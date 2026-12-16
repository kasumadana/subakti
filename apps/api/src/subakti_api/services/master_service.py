"""F02 master data service: versioned reads, optimistic-locked mutations, and atomic audit trail."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from subakti_api.errors import ApiError
from subakti_api.schemas.auth import SessionMode, UserRole
from subakti_api.schemas.common import OverlapStatus
from subakti_api.schemas.master import (
    AuditEventOut,
    AuditEventsResponse,
    ClusterMutationResponse,
    ClusterUpdateRequest,
    CorridorMasterResponse,
    EconomicClusterOut,
    GateCondition,
    GateMutationResponse,
    GateOut,
    GateUpdateRequest,
    MasterImpactSummary,
    ParcelMutationResponse,
    ParcelOut,
    ParcelPhase,
    ParcelUpdateRequest,
    UnitBasis,
    ZoneMutationResponse,
    ZoneOut,
    ZoneUpdateRequest,
)
from subakti_api.services.auth_service import AuthenticatedSession


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _row_to_zone(row: dict[str, Any]) -> ZoneOut:
    return ZoneOut(
        id=row["id"],
        corridorId=row["corridor_id"],
        name=row["name"],
        zoneType=row["zone_type"],
        safeCapacity=_to_float(row["safe_capacity"]),
        capacityUnit=row["capacity_unit"],
        unitBasis=UnitBasis(row["unit_basis"]),
        baseFlow=_to_float(row["base_flow"]),
        retentionVolume=_to_float(row["retention_volume"]),
        initialVolume=_to_float(row["initial_volume"]),
        releaseLimit=_to_float(row["release_limit"]),
        geometrySource=row["geometry_source"],
        origin=row["origin"],
    )


def _row_to_gate(row: dict[str, Any]) -> GateOut:
    return GateOut(
        id=row["id"],
        corridorId=row["corridor_id"],
        name=row["name"],
        fromZoneId=row["from_zone_id"],
        toZoneId=row["to_zone_id"],
        maxDischarge=_to_float(row["max_discharge"]),
        actualOpeningPct=row["actual_opening_pct"],
        observedAt=row["observed_at"],
        condition=GateCondition(row["condition"]),
        origin=row["origin"],
    )


def _row_to_parcel(row: dict[str, Any]) -> ParcelOut:
    return ParcelOut(
        id=row["id"],
        corridorId=row["corridor_id"],
        supplyGateId=row["supply_gate_id"],
        zoneId=row["zone_id"],
        name=row["name"],
        areaHa=_to_float(row["area_ha"]),
        phase=ParcelPhase(row["phase"]),
        minDemand=_to_float(row["min_demand"]),
        maxDemand=_to_float(row["max_demand"]),
        demandUnit=row["demand_unit"],
        effectiveDate=row["effective_date"],
        origin=row["origin"],
    )


def _row_to_cluster(row: dict[str, Any]) -> EconomicClusterOut:
    return EconomicClusterOut(
        id=row["id"],
        corridorId=row["corridor_id"],
        zoneId=row["zone_id"],
        name=row["name"],
        unitCount=row["unit_count"],
        overlapStatus=OverlapStatus(row["overlap_status"]),
        exposureThresholdPct=row["exposure_threshold_pct"],
        method=row["method"],
        source=row["source"],
        effectiveDate=row["effective_date"],
        origin=row["origin"],
    )


def _count_impacted_drafts(db: Session, corridor_id: str) -> int:
    return int(
        db.execute(
            text(
                """
                SELECT COUNT(*)
                FROM schedule_versions
                WHERE corridor_id = :corridor_id
                  AND status IN ('DRAFT', 'APPROVED_PENDING_READINESS')
                """
            ),
            {"corridor_id": corridor_id},
        ).scalar_one()
    )


def _lock_and_check_master_version(
    db: Session,
    *,
    corridor_id: str,
    expected_master_version: int,
) -> int:
    row = (
        db.execute(
            text(
                """
                SELECT master_version
                FROM corridors
                WHERE id = :corridor_id
                FOR UPDATE
                """
            ),
            {"corridor_id": corridor_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise ApiError(
            status_code=404,
            code="CORRIDOR_NOT_FOUND",
            message=f"Koridor '{corridor_id}' tidak ditemukan.",
        )

    current_version = int(row["master_version"])
    if current_version != expected_master_version:
        raise ApiError(
            status_code=409,
            code="MASTER_VERSION_CONFLICT",
            message=(
                f"Versi master koridor telah berubah (diharapkan {expected_master_version}, "
                f"terkini {current_version}). Muat ulang snapshot master sebelum menyimpan."
            ),
            retryable=False,
            current_revision=current_version,
        )
    return current_version


def _bump_version_and_audit(
    db: Session,
    *,
    corridor_id: str,
    session: AuthenticatedSession,
    action: str,
    target_type: str,
    target_id: str,
    before_ref: dict[str, Any],
    after_ref: dict[str, Any],
    correlation_id: str,
) -> tuple[int, datetime, str, MasterImpactSummary]:
    updated_corridor = (
        db.execute(
            text(
                """
                UPDATE corridors
                   SET master_version = master_version + 1,
                       updated_at = now()
                 WHERE id = :corridor_id
                RETURNING master_version, updated_at
                """
            ),
            {"corridor_id": corridor_id},
        )
        .mappings()
        .one()
    )
    new_version = int(updated_corridor["master_version"])
    updated_at: datetime = updated_corridor["updated_at"]

    audit_id = f"aud_{uuid4().hex[:16]}"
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
                :actor_id, :actor_role, :action, :target_type, :target_id,
                CAST(:before_ref AS jsonb), CAST(:after_ref AS jsonb),
                'SUCCESS', :correlation_id
            )
            """
        ),
        {
            "id": audit_id,
            "corridor_id": corridor_id,
            "mode": session.mode.value,
            "isolation_session_id": session.isolation_session_id,
            "actor_id": session.user_id,
            "actor_role": session.role.value,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "before_ref": json.dumps(before_ref, default=str),
            "after_ref": json.dumps({**after_ref, "masterVersion": new_version}, default=str),
            "correlation_id": correlation_id,
        },
    )

    draft_count = _count_impacted_drafts(db, corridor_id)
    impact = MasterImpactSummary(
        affectedDraftCount=draft_count,
        requiresRevalidation=draft_count > 0,
    )
    return new_version, updated_at, audit_id, impact


