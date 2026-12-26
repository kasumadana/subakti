"""Durable idempotency helpers backed by `idempotency_keys` (migration 0007)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from subakti_api.errors import ApiError
from subakti_api.schemas.auth import SessionMode

DEFAULT_IDEMPOTENCY_TTL_HOURS = 24


@dataclass(frozen=True, slots=True)
class IdempotencyScope:
    corridor_id: str
    mode: SessionMode
    isolation_session_id: str
    actor_id: str
    action: str
    idempotency_key: str


def compute_request_hash(payload: dict[str, Any]) -> str:
    """Compute a stable SHA-256 hash over canonical JSON request parameters."""
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def lookup_idempotency_record(
    db: Session,
    scope: IdempotencyScope,
    request_hash: str,
) -> dict[str, Any] | None:
    """Return stored response body if key is unexpired and hash matches.

    Deletes expired records in place so they are never replayed. Raises `409` on hash mismatch.
    """
    row = (
        db.execute(
            text(
                """
                SELECT id, request_hash, response_body_json, expires_at
                FROM idempotency_keys
                WHERE corridor_id = :corridor_id
                  AND mode = :mode
                  AND isolation_session_id = :isolation_session_id
                  AND actor_id = :actor_id
                  AND action = :action
                  AND idempotency_key = :idempotency_key
                LIMIT 1
                """
            ),
            {
                "corridor_id": scope.corridor_id,
                "mode": scope.mode.value,
                "isolation_session_id": scope.isolation_session_id,
                "actor_id": scope.actor_id,
                "action": scope.action,
                "idempotency_key": scope.idempotency_key,
            },
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    if row["expires_at"] <= datetime.now(UTC):
        db.execute(text("DELETE FROM idempotency_keys WHERE id = :id"), {"id": row["id"]})
        return None
    if row["request_hash"] != request_hash:
        raise ApiError(
            status_code=409,
            code="IDEMPOTENCY_PAYLOAD_MISMATCH",
            message="idempotencyKey sudah dipakai untuk permintaan dengan isi berbeda.",
        )
    body = row["response_body_json"]
    return dict(body) if isinstance(body, dict) else {}


def store_idempotency_record(
    db: Session,
    scope: IdempotencyScope,
    *,
    request_hash: str,
    response_status: int,
    response_body: dict[str, Any],
    ttl_hours: int = DEFAULT_IDEMPOTENCY_TTL_HOURS,
) -> dict[str, Any] | None:
    """Insert an idempotency record inside a savepoint; evicts expired row and handles races."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=ttl_hours)
    db.execute(
        text(
            """
            DELETE FROM idempotency_keys
            WHERE corridor_id = :corridor_id
              AND mode = :mode
              AND isolation_session_id = :isolation_session_id
              AND actor_id = :actor_id
              AND action = :action
              AND idempotency_key = :idempotency_key
              AND expires_at <= :now
            """
        ),
        {
            "corridor_id": scope.corridor_id,
            "mode": scope.mode.value,
            "isolation_session_id": scope.isolation_session_id,
            "actor_id": scope.actor_id,
            "action": scope.action,
            "idempotency_key": scope.idempotency_key,
            "now": now,
        },
    )
    try:
        with db.begin_nested():
            db.execute(
                text(
                    """
                    INSERT INTO idempotency_keys (
                        id, corridor_id, mode, isolation_session_id, actor_id,
                        action, idempotency_key, request_hash,
                        response_status, response_body_json, created_at, expires_at
                    )
                    VALUES (
                        :id, :corridor_id, :mode, :isolation_session_id, :actor_id,
                        :action, :idempotency_key, :request_hash,
                        :response_status, CAST(:response_body_json AS jsonb),
                        :created_at, :expires_at
                    )
                    """
                ),
                {
                    "id": f"idem_{uuid4().hex[:16]}",
                    "corridor_id": scope.corridor_id,
                    "mode": scope.mode.value,
                    "isolation_session_id": scope.isolation_session_id,
                    "actor_id": scope.actor_id,
                    "action": scope.action,
                    "idempotency_key": scope.idempotency_key,
                    "request_hash": request_hash,
                    "response_status": response_status,
                    "response_body_json": json.dumps(response_body),
                    "created_at": now,
                    "expires_at": expires_at,
                },
            )
    except IntegrityError:
        existing = lookup_idempotency_record(db, scope, request_hash)
        if existing is not None:
            return existing
        raise
    return None
