"""Agent run orchestration, durable event log, and SSE streaming service (BE-04 / F04)."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncIterable
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

import ortools
from fastapi import BackgroundTasks
from fastapi.sse import ServerSentEvent
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from subakti_api.auth.dependencies import ensure_corridor_access
from subakti_api.config import settings
from subakti_api.errors import ApiError
from subakti_api.planning.agent_contracts import (
    Budget,
    CorridorRef,
    GoalContext,
    HumanDecision,
)
from subakti_api.planning.graph import AgentDeps, build_graph, resume_run
from subakti_api.schemas.auth import SessionMode
from subakti_api.schemas.runs import (
    CreateRunRequest,
    RunAcceptedResponse,
    RunDetailResponse,
    RunTraceEventOut,
)
from subakti_api.schemas.snapshot import CorridorSnapshotResponse
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.llm import build_planner_model
from subakti_api.services.planning_adapters import (
    DbDraftWriterPort,
    DbSnapshotReaderPort,
    DbWeatherPort,
    InMemoryCheckpointerPort,
    build_frozen_snapshot_dict,
)
from subakti_api.services.snapshot_service import build_corridor_snapshot

TERMINAL_RUN_STATUSES = frozenset({"AWAITING_APPROVAL", "COMPLETED", "FAILED"})


def _compute_run_idempotency_hash(req: CreateRunRequest) -> str:
    payload = {
        "corridorId": req.corridor_id,
        "instruction": req.instruction,
        "horizonDate": req.horizon_date.isoformat() if req.horizon_date else None,
        "triggerType": req.trigger_type,
        "parentRunId": req.parent_run_id,
        "sandboxScenario": (
            req.sandbox_scenario.model_dump(mode="json", by_alias=True)
            if req.sandbox_scenario is not None
            else None
        ),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _find_existing_run_by_idempotency(
    db: Session,
    *,
    corridor_id: str,
    mode: SessionMode,
    isolation_session_id: str,
    idempotency_key: str,
) -> dict[str, Any] | None:
    row = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, mode, status, instruction, trigger_type,
                       idempotency_payload_hash, created_at
                FROM agent_runs
                WHERE corridor_id = :corridor_id
                  AND mode = :mode
                  AND isolation_session_id = :isolation_session_id
                  AND idempotency_key = :idempotency_key
                LIMIT 1
                """
            ),
            {
                "corridor_id": corridor_id,
                "mode": mode.value,
                "isolation_session_id": isolation_session_id,
                "idempotency_key": idempotency_key,
            },
        )
        .mappings()
        .first()
    )
    return dict(row) if row is not None else None


def _handle_existing_idempotent_run(
    existing: dict[str, Any],
    *,
    req: CreateRunRequest,
    payload_hash: str,
) -> RunAcceptedResponse:
    stored_hash = existing.get("idempotency_payload_hash")
    if stored_hash is not None:
        matched = stored_hash == payload_hash
    else:
        matched = (
            existing["instruction"] == req.instruction
            and existing["trigger_type"] == req.trigger_type
        )
    if not matched:
        raise ApiError(
            status_code=409,
            code="IDEMPOTENCY_PAYLOAD_MISMATCH",
            message="idempotencyKey sudah dipakai untuk payload proses berbeda.",
        )
    return RunAcceptedResponse(
        runId=str(existing["id"]),
        corridorId=str(existing["corridor_id"]),
        mode=SessionMode(existing["mode"]),
        status=str(existing["status"]),
        streamUrl=f"/api/v1/runs/{existing['id']}/stream",
        createdAt=existing["created_at"],
        deduplicated=True,
    )


def _append_run_event(
    db: Session,
    *,
    run_id: str,
    event_type: str,
    payload: dict[str, Any],
) -> int:
    # Serialize sequence assignment per run_id across background tasks and API requests.
    db.execute(
        text("SELECT 1 FROM agent_runs WHERE id = :run_id FOR UPDATE"),
        {"run_id": run_id},
    )
    next_seq = int(
        db.execute(
            text("SELECT COALESCE(MAX(seq), 0) + 1 FROM agent_run_events WHERE run_id = :run_id"),
            {"run_id": run_id},
        ).scalar_one()
    )
    db.execute(
        text(
            """
            INSERT INTO agent_run_events (run_id, seq, event_type, payload_json)
            VALUES (:run_id, :seq, :event_type, CAST(:payload AS jsonb))
            """
        ),
        {
            "run_id": run_id,
            "seq": next_seq,
            "event_type": event_type,
            "payload": json.dumps(payload),
        },
    )
    return next_seq