def get_corridor_master(
    db: Session,
    *,
    corridor_id: str,
    session: AuthenticatedSession,
) -> CorridorMasterResponse:
    corridor = (
        db.execute(
            text(
                """
                SELECT id, name, public_slug, timezone, alert_status, alert_source,
                       master_version, origin, updated_at
                FROM corridors
                WHERE id = :corridor_id
                """
            ),
            {"corridor_id": corridor_id},
        )
        .mappings()
        .first()
    )
    if not corridor:
        raise ApiError(
            status_code=404,
            code="CORRIDOR_NOT_FOUND",
            message=f"Koridor '{corridor_id}' tidak ditemukan.",
        )

    zone_rows = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, name, zone_type, safe_capacity, capacity_unit,
                       unit_basis, base_flow, retention_volume, initial_volume,
                       release_limit, geometry_source, origin
                FROM zones
                WHERE corridor_id = :corridor_id
                ORDER BY id
                """
            ),
            {"corridor_id": corridor_id},
        )
        .mappings()
        .all()
    )

    gate_query = """
        SELECT id, corridor_id, name, from_zone_id, to_zone_id, max_discharge,
               actual_opening_pct, observed_at, condition, origin
        FROM gates
        WHERE corridor_id = :corridor_id
    """
    gate_params: dict[str, Any] = {"corridor_id": corridor_id}
    if session.role == UserRole.GATEKEEPER:
        gate_query += " AND id = :assigned_gate_id"
        gate_params["assigned_gate_id"] = session.assigned_gate_id or ""
    gate_query += " ORDER BY id"
    gate_rows = db.execute(text(gate_query), gate_params).mappings().all()

    parcel_query = """
        SELECT id, corridor_id, supply_gate_id, zone_id, name, area_ha, phase,
               min_demand, max_demand, demand_unit, effective_date, origin
        FROM parcels
        WHERE corridor_id = :corridor_id
    """
    parcel_params: dict[str, Any] = {"corridor_id": corridor_id}
    if session.role == UserRole.GATEKEEPER:
        parcel_query += " AND supply_gate_id = :assigned_gate_id"
        parcel_params["assigned_gate_id"] = session.assigned_gate_id or ""
    parcel_query += " ORDER BY id"
    parcel_rows = db.execute(text(parcel_query), parcel_params).mappings().all()

    cluster_rows = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, zone_id, name, unit_count, overlap_status,
                       exposure_threshold_pct, method, source, effective_date, origin
                FROM economic_clusters
                WHERE corridor_id = :corridor_id
                ORDER BY id
                """
            ),
            {"corridor_id": corridor_id},
        )
        .mappings()
        .all()
    )

    return CorridorMasterResponse(
        corridorId=corridor["id"],
        name=corridor["name"],
        publicSlug=corridor["public_slug"],
        timezone=corridor["timezone"],
        alertStatus=corridor["alert_status"],
        alertSource=corridor["alert_source"],
        masterVersion=corridor["master_version"],
        origin=corridor["origin"],
        updatedAt=corridor["updated_at"],
        impactedDraftCount=_count_impacted_drafts(db, corridor_id),
        zones=[_row_to_zone(dict(r)) for r in zone_rows],
        gates=[_row_to_gate(dict(r)) for r in gate_rows],
        parcels=[_row_to_parcel(dict(r)) for r in parcel_rows],
        economicClusters=[_row_to_cluster(dict(r)) for r in cluster_rows],
    )


