from enum import StrEnum

from pydantic import BaseModel, Field


class SolverStatus(StrEnum):
    OPTIMAL = "OPTIMAL"
    FEASIBLE = "FEASIBLE"
    INFEASIBLE = "INFEASIBLE"
    MODEL_INVALID = "MODEL_INVALID"
    UNKNOWN = "UNKNOWN"
    # API/run-level status only; DB schedule_revisions stores executed solver statuses.
    NOT_RUN = "NOT_RUN"


class ViolationCode(StrEnum):
    CAPACITY_EXCEEDED = "CAPACITY_EXCEEDED"
    GRID_VIOLATION = "GRID_VIOLATION"
    RANGE_VIOLATION = "RANGE_VIOLATION"
    LOCK_VIOLATION = "LOCK_VIOLATION"
    LOCK_FLAG_MISMATCH = "LOCK_FLAG_MISMATCH"
    BLOCKED_GATE_VIOLATION = "BLOCKED_GATE_VIOLATION"
    INFEASIBLE_LOCK_CONFLICT = "INFEASIBLE_LOCK_CONFLICT"
    INFEASIBLE_BLOCKED_GATE = "INFEASIBLE_BLOCKED_GATE"
    ACTUAL_OFF_GRID = "ACTUAL_OFF_GRID"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    INVALID_CAPACITY = "INVALID_CAPACITY"
    MISSING_ALLOCATION = "MISSING_ALLOCATION"
    DUPLICATE_ALLOCATION = "DUPLICATE_ALLOCATION"
    UNEXPECTED_ALLOCATION = "UNEXPECTED_ALLOCATION"
    MODEL_INVALID = "MODEL_INVALID"
    DEMAND_UNMET = "DEMAND_UNMET"
    DEMAND_EXCEEDS_CAP = "DEMAND_EXCEEDS_CAP"
    INFEASIBLE_CONSTRAINTS_CONFLICT = "INFEASIBLE_CONSTRAINTS_CONFLICT"


class AllocationKind(StrEnum):
    ACTUAL = "ACTUAL"
    BASELINE = "BASELINE"
    PROPOSED = "PROPOSED"
    APPROVED = "APPROVED"


class OverlapStatus(StrEnum):
    DISJOINT_VERIFIED = "DISJOINT_VERIFIED"
    UNKNOWN = "UNKNOWN"


class ViolationItem(BaseModel):
    code: ViolationCode
    object_type: str = Field(alias="objectType")
    object_id: str = Field(alias="objectId")
    slot_start: str | None = Field(default=None, alias="slotStart")
    value: float | int | None = None
    threshold: float | int | None = None
    unit: str | None = None
    checked_revision: int | None = Field(default=None, alias="checkedRevision")
    input_snapshot_hash: str | None = Field(default=None, alias="inputSnapshotHash")

    model_config = {"populate_by_name": True}


class ErrorDetail(BaseModel):
    code: str
    message: str
    correlation_id: str = Field(alias="correlationId")
    retryable: bool = False
    current_revision: int | None = Field(default=None, alias="currentRevision")
    violations: list[ViolationItem] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class ErrorEnvelope(BaseModel):
    error: ErrorDetail
