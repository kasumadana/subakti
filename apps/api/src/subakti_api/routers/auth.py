"""F01 authentication endpoints: login, one-click demo login, session inspection, and logout."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from subakti_api.auth.dependencies import DbSession, get_current_session
from subakti_api.config import settings
from subakti_api.errors import get_correlation_id
from subakti_api.schemas.auth import (
    AuthLoginResponse,
    DemoLoginRequest,
    LoginRequest,
    LogoutResponse,
    SessionInfoResponse,
    SessionUserInfo,
)
from subakti_api.services.auth_service import (
    AuthenticatedSession,
    login_demo_persona,
    login_with_credentials,
    revoke_session,
)

CurrentSession = Annotated[AuthenticatedSession, Depends(get_current_session)]

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _to_user_info(session: AuthenticatedSession) -> SessionUserInfo:
    return SessionUserInfo(
        userId=session.user_id,
        username=session.username,
        displayName=session.display_name,
        role=session.role,
        allowedCorridorIds=list(session.allowed_corridor_ids),
        assignedGateId=session.assigned_gate_id,
        isDemo=session.is_demo,
    )


def _set_session_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=raw_token,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        max_age=settings.auth_session_ttl_minutes * 60,
        path="/",
    )


@router.post("/login", response_model=AuthLoginResponse, summary="Masuk dengan username & sandi")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> AuthLoginResponse:
    session, raw_token = login_with_credentials(
        db,
        username=payload.username,
        password=payload.password,
        correlation_id=get_correlation_id(request),
    )
    _set_session_cookie(response, raw_token)
    return AuthLoginResponse(
        sessionId=session.session_id,
        mode=session.mode,
        isolationSessionId=session.isolation_session_id,
        expiresAt=session.expires_at,
        user=_to_user_info(session),
        accessToken=raw_token,
    )


@router.post("/demo", response_model=AuthLoginResponse, summary="Akses cepat demo satu klik")
def demo_login(
    payload: DemoLoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> AuthLoginResponse:
    session, raw_token = login_demo_persona(
        db,
        persona=payload.persona,
        correlation_id=get_correlation_id(request),
    )
    _set_session_cookie(response, raw_token)
    return AuthLoginResponse(
        sessionId=session.session_id,
        mode=session.mode,
        isolationSessionId=session.isolation_session_id,
        expiresAt=session.expires_at,
        user=_to_user_info(session),
        accessToken=raw_token,
    )


@router.get("/me", response_model=SessionInfoResponse, summary="Baca identitas dan cakupan sesi")
def get_me(
    session: CurrentSession,
) -> SessionInfoResponse:
    return SessionInfoResponse(
        sessionId=session.session_id,
        mode=session.mode,
        isolationSessionId=session.isolation_session_id,
        expiresAt=session.expires_at,
        user=_to_user_info(session),
    )


@router.post("/logout", response_model=LogoutResponse, summary="Akhiri dan cabut sesi di server")
def logout(
    request: Request,
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> LogoutResponse:
    revoke_session(db, session=session, correlation_id=get_correlation_id(request))
    response.delete_cookie(key=settings.auth_cookie_name, path="/")
    return LogoutResponse(sessionId=session.session_id, revoked=True)
