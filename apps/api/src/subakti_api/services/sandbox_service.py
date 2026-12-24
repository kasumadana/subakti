"""Isolated sandbox session lifecycle and safe reset service (F11 / Q11)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from subakti_api.auth.dependencies import ensure_coordinator
from subakti_api.auth.security import generate_session_token
from subakti_api.config import settings
from subakti_api.errors import ApiError
from subakti_api.schemas.auth import SessionMode
from subakti_api.schemas.sandbox import (
    CreateSandboxSessionRequest,
    SandboxResetRequest,
    SandboxResetResponse,
    SandboxSessionResponse,
)
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.idempotency import (
    compute_request_hash,
    lookup_idempotency_record,
    store_idempotency_record,
)


def create_sandbox_session(
    db: Session,
    *,
    session: AuthenticatedSession,
    req: CreateSandboxSessionRequest,
    correlation_id: str,
) -> tuple[SandboxSessionResponse, str]:
    """Create a dedicated `SANDBOX` auth session and metadata row scoped to one corridor."""
    ensure_coordinator(req.corridor_id, session)

    corridor_exists = db.execute(
        text("SELECT 1 FROM corridors WHERE id = :corridor_id"),
        {"corridor_id": req.corridor_id},
    ).scalar_one_or_none()
    if not corridor_exists:
        raise ApiError(
            status_code=404,
            code="CORRIDOR_NOT_FOUND",
            message=f"Koridor '{req.corridor_id}' tidak ditemukan.",
        )

    raw_token, token_hash = generate_session_token()
    auth_session_id = f"ses_{uuid4().hex[:16]}"
    sandbox_session_id = f"sbx_{uuid4().hex[:12]}"
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.auth_session_ttl_minutes)

    db.execute(
        text(
            """
            INSERT INTO auth_sessions (
                id, token_hash, user_id, mode, isolation_session_id,
                created_at, expires_at, last_seen_at
            )
            VALUES (
                :id, :token_hash, :user_id, 'SANDBOX', :isolation_session_id,
                :created_at, :expires_at, :last_seen_at
            )
            """
        ),
        {
            "id": auth_session_id,
            "token_hash": token_hash,
            "user_id": session.user_id,
            "isolation_session_id": sandbox_session_id,
            "created_at": now,
            "expires_at": expires_at,
            "last_seen_at": now,
        },
    )
    db.execute(
        text(
            """
            INSERT INTO sandbox_sessions (
                id, auth_session_id, user_id, corridor_id, scenario_key,
                status, reset_count, created_at, expires_at
            )
            VALUES (
                :id, :auth_session_id, :user_id, :corridor_id, :scenario_key,
                'ACTIVE', 0, :created_at, :expires_at
            )
            """
        ),
        {
            "id": sandbox_session_id,
            "auth_session_id": auth_session_id,
            "user_id": session.user_id,
            "corridor_id": req.corridor_id,
            "scenario_key": req.scenario_key,
            "created_at": now,
            "expires_at": expires_at,
        },
    )
    db.execute(
        text(
            """
            INSERT INTO audit_events (
                id, corridor_id, mode, isolation_session_id,
                actor_id, actor_role, action, target_type, target_id,
                before_ref, after_ref, outcome, correlation_id
            )
            VALUES (
                :id, :corridor_id, 'SANDBOX', :isolation_session_id,
                :actor_id, :actor_role, 'SANDBOX_SESSION_CREATED', 'SANDBOX_SESSION', :target_id,
                NULL, NULL, 'ALLOWED', :correlation_id
            )
            """
        ),
        {
            "id": f"aud_{uuid4().hex[:16]}",
            "corridor_id": req.corridor_id,
            "isolation_session_id": sandbox_session_id,
            "actor_id": session.user_id,
            "actor_role": session.role.value,
            "target_id": sandbox_session_id,
            "correlation_id": correlation_id,
        },
    )
    db.commit()

    return (
        SandboxSessionResponse(
            sandboxSessionId=sandbox_session_id,
            corridorId=req.corridor_id,
            mode="SANDBOX",
            scenarioKey=req.scenario_key,
            status="ACTIVE",
            resetCount=0,
            createdAt=now,
            lastResetAt=None,
            expiresAt=expires_at,
            accessToken=raw_token,
            tokenType="Bearer",
        ),
        raw_token,
    )


def get_current_sandbox_session(
    db: Session,
    *,
    session: AuthenticatedSession,
) -> SandboxSessionResponse:
    if session.mode != SessionMode.SANDBOX:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN_SCOPE",
            message="Endpoint ini hanya tersedia pada sesi mode SANDBOX.",
        )

    row = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, scenario_key, status, reset_count,
                       created_at, last_reset_at, expires_at
                FROM sandbox_sessions
                WHERE id = :id
                LIMIT 1
                """
            ),
            {"id": session.isolation_session_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise ApiError(
            status_code=404,
            code="SANDBOX_SESSION_NOT_FOUND",
            message="Sesi sandbox tidak ditemukan.",
        )
    return SandboxSessionResponse(
        sandboxSessionId=str(row["id"]),
        corridorId=str(row["corridor_id"]),
        mode="SANDBOX",
        scenarioKey=row["scenario_key"],
        status=str(row["status"]),
        resetCount=int(row["reset_count"]),
        createdAt=row["created_at"],
        lastResetAt=row["last_reset_at"],
        expiresAt=row["expires_at"],
    )


def reset_current_sandbox_session(
    db: Session,
    *,
    session: AuthenticatedSession,
    req: SandboxResetRequest,
    correlation_id: str,
) -> SandboxResetResponse:
    """Delete ONLY rows owned by the active SANDBOX session without touching audit/ops/demo."""
    if session.mode != SessionMode.SANDBOX:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN_SCOPE",
            message="Reset sandbox hanya diizinkan pada sesi mode SANDBOX.",
        )

    sandbox_row = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, reset_count
                FROM sandbox_sessions
                WHERE id = :id
                FOR UPDATE
                """
            ),
            {"id": session.isolation_session_id},
        )
        .mappings()
        .first()
    )
    if sandbox_row is None:
        raise ApiError(
            status_code=404,
            code="SANDBOX_SESSION_NOT_FOUND",
            message="Sesi sandbox tidak ditemukan.",
        )

    corridor_id = str(sandbox_row["corridor_id"])
    iso_id = session.isolation_session_id
    req_hash = (
        compute_request_hash({"sandboxSessionId": iso_id, "action": "SANDBOX_RESET"})
        if req.idempotency_key
        else None
    )
    if req.idempotency_key and req_hash is not None:
        cached = lookup_idempotency_record(
            db,
            corridor_id=corridor_id,
            mode=SessionMode.SANDBOX,
            isolation_session_id=iso_id,
            action="SANDBOX_RESET",
            idempotency_key=req.idempotency_key,
            request_hash=req_hash,
        )
        if cached is not None:
            cached["deduplicated"] = True
            return SandboxResetResponse.model_validate(cached)

    deleted_counts: dict[str, int] = {}
    params = {"iso": iso_id}

    deleted_counts["corridor_publications"] = db.execute(
        text(
            "DELETE FROM corridor_publications "
            "WHERE mode = 'SANDBOX' AND isolation_session_id = :iso"
        ),
        params,
    ).rowcount or 0

    db.execute(
        text(
            "UPDATE schedule_versions SET superseded_by_version_id = NULL "
            "WHERE mode = 'SANDBOX' AND isolation_session_id = :iso"
        ),
        params,
    )
    deleted_counts["schedule_versions"] = db.execute(
        text(
            "DELETE FROM schedule_versions "
            "WHERE mode = 'SANDBOX' AND isolation_session_id = :iso"
        ),
        params,
    ).rowcount or 0

    db.execute(
        text(
            "UPDATE agent_runs SET parent_run_id = NULL "
            "WHERE mode = 'SANDBOX' AND isolation_session_id = :iso"
        ),
        params,
    )
    deleted_counts["agent_runs"] = db.execute(
        text(
            "DELETE FROM agent_runs "
            "WHERE mode = 'SANDBOX' AND isolation_session_id = :iso"
        ),
        params,
    ).rowcount or 0

    deleted_counts["weather_snapshots"] = db.execute(
        text(
            "DELETE FROM weather_snapshots "
            "WHERE mode = 'SANDBOX' AND isolation_session_id = :iso"
        ),
        params,
    ).rowcount or 0

    if req.idempotency_key:
        deleted_counts["idempotency_keys"] = db.execute(
            text(
                "DELETE FROM idempotency_keys "
                "WHERE mode = 'SANDBOX' AND isolation_session_id = :iso "
                "AND NOT (action = 'SANDBOX_RESET' AND idempotency_key = :idem_key)"
            ),
            {"iso": iso_id, "idem_key": req.idempotency_key},
        ).rowcount or 0
    else:
        deleted_counts["idempotency_keys"] = db.execute(
            text(
                "DELETE FROM idempotency_keys "
                "WHERE mode = 'SANDBOX' AND isolation_session_id = :iso"
            ),
            params,
        ).rowcount or 0

    now = datetime.now(UTC)
    new_reset_count = int(sandbox_row["reset_count"]) + 1
    db.execute(
        text(
            """
            UPDATE sandbox_sessions
               SET reset_count = :reset_count,
                   last_reset_at = :now,
                   status = 'ACTIVE'
             WHERE id = :id
            """
        ),
        {"id": iso_id, "reset_count": new_reset_count, "now": now},
    )
    db.execute(
        text(
            """
            INSERT INTO audit_events (
                id, corridor_id, mode, isolation_session_id,
                actor_id, actor_role, action, target_type, target_id,
                before_ref, after_ref, outcome, correlation_id
            )
            VALUES (
                :id, :corridor_id, 'SANDBOX', :isolation_session_id,
                :actor_id, :actor_role, 'SANDBOX_RESET', 'SANDBOX_SESSION', :target_id,
                NULL, CAST(:after_ref AS jsonb), 'ALLOWED', :correlation_id
            )
            """
        ),
        {
            "id": f"aud_{uuid4().hex[:16]}",
            "corridor_id": corridor_id,
            "isolation_session_id": iso_id,
            "actor_id": session.user_id,
            "actor_role": session.role.value,
            "target_id": iso_id,
            "after_ref": f'{{"resetCount":{new_reset_count}}}',
            "correlation_id": correlation_id,
        },
    )

    resp = SandboxResetResponse(
        sandboxSessionId=iso_id,
        status="ACTIVE",
        resetCount=new_reset_count,
        lastResetAt=now,
        deletedCounts=deleted_counts,
        deduplicated=False,
    )
    if req.idempotency_key and req_hash is not None:
        store_idempotency_record(
            db,
            corridor_id=corridor_id,
            mode=SessionMode.SANDBOX,
            isolation_session_id=iso_id,
            actor_id=session.user_id,
            action="SANDBOX_RESET",
            idempotency_key=req.idempotency_key,
            request_hash=req_hash,
            response_status=200,
            response_body=resp.model_dump(mode="json", by_alias=True),
        )
    db.commit()
    return resp