def get_gate_detail(db: Session, *, corridor_id: str, gate_id: str) -> GateOut:
    row = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, name, from_zone_id, to_zone_id, max_discharge,
                       actual_opening_pct, observed_at, condition, origin
                FROM gates
                WHERE id = :gate_id AND corridor_id = :corridor_id
                """
            ),
            {"gate_id": gate_id, "corridor_id": corridor_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise ApiError(
            status_code=404,
            code="OBJECT_NOT_IN_CORRIDOR",
            message=f"Pintu '{gate_id}' tidak ditemukan pada koridor '{corridor_id}'.",
        )
    return _row_to_gate(dict(row))


def update_zone(
    db: Session,
    *,
    corridor_id: str,
    zone_id: str,
    payload: ZoneUpdateRequest,
    session: AuthenticatedSession,
    correlation_id: str,
) -> ZoneMutationResponse:
    _lock_and_check_master_version(
        db,
        corridor_id=corridor_id,
        expected_master_version=payload.expected_master_version,
    )

    existing = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, name, zone_type, safe_capacity, capacity_unit,
                       unit_basis, base_flow, retention_volume, initial_volume,
                       release_limit, geometry_source, origin
                FROM zones
                WHERE id = :zone_id AND corridor_id = :corridor_id
                FOR UPDATE
                """
            ),
            {"zone_id": zone_id, "corridor_id": corridor_id},
        )
        .mappings()
        .first()
    )
    if not existing:
        db.rollback()
        raise ApiError(
            status_code=404,
            code="OBJECT_NOT_IN_CORRIDOR",
            message=f"Zona '{zone_id}' tidak ditemukan pada koridor '{corridor_id}'.",
        )

    fields_set = payload.model_fields_set
    new_safe_capacity = (
        payload.safe_capacity
        if "safe_capacity" in fields_set
        else _to_float(existing["safe_capacity"])
    )
    new_capacity_unit = (
        payload.capacity_unit if "capacity_unit" in fields_set else existing["capacity_unit"]
    )
    new_base_flow = (
        payload.base_flow if "base_flow" in fields_set else _to_float(existing["base_flow"])
    )
    new_retention_volume = (
        payload.retention_volume
        if "retention_volume" in fields_set
        else _to_float(existing["retention_volume"])
    )
    new_initial_volume = (
        payload.initial_volume
        if "initial_volume" in fields_set
        else _to_float(existing["initial_volume"])
    )
    new_release_limit = (
        payload.release_limit
        if "release_limit" in fields_set
        else _to_float(existing["release_limit"])
    )

    if (
        new_retention_volume is not None
        and new_initial_volume is not None
        and new_initial_volume > new_retention_volume
    ):
        db.rollback()
        raise ApiError(
            status_code=422,
            code="INVALID_RETENTION_BOUNDS",
            message="initialVolume tidak boleh melebihi retentionVolume.",
        )

    before_ref = {
        "safeCapacity": _to_float(existing["safe_capacity"]),
        "capacityUnit": existing["capacity_unit"],
        "baseFlow": _to_float(existing["base_flow"]),
        "retentionVolume": _to_float(existing["retention_volume"]),
        "initialVolume": _to_float(existing["initial_volume"]),
        "releaseLimit": _to_float(existing["release_limit"]),
    }

    updated_row = (
        db.execute(
            text(
                """
                UPDATE zones
                   SET safe_capacity = :safe_capacity,
                       capacity_unit = :capacity_unit,
                       base_flow = :base_flow,
                       retention_volume = :retention_volume,
                       initial_volume = :initial_volume,
                       release_limit = :release_limit
                 WHERE id = :zone_id AND corridor_id = :corridor_id
                RETURNING id, corridor_id, name, zone_type, safe_capacity, capacity_unit,
                          unit_basis, base_flow, retention_volume, initial_volume,
                          release_limit, geometry_source, origin
                """
            ),
            {
                "zone_id": zone_id,
                "corridor_id": corridor_id,
                "safe_capacity": new_safe_capacity,
                "capacity_unit": new_capacity_unit,
                "base_flow": new_base_flow,
                "retention_volume": new_retention_volume,
                "initial_volume": new_initial_volume,
                "release_limit": new_release_limit,
            },
        )
        .mappings()
        .one()
    )

    after_ref = {
        "safeCapacity": _to_float(updated_row["safe_capacity"]),
        "capacityUnit": updated_row["capacity_unit"],
        "baseFlow": _to_float(updated_row["base_flow"]),
        "retentionVolume": _to_float(updated_row["retention_volume"]),
        "initialVolume": _to_float(updated_row["initial_volume"]),
        "releaseLimit": _to_float(updated_row["release_limit"]),
        "reason": payload.reason,
    }

    new_version, updated_at, audit_id, impact = _bump_version_and_audit(
        db,
        corridor_id=corridor_id,
        session=session,
        action="MASTER_ZONE_UPDATED",
        target_type="ZONE",
        target_id=zone_id,
        before_ref=before_ref,
        after_ref=after_ref,
        correlation_id=correlation_id,
    )
    db.commit()

    return ZoneMutationResponse(
        corridorId=corridor_id,
        masterVersion=new_version,
        updatedAt=updated_at,
        auditEventId=audit_id,
        impact=impact,
        zone=_row_to_zone(dict(updated_row)),
    )


