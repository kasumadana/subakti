"""FastAPI router for isolated sandbox sessions and reset (F11 / Q11)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from subakti_api.auth.dependencies import DbSession, get_current_session
from subakti_api.errors import get_correlation_id
from subakti_api.routers.auth import _set_session_cookie
from subakti_api.schemas.sandbox import (
    CreateSandboxSessionRequest,
    SandboxResetRequest,
    SandboxResetResponse,
    SandboxSessionResponse,
)
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.sandbox_service import (
    create_sandbox_session,
    get_current_sandbox_session,
    reset_current_sandbox_session,
)

CurrentSession = Annotated[AuthenticatedSession, Depends(get_current_session)]

router = APIRouter(prefix="/api/v1/sandbox", tags=["sandbox"])


@router.post(
    "/sessions",
    status_code=status.HTTP_201_CREATED,
    response_model=SandboxSessionResponse,
    summary="Buat sesi SANDBOX terisolasi untuk uji skenario tanpa memengaruhi operasi/publik",
)
def post_sandbox_session(
    req: CreateSandboxSessionRequest,
    request: Request,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> SandboxSessionResponse:
    response.headers["Cache-Control"] = "private, no-store"
    sandbox_resp, raw_token = create_sandbox_session(
        db,
        session=session,
        req=req,
        correlation_id=get_correlation_id(request),
    )
    _set_session_cookie(response, raw_token)
    return sandbox_resp


@router.get(
    "/sessions/current",
    response_model=SandboxSessionResponse,
    summary="Baca metadata sesi SANDBOX aktif",
)
def get_sandbox_session(
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> SandboxSessionResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return get_current_sandbox_session(db, session=session)


@router.post(
    "/sessions/current/reset",
    response_model=SandboxResetResponse,
    summary="Reset seluruh data milik sesi SANDBOX aktif tanpa menyentuh operasi, demo, atau audit",
)
def post_reset_sandbox_session(
    req: SandboxResetRequest,
    request: Request,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> SandboxResetResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return reset_current_sandbox_session(
        db,
        session=session,
        req=req,
        correlation_id=get_correlation_id(request),
    )