def create_run_record(
    db: Session,
    *,
    session: AuthenticatedSession,
    req: CreateRunRequest,
    blocked_gate_ids: tuple[str, ...] = (),
    commit: bool = True,
) -> tuple[RunAcceptedResponse, dict[str, Any] | None]:
    """Persist a new `RUNNING` agent run and its frozen snapshot, returning background job spec.

    If `idempotency_key` matches an existing run with identical inputs, returns the existing run
    with `deduplicated=True` and `job=None` so the caller does not re-execute the graph.
    """
    if req.sandbox_scenario is not None and session.mode != SessionMode.SANDBOX:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN_SCOPE",
            message="Parameter sandboxScenario hanya diizinkan pada mode SANDBOX.",
        )

    payload_hash = _compute_run_idempotency_hash(req) if req.idempotency_key else None
    if req.idempotency_key and payload_hash is not None:
        existing = _find_existing_run_by_idempotency(
            db,
            corridor_id=req.corridor_id,
            mode=session.mode,
            isolation_session_id=session.isolation_session_id,
            idempotency_key=req.idempotency_key,
        )
        if existing is not None:
            return (
                _handle_existing_idempotent_run(existing, req=req, payload_hash=payload_hash),
                None,
            )

    captured_at = datetime.now(UTC)
    horizon_date: date | None = req.horizon_date
    snapshot_out: CorridorSnapshotResponse = build_corridor_snapshot(
        db,
        corridor_id=req.corridor_id,
        session=session,
        horizon_date=horizon_date,
        now=captured_at,
        full_corridor_scope=True,
    )

    scenario = req.sandbox_scenario
    effective_blocked = tuple(
        dict.fromkeys([*blocked_gate_ids, *(scenario.blocked_gate_ids if scenario else [])])
    )
    rainfall_mult = scenario.rainfall_multiplier if scenario else 1.0

    frozen_dict = build_frozen_snapshot_dict(
        snapshot_out,
        mode=session.mode,
        blocked_gate_ids=effective_blocked,
        rainfall_multiplier=rainfall_mult,
    )

    _, llm_provider, llm_model = build_planner_model()
    run_id = f"run_{uuid4().hex[:16]}"
    now_utc = datetime.now(UTC)

    def _insert_run_and_start_event() -> None:
        db.execute(
            text(
                """
                INSERT INTO agent_runs (
                    id, corridor_id, mode, isolation_session_id, trigger_type,
                    input_snapshot_id, parent_run_id, status, tool_calls, solver_attempts,
                    ortools_version, tool_schema_version, llm_provider, llm_model,
                    instruction, frozen_snapshot_json, idempotency_key,
                    idempotency_payload_hash, created_at
                )
                VALUES (
                    :id, :corridor_id, :mode, :isolation_session_id, :trigger_type,
                    :input_snapshot_id, :parent_run_id, 'RUNNING', 0, 0,
                    :ortools_version, '0.3.0', :llm_provider, :llm_model,
                    :instruction, CAST(:frozen_snapshot_json AS jsonb), :idempotency_key,
                    :idempotency_payload_hash, :created_at
                )
                """
            ),
            {
                "id": run_id,
                "corridor_id": req.corridor_id,
                "mode": session.mode.value,
                "isolation_session_id": session.isolation_session_id,
                "trigger_type": req.trigger_type,
                "input_snapshot_id": snapshot_out.snapshot_id,
                "parent_run_id": req.parent_run_id,
                "ortools_version": ortools.__version__,
                "llm_provider": llm_provider,
                "llm_model": llm_model,
                "instruction": req.instruction,
                "frozen_snapshot_json": json.dumps(frozen_dict),
                "idempotency_key": req.idempotency_key,
                "idempotency_payload_hash": payload_hash,
                "created_at": now_utc,
            },
        )
        _append_run_event(
            db,
            run_id=run_id,
            event_type="run_started",
            payload={
                "kind": "DECISION",
                "name": "run_started",
                "status": "OK",
                "summary": f"Proses agen dimulai untuk koridor {req.corridor_id}.",
                "durationMs": 0,
                "data": {
                    "corridorId": req.corridor_id,
                    "mode": session.mode.value,
                    "triggerType": req.trigger_type,
                    "snapshotId": snapshot_out.snapshot_id,
                    "llmProvider": llm_provider,
                    "llmModel": llm_model,
                },
            },
        )

    if req.idempotency_key and payload_hash is not None:
        try:
            with db.begin_nested():
                _insert_run_and_start_event()
        except IntegrityError:
            existing = _find_existing_run_by_idempotency(
                db,
                corridor_id=req.corridor_id,
                mode=session.mode,
                isolation_session_id=session.isolation_session_id,
                idempotency_key=req.idempotency_key,
            )
            if existing is not None:
                return (
                    _handle_existing_idempotent_run(existing, req=req, payload_hash=payload_hash),
                    None,
                )
            raise
    else:
        _insert_run_and_start_event()

    if commit:
        db.commit()

    allowed_corridors = tuple(
        CorridorRef(id=cid, name=snapshot_out.corridor.name if cid == req.corridor_id else cid)
        for cid in session.allowed_corridor_ids
    )
    goal_context = GoalContext(
        allowed_corridors=allowed_corridors,
        horizon_start=snapshot_out.horizon.start,
        horizon_end=snapshot_out.horizon.end,
        now=snapshot_out.horizon.frozen_through,
    )

    job: dict[str, Any] = {
        "run_id": run_id,
        "corridor_id": req.corridor_id,
        "mode": session.mode,
        "isolation_session_id": session.isolation_session_id,
        "user_id": session.user_id,
        "instruction": req.instruction,
        "snapshot_out": snapshot_out,
        "frozen_dict": frozen_dict,
        "goal_context": goal_context,
        "rainfall_multiplier": rainfall_mult,
    }

    accepted = RunAcceptedResponse(
        runId=run_id,
        corridorId=req.corridor_id,
        mode=session.mode,
        status="RUNNING",
        streamUrl=f"/api/v1/runs/{run_id}/stream",
        createdAt=now_utc,
        deduplicated=False,
    )
    return accepted, job


