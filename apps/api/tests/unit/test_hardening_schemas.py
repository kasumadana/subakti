"""Unit tests for T-12 hardening schemas and idempotency hash helper."""

from __future__ import annotations

from datetime import UTC, datetime

from subakti_api.schemas.auth import SessionMode
from subakti_api.schemas.runs import GateReadinessRequest
from subakti_api.schemas.sandbox import (
    CreateSandboxSessionRequest,
    SandboxResetRequest,
    SandboxResetResponse,
    SandboxSessionResponse,
)
from subakti_api.services.idempotency import IdempotencyScope, compute_request_hash


def test_compute_request_hash_is_canonical_and_sensitive_to_changes() -> None:
    h1 = compute_request_hash({"a": 1, "b": "READY"})
    h2 = compute_request_hash({"b": "READY", "a": 1})
    h3 = compute_request_hash({"a": 1, "b": "BLOCKED"})
    assert h1 == h2
    assert h1 != h3
    assert h1.startswith("sha256:")


def test_idempotency_scope_includes_actor_id() -> None:
    s1 = IdempotencyScope("cor-1", SessionMode.OPERATIONAL, "", "usr-1", "GATE_READINESS", "k1")
    s2 = IdempotencyScope("cor-1", SessionMode.OPERATIONAL, "", "usr-2", "GATE_READINESS", "k1")
    assert s1 != s2


def test_gate_readiness_request_accepts_idempotency_key_alias() -> None:
    req = GateReadinessRequest.model_validate(
        {"gateId": "T-04", "state": "READY", "idempotencyKey": "idem-rd-1"}
    )
    assert req.gate_id == "T-04"
    assert req.idempotency_key == "idem-rd-1"


def test_sandbox_schemas_roundtrip_camel_case() -> None:
    now = datetime.now(UTC)
    create_req = CreateSandboxSessionRequest.model_validate(
        {"corridorId": "cor-tukad-badung", "scenarioKey": "extreme-rain"}
    )
    assert create_req.corridor_id == "cor-tukad-badung"
    assert create_req.scenario_key == "extreme-rain"

    reset_req = SandboxResetRequest.model_validate({"idempotencyKey": "idem-reset-1"})
    assert reset_req.idempotency_key == "idem-reset-1"

    ses = SandboxSessionResponse(
        sandboxSessionId="sbx_1",
        corridorId="cor-tukad-badung",
        status="ACTIVE",
        resetCount=0,
        createdAt=now,
        expiresAt=now,
    )
    dumped = ses.model_dump(by_alias=True)
    assert dumped["sandboxSessionId"] == "sbx_1"
    assert dumped["mode"] == "SANDBOX"

    rst = SandboxResetResponse(
        sandboxSessionId="sbx_1",
        status="ACTIVE",
        resetCount=1,
        lastResetAt=now,
        deletedCounts={"agent_runs": 1},
    )
    assert rst.model_dump(by_alias=True)["deletedCounts"] == {"agent_runs": 1}
