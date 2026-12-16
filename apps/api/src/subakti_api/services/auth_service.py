"""Authentication service: login, demo login, session validation, and revocation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from subakti_api.auth.security import (
    generate_session_token,
    hash_session_token,
    verify_password,
)
from subakti_api.config import settings
from subakti_api.errors import ApiError
from subakti_api.schemas.auth import DemoPersona, SessionMode, UserRole

DEMO_PERSONA_USER_IDS: dict[DemoPersona, str] = {
    DemoPersona.COORD_1: "usr-demo-coord-1",
    DemoPersona.COORD_2: "usr-demo-coord-2",
    DemoPersona.GATE_T01: "usr-demo-gate-t01",
    DemoPersona.GATE_T04: "usr-demo-gate-t04",
}


@dataclass(frozen=True)
class AuthenticatedSession:
    session_id: str
    user_id: str
    username: str | None
    display_name: str
    role: UserRole
    allowed_corridor_ids: tuple[str, ...]
    assigned_gate_id: str | None
    is_demo: bool
    mode: SessionMode
    isolation_session_id: str
    expires_at: datetime


def _create_session_for_user(
    db: Session,
    *,
    user_row: dict,
    mode: SessionMode,
    correlation_id: str,
) -> tuple[AuthenticatedSession, str]:
    raw_token, token_hash = generate_session_token()
    session_id = f"ses_{uuid4().hex[:16]}"
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.auth_session_ttl_minutes)

    if mode == SessionMode.DEMO:
        isolation_session_id = f"demo_{uuid4().hex[:12]}"
    elif mode == SessionMode.SANDBOX:
        isolation_session_id = f"sbx_{uuid4().hex[:12]}"
    else:
        isolation_session_id = ""

    db.execute(
        text(
            """
            INSERT INTO auth_sessions (
                id, token_hash, user_id, mode, isolation_session_id,
                created_at, expires_at, last_seen_at
            )
            VALUES (
                :id, :token_hash, :user_id, :mode, :isolation_session_id,
                :created_at, :expires_at, :last_seen_at
            )
            """
        ),
        {
            "id": session_id,
            "token_hash": token_hash,
            "user_id": user_row["id"],
            "mode": mode.value,
            "isolation_session_id": isolation_session_id,
            "created_at": now,
            "expires_at": expires_at,
            "last_seen_at": now,
        },
    )

    corridors = list(user_row["allowed_corridor_ids"] or [])
    if corridors:
        db.execute(
            text(
                """
                INSERT INTO audit_events (
                    id, corridor_id, mode, isolation_session_id,
                    actor_id, actor_role, action, target_type, target_id,
                    before_ref, after_ref, outcome, correlation_id
                )
                VALUES (
                    :id, :corridor_id, :mode, :isolation_session_id,
                    :actor_id, :actor_role, 'AUTH_SESSION_CREATED', 'SESSION', :target_id,
                    NULL, CAST(:after_ref AS jsonb), 'SUCCESS', :correlation_id
                )
                """
            ),
            {
                "id": f"aud_{uuid4().hex[:16]}",
                "corridor_id": corridors[0],
                "mode": mode.value,
                "isolation_session_id": isolation_session_id,
                "actor_id": user_row["id"],
                "actor_role": user_row["role"],
                "target_id": session_id,
                "after_ref": (
                    f'{{"mode":"{mode.value}",'
                    f'"isDemo":{str(bool(user_row["is_demo"])).lower()}}}'
                ),
                "correlation_id": correlation_id,
            },
        )

    db.commit()

    auth_session = AuthenticatedSession(
        session_id=session_id,
        user_id=user_row["id"],
        username=user_row["username"],
        display_name=user_row["display_name"],
        role=UserRole(user_row["role"]),
        allowed_corridor_ids=tuple(corridors),
        assigned_gate_id=user_row["assigned_gate_id"],
        is_demo=bool(user_row["is_demo"]),
        mode=mode,
        isolation_session_id=isolation_session_id,
        expires_at=expires_at,
    )
    return auth_session, raw_token


def login_with_credentials(
    db: Session,
    *,
    username: str,
    password: str,
    correlation_id: str,
) -> tuple[AuthenticatedSession, str]:
    row = (
        db.execute(
            text(
                """
                SELECT id, username, display_name, role, allowed_corridor_ids,
                       assigned_gate_id, password_hash, is_demo, is_active
                FROM users
                WHERE username = :username
                """
            ),
            {"username": username.strip()},
        )
        .mappings()
        .first()
    )

    if not row or not row["is_active"] or not verify_password(password, row["password_hash"]):
        raise ApiError(
            status_code=401,
            code="INVALID_CREDENTIALS",
            message="Username atau kata sandi tidak sah.",
        )

    mode = SessionMode.DEMO if row["is_demo"] else SessionMode.OPERATIONAL
    return _create_session_for_user(
        db,
        user_row=dict(row),
        mode=mode,
        correlation_id=correlation_id,
    )


def login_demo_persona(
    db: Session,
    *,
    persona: DemoPersona,
    correlation_id: str,
) -> tuple[AuthenticatedSession, str]:
    if not settings.demo_login_enabled:
        raise ApiError(
            status_code=403,
            code="DEMO_LOGIN_DISABLED",
            message="Akses demo cepat dinonaktifkan pada lingkungan ini.",
        )

    user_id = DEMO_PERSONA_USER_IDS[persona]
    row = (
        db.execute(
            text(
                """
                SELECT id, username, display_name, role, allowed_corridor_ids,
                       assigned_gate_id, is_demo, is_active
                FROM users
                WHERE id = :user_id AND is_demo = true AND is_active = true
                """
            ),
            {"user_id": user_id},
        )
        .mappings()
        .first()
    )

    if not row:
        raise ApiError(
            status_code=404,
            code="DEMO_ACCOUNT_NOT_FOUND",
            message="Akun demo tidak tersedia; pastikan seed demo sudah dijalankan.",
        )

    return _create_session_for_user(
        db,
        user_row=dict(row),
        mode=SessionMode.DEMO,
        correlation_id=correlation_id,
    )


def resolve_session_by_token(db: Session, raw_token: str) -> AuthenticatedSession:
    token_hash = hash_session_token(raw_token)
    row = (
        db.execute(
            text(
                """
                SELECT s.id AS session_id,
                       s.mode,
                       s.isolation_session_id,
                       s.expires_at,
                       s.revoked_at,
                       u.id AS user_id,
                       u.username,
                       u.display_name,
                       u.role,
                       u.allowed_corridor_ids,
                       u.assigned_gate_id,
                       u.is_demo,
                       u.is_active
                FROM auth_sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = :token_hash
                """
            ),
            {"token_hash": token_hash},
        )
        .mappings()
        .first()
    )

    if not row:
        raise ApiError(
            status_code=401,
            code="UNAUTHENTICATED",
            message="Sesi tidak ditemukan atau tidak sah.",
        )

    if row["revoked_at"] is not None:
        raise ApiError(
            status_code=401,
            code="SESSION_REVOKED",
            message="Sesi telah diakhiri; silakan masuk kembali.",
        )

    now = datetime.now(UTC)
    if row["expires_at"] <= now:
        raise ApiError(
            status_code=401,
            code="SESSION_EXPIRED",
            message="Sesi telah kedaluwarsa; silakan masuk kembali.",
        )

    if not row["is_active"]:
        raise ApiError(
            status_code=401,
            code="ACCOUNT_INACTIVE",
            message="Akun tidak aktif.",
        )

    return AuthenticatedSession(
        session_id=row["session_id"],
        user_id=row["user_id"],
        username=row["username"],
        display_name=row["display_name"],
        role=UserRole(row["role"]),
        allowed_corridor_ids=tuple(row["allowed_corridor_ids"] or []),
        assigned_gate_id=row["assigned_gate_id"],
        is_demo=bool(row["is_demo"]),
        mode=SessionMode(row["mode"]),
        isolation_session_id=row["isolation_session_id"],
        expires_at=row["expires_at"],
    )


def revoke_session(
    db: Session,
    *,
    session: AuthenticatedSession,
    correlation_id: str,
) -> None:
    now = datetime.now(UTC)
    db.execute(
        text(
            """
            UPDATE auth_sessions
               SET revoked_at = :now
             WHERE id = :session_id AND revoked_at IS NULL
            """
        ),
        {"now": now, "session_id": session.session_id},
    )

    if session.allowed_corridor_ids:
        db.execute(
            text(
                """
                INSERT INTO audit_events (
                    id, corridor_id, mode, isolation_session_id,
                    actor_id, actor_role, action, target_type, target_id,
                    before_ref, after_ref, outcome, correlation_id
                )
                VALUES (
                    :id, :corridor_id, :mode, :isolation_session_id,
                    :actor_id, :actor_role, 'AUTH_SESSION_REVOKED', 'SESSION', :target_id,
                    NULL, NULL, 'SUCCESS', :correlation_id
                )
                """
            ),
            {
                "id": f"aud_{uuid4().hex[:16]}",
                "corridor_id": session.allowed_corridor_ids[0],
                "mode": session.mode.value,
                "isolation_session_id": session.isolation_session_id,
                "actor_id": session.user_id,
                "actor_role": session.role.value,
                "target_id": session.session_id,
                "correlation_id": correlation_id,
            },
        )
    db.commit()
