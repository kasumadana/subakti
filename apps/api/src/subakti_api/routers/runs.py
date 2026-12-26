"""FastAPI router for agent run triggering, inspection, and SSE trace streaming (BE-04 / F04)."""

from __future__ import annotations

from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Response, status
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy.engine import Engine

from subakti_api.auth.dependencies import DbSession, ensure_coordinator, get_current_session
from subakti_api.schemas.runs import CreateRunRequest, RunAcceptedResponse, RunDetailResponse
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.run_service import (
    _load_scoped_run,
    create_run_record,
    execute_run_job,
    get_run_detail,
    list_runs,
    stream_run_events,
)

CurrentSession = Annotated[AuthenticatedSession, Depends(get_current_session)]

router = APIRouter(prefix="/api/v1/runs", tags=["agent-runs"])


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=RunAcceptedResponse,
    summary="Picu orkestrator agen LangGraph pada mode OPERATIONAL, DEMO, atau SANDBOX",
)
def start_agent_run(
    req: CreateRunRequest,
    background_tasks: BackgroundTasks,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> RunAcceptedResponse:
    ensure_coordinator(req.corridor_id, session)
    response.headers["Cache-Control"] = "private, no-store"
    accepted, job = create_run_record(db, session=session, req=req)
    if job is not None:
        background_tasks.add_task(execute_run_job, db.get_bind(), job)
    return accepted


@router.get(
    "",
    response_model=list[RunDetailResponse],
    summary="Daftar proses agen terbaru pada cakupan sesi aktif",
)
def get_runs(
    response: Response,
    session: CurrentSession,
    db: DbSession,
    corridor_id: Annotated[str | None, Query(alias="corridorId")] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> list[RunDetailResponse]:
    response.headers["Cache-Control"] = "private, no-store"
    return list_runs(db, session=session, corridor_id=corridor_id, limit=limit)


@router.get(
    "/{run_id}",
    response_model=RunDetailResponse,
    summary="Baca status, hasil, dan jejak langkah proses agen",
)
def get_run(
    run_id: str,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> RunDetailResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return get_run_detail(db, run_id=run_id, session=session)


def _prepare_sse_stream(
    run_id: str,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> Engine:
    # Enforce auth, corridor scope, and (mode, isolation_session_id) before streaming starts,
    # and prevent proxy buffering/transformation. FastAPI's EventSourceResponse already emits
    # `X-Accel-Buffering: no`.
    _load_scoped_run(db, run_id=run_id, session=session)
    response.headers["Cache-Control"] = "private, no-cache, no-transform"
    engine = db.get_bind()
    db.close()
    return engine


@router.get(
    "/{run_id}/stream",
    response_class=EventSourceResponse,
    summary="Aliran SSE jejak eksekusi agen dengan dukungan pemulihan Last-Event-ID",
)
async def stream_run(
    run_id: str,
    engine: Annotated[Engine, Depends(_prepare_sse_stream)],
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> AsyncIterable[ServerSentEvent]:
    async for event in stream_run_events(engine, run_id=run_id, last_event_id=last_event_id):
        yield event