def update_gate(
    db: Session,
    *,
    corridor_id: str,
    gate_id: str,
    payload: GateUpdateRequest,
    session: AuthenticatedSession,
    correlation_id: str,
) -> GateMutationResponse:
    _lock_and_check_master_version(
        db,
        corridor_id=corridor_id,
        expected_master_version=payload.expected_master_version,
    )

    existing = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, name, from_zone_id, to_zone_id, max_discharge,
                       actual_opening_pct, observed_at, condition, origin
                FROM gates
                WHERE id = :gate_id AND corridor_id = :corridor_id
                FOR UPDATE
                """
            ),
            {"gate_id": gate_id, "corridor_id": corridor_id},
        )
        .mappings()
        .first()
    )
    if not existing:
        db.rollback()
        raise ApiError(
            status_code=404,
            code="OBJECT_NOT_IN_CORRIDOR",
            message=f"Pintu '{gate_id}' tidak ditemukan pada koridor '{corridor_id}'.",
        )

    fields_set = payload.model_fields_set
    new_condition = (
        payload.condition.value
        if "condition" in fields_set and payload.condition
        else existing["condition"]
    )
    new_max_discharge = (
        payload.max_discharge
        if "max_discharge" in fields_set
        else _to_float(existing["max_discharge"])
    )
    new_actual_opening = (
        payload.actual_opening_pct
        if "actual_opening_pct" in fields_set
        else existing["actual_opening_pct"]
    )

    before_ref = {
        "condition": existing["condition"],
        "maxDischarge": _to_float(existing["max_discharge"]),
        "actualOpeningPct": existing["actual_opening_pct"],
    }

    updated_row = (
        db.execute(
            text(
                """
                UPDATE gates
                   SET condition = :condition,
                       max_discharge = :max_discharge,
                       actual_opening_pct = :actual_opening_pct,
                       observed_at = CASE
                           WHEN :opening_changed THEN now()
                           ELSE observed_at
                       END
                 WHERE id = :gate_id AND corridor_id = :corridor_id
                RETURNING id, corridor_id, name, from_zone_id, to_zone_id, max_discharge,
                          actual_opening_pct, observed_at, condition, origin
                """
            ),
            {
                "gate_id": gate_id,
                "corridor_id": corridor_id,
                "condition": new_condition,
                "max_discharge": new_max_discharge,
                "actual_opening_pct": new_actual_opening,
                "opening_changed": "actual_opening_pct" in fields_set,
            },
        )
        .mappings()
        .one()
    )

    after_ref = {
        "condition": updated_row["condition"],
        "maxDischarge": _to_float(updated_row["max_discharge"]),
        "actualOpeningPct": updated_row["actual_opening_pct"],
        "reason": payload.reason,
    }

    new_version, updated_at, audit_id, impact = _bump_version_and_audit(
        db,
        corridor_id=corridor_id,
        session=session,
        action="MASTER_GATE_UPDATED",
        target_type="GATE",
        target_id=gate_id,
        before_ref=before_ref,
        after_ref=after_ref,
        correlation_id=correlation_id,
    )
    db.commit()

    return GateMutationResponse(
        corridorId=corridor_id,
        masterVersion=new_version,
        updatedAt=updated_at,
        auditEventId=audit_id,
        impact=impact,
        gate=_row_to_gate(dict(updated_row)),
    )


def update_parcel(
    db: Session,
    *,
    corridor_id: str,
    parcel_id: str,
    payload: ParcelUpdateRequest,
    session: AuthenticatedSession,
    correlation_id: str,
) -> ParcelMutationResponse:
    _lock_and_check_master_version(
        db,
        corridor_id=corridor_id,
        expected_master_version=payload.expected_master_version,
    )

    existing = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, supply_gate_id, zone_id, name, area_ha, phase,
                       min_demand, max_demand, demand_unit, effective_date, origin
                FROM parcels
                WHERE id = :parcel_id AND corridor_id = :corridor_id
                FOR UPDATE
                """
            ),
            {"parcel_id": parcel_id, "corridor_id": corridor_id},
        )
        .mappings()
        .first()
    )
    if not existing:
        db.rollback()
        raise ApiError(
            status_code=404,
            code="OBJECT_NOT_IN_CORRIDOR",
            message=f"Petak '{parcel_id}' tidak ditemukan pada koridor '{corridor_id}'.",
        )

    fields_set = payload.model_fields_set
    new_phase = (
        payload.phase.value if "phase" in fields_set and payload.phase else existing["phase"]
    )
    new_area_ha = payload.area_ha if "area_ha" in fields_set else _to_float(existing["area_ha"])
    new_min_demand = (
        payload.min_demand if "min_demand" in fields_set else _to_float(existing["min_demand"])
    )
    new_max_demand = (
        payload.max_demand if "max_demand" in fields_set else _to_float(existing["max_demand"])
    )
    new_demand_unit = (
        payload.demand_unit if "demand_unit" in fields_set else existing["demand_unit"]
    )

    if (
        new_min_demand is not None
        and new_max_demand is not None
        and new_max_demand < new_min_demand
    ):
        db.rollback()
        raise ApiError(
            status_code=422,
            code="INVALID_DEMAND_BOUNDS",
            message="maxDemand tidak boleh lebih kecil dari minDemand.",
        )

    before_ref = {
        "phase": existing["phase"],
        "areaHa": _to_float(existing["area_ha"]),
        "minDemand": _to_float(existing["min_demand"]),
        "maxDemand": _to_float(existing["max_demand"]),
        "demandUnit": existing["demand_unit"],
    }

    updated_row = (
        db.execute(
            text(
                """
                UPDATE parcels
                   SET phase = :phase,
                       area_ha = :area_ha,
                       min_demand = :min_demand,
                       max_demand = :max_demand,
                       demand_unit = :demand_unit
                 WHERE id = :parcel_id AND corridor_id = :corridor_id
                RETURNING id, corridor_id, supply_gate_id, zone_id, name, area_ha, phase,
                          min_demand, max_demand, demand_unit, effective_date, origin
                """
            ),
            {
                "parcel_id": parcel_id,
                "corridor_id": corridor_id,
                "phase": new_phase,
                "area_ha": new_area_ha,
                "min_demand": new_min_demand,
                "max_demand": new_max_demand,
                "demand_unit": new_demand_unit,
            },
        )
        .mappings()
        .one()
    )

    after_ref = {
        "phase": updated_row["phase"],
        "areaHa": _to_float(updated_row["area_ha"]),
        "minDemand": _to_float(updated_row["min_demand"]),
        "maxDemand": _to_float(updated_row["max_demand"]),
        "demandUnit": updated_row["demand_unit"],
        "reason": payload.reason,
    }

    new_version, updated_at, audit_id, impact = _bump_version_and_audit(
        db,
        corridor_id=corridor_id,
        session=session,
        action="MASTER_PARCEL_UPDATED",
        target_type="PARCEL",
        target_id=parcel_id,
        before_ref=before_ref,
        after_ref=after_ref,
        correlation_id=correlation_id,
    )
    db.commit()

    return ParcelMutationResponse(
        corridorId=corridor_id,
        masterVersion=new_version,
        updatedAt=updated_at,
        auditEventId=audit_id,
        impact=impact,
        parcel=_row_to_parcel(dict(updated_row)),
    )


