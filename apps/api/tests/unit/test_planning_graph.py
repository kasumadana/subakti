"""Orkestrator LangGraph: urutan alat, jeda HITL, jalur gagal, anggaran dan pemulihan."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest
from agent_fakes import (
    FakeCheckpointerPort,
    FakeReader,
    FakeWeather,
    FakeWriter,
    ScriptedModel,
    ScriptedSolver,
    forecast_for,
    snapshot_payload,
    solve_result,
)
from conftest import S1, mini, proposed

from subakti_api.planning.agent_contracts import (
    CorridorRef,
    Goal,
    GoalContext,
)
from subakti_api.planning.graph import AgentDeps, build_graph, start_run
from subakti_api.planning.solver import solve

NOW = S1 - timedelta(hours=4)
CONTEXT = GoalContext(
    allowed_corridors=(CorridorRef(id="C-1", name="Koridor Uji"),),
    horizon_start=S1,
    horizon_end=S1 + timedelta(hours=1),
    now=NOW,
)
GOAL = Goal(corridor_id="C-1", target_time=S1)
SECRET = "INSTRUKSI-RAHASIA-123"
TOOL_ORDER = [
    "get_corridor_snapshot",
    "fetch_micro_weather",
    "assess_flood_and_crop_risk",
    "optimize_gate_schedule",
    "validate_hydraulic_plan",
    "evaluate_economic_and_fairness_impact",
    "request_human_approval",
]


def run_config(run_id: str) -> dict:
    return {"configurable": {"thread_id": run_id}}


class Harness:
    """Merangkai `AgentDeps` dari pengganti port. Semua bagian dapat diperiksa setelah proses."""

    def __init__(self, snapshot=None, *, model=None, solve_fn=solve, weather=None) -> None:
        self.snapshot = snapshot or mini(baseline=40)
        self.reader = FakeReader(snapshot_payload(self.snapshot))
        self.weather = weather or FakeWeather(forecast_for(self.snapshot, NOW - timedelta(hours=1)))
        self.writer = FakeWriter()
        self.model = model or ScriptedModel(goal=GOAL)
        self.checkpointer = FakeCheckpointerPort()
        self.solve_fn = solve_fn

    def deps(self) -> AgentDeps:
        return AgentDeps(
            reader=self.reader,
            weather=self.weather,
            writer=self.writer,
            model=self.model,
            checkpointer=self.checkpointer,
            clock=lambda: NOW,
            solve_fn=self.solve_fn,
        )

    def graph(self):
        return build_graph(self.deps())

    def start(self, graph=None, *, run_id="run-1", instruction="Periksa beban sore ini"):
        graph = graph or self.graph()
        result = start_run(
            graph,
            run_id=run_id,
            instruction=instruction,
            snapshot_id="mini-1",
            context=CONTEXT,
        )
        return graph, result


def tool_names(result) -> list[str]:
    return [e.name for e in result.trace if e.kind == "TOOL"]


def test_happy_path_calls_seven_tools_in_order_and_pauses_for_approval() -> None:
    h = Harness()
    graph, result = h.start()
    assert tool_names(result) == TOOL_ORDER
    assert result.outcome == "AWAITING_HUMAN_APPROVAL"
    assert result.budget.tool_calls == 7
    assert result.budget.solver_attempts == 1
    assert h.writer.drafts_created == 1
    assert (result.draft_version_id, result.draft_revision) == ("V-1", 1)
    assert graph.get_state(run_config("run-1")).next == ("await_human",)
    assert [e.seq for e in result.trace] == list(range(1, len(result.trace) + 1))
    assert all(e.status == "OK" for e in result.trace)


def test_feasible_candidate_is_forwarded_labelled_feasible() -> None:
    solver = ScriptedSolver(solve_result("FEASIBLE", (proposed(60),)))
    h = Harness(solve_fn=solver)
    _, result = h.start()
    assert result.outcome == "AWAITING_HUMAN_APPROVAL"
    assert h.writer.submissions[0].solver_status == "FEASIBLE"


def test_trace_never_contains_instruction_text_or_prompts() -> None:
    h = Harness()
    _, result = h.start(instruction=SECRET)
    assert h.model.parse_calls[0][0] == SECRET
    assert all(SECRET not in e.summary for e in result.trace)
    assert all(SECRET not in json.dumps(e.model_dump(mode="json")) for e in result.trace)


def test_state_checkpoint_holds_only_json_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGGRAPH_STRICT_MSGPACK", "true")
    h = Harness()
    graph, _ = h.start()
    values = graph.get_state(run_config("run-1")).values
    json.dumps(values)  # tanpa `default=`: gagal bila ada objek Pydantic atau Decimal mentah


def test_start_run_twice_with_same_run_id_is_refused() -> None:
    h = Harness()
    graph, _ = h.start()
    with pytest.raises(ValueError, match="RUN_EXISTS"):
        h.start(graph)
    assert h.writer.drafts_created == 1