def execute_run_job(engine: Engine, job: dict[str, Any]) -> None:
    """Execute the LangGraph orchestrator in a background task with its own DB session."""
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    run_id: str = job["run_id"]
    corridor_id: str = job["corridor_id"]
    mode: SessionMode = job["mode"]
    isolation_session_id: str = job["isolation_session_id"]
    user_id: str = job["user_id"]
    instruction: str = job["instruction"]
    snapshot_out: CorridorSnapshotResponse = job["snapshot_out"]
    frozen_dict: dict[str, Any] = job["frozen_dict"]
    goal_context: GoalContext = job["goal_context"]

    model_port, _, _ = build_planner_model()
    slot_starts = tuple(s.slot_start for s in snapshot_out.weather.series)

    db = session_factory()
    try:
        deps = AgentDeps(
            reader=DbSnapshotReaderPort(frozen_dict),
            weather=DbWeatherPort(
                snapshot_out,
                mode=mode,
                rainfall_multiplier=float(job.get("rainfall_multiplier", 1.0)),
            ),
            writer=DbDraftWriterPort(
                db,
                corridor_id=corridor_id,
                mode=mode,
                isolation_session_id=isolation_session_id,
                baseline_openings=snapshot_out.baseline_policy.initial_openings,
                slot_starts=slot_starts,
                created_by=user_id,
            ),
            model=model_port,
            checkpointer=InMemoryCheckpointerPort(),
            clock=lambda: snapshot_out.captured_at,
            allow_demo_weather=(mode != SessionMode.OPERATIONAL),
        )
        graph = build_graph(deps)
        config: dict[str, Any] = {"configurable": {"thread_id": run_id}}
        initial_state: dict[str, Any] = {
            "run_id": run_id,
            "instruction": instruction,
            "snapshot_id": snapshot_out.snapshot_id,
            "context": goal_context.model_dump(mode="json"),
            "budget": Budget().model_dump(mode="json"),
            "trace": [],
        }

        emitted_trace_count = 0
        for chunk in graph.stream(initial_state, config, stream_mode="updates"):
            if not isinstance(chunk, dict):
                continue
            for node_name, update in chunk.items():
                if not isinstance(update, dict):
                    continue
                trace_rows = update.get("trace")
                if isinstance(trace_rows, list) and len(trace_rows) > emitted_trace_count:
                    for item in trace_rows[emitted_trace_count:]:
                        kind = str(item.get("kind") or "TOOL")
                        event_type = "tool_step" if kind == "TOOL" else "decision_step"
                        _append_run_event(
                            db,
                            run_id=run_id,
                            event_type=event_type,
                            payload={
                                "kind": kind,
                                "name": item.get("name"),
                                "status": item.get("status"),
                                "summary": item.get("summary"),
                                "durationMs": item.get("duration_ms"),
                                "data": {"node": node_name, "traceSeq": item.get("seq")},
                            },
                        )
                    emitted_trace_count = len(trace_rows)
                    db.commit()

                receipt = update.get("receipt")
                if isinstance(receipt, dict) and receipt.get("version_id"):
                    _append_run_event(
                        db,
                        run_id=run_id,
                        event_type="draft_created",
                        payload={
                            "kind": "TOOL",
                            "name": "draft_created",
                            "status": "OK",
                            "summary": (
                                f"Draf {receipt['version_id']} revisi {receipt['revision']} "
                                "tersimpan menunggu persetujuan."
                            ),
                            "durationMs": 0,
                            "data": {
                                "versionId": receipt["version_id"],
                                "revision": receipt["revision"],
                                "deduplicated": bool(receipt.get("deduplicated", False)),
                            },
                        },
                    )
                    db.commit()

        state = graph.get_state(config).values
        outcome = str(state.get("outcome") or "FAILED")
        reason = state.get("reason")
        budget_raw = state.get("budget") or {}
        tool_calls = int(budget_raw.get("tool_calls", 0))
        solver_attempts = int(budget_raw.get("solver_attempts", 0))
        solved_raw = state.get("solved") or {}
        params_raw = state.get("params") or {}
        solver_params_json = json.dumps(params_raw) if params_raw else None
        num_workers = solved_raw.get("num_workers")
        time_limit_sec = (
            solved_raw.get("time_limit_sec")
            if solved_raw.get("time_limit_sec") is not None
            else params_raw.get("time_limit_sec")
        )
        random_seed = (
            solved_raw.get("random_seed")
            if solved_raw.get("random_seed") is not None
            else params_raw.get("seed")
        )

        if outcome == "AWAITING_HUMAN_APPROVAL":
            run_status = "AWAITING_APPROVAL"
            finished_at = None
        elif outcome in ("HUMAN_APPROVED", "HUMAN_REJECTED", "NEEDS_CLARIFICATION", "REFUSED"):
            run_status = "COMPLETED"
            finished_at = datetime.now(UTC)
        else:
            run_status = "FAILED"
            finished_at = datetime.now(UTC)

        db.execute(
            text(
                """
                UPDATE agent_runs
                   SET status = :status,
                       outcome = :outcome,
                       reason = :reason,
                       tool_calls = :tool_calls,
                       solver_attempts = :solver_attempts,
                       solver_params_json = CAST(:solver_params_json AS jsonb),
                       num_workers = :num_workers,
                       time_limit_sec = :time_limit_sec,
                       random_seed = :random_seed,
                       finished_at = :finished_at
                 WHERE id = :run_id
                """
            ),
            {
                "run_id": run_id,
                "status": run_status,
                "outcome": outcome,
                "reason": reason,
                "tool_calls": tool_calls,
                "solver_attempts": solver_attempts,
                "solver_params_json": solver_params_json,
                "num_workers": num_workers,
                "time_limit_sec": time_limit_sec,
                "random_seed": random_seed,
                "finished_at": finished_at,
            },
        )
        _append_run_event(
            db,
            run_id=run_id,
            event_type="run_finished",
            payload={
                "kind": "DECISION",
                "name": "run_finished",
                "status": "OK" if run_status != "FAILED" else "STOPPED",
                "summary": f"Status proses: {run_status} ({outcome}).",
                "durationMs": 0,
                "data": {
                    "runStatus": run_status,
                    "outcome": outcome,
                    "reason": reason,
                    "toolCalls": tool_calls,
                    "solverAttempts": solver_attempts,
                },
            },
        )
        db.commit()
    except Exception as exc:  # noqa: BLE001 — record terminal run failure safely
        db.rollback()
        try:
            db.execute(
                text(
                    """
                    UPDATE agent_runs
                       SET status = 'FAILED',
                           outcome = 'MODEL_EXECUTION_FAILED',
                           reason = :reason,
                           finished_at = :finished_at
                     WHERE id = :run_id
                    """
                ),
                {
                    "run_id": run_id,
                    "reason": type(exc).__name__,
                    "finished_at": datetime.now(UTC),
                },
            )
            _append_run_event(
                db,
                run_id=run_id,
                event_type="run_failed",
                payload={
                    "kind": "DECISION",
                    "name": "run_failed",
                    "status": "FAILED",
                    "summary": f"Eksekusi agen gagal ({type(exc).__name__}).",
                    "durationMs": 0,
                    "data": {"outcome": "MODEL_EXECUTION_FAILED", "errorType": type(exc).__name__},
                },
            )
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
    finally:
        db.close()


