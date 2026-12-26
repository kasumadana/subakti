"""Pydantic schemas for multi-corridor listing, frozen operational snapshots, and weather."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from subakti_api.schemas.auth import SessionMode
from subakti_api.schemas.common import OverlapStatus
from subakti_api.schemas.master import GateCondition, ParcelPhase, UnitBasis


class WeatherFreshness(StrEnum):
    FRESH = "FRESH"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


class WeatherCompleteness(StrEnum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    MISSING = "MISSING"


class DataIssueSeverity(StrEnum):
    BLOCKING_FOR_PLANNING = "BLOCKING_FOR_PLANNING"
    WARNING = "WARNING"


class DataIssueCode(StrEnum):
    WEATHER_DATA_STALE = "WEATHER_DATA_STALE"
    WEATHER_DATA_UNAVAILABLE = "WEATHER_DATA_UNAVAILABLE"
    WEATHER_DATA_PARTIAL = "WEATHER_DATA_PARTIAL"
    WEATHER_DATA_MISSING = "WEATHER_DATA_MISSING"
    MISSING_ZONE_CAPACITY = "MISSING_ZONE_CAPACITY"
    MISSING_ZONE_BASE_FLOW = "MISSING_ZONE_BASE_FLOW"
    MISSING_RETENTION_PARAMS = "MISSING_RETENTION_PARAMS"
    MISSING_GATE_DISCHARGE = "MISSING_GATE_DISCHARGE"
    MISSING_PARCEL_DEMAND = "MISSING_PARCEL_DEMAND"
    CLUSTER_OVERLAP_UNKNOWN = "CLUSTER_OVERLAP_UNKNOWN"


class QuantityOut(BaseModel):
    value: float
    unit: str


class NullableQuantityOut(BaseModel):
    value: float | None = None
    unit: str
    missing_reason: str | None = Field(default=None, alias="missingReason")

    model_config = {"populate_by_name": True}


class SourceSupplyOut(BaseModel):
    zone_id: str = Field(alias="zoneId")
    inflow_by_slot: list[float] | None = Field(default=None, alias="inflowBySlot")
    missing_reason: str | None = Field(default=None, alias="missingReason")

    model_config = {"populate_by_name": True}


class ZoneBaseFlowOut(BaseModel):
    value: float | None = None
    unit: str
    includes_runoff: bool = Field(default=False, alias="includesRunoff")
    missing_reason: str | None = Field(default=None, alias="missingReason")

    model_config = {"populate_by_name": True}


class CorridorSummaryOut(BaseModel):
    corridor_id: str = Field(alias="corridorId")
    name: str
    public_slug: str = Field(alias="publicSlug")
    timezone: str
    alert_status: str = Field(alias="alertStatus")
    alert_source: str = Field(alias="alertSource")
    master_version: int = Field(alias="masterVersion")
    origin: str
    zone_count: int = Field(alias="zoneCount")
    gate_count: int = Field(alias="gateCount")
    parcel_count: int = Field(alias="parcelCount")
    cluster_count: int = Field(alias="clusterCount")
    has_published_schedule: bool = Field(alias="hasPublishedSchedule")
    updated_at: datetime = Field(alias="updatedAt")

    model_config = {"populate_by_name": True}


class CorridorListResponse(BaseModel):
    mode: SessionMode
    items: list[CorridorSummaryOut]


class SnapshotCorridorOut(BaseModel):
    corridor_id: str = Field(alias="corridorId")
    name: str
    public_slug: str = Field(alias="publicSlug")
    timezone: str
    mode: SessionMode
    origin: str
    master_version: int = Field(alias="masterVersion")
    alert_status: str = Field(alias="alertStatus")
    alert_source: str = Field(alias="alertSource")

    model_config = {"populate_by_name": True}


class HorizonOut(BaseModel):
    kind: str = "CALENDAR_DAY"
    start: datetime
    end: datetime
    interval_minutes: int = Field(default=60, alias="intervalMinutes")
    slot_count: int = Field(default=24, alias="slotCount")
    frozen_through: datetime = Field(alias="frozenThrough")

    model_config = {"populate_by_name": True}


class BaselinePolicyOut(BaseModel):
    kind: str = "HOLD_INITIAL_OPENING"
    version: str = "baseline-v1"
    source: str = "CAPTURED_ACTUAL_OPENINGS"
    initial_openings: dict[str, int | None] = Field(alias="initialOpenings")

    model_config = {"populate_by_name": True}


class GateLockOut(BaseModel):
    gate_id: str = Field(alias="gateId")
    slot_start: datetime = Field(alias="slotStart")
    opening_pct: int = Field(alias="openingPct", ge=0, le=100)
    locked_by: str | None = Field(default=None, alias="lockedBy")

    model_config = {"populate_by_name": True}


class WeatherLocationOut(BaseModel):
    location_id: str = Field(alias="locationId")
    role: str
    label: str

    model_config = {"populate_by_name": True}


class WeatherSlotOut(BaseModel):
    slot_start: datetime = Field(alias="slotStart")
    slot_end: datetime = Field(alias="slotEnd")
    is_past_observation: bool = Field(alias="isPastObservation")
    upstream_precipitation: QuantityOut | None = Field(
        default=None, alias="upstreamPrecipitation"
    )
    downstream_precipitation: QuantityOut | None = Field(
        default=None, alias="downstreamPrecipitation"
    )
    missing_reason: str | None = Field(default=None, alias="missingReason")

    model_config = {"populate_by_name": True}


class WeatherSnapshotOut(BaseModel):
    weather_snapshot_id: str | None = Field(default=None, alias="weatherSnapshotId")
    source: str
    source_variable: str = Field(default="precipitation", alias="sourceVariable")
    fetched_at: datetime | None = Field(default=None, alias="fetchedAt")
    freshness: WeatherFreshness
    stale_threshold_minutes: int = Field(alias="staleThresholdMinutes")
    completeness: WeatherCompleteness
    fallback_reason: str | None = Field(default=None, alias="fallbackReason")
    locations: list[WeatherLocationOut] = Field(default_factory=list)
    series: list[WeatherSlotOut] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class ZoneRetentionOut(BaseModel):
    retention_volume: QuantityOut | None = Field(default=None, alias="retentionVolume")
    initial_volume: QuantityOut | None = Field(default=None, alias="initialVolume")
    release_limit: QuantityOut | None = Field(default=None, alias="releaseLimit")
    missing_reason: str | None = Field(default=None, alias="missingReason")

    model_config = {"populate_by_name": True}


class SnapshotZoneOut(BaseModel):
    zone_id: str = Field(alias="zoneId")
    name: str
    zone_type: str = Field(alias="zoneType")
    safe_capacity: QuantityOut | None = Field(default=None, alias="safeCapacity")
    base_flow: ZoneBaseFlowOut | None = Field(default=None, alias="baseFlow")
    retention: ZoneRetentionOut | None = None
    missing_reason: str | None = Field(default=None, alias="missingReason")
    geometry: dict[str, Any] | None = None
    geometry_source: str = Field(alias="geometrySource")

    model_config = {"populate_by_name": True}


class SnapshotGateOut(BaseModel):
    gate_id: str = Field(alias="gateId")
    name: str
    from_zone_id: str = Field(alias="fromZoneId")
    to_zone_id: str = Field(alias="toZoneId")
    max_discharge: QuantityOut | None = Field(default=None, alias="maxDischarge")
    actual_opening_pct: int | None = Field(default=None, alias="actualOpeningPct")
    observed_at: datetime | None = Field(default=None, alias="observedAt")
    condition: GateCondition
    missing_reason: str | None = Field(default=None, alias="missingReason")

    model_config = {"populate_by_name": True}


class SnapshotParcelOut(BaseModel):
    parcel_id: str = Field(alias="parcelId")
    name: str
    supply_gate_id: str = Field(alias="supplyGateId")
    zone_id: str = Field(alias="zoneId")
    phase: ParcelPhase
    area_ha: float | None = Field(default=None, alias="areaHa")
    min_demand: QuantityOut | None = Field(default=None, alias="minDemand")
    max_demand: QuantityOut | None = Field(default=None, alias="maxDemand")
    effective_date: date | None = Field(default=None, alias="effectiveDate")
    missing_reason: str | None = Field(default=None, alias="missingReason")

    model_config = {"populate_by_name": True}


class SnapshotClusterOut(BaseModel):
    cluster_id: str = Field(alias="clusterId")
    name: str
    zone_id: str = Field(alias="zoneId")
    unit_count: int = Field(alias="unitCount")
    overlap_status: OverlapStatus = Field(alias="overlapStatus")
    exposure_threshold_pct: int = Field(alias="exposureThresholdPct")
    method: str
    source: str
    effective_date: date | None = Field(default=None, alias="effectiveDate")
    origin: str

    model_config = {"populate_by_name": True}


class SnapshotTopologyOut(BaseModel):
    geometry_mode: str = Field(alias="geometryMode")
    unit_basis: UnitBasis = Field(alias="unitBasis")
    decision_step_pct: int = Field(default=10, alias="decisionStepPct")
    source_supply: SourceSupplyOut | None = Field(default=None, alias="sourceSupply")
    runoff_coefficient: NullableQuantityOut = Field(alias="runoffCoefficient")
    zones: list[SnapshotZoneOut]
    gates: list[SnapshotGateOut]
    parcels: list[SnapshotParcelOut]
    clusters: list[SnapshotClusterOut]

    model_config = {"populate_by_name": True}


class DataIssueOut(BaseModel):
    code: DataIssueCode
    severity: DataIssueSeverity
    target: str
    message: str


class CorridorSnapshotResponse(BaseModel):
    schema_version: str = Field(default="0.3.0", alias="schemaVersion")
    snapshot_id: str = Field(alias="snapshotId")
    input_snapshot_hash: str = Field(alias="inputSnapshotHash")
    corridor: SnapshotCorridorOut
    captured_at: datetime = Field(alias="capturedAt")
    horizon: HorizonOut
    baseline_policy: BaselinePolicyOut = Field(alias="baselinePolicy")
    locks: list[GateLockOut] = Field(default_factory=list)
    weather: WeatherSnapshotOut
    topology: SnapshotTopologyOut
    data_issues: list[DataIssueOut] = Field(default_factory=list, alias="dataIssues")

    model_config = {"populate_by_name": True}