def update_cluster(
    db: Session,
    *,
    corridor_id: str,
    cluster_id: str,
    payload: ClusterUpdateRequest,
    session: AuthenticatedSession,
    correlation_id: str,
) -> ClusterMutationResponse:
    _lock_and_check_master_version(
        db,
        corridor_id=corridor_id,
        expected_master_version=payload.expected_master_version,
    )

    existing = (
        db.execute(
            text(
                """
                SELECT id, corridor_id, zone_id, name, unit_count, overlap_status,
                       exposure_threshold_pct, method, source, effective_date, origin
                FROM economic_clusters
                WHERE id = :cluster_id AND corridor_id = :corridor_id
                FOR UPDATE
                """
            ),
            {"cluster_id": cluster_id, "corridor_id": corridor_id},
        )
        .mappings()
        .first()
    )
    if not existing:
        db.rollback()
        raise ApiError(
            status_code=404,
            code="OBJECT_NOT_IN_CORRIDOR",
            message=f"Klaster ekonomi '{cluster_id}' tidak ditemukan pada koridor '{corridor_id}'.",
        )

    fields_set = payload.model_fields_set
    new_unit_count = (
        payload.unit_count if "unit_count" in fields_set else existing["unit_count"]
    )
    new_overlap_status = (
        payload.overlap_status.value
        if "overlap_status" in fields_set and payload.overlap_status
        else existing["overlap_status"]
    )
    new_threshold = (
        payload.exposure_threshold_pct
        if "exposure_threshold_pct" in fields_set
        else existing["exposure_threshold_pct"]
    )

    before_ref = {
        "unitCount": existing["unit_count"],
        "overlapStatus": existing["overlap_status"],
        "exposureThresholdPct": existing["exposure_threshold_pct"],
    }

    updated_row = (
        db.execute(
            text(
                """
                UPDATE economic_clusters
                   SET unit_count = :unit_count,
                       overlap_status = :overlap_status,
                       exposure_threshold_pct = :exposure_threshold_pct
                 WHERE id = :cluster_id AND corridor_id = :corridor_id
                RETURNING id, corridor_id, zone_id, name, unit_count, overlap_status,
                          exposure_threshold_pct, method, source, effective_date, origin
                """
            ),
            {
                "cluster_id": cluster_id,
                "corridor_id": corridor_id,
                "unit_count": new_unit_count,
                "overlap_status": new_overlap_status,
                "exposure_threshold_pct": new_threshold,
            },
        )
        .mappings()
        .one()
    )

    after_ref = {
        "unitCount": updated_row["unit_count"],
        "overlapStatus": updated_row["overlap_status"],
        "exposureThresholdPct": updated_row["exposure_threshold_pct"],
        "reason": payload.reason,
    }

    new_version, updated_at, audit_id, impact = _bump_version_and_audit(
        db,
        corridor_id=corridor_id,
        session=session,
        action="MASTER_CLUSTER_UPDATED",
        target_type="ECONOMIC_CLUSTER",
        target_id=cluster_id,
        before_ref=before_ref,
        after_ref=after_ref,
        correlation_id=correlation_id,
    )
    db.commit()

    return ClusterMutationResponse(
        corridorId=corridor_id,
        masterVersion=new_version,
        updatedAt=updated_at,
        auditEventId=audit_id,
        impact=impact,
        cluster=_row_to_cluster(dict(updated_row)),
    )


