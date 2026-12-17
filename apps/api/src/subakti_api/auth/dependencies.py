"""FastAPI dependencies for session authentication and RBAC/scope enforcement."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from subakti_api.config import settings
from subakti_api.db.session import get_db
from subakti_api.errors import ApiError
from subakti_api.schemas.auth import UserRole
from subakti_api.services.auth_service import AuthenticatedSession, resolve_session_by_token

DbSession = Annotated[Session, Depends(get_db)]


def _extract_raw_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization")
    if auth_header:
        parts = auth_header.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
        raise ApiError(
            status_code=401,
            code="INVALID_AUTH_HEADER",
            message="Header Authorization harus menggunakan format Bearer <token>.",
        )

    cookie_token = request.cookies.get(settings.auth_cookie_name)
    if cookie_token:
        return cookie_token.strip()

    return None


def get_current_session(
    request: Request,
    db: DbSession,
) -> AuthenticatedSession:
    raw_token = _extract_raw_token(request)
    if not raw_token:
        raise ApiError(
            status_code=401,
            code="UNAUTHENTICATED",
            message="Autentikasi diperlukan untuk mengakses endpoint ini.",
        )
    return resolve_session_by_token(db, raw_token)


def ensure_corridor_access(corridor_id: str, session: AuthenticatedSession) -> None:
    if corridor_id not in session.allowed_corridor_ids:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN_CORRIDOR",
            message=f"Sesi tidak memiliki hak akses ke koridor '{corridor_id}'.",
        )


def ensure_coordinator(corridor_id: str, session: AuthenticatedSession) -> None:
    ensure_corridor_access(corridor_id, session)
    if session.role != UserRole.COORDINATOR:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN_ROLE",
            message="Aksi ini hanya diizinkan untuk peran COORDINATOR.",
        )


def ensure_gate_access(corridor_id: str, gate_id: str, session: AuthenticatedSession) -> None:
    ensure_corridor_access(corridor_id, session)
    if session.role == UserRole.GATEKEEPER and session.assigned_gate_id != gate_id:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN_GATE",
            message=f"Penjaga hanya memiliki akses ke pintu tugas '{session.assigned_gate_id}'.",
        )