def dispatch_run_job(
    background_tasks: BackgroundTasks,
    engine: Engine,
    job: dict[str, Any],
) -> None:
    """Run agent graph inline in serverless deployments or via FastAPI BackgroundTasks."""
    if settings.run_execution_mode == "inline":
        execute_run_job(engine, job)
        return
    background_tasks.add_task(execute_run_job, engine, job)


def resume_graph_decision(
    db: Session,
    *,
    run_id: str | None,
    version_id: str,
    kind: str,
) -> None:
    """Best-effort resume of a paused LangGraph thread and durable DB run status update."""
    if not run_id:
        return
    outcome = "HUMAN_APPROVED" if kind == "APPROVE" else "HUMAN_REJECTED"
    try:
        model_port, _, _ = build_planner_model()

        class _NoopPort:
            def get_frozen_snapshot(self, *, corridor_id: str, snapshot_id: str) -> dict[str, Any]:
                raise RuntimeError("UNEXPECTED_CALL_ON_RESUME")

            def get_forecast(self, *, corridor_id: str, slot_starts: Any) -> Any:
                raise RuntimeError("UNEXPECTED_CALL_ON_RESUME")

            def create_draft(self, submission: Any) -> Any:
                raise RuntimeError("UNEXPECTED_CALL_ON_RESUME")

        noop = _NoopPort()
        deps = AgentDeps(
            reader=noop,  # type: ignore[arg-type]
            weather=noop,  # type: ignore[arg-type]
            writer=noop,  # type: ignore[arg-type]
            model=model_port,
            checkpointer=InMemoryCheckpointerPort(),
            clock=lambda: datetime.now(UTC),
        )
        graph = build_graph(deps)
        result = resume_run(
            graph,
            run_id=run_id,
            decision=HumanDecision(kind=kind, version_id=version_id),  # type: ignore[arg-type]
        )
        outcome = result.outcome
    except (ValueError, RuntimeError):
        # Checkpoint may be absent after process restart; DB state remains source of truth.
        pass

    db.execute(
        text(
            """
            UPDATE agent_runs
               SET status = 'COMPLETED',
                   outcome = :outcome,
                   finished_at = now()
             WHERE id = :run_id
            """
        ),
        {"outcome": outcome, "run_id": run_id},
    )
    _append_run_event(
        db,
        run_id=run_id,
        event_type="human_decision",
        payload={
            "kind": "DECISION",
            "name": "human_decision",
            "status": "OK",
            "summary": f"Keputusan manusia tercatat: {kind}.",
            "durationMs": 0,
            "data": {"versionId": version_id, "decision": kind, "outcome": outcome},
        },
    )
    db.commit()


