"""FastAPI router for draft workbench, approval, rejection, readiness, and atomic publish."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response

from subakti_api.auth.dependencies import DbSession, get_current_session
from subakti_api.errors import get_correlation_id
from subakti_api.schemas.runs import (
    ApproveDraftRequest,
    DraftDetailResponse,
    GateReadinessRequest,
    GateReadinessResponse,
    PatchDraftRequest,
    RejectDraftRequest,
)
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.draft_service import (
    approve_draft,
    get_draft_detail,
    list_drafts,
    patch_draft,
    record_gate_readiness,
    reject_draft,
)
from subakti_api.services.run_service import execute_run_job

CurrentSession = Annotated[AuthenticatedSession, Depends(get_current_session)]

router = APIRouter(prefix="/api/v1/drafts", tags=["drafts-approval"])


@router.get(
    "",
    response_model=list[DraftDetailResponse],
    summary="Daftar versi/draf jadwal pada cakupan sesi aktif",
)
def get_drafts(
    response: Response,
    session: CurrentSession,
    db: DbSession,
    corridor_id: Annotated[str | None, Query(alias="corridorId")] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> list[DraftDetailResponse]:
    response.headers["Cache-Control"] = "private, no-store"
    return list_drafts(db, session=session, corridor_id=corridor_id, limit=limit)


@router.get(
    "/{version_id}",
    response_model=DraftDetailResponse,
    summary="Baca detail versi jadwal, alokasi, hasil validasi, alasan, dan status kesiapan",
)
def get_draft(
    version_id: str,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> DraftDetailResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return get_draft_detail(db, version_id=version_id, session=session)


@router.patch(
    "/{version_id}",
    response_model=DraftDetailResponse,
    summary="Override bukaan pintu atau kunci slot koordinator lalu validasi ulang independen",
)
def update_draft(
    version_id: str,
    req: PatchDraftRequest,
    request: Request,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> DraftDetailResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return patch_draft(
        db,
        version_id=version_id,
        req=req,
        session=session,
        correlation_id=get_correlation_id(request),
    )


@router.post(
    "/{version_id}/approve",
    response_model=DraftDetailResponse,
    summary="Setujui revisi VALID dan buat kewajiban kesiapan pintu secara atomik",
)
def post_approve_draft(
    version_id: str,
    req: ApproveDraftRequest,
    request: Request,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> DraftDetailResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return approve_draft(
        db,
        version_id=version_id,
        req=req,
        session=session,
        correlation_id=get_correlation_id(request),
    )


@router.post(
    "/{version_id}/reject",
    response_model=DraftDetailResponse,
    summary="Tolak draf jadwal tanpa mengubah publikasi aktif",
)
def post_reject_draft(
    version_id: str,
    req: RejectDraftRequest,
    request: Request,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> DraftDetailResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return reject_draft(
        db,
        version_id=version_id,
        req=req,
        session=session,
        correlation_id=get_correlation_id(request),
    )


@router.post(
    "/{version_id}/readiness",
    response_model=GateReadinessResponse,
    summary="Konfirmasi kesiapan pintu (READY/BLOCKED); finalisasi atomik atau picu replanning",
)
def post_gate_readiness(
    version_id: str,
    req: GateReadinessRequest,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    session: CurrentSession,
    db: DbSession,
) -> GateReadinessResponse:
    response.headers["Cache-Control"] = "private, no-store"
    result, replan_job = record_gate_readiness(
        db,
        version_id=version_id,
        req=req,
        session=session,
        correlation_id=get_correlation_id(request),
    )
    if replan_job is not None:
        background_tasks.add_task(execute_run_job, db.get_bind(), replan_job)
    return result
