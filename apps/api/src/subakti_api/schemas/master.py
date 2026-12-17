"""Pydantic schemas for F02 versioned master data and internal audit events."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, model_validator

from subakti_api.schemas.common import OverlapStatus


class GateCondition(StrEnum):
    OPERATIONAL = "OPERATIONAL"
    BLOCKED = "BLOCKED"
    MAINTENANCE = "MAINTENANCE"


class ParcelPhase(StrEnum):
    PERSEMAIAN = "PERSEMAIAN"
    VEGETATIF = "VEGETATIF"
    GENERATIF = "GENERATIF"
    PANEN = "PANEN"
    BERA = "BERA"


class UnitBasis(StrEnum):
    SYNTHETIC_MODEL = "SYNTHETIC_MODEL"
    PHYSICAL_CALIBRATED = "PHYSICAL_CALIBRATED"


class ZoneOut(BaseModel):
    id: str
    corridor_id: str = Field(alias="corridorId")
    name: str
    zone_type: str = Field(alias="zoneType")
    safe_capacity: float | None = Field(default=None, alias="safeCapacity")
    capacity_unit: str | None = Field(default=None, alias="capacityUnit")
    unit_basis: UnitBasis = Field(alias="unitBasis")
    base_flow: float | None = Field(default=None, alias="baseFlow")
    retention_volume: float | None = Field(default=None, alias="retentionVolume")
    initial_volume: float | None = Field(default=None, alias="initialVolume")
    release_limit: float | None = Field(default=None, alias="releaseLimit")
    geometry_source: str = Field(alias="geometrySource")
    origin: str

    model_config = {"populate_by_name": True}


class GateOut(BaseModel):
    id: str
    corridor_id: str = Field(alias="corridorId")
    name: str
    from_zone_id: str = Field(alias="fromZoneId")
    to_zone_id: str = Field(alias="toZoneId")
    max_discharge: float | None = Field(default=None, alias="maxDischarge")
    actual_opening_pct: int | None = Field(default=None, alias="actualOpeningPct")
    observed_at: datetime | None = Field(default=None, alias="observedAt")
    condition: GateCondition
    origin: str

    model_config = {"populate_by_name": True}


class ParcelOut(BaseModel):
    id: str
    corridor_id: str = Field(alias="corridorId")
    supply_gate_id: str = Field(alias="supplyGateId")
    zone_id: str = Field(alias="zoneId")
    name: str
    area_ha: float | None = Field(default=None, alias="areaHa")
    phase: ParcelPhase
    min_demand: float | None = Field(default=None, alias="minDemand")
    max_demand: float | None = Field(default=None, alias="maxDemand")
    demand_unit: str | None = Field(default=None, alias="demandUnit")
    effective_date: date | None = Field(default=None, alias="effectiveDate")
    origin: str

    model_config = {"populate_by_name": True}


class EconomicClusterOut(BaseModel):
    id: str
    corridor_id: str = Field(alias="corridorId")
    zone_id: str = Field(alias="zoneId")
    name: str
    unit_count: int = Field(alias="unitCount")
    overlap_status: OverlapStatus = Field(alias="overlapStatus")
    exposure_threshold_pct: int = Field(alias="exposureThresholdPct")
    method: str
    source: str
    effective_date: date | None = Field(default=None, alias="effectiveDate")
    origin: str

    model_config = {"populate_by_name": True}


class CorridorMasterResponse(BaseModel):
    corridor_id: str = Field(alias="corridorId")
    name: str
    public_slug: str = Field(alias="publicSlug")
    timezone: str
    alert_status: str = Field(alias="alertStatus")
    alert_source: str = Field(alias="alertSource")
    master_version: int = Field(alias="masterVersion")
    origin: str
    updated_at: datetime = Field(alias="updatedAt")
    impacted_draft_count: int = Field(alias="impactedDraftCount")
    zones: list[ZoneOut]
    gates: list[GateOut]
    parcels: list[ParcelOut]
    economic_clusters: list[EconomicClusterOut] = Field(alias="economicClusters")

    model_config = {"populate_by_name": True}


class MasterImpactSummary(BaseModel):
    affected_draft_count: int = Field(alias="affectedDraftCount")
    requires_revalidation: bool = Field(alias="requiresRevalidation")

    model_config = {"populate_by_name": True}


class ZoneUpdateRequest(BaseModel):
    expected_master_version: int = Field(alias="expectedMasterVersion", ge=1)
    safe_capacity: float | None = Field(default=None, alias="safeCapacity", gt=0)
    capacity_unit: str | None = Field(
        default=None, alias="capacityUnit", min_length=1, max_length=32
    )
    base_flow: float | None = Field(default=None, alias="baseFlow", ge=0)
    retention_volume: float | None = Field(default=None, alias="retentionVolume", gt=0)
    initial_volume: float | None = Field(default=None, alias="initialVolume", ge=0)
    release_limit: float | None = Field(default=None, alias="releaseLimit", gt=0)
    reason: str | None = Field(default=None, max_length=300)

    model_config = {"populate_by_name": True, "extra": "forbid"}

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> ZoneUpdateRequest:
        mutable_fields = (
            "safe_capacity",
            "capacity_unit",
            "base_flow",
            "retention_volume",
            "initial_volume",
            "release_limit",
        )
        if not any(f in self.model_fields_set for f in mutable_fields):
            raise ValueError("Minimal satu atribut zona harus disertakan untuk pembaruan.")
        return self


class GateUpdateRequest(BaseModel):
    expected_master_version: int = Field(alias="expectedMasterVersion", ge=1)
    condition: GateCondition | None = None
    max_discharge: float | None = Field(default=None, alias="maxDischarge", gt=0)
    actual_opening_pct: int | None = Field(default=None, alias="actualOpeningPct", ge=0, le=100)
    reason: str | None = Field(default=None, max_length=300)

    model_config = {"populate_by_name": True, "extra": "forbid"}

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> GateUpdateRequest:
        mutable_fields = ("condition", "max_discharge", "actual_opening_pct")
        if not any(f in self.model_fields_set for f in mutable_fields):
            raise ValueError("Minimal satu atribut pintu harus disertakan untuk pembaruan.")
        return self


class ParcelUpdateRequest(BaseModel):
    expected_master_version: int = Field(alias="expectedMasterVersion", ge=1)
    phase: ParcelPhase | None = None
    area_ha: float | None = Field(default=None, alias="areaHa", gt=0)
    min_demand: float | None = Field(default=None, alias="minDemand", ge=0)
    max_demand: float | None = Field(default=None, alias="maxDemand", ge=0)
    demand_unit: str | None = Field(default=None, alias="demandUnit", min_length=1, max_length=32)
    reason: str | None = Field(default=None, max_length=300)

    model_config = {"populate_by_name": True, "extra": "forbid"}

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> ParcelUpdateRequest:
        mutable_fields = ("phase", "area_ha", "min_demand", "max_demand", "demand_unit")
        if not any(f in self.model_fields_set for f in mutable_fields):
            raise ValueError("Minimal satu atribut petak harus disertakan untuk pembaruan.")
        return self


class ClusterUpdateRequest(BaseModel):
    expected_master_version: int = Field(alias="expectedMasterVersion", ge=1)
    unit_count: int | None = Field(default=None, alias="unitCount", ge=0)
    overlap_status: OverlapStatus | None = Field(default=None, alias="overlapStatus")
    exposure_threshold_pct: int | None = Field(
        default=None, alias="exposureThresholdPct", ge=1, le=200
    )
    reason: str | None = Field(default=None, max_length=300)

    model_config = {"populate_by_name": True, "extra": "forbid"}

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> ClusterUpdateRequest:
        mutable_fields = ("unit_count", "overlap_status", "exposure_threshold_pct")
        if not any(f in self.model_fields_set for f in mutable_fields):
            raise ValueError("Minimal satu atribut klaster harus disertakan untuk pembaruan.")
        return self


class ZoneMutationResponse(BaseModel):
    corridor_id: str = Field(alias="corridorId")
    master_version: int = Field(alias="masterVersion")
    updated_at: datetime = Field(alias="updatedAt")
    audit_event_id: str = Field(alias="auditEventId")
    impact: MasterImpactSummary
    zone: ZoneOut

    model_config = {"populate_by_name": True}


class GateMutationResponse(BaseModel):
    corridor_id: str = Field(alias="corridorId")
    master_version: int = Field(alias="masterVersion")
    updated_at: datetime = Field(alias="updatedAt")
    audit_event_id: str = Field(alias="auditEventId")
    impact: MasterImpactSummary
    gate: GateOut

    model_config = {"populate_by_name": True}


class ParcelMutationResponse(BaseModel):
    corridor_id: str = Field(alias="corridorId")
    master_version: int = Field(alias="masterVersion")
    updated_at: datetime = Field(alias="updatedAt")
    audit_event_id: str = Field(alias="auditEventId")
    impact: MasterImpactSummary
    parcel: ParcelOut

    model_config = {"populate_by_name": True}


class ClusterMutationResponse(BaseModel):
    corridor_id: str = Field(alias="corridorId")
    master_version: int = Field(alias="masterVersion")
    updated_at: datetime = Field(alias="updatedAt")
    audit_event_id: str = Field(alias="auditEventId")
    impact: MasterImpactSummary
    cluster: EconomicClusterOut

    model_config = {"populate_by_name": True}


class AuditEventOut(BaseModel):
    id: str
    corridor_id: str = Field(alias="corridorId")
    mode: str
    isolation_session_id: str | None = Field(default=None, alias="isolationSessionId")
    actor_id: str | None = Field(default=None, alias="actorId")
    actor_role: str = Field(alias="actorRole")
    action: str
    target_type: str = Field(alias="targetType")
    target_id: str = Field(alias="targetId")
    before_ref: dict[str, Any] | None = Field(default=None, alias="beforeRef")
    after_ref: dict[str, Any] | None = Field(default=None, alias="afterRef")
    outcome: str
    correlation_id: str = Field(alias="correlationId")
    occurred_at: datetime = Field(alias="occurredAt")

    model_config = {"populate_by_name": True}


class AuditEventsResponse(BaseModel):
    corridor_id: str = Field(alias="corridorId")
    mode: str
    isolation_session_id: str = Field(alias="isolationSessionId")
    items: list[AuditEventOut]

    model_config = {"populate_by_name": True}