def _load_scoped_run(
    db: Session,
    *,
    run_id: str,
    session: AuthenticatedSession,
) -> dict[str, Any]:
    row = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, mode, isolation_session_id, trigger_type,
                       input_snapshot_id, parent_run_id, status, outcome, reason,
                       tool_calls, solver_attempts, llm_provider, llm_model,
                       created_at, finished_at
                FROM agent_runs
                WHERE id = :run_id
                LIMIT 1
                """
            ),
            {"run_id": run_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise ApiError(
            status_code=404, code="RUN_NOT_FOUND", message="Proses agen tidak ditemukan."
        )
    ensure_corridor_access(str(row["corridor_id"]), session)
    if (
        str(row["mode"]) != session.mode.value
        or str(row["isolation_session_id"]) != session.isolation_session_id
    ):
        raise ApiError(
            status_code=404, code="RUN_NOT_FOUND", message="Proses agen tidak ditemukan."
        )
    return dict(row)


def _fetch_run_events(db: Session, *, run_id: str, after_seq: int = 0) -> list[RunTraceEventOut]:
    rows = (
        db.execute(
            text(
                """
                SELECT seq, event_type, payload_json, created_at
                FROM agent_run_events
                WHERE run_id = :run_id AND seq > :after_seq
                ORDER BY seq ASC
                """
            ),
            {"run_id": run_id, "after_seq": after_seq},
        )
        .mappings()
        .all()
    )
    out: list[RunTraceEventOut] = []
    for r in rows:
        payload = r["payload_json"] if isinstance(r["payload_json"], dict) else {}
        out.append(
            RunTraceEventOut(
                seq=int(r["seq"]),
                eventType=str(r["event_type"]),
                kind=payload.get("kind"),
                name=payload.get("name"),
                status=payload.get("status"),
                summary=payload.get("summary"),
                durationMs=payload.get("durationMs"),
                createdAt=r["created_at"],
                data=payload.get("data") if isinstance(payload.get("data"), dict) else {},
            )
        )
    return out


def list_runs(
    db: Session,
    *,
    session: AuthenticatedSession,
    corridor_id: str | None = None,
    limit: int = 20,
) -> list[RunDetailResponse]:
    params: dict[str, Any] = {
        "mode": session.mode.value,
        "isolation_session_id": session.isolation_session_id,
        "allowed_ids": list(session.allowed_corridor_ids),
        "limit": limit,
    }
    clause = ""
    if corridor_id is not None:
        ensure_corridor_access(corridor_id, session)
        clause = "AND r.corridor_id = :corridor_id"
        params["corridor_id"] = corridor_id

    rows = (
        db.execute(
            text(
                f"""
                SELECT r.id, r.corridor_id, r.mode, r.trigger_type, r.parent_run_id,
                       r.status, r.outcome, r.reason, r.tool_calls, r.solver_attempts,
                       r.input_snapshot_id, r.llm_provider, r.llm_model,
                       r.created_at, r.finished_at,
                       sv.id AS draft_version_id, sv.current_revision AS draft_revision
                FROM agent_runs r
                LEFT JOIN LATERAL (
                    SELECT id, current_revision
                    FROM schedule_versions
                    WHERE run_id = r.id
                    ORDER BY created_at DESC, version_number DESC
                    LIMIT 1
                ) sv ON true
                WHERE r.mode = :mode
                  AND r.isolation_session_id = :isolation_session_id
                  AND r.corridor_id = ANY(:allowed_ids)
                  {clause}
                ORDER BY r.created_at DESC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    if not rows:
        return []

    run_ids = [str(row["id"]) for row in rows]
    event_rows = (
        db.execute(
            text(
                """
                SELECT run_id, seq, event_type, payload_json, created_at
                FROM agent_run_events
                WHERE run_id = ANY(:run_ids)
                ORDER BY run_id ASC, seq ASC
                """
            ),
            {"run_ids": run_ids},
        )
        .mappings()
        .all()
    )
    events_by_run: dict[str, list[RunTraceEventOut]] = {}
    for er in event_rows:
        payload = er["payload_json"] if isinstance(er["payload_json"], dict) else {}
        events_by_run.setdefault(str(er["run_id"]), []).append(
            RunTraceEventOut(
                seq=int(er["seq"]),
                eventType=str(er["event_type"]),
                kind=payload.get("kind"),
                name=payload.get("name"),
                status=payload.get("status"),
                summary=payload.get("summary"),
                durationMs=payload.get("durationMs"),
                createdAt=er["created_at"],
                data=payload.get("data") if isinstance(payload.get("data"), dict) else {},
            )
        )

    items: list[RunDetailResponse] = []
    for row in rows:
        events = events_by_run.get(str(row["id"]), [])
        items.append(
            RunDetailResponse(
                runId=str(row["id"]),
                corridorId=str(row["corridor_id"]),
                mode=SessionMode(row["mode"]),
                triggerType=str(row["trigger_type"]),
                parentRunId=row["parent_run_id"],
                status=str(row["status"]),
                outcome=row["outcome"],
                reason=row["reason"],
                toolCalls=int(row["tool_calls"]),
                solverAttempts=int(row["solver_attempts"]),
                inputSnapshotId=str(row["input_snapshot_id"]),
                draftVersionId=row["draft_version_id"],
                draftRevision=row["draft_revision"],
                llmProvider=row["llm_provider"],
                llmModel=row["llm_model"],
                lastEventSeq=events[-1].seq if events else 0,
                trace=events,
                createdAt=row["created_at"],
                finishedAt=row["finished_at"],
            )
        )
    return items


