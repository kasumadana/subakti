"""Pydantic v2 schemas for agent runs, SSE trace, drafts, approval, readiness, and publish."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from subakti_api.schemas.auth import SessionMode


class _CamelModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class SandboxScenarioOverride(_CamelModel):
    rainfall_multiplier: float = Field(default=1.0, ge=0.0, le=5.0, alias="rainfallMultiplier")
    blocked_gate_ids: list[str] = Field(default_factory=list, alias="blockedGateIds")


class CreateRunRequest(_CamelModel):
    corridor_id: str = Field(alias="corridorId")
    instruction: str = Field(
        default="Optimalkan bukaan pintu untuk menjaga kapasitas hilir."
    )
    horizon_date: date | None = Field(default=None, alias="horizonDate")
    trigger_type: Literal["COMMAND", "WEATHER_UPDATE", "GATE_BLOCKED"] = Field(
        default="COMMAND", alias="triggerType"
    )
    parent_run_id: str | None = Field(default=None, alias="parentRunId")
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")
    sandbox_scenario: SandboxScenarioOverride | None = Field(
        default=None, alias="sandboxScenario"
    )


class RunAcceptedResponse(_CamelModel):
    run_id: str = Field(alias="runId")
    corridor_id: str = Field(alias="corridorId")
    mode: SessionMode
    status: str
    stream_url: str = Field(alias="streamUrl")
    created_at: datetime = Field(alias="createdAt")
    deduplicated: bool = False


class RunTraceEventOut(_CamelModel):
    seq: int
    event_type: str = Field(alias="eventType")
    kind: str | None = None
    name: str | None = None
    status: str | None = None
    summary: str | None = None
    duration_ms: int | None = Field(default=None, alias="durationMs")
    created_at: datetime = Field(alias="createdAt")
    data: dict[str, Any] = Field(default_factory=dict)


class RunDetailResponse(_CamelModel):
    run_id: str = Field(alias="runId")
    corridor_id: str = Field(alias="corridorId")
    mode: SessionMode
    trigger_type: str = Field(alias="triggerType")
    parent_run_id: str | None = Field(default=None, alias="parentRunId")
    status: str
    outcome: str | None = None
    reason: str | None = None
    tool_calls: int = Field(alias="toolCalls")
    solver_attempts: int = Field(alias="solverAttempts")
    input_snapshot_id: str = Field(alias="inputSnapshotId")
    draft_version_id: str | None = Field(default=None, alias="draftVersionId")
    draft_revision: int | None = Field(default=None, alias="draftRevision")
    llm_provider: str | None = Field(default=None, alias="llmProvider")
    llm_model: str | None = Field(default=None, alias="llmModel")
    last_event_seq: int = Field(alias="lastEventSeq")
    trace: list[RunTraceEventOut] = Field(default_factory=list)
    created_at: datetime = Field(alias="createdAt")
    finished_at: datetime | None = Field(default=None, alias="finishedAt")


class AllocationItemOut(_CamelModel):
    kind: str
    gate_id: str = Field(alias="gateId")
    slot_start: datetime = Field(alias="slotStart")
    opening_pct: int = Field(alias="openingPct")
    is_locked: bool = Field(alias="isLocked")
    locked_by: str | None = Field(default=None, alias="lockedBy")


class GateReadinessItemOut(_CamelModel):
    id: str
    gate_id: str = Field(alias="gateId")
    state: Literal["PENDING", "READY", "BLOCKED"]
    reported_by: str | None = Field(default=None, alias="reportedBy")
    issue_type: str | None = Field(default=None, alias="issueType")
    note: str | None = None
    reported_at: datetime = Field(alias="reportedAt")
    is_effective: bool = Field(alias="isEffective")


class DraftDetailResponse(_CamelModel):
    version_id: str = Field(alias="versionId")
    corridor_id: str = Field(alias="corridorId")
    run_id: str | None = Field(default=None, alias="runId")
    version_number: int = Field(alias="versionNumber")
    current_revision: int = Field(alias="currentRevision")
    mode: SessionMode
    plan_status: str = Field(alias="planStatus")
    validation_status: str = Field(alias="validationStatus")
    solver_status: str = Field(alias="solverStatus")
    input_snapshot_hash: str = Field(alias="inputSnapshotHash")
    candidate_hash: str = Field(alias="candidateHash")
    validator_version: str = Field(alias="validatorVersion")
    allocations: list[AllocationItemOut] = Field(default_factory=list)
    baseline_allocations: list[AllocationItemOut] = Field(
        default_factory=list, alias="baselineAllocations"
    )
    violations: list[dict[str, Any]] = Field(default_factory=list)
    impact_metrics: dict[str, Any] | None = Field(default=None, alias="impactMetrics")
    rationales: list[dict[str, Any]] = Field(default_factory=list)
    readiness: list[GateReadinessItemOut] = Field(default_factory=list)
    approved_revision: int | None = Field(default=None, alias="approvedRevision")
    approved_candidate_hash: str | None = Field(default=None, alias="approvedCandidateHash")
    approved_by: str | None = Field(default=None, alias="approvedBy")
    approved_at: datetime | None = Field(default=None, alias="approvedAt")
    finalized_at: datetime | None = Field(default=None, alias="finalizedAt")
    superseded_by_version_id: str | None = Field(default=None, alias="supersededByVersionId")
    created_at: datetime = Field(alias="createdAt")


class AllocationOverrideItem(_CamelModel):
    gate_id: str = Field(alias="gateId")
    slot_start: datetime = Field(alias="slotStart")
    opening_pct: int = Field(ge=0, le=100, alias="openingPct")
    is_locked: bool | None = Field(default=None, alias="isLocked")


class PatchDraftRequest(_CamelModel):
    expected_revision: int = Field(ge=1, alias="expectedRevision")
    changes: list[AllocationOverrideItem] = Field(min_length=1)


class ApproveDraftRequest(_CamelModel):
    expected_revision: int = Field(ge=1, alias="expectedRevision")
    candidate_hash: str = Field(alias="candidateHash")
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")


class RejectDraftRequest(_CamelModel):
    expected_revision: int = Field(ge=1, alias="expectedRevision")
    reason: str | None = None


class GateReadinessRequest(_CamelModel):
    gate_id: str = Field(alias="gateId")
    state: Literal["READY", "BLOCKED"]
    issue_type: str | None = Field(default=None, alias="issueType")
    note: str | None = None
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")


class GateReadinessResponse(_CamelModel):
    draft: DraftDetailResponse
    finalized: bool
    published: bool
    replan_run_id: str | None = Field(default=None, alias="replanRunId")
