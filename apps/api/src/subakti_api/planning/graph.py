"""Orkestrator agen LangGraph: tujuh alat bertipe, jeda persetujuan manusia, jejak terstruktur.

Graf hanya memilih urutan alat dari hasil alat. Agen tidak punya alat untuk menyetujui,
mengonfirmasi, atau menerbitkan: draf disimpan lewat `DraftWriterPort.create_draft` lalu proses
berhenti di `interrupt` sampai server meneruskan keputusan manusia.

State graf hanya berisi nilai JSON polos (`model_dump(mode="json")`) agar checkpoint tidak
bergantung pada tipe kustom. Setiap node memuat modelnya kembali dari dict.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, ValidationError

from subakti_api.planning.agent_contracts import (
    AgentResult,
    Budget,
    Clarification,
    GateRationale,
    Goal,
    GoalContext,
    HumanDecision,
    ModelUnavailableError,
    Refusal,
    SolverParams,
    ToolError,
    TraceEvent,
    ValidatedCandidate,
    WeatherForecast,
)
from subakti_api.planning.contracts import (
    FrozenSnapshot,
    ImpactMetrics,
    SolveResult,
    ValidationResult,
    snapshot_hash,
)
from subakti_api.planning.narration import (
    build_decision_facts,
    compose_rationales,
    resolve_goal,
    sanitize_clarification,
    template_rationales,
)
from subakti_api.planning.ports import (
    CheckpointerPort,
    DraftWriterPort,
    PlannerModelPort,
    SnapshotReaderPort,
    WeatherPort,
)
from subakti_api.planning.solver import solve
from subakti_api.planning.tools import (
    assess_flood_and_crop_risk,
    evaluate_economic_and_fairness_impact,
    fetch_micro_weather,
    get_corridor_snapshot,
    next_solver_params,
    optimize_gate_schedule,
    request_human_approval,
    validate_hydraulic_plan,
)
from subakti_api.planning.validator import input_blocker

CANDIDATE_STATUSES = ("OPTIMAL", "FEASIBLE")


class AgentState(TypedDict, total=False):
    """Nilai JSON polos. Masukan: `run_id`, `instruction`, `snapshot_id`, `context`."""

    run_id: str
    instruction: str
    snapshot_id: str
    context: dict[str, Any]
    goal: dict[str, Any]
    snapshot: dict[str, Any]
    weather: dict[str, Any]
    risk: dict[str, Any]
    params: dict[str, Any]
    solved: dict[str, Any]
    validation: dict[str, Any] | None
    candidate: dict[str, Any]
    impact: dict[str, Any]
    rationales: list[dict[str, Any]]
    receipt: dict[str, Any]
    decision: dict[str, Any]
    budget: dict[str, Any]
    trace: list[dict[str, Any]]
    outcome: str
    reason: str | None


@dataclass(frozen=True, slots=True)
class AgentDeps:
    """Ketergantungan luar disuntikkan. `planning/` tidak mengenal penyedia atau basis data."""

    reader: SnapshotReaderPort
    weather: WeatherPort
    writer: DraftWriterPort
    model: PlannerModelPort
    checkpointer: CheckpointerPort
    clock: Callable[[], datetime]
    # Placeholder berlabel sampai C11 menetapkan batas usia prakiraan per sumber.
    weather_max_age: timedelta = timedelta(hours=3)
    allow_demo_weather: bool = True
    solve_fn: Callable[..., SolveResult] = solve


def _dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")


class _Step:
    """Satu langkah graf: memuat anggaran, mengukur durasi dan menulis satu baris jejak."""

    def __init__(
        self, state: AgentState, name: str, *, kind: Literal["TOOL", "DECISION"] = "TOOL"
    ) -> None:
        self.state = state
        self.name = name
        self.kind = kind
        self.started = time.monotonic()
        self.budget = Budget.model_validate(state["budget"])

    def update(
        self,
        summary: str,
        *,
        budget: Budget | None = None,
        status: Literal["OK", "FAILED", "STOPPED"] = "OK",
        **fields: Any,
    ) -> dict[str, Any]:
        events = list(self.state.get("trace", []))
        event = TraceEvent(
            seq=len(events) + 1,
            kind=self.kind,
            name=self.name,
            status=status,
            summary=summary,
            duration_ms=int((time.monotonic() - self.started) * 1000),
        )
        return {**fields, "budget": _dump(budget or self.budget), "trace": [*events, _dump(event)]}


def _snapshot(state: AgentState) -> FrozenSnapshot:
    return FrozenSnapshot.model_validate(state["snapshot"])


def build_graph(deps: AgentDeps) -> CompiledStateGraph:
    def ingest_goal(state: AgentState) -> dict[str, Any]:
        step = _Step(state, "interpret_goal", kind="DECISION")
        context = GoalContext.model_validate(state["context"])
        try:
            decision = resolve_goal(deps.model, state["instruction"], context)
        except ModelUnavailableError:
            return step.update(
                "model bahasa tidak tersedia",
                status="FAILED",
                outcome="PROVIDER_UNAVAILABLE",
                reason="MODEL_UNAVAILABLE",
            )
        except ValidationError:
            return step.update(
                "keluaran model tidak sesuai bentuk tujuan",
                status="FAILED",
                outcome="PROVIDER_UNAVAILABLE",
                reason="MODEL_INVALID_OUTPUT",
            )
        if isinstance(decision, Refusal):
            return step.update(
                "koridor tidak berizin",
                status="STOPPED",
                outcome="REFUSED",
                reason=decision.reason,
            )
        if isinstance(decision, Clarification):
            question = sanitize_clarification(decision.question)
            return step.update(
                f"perlu klarifikasi: {question}",
                status="STOPPED",
                outcome="NEEDS_CLARIFICATION",
                reason="AMBIGUOUS_GOAL",
            )
        return step.update(
            f"tujuan diterima untuk koridor {decision.corridor_id}", goal=_dump(decision)
        )

    def load_snapshot(state: AgentState) -> dict[str, Any]:
        step = _Step(state, "get_corridor_snapshot")
        budget = step.budget.spend()
        goal = Goal.model_validate(state["goal"])
        try:
            snapshot = get_corridor_snapshot(
                deps.reader, corridor_id=goal.corridor_id, snapshot_id=state["snapshot_id"]
            )
        except ToolError as error:
            return step.update(
                f"gagal: {error.code}",
                budget=budget,
                status="FAILED",
                outcome="DATA_UNAVAILABLE",
                reason=error.code,
            )
        blocker = input_blocker(snapshot)
        if blocker is not None:
            return step.update(
                f"data belum cukup: {blocker.reason}",
                budget=budget,
                status="STOPPED",
                outcome="DATA_UNAVAILABLE",
                reason=blocker.reason,
            )
        summary = f"{len(snapshot.gates)} pintu, {len(snapshot.slot_starts)} slot"
        return step.update(summary, budget=budget, snapshot=_dump(snapshot))

    def load_weather(state: AgentState) -> dict[str, Any]:
        step = _Step(state, "fetch_micro_weather")
        budget = step.budget.spend()
        goal = Goal.model_validate(state["goal"])
        try:
            forecast = fetch_micro_weather(
                deps.weather,
                corridor_id=goal.corridor_id,
                snapshot=_snapshot(state),
                now=deps.clock(),
                max_age=deps.weather_max_age,
                allow_demo=deps.allow_demo_weather,
            )
        except ToolError as error:
            return step.update(
                f"gagal: {error.code}",
                budget=budget,
                status="FAILED",
                outcome="DATA_UNAVAILABLE",
                reason=error.code,
            )
        missing = sum(
            1 for p in forecast.points if p.upstream_mm is None or p.downstream_mm is None
        )
        summary = f"sumber {forecast.source}, {missing} titik kosong"
        if forecast.is_demo:
            summary += " (DEMO)"
        return step.update(summary, budget=budget, weather=_dump(forecast))

    def assess_risk(state: AgentState) -> dict[str, Any]:
        step = _Step(state, "assess_flood_and_crop_risk")
        budget = step.budget.spend()
        risk = assess_flood_and_crop_risk(
            _snapshot(state), WeatherForecast.model_validate(state["weather"])
        )
        if risk.status == "AVAILABLE":
            summary = f"{sum(1 for z in risk.zone_loads if z.exceeds)} slot zona melebihi kapasitas"
        else:
            summary = f"tidak tersedia: {risk.reason}"
        return step.update(summary, budget=budget, risk=_dump(risk))

    def optimize(state: AgentState) -> dict[str, Any]:
        step = _Step(state, "optimize_gate_schedule")
        snapshot = _snapshot(state)
        params = SolverParams.model_validate(state.get("params") or {})
        budget = step.budget.start_attempt(params.fingerprint(snapshot_hash(snapshot)))
        solved = optimize_gate_schedule(snapshot, params, solve_fn=deps.solve_fn)
        return step.update(
            f"status {solved.status}",
            budget=budget,
            params=_dump(params),
            solved=_dump(solved),
            validation=None,
        )

    def validate(state: AgentState) -> dict[str, Any]:
        step = _Step(state, "validate_hydraulic_plan")
        budget = step.budget.spend()
        solved = SolveResult.model_validate(state["solved"])
        validation = validate_hydraulic_plan(_snapshot(state), solved)
        if validation.violations:
            codes = ", ".join(dict.fromkeys(v.code for v in validation.violations))
            summary = (
                f"hasil {validation.status}, {len(validation.violations)} pelanggaran ({codes})"
            )
        else:
            summary = f"hasil {validation.status}, 0 pelanggaran"
        return step.update(summary, budget=budget, validation=_dump(validation))

    def evaluate_impact(state: AgentState) -> dict[str, Any]:
        step = _Step(state, "evaluate_economic_and_fairness_impact")
        budget = step.budget.spend()
        candidate = ValidatedCandidate.from_checked(
            SolveResult.model_validate(state["solved"]),
            ValidationResult.model_validate(state["validation"]),
        )
        impact = evaluate_economic_and_fairness_impact(_snapshot(state), candidate)
        summary = f"dampak {impact.status}" + (f": {impact.reason}" if impact.reason else "")
        return step.update(summary, budget=budget, candidate=_dump(candidate), impact=_dump(impact))

    def retry_or_stop(state: AgentState) -> dict[str, Any]:
        """Percobaan ulang hanya dengan alternatif sah dan selama anggaran cukup."""
        step = _Step(state, "plan_next_attempt", kind="DECISION")
        solved = SolveResult.model_validate(state["solved"])
        raw = state.get("validation")
        checked = None if raw is None else ValidationResult.model_validate(raw)
        following = next_solver_params(
            SolverParams.model_validate(state["params"]), solved=solved, validation=checked
        )
        if following is None:
            reason = (
                (solved.reason or solved.status)
                if checked is None
                else f"VALIDATION_{checked.status}"
            )
            return step.update(
                f"tidak ada alternatif sah: {reason}",
                status="STOPPED",
                outcome="NO_VALID_PLAN",
                reason=reason,
            )
        if not step.budget.may_attempt_solver():
            return step.update(
                "batas percobaan solver atau panggilan alat tercapai",
                status="STOPPED",
                outcome="BUDGET_EXHAUSTED",
                reason="SOLVER_BUDGET",
            )
        if following.fingerprint(snapshot_hash(_snapshot(state))) in step.budget.seen_params:
            return step.update(
                "parameter solver identik sudah dicoba",
                status="STOPPED",
                outcome="BUDGET_EXHAUSTED",
                reason="REPEATED_SOLVER_PARAMS",
            )
        return step.update(
            f"percobaan ulang: batas waktu {following.time_limit_sec:g} dtk, seed {following.seed}",
            params=_dump(following),
        )

    def narrate(state: AgentState) -> dict[str, Any]:
        step = _Step(state, "compose_rationales", kind="DECISION")
        facts = build_decision_facts(
            _snapshot(state),
            ValidatedCandidate.model_validate(state["candidate"]),
            ImpactMetrics.model_validate(state["impact"]),
            WeatherForecast.model_validate(state["weather"]),
        )
        rationales = compose_rationales(deps.model, facts)
        source = "templat deterministik" if rationales == template_rationales(facts) else "model"
        return step.update(
            f"alasan per pintu dari {source}", rationales=[_dump(r) for r in rationales]
        )

    def save_draft(state: AgentState) -> dict[str, Any]:
        step = _Step(state, "request_human_approval")
        budget = step.budget.spend()
        receipt = request_human_approval(
            deps.writer,
            run_id=state["run_id"],
            snapshot=_snapshot(state),
            candidate=ValidatedCandidate.model_validate(state["candidate"]),
            impact=ImpactMetrics.model_validate(state["impact"]),
            rationales=tuple(GateRationale.model_validate(r) for r in state["rationales"]),
        )
        summary = f"draf {receipt.version_id} revisi {receipt.revision} menunggu keputusan manusia"
        return step.update(
            summary,
            budget=budget,
            receipt=asdict(receipt),
            outcome="AWAITING_HUMAN_APPROVAL",
            reason=None,
        )

    def await_human(state: AgentState) -> dict[str, Any]:
        # Node berjalan ulang dari awal saat dilanjutkan: tanpa efek samping sebelum `interrupt`.
        receipt = state["receipt"]
        decision = interrupt(
            {
                "type": "HUMAN_APPROVAL",
                "run_id": state["run_id"],
                "version_id": receipt["version_id"],
                "revision": receipt["revision"],
                "candidate_hash": ValidatedCandidate.model_validate(
                    state["candidate"]
                ).validation.candidate_hash,
            }
        )
        return {"decision": decision}

    def finish(state: AgentState) -> dict[str, Any]:
        """Teruskan keputusan manusia. Agen tidak menyetujui sendiri, server menunggu kesiapan."""
        step = _Step(state, "human_decision", kind="DECISION")
        kind = HumanDecision.model_validate(state["decision"]).kind
        outcome = "HUMAN_APPROVED" if kind == "APPROVE" else "HUMAN_REJECTED"
        return step.update(f"keputusan manusia diteruskan: {kind}", outcome=outcome, reason=None)

    def continue_to(target: str) -> Callable[[AgentState], str]:
        """Lanjut ke `target` kecuali node sebelumnya sudah menetapkan hasil akhir."""

        def route(state: AgentState) -> str:
            return END if state.get("outcome") else target

        return route

    def route_after_optimize(state: AgentState) -> str:
        status = SolveResult.model_validate(state["solved"]).status
        return "validate" if status in CANDIDATE_STATUSES else "retry_or_stop"

    def route_after_validate(state: AgentState) -> str:
        valid = (state["validation"] or {}).get("status") == "VALID"
        return "evaluate_impact" if valid else "retry_or_stop"

    graph = StateGraph(AgentState)
    nodes = {
        "ingest_goal": ingest_goal,
        "load_snapshot": load_snapshot,
        "load_weather": load_weather,
        "assess_risk": assess_risk,
        "optimize": optimize,
        "validate": validate,
        "retry_or_stop": retry_or_stop,
        "evaluate_impact": evaluate_impact,
        "narrate": narrate,
        "save_draft": save_draft,
        "await_human": await_human,
        "finish": finish,
    }
    for name, node in nodes.items():
        graph.add_node(name, node)
    graph.add_edge(START, "ingest_goal")
    for source, target in (
        ("ingest_goal", "load_snapshot"),
        ("load_snapshot", "load_weather"),
        ("load_weather", "assess_risk"),
        ("retry_or_stop", "optimize"),
    ):
        graph.add_conditional_edges(source, continue_to(target), {target: target, END: END})
    graph.add_edge("assess_risk", "optimize")
    graph.add_conditional_edges(
        "optimize", route_after_optimize, {"validate": "validate", "retry_or_stop": "retry_or_stop"}
    )
    graph.add_conditional_edges(
        "validate",
        route_after_validate,
        {"evaluate_impact": "evaluate_impact", "retry_or_stop": "retry_or_stop"},
    )
    for source, target in (
        ("evaluate_impact", "narrate"),
        ("narrate", "save_draft"),
        ("save_draft", "await_human"),
        ("await_human", "finish"),
        ("finish", END),
    ):
        graph.add_edge(source, target)
    return graph.compile(checkpointer=deps.checkpointer.get_checkpointer())


def _config(run_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": run_id}}


def _result(graph: CompiledStateGraph, run_id: str) -> AgentResult:
    values = graph.get_state(_config(run_id)).values
    receipt = values.get("receipt") or {}
    return AgentResult(
        run_id=run_id,
        outcome=values["outcome"],
        reason=values.get("reason"),
        trace=tuple(TraceEvent.model_validate(e) for e in values.get("trace", [])),
        budget=Budget.model_validate(values["budget"]),
        draft_version_id=receipt.get("version_id"),
        draft_revision=receipt.get("revision"),
    )


def start_run(
    graph: CompiledStateGraph,
    *,
    run_id: str,
    instruction: str,
    snapshot_id: str,
    context: GoalContext,
) -> AgentResult:
    """Mulai proses baru. `run_id` menjadi `thread_id` checkpoint dan tidak boleh dipakai ulang.

    Kegagalan bisnis menjadi `AgentResult` dengan `outcome` dan `reason`. Galat infrastruktur
    (pembaca, penulis draf, checkpointer) sengaja merambat: A2 memetakannya ke
    `MODEL_EXECUTION_FAILED` dan memulai proses baru dengan `run_id` lain.
    """
    config = _config(run_id)
    if graph.get_state(config).values:
        raise ValueError("RUN_EXISTS")
    graph.invoke(
        {
            "run_id": run_id,
            "instruction": instruction,
            "snapshot_id": snapshot_id,
            "context": _dump(context),
            "budget": _dump(Budget()),
            "trace": [],
        },
        config,
    )
    return _result(graph, run_id)


def resume_run(graph: CompiledStateGraph, *, run_id: str, decision: HumanDecision) -> AgentResult:
    """Teruskan keputusan manusia ke proses yang berhenti di jeda persetujuan.

    Server wajib sudah memvalidasi aktor dan revisi. Di sini hanya dijaga bahwa proses memang
    sedang menunggu dan bahwa keputusan menunjuk draf yang sama dengan yang dijeda.
    """
    config = _config(run_id)
    paused = graph.get_state(config)
    if paused.next != ("await_human",):
        raise ValueError("NO_PENDING_APPROVAL")
    if decision.version_id != paused.values["receipt"]["version_id"]:
        raise ValueError("VERSION_MISMATCH")
    graph.invoke(Command(resume=_dump(decision)), config)
    return _result(graph, run_id)