def get_run_detail(
    db: Session,
    *,
    run_id: str,
    session: AuthenticatedSession,
) -> RunDetailResponse:
    row = _load_scoped_run(db, run_id=run_id, session=session)
    draft_row = (
        db.execute(
            text(
                """
                SELECT id, current_revision
                FROM schedule_versions
                WHERE run_id = :run_id
                ORDER BY created_at DESC
                LIMIT 1
                """
            ),
            {"run_id": run_id},
        )
        .mappings()
        .first()
    )
    events = _fetch_run_events(db, run_id=run_id)
    return RunDetailResponse(
        runId=str(row["id"]),
        corridorId=str(row["corridor_id"]),
        mode=SessionMode(row["mode"]),
        triggerType=str(row["trigger_type"]),
        parentRunId=row["parent_run_id"],
        status=str(row["status"]),
        outcome=row["outcome"],
        reason=row["reason"],
        toolCalls=int(row["tool_calls"]),
        solverAttempts=int(row["solver_attempts"]),
        inputSnapshotId=str(row["input_snapshot_id"]),
        draftVersionId=str(draft_row["id"]) if draft_row else None,
        draftRevision=int(draft_row["current_revision"]) if draft_row else None,
        llmProvider=row["llm_provider"],
        llmModel=row["llm_model"],
        lastEventSeq=events[-1].seq if events else 0,
        trace=events,
        createdAt=row["created_at"],
        finishedAt=row["finished_at"],
    )