def list_audit_events(
    db: Session,
    *,
    corridor_id: str,
    session: AuthenticatedSession,
    target_type: str | None = None,
    target_id: str | None = None,
    action: str | None = None,
    limit: int = 50,
) -> AuditEventsResponse:
    clauses = ["corridor_id = :corridor_id", "mode = :mode"]
    params: dict[str, Any] = {
        "corridor_id": corridor_id,
        "mode": session.mode.value,
        "limit": limit,
    }

    if session.mode in (SessionMode.DEMO, SessionMode.SANDBOX):
        clauses.append("isolation_session_id = :isolation_session_id")
        params["isolation_session_id"] = session.isolation_session_id

    if target_type:
        clauses.append("target_type = :target_type")
        params["target_type"] = target_type
    if target_id:
        clauses.append("target_id = :target_id")
        params["target_id"] = target_id
    if action:
        clauses.append("action = :action")
        params["action"] = action

    where_sql = " AND ".join(clauses)
    rows = (
        db.execute(
            text(
                f"""
                SELECT id, corridor_id, mode, isolation_session_id,
                       actor_id, actor_role, action, target_type, target_id,
                       before_ref, after_ref, outcome, correlation_id, occurred_at
                FROM audit_events
                WHERE {where_sql}
                ORDER BY occurred_at DESC, id DESC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )

    items = [
        AuditEventOut(
            id=r["id"],
            corridorId=r["corridor_id"],
            mode=r["mode"],
            isolationSessionId=r["isolation_session_id"],
            actorId=r["actor_id"],
            actorRole=r["actor_role"],
            action=r["action"],
            targetType=r["target_type"],
            targetId=r["target_id"],
            beforeRef=r["before_ref"],
            afterRef=r["after_ref"],
            outcome=r["outcome"],
            correlationId=r["correlation_id"],
            occurredAt=r["occurred_at"],
        )
        for r in rows
    ]
    return AuditEventsResponse(
        corridorId=corridor_id,
        mode=session.mode.value,
        isolationSessionId=session.isolation_session_id,
        items=items,
    )