def _poll_run_events_and_status(
    session_factory: sessionmaker[Session],
    run_id: str,
    after_seq: int,
) -> tuple[list[RunTraceEventOut], str | None]:
    with session_factory() as db:
        events = _fetch_run_events(db, run_id=run_id, after_seq=after_seq)
        status_row = db.execute(
            text("SELECT status FROM agent_runs WHERE id = :run_id"),
            {"run_id": run_id},
        ).scalar_one_or_none()
    return events, str(status_row) if status_row is not None else None


async def stream_run_events(
    engine: Engine,
    *,
    run_id: str,
    last_event_id: str | None,
) -> AsyncIterable[ServerSentEvent]:
    """Yield durable `agent_run_events` as SSE frames with `Last-Event-ID` resume support."""
    cursor = 0
    if last_event_id:
        try:
            cursor = max(0, int(last_event_id.strip()))
        except ValueError:
            cursor = 0

    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    deadline = asyncio.get_running_loop().time() + 30.0

    while True:
        events, status_row = await asyncio.to_thread(
            _poll_run_events_and_status, session_factory, run_id, cursor
        )

        for ev in events:
            cursor = ev.seq
            yield ServerSentEvent(
                id=str(ev.seq),
                event=ev.event_type,
                data=ev.model_dump(mode="json", by_alias=True),
            )

        if status_row is None or status_row in TERMINAL_RUN_STATUSES:
            # Flush any trailing event committed right as status flipped terminal.
            tail, _ = await asyncio.to_thread(
                _poll_run_events_and_status, session_factory, run_id, cursor
            )
            for ev in tail:
                cursor = ev.seq
                yield ServerSentEvent(
                    id=str(ev.seq),
                    event=ev.event_type,
                    data=ev.model_dump(mode="json", by_alias=True),
                )
            return

        if asyncio.get_running_loop().time() >= deadline:
            yield ServerSentEvent(comment="stream timeout")
            return

        await asyncio.sleep(0.1)
