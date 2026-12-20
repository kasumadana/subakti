"""Multi-corridor listing and frozen operational snapshot assembly with dataIssues evaluation."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from subakti_api.config import settings
from subakti_api.errors import ApiError
from subakti_api.schemas.auth import SessionMode, UserRole
from subakti_api.schemas.common import OverlapStatus
from subakti_api.schemas.master import GateCondition, ParcelPhase, UnitBasis
from subakti_api.schemas.snapshot import (
    BaselinePolicyOut,
    CorridorListResponse,
    CorridorSnapshotResponse,
    CorridorSummaryOut,
    DataIssueCode,
    DataIssueOut,
    DataIssueSeverity,
    HorizonOut,
    QuantityOut,
    SnapshotClusterOut,
    SnapshotCorridorOut,
    SnapshotGateOut,
    SnapshotParcelOut,
    SnapshotTopologyOut,
    SnapshotZoneOut,
    WeatherCompleteness,
    WeatherFreshness,
    WeatherSnapshotOut,
    ZoneRetentionOut,
)
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.weather import (
    DEFAULT_DEMO_HORIZON_DATE,
    build_ephemeral_fixture_weather,
    fetch_and_store_weather,
    get_latest_weather_snapshot,
)


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _qty(val: Any, unit: str | None, default_unit: str) -> QuantityOut | None:
    num = _to_float(val)
    if num is None:
        return None
    return QuantityOut(value=num, unit=unit or default_unit)


def list_corridors(
    db: Session,
    *,
    session: AuthenticatedSession,
) -> CorridorListResponse:
    """List corridors authorized for the authenticated session."""
    allowed_ids = list(session.allowed_corridor_ids)
    if not allowed_ids:
        return CorridorListResponse(mode=session.mode, items=[])

    rows = (
        db.execute(
            text(
                """
                SELECT
                    c.id,
                    c.name,
                    c.public_slug,
                    c.timezone,
                    c.alert_status,
                    c.alert_source,
                    c.master_version,
                    c.origin,
                    c.updated_at,
                    (SELECT COUNT(*) FROM zones z WHERE z.corridor_id = c.id) AS zone_count,
                    (SELECT COUNT(*) FROM gates g WHERE g.corridor_id = c.id) AS gate_count,
                    (SELECT COUNT(*) FROM parcels p WHERE p.corridor_id = c.id) AS parcel_count,
                    (
                        SELECT COUNT(*) FROM economic_clusters ec WHERE ec.corridor_id = c.id
                    ) AS cluster_count,
                    EXISTS (
                        SELECT 1
                        FROM corridor_publications cp
                        LEFT JOIN schedule_versions sv ON sv.id = cp.active_version_id
                        WHERE cp.corridor_id = c.id
                          AND cp.publication_state = 'PUBLISHED'
                          AND (
                              (cp.mode = 'OPERATIONAL' AND cp.isolation_session_id = '')
                              OR (cp.mode = 'DEMO' AND cp.isolation_session_id = 'demo-baseline')
                          )
                          AND (cp.active_version_id IS NULL OR sv.status = 'FINAL')
                    ) AS has_published_schedule
                FROM corridors c
                WHERE c.id = ANY(:allowed_ids)
                ORDER BY c.id ASC
                """
            ),
            {"allowed_ids": allowed_ids},
        )
        .mappings()
        .all()
    )

    items = [
        CorridorSummaryOut(
            corridorId=row["id"],
            name=row["name"],
            publicSlug=row["public_slug"],
            timezone=row["timezone"],
            alertStatus=row["alert_status"],
            alertSource=row["alert_source"],
            masterVersion=int(row["master_version"]),
            origin=row["origin"],
            zoneCount=int(row["zone_count"]),
            gateCount=int(row["gate_count"]),
            parcelCount=int(row["parcel_count"]),
            clusterCount=int(row["cluster_count"]),
            hasPublishedSchedule=bool(row["has_published_schedule"]),
            updatedAt=row["updated_at"],
        )
        for row in rows
    ]
    return CorridorListResponse(mode=session.mode, items=items)


def _evaluate_data_issues(
    *,
    weather: WeatherSnapshotOut,
    zones: list[SnapshotZoneOut],
    gates: list[SnapshotGateOut],
    parcels: list[SnapshotParcelOut],
    clusters: list[SnapshotClusterOut],
) -> list[DataIssueOut]:
    issues: list[DataIssueOut] = []

    if weather.weather_snapshot_id is None or weather.completeness == WeatherCompleteness.MISSING:
        issues.append(
            DataIssueOut(
                code=DataIssueCode.WEATHER_DATA_MISSING,
                severity=DataIssueSeverity.BLOCKING_FOR_PLANNING,
                target="weather",
                message="Data prakiraan cuaca belum tersedia untuk koridor ini; optimasi ditahan.",
            )
        )
    else:
        if weather.freshness == WeatherFreshness.STALE:
            issues.append(
                DataIssueOut(
                    code=DataIssueCode.WEATHER_DATA_STALE,
                    severity=DataIssueSeverity.BLOCKING_FOR_PLANNING,
                    target="weather",
                    message=(
                        "Prakiraan cuaca melewati batas kesegaran "
                        f"({weather.stale_threshold_minutes} menit); optimasi ditahan."
                    ),
                )
            )
        elif weather.freshness in (WeatherFreshness.UNAVAILABLE, WeatherFreshness.UNKNOWN):
            issues.append(
                DataIssueOut(
                    code=DataIssueCode.WEATHER_DATA_UNAVAILABLE,
                    severity=DataIssueSeverity.BLOCKING_FOR_PLANNING,
                    target="weather",
                    message=(
                        "Layanan prakiraan cuaca tidak tersedia; menggunakan fallback "
                        "fixture sintetis berlabel UNAVAILABLE dan tidak dianggap aman."
                    ),
                )
            )

        if weather.completeness == WeatherCompleteness.PARTIAL:
            issues.append(
                DataIssueOut(
                    code=DataIssueCode.WEATHER_DATA_PARTIAL,
                    severity=DataIssueSeverity.BLOCKING_FOR_PLANNING,
                    target="weather",
                    message=(
                        "Sebagian slot prakiraan cuaca hilang atau kosong; optimasi ditahan "
                        "karena nilai kosong tidak boleh dianggap 0 mm."
                    ),
                )
            )

    for zone in zones:
        if zone.zone_type == "RETENTION_BASIN":
            ret = zone.retention
            if (
                ret is None
                or ret.retention_volume is None
                or ret.initial_volume is None
                or ret.release_limit is None
            ):
                issues.append(
                    DataIssueOut(
                        code=DataIssueCode.MISSING_RETENTION_PARAMS,
                        severity=DataIssueSeverity.WARNING,
                        target=f"zone:{zone.zone_id}",
                        message=(
                            f"Parameter retensi zona '{zone.zone_id}' belum lengkap "
                            "(retentionVolume/initialVolume/releaseLimit)."
                        ),
                    )
                )
        elif zone.safe_capacity is None:
            issues.append(
                DataIssueOut(
                    code=DataIssueCode.MISSING_ZONE_CAPACITY,
                    severity=DataIssueSeverity.BLOCKING_FOR_PLANNING,
                    target=f"zone:{zone.zone_id}",
                    message=(
                        f"Kapasitas aman zona '{zone.zone_id}' belum tersedia; optimasi ditahan."
                    ),
                )
            )

    for gate in gates:
        if gate.max_discharge is None:
            issues.append(
                DataIssueOut(
                    code=DataIssueCode.MISSING_GATE_DISCHARGE,
                    severity=DataIssueSeverity.WARNING,
                    target=f"gate:{gate.gate_id}",
                    message=f"Debit maksimum pintu '{gate.gate_id}' belum ditetapkan.",
                )
            )

    for parcel in parcels:
        if parcel.min_demand is None or parcel.max_demand is None:
            issues.append(
                DataIssueOut(
                    code=DataIssueCode.MISSING_PARCEL_DEMAND,
                    severity=DataIssueSeverity.WARNING,
                    target=f"parcel:{parcel.parcel_id}",
                    message=(
                        f"Batas kebutuhan air petak '{parcel.parcel_id}' "
                        "(minDemand/maxDemand) belum ditetapkan."
                    ),
                )
            )

    for cluster in clusters:
        if cluster.overlap_status == OverlapStatus.UNKNOWN:
            issues.append(
                DataIssueOut(
                    code=DataIssueCode.CLUSTER_OVERLAP_UNKNOWN,
                    severity=DataIssueSeverity.WARNING,
                    target=f"cluster:{cluster.cluster_id}",
                    message=(
                        f"Status tumpang tindih klaster '{cluster.cluster_id}' masih UNKNOWN; "
                        "agregasi lintas klaster ditahan."
                    ),
                )
            )

    return issues


def _compute_snapshot_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def build_corridor_snapshot(
    db: Session,
    *,
    corridor_id: str,
    session: AuthenticatedSession,
    horizon_date: date | None = None,
    refresh_weather: bool = False,
    http_client: httpx.Client | None = None,
    now: datetime | None = None,
) -> CorridorSnapshotResponse:
    """Assemble a frozen operational snapshot for a corridor with dataIssues evaluation."""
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

    tz_name = corridor["timezone"]
    tz = ZoneInfo(tz_name)
    captured_at = (now or datetime.now(tz)).astimezone(tz)

    zone_rows = (
        db.execute(
            text(
                """
                SELECT id, name, zone_type, safe_capacity, capacity_unit, unit_basis,
                       base_flow, retention_volume, initial_volume, release_limit,
                       geometry_geojson, geometry_source
                FROM zones
                WHERE corridor_id = :corridor_id
                ORDER BY id ASC
                """
            ),
            {"corridor_id": corridor_id},
        )
        .mappings()
        .all()
    )

    gate_query = """
        SELECT id, name, from_zone_id, to_zone_id, max_discharge,
               actual_opening_pct, observed_at, condition
        FROM gates
        WHERE corridor_id = :corridor_id
    """
    gate_params: dict[str, Any] = {"corridor_id": corridor_id}
    if session.role == UserRole.GATEKEEPER:
        gate_query += " AND id = :assigned_gate_id"
        gate_params["assigned_gate_id"] = session.assigned_gate_id or ""
    gate_query += " ORDER BY id ASC"
    gate_rows = db.execute(text(gate_query), gate_params).mappings().all()

    parcel_query = """
        SELECT id, supply_gate_id, zone_id, name, area_ha, phase,
               min_demand, max_demand, demand_unit, effective_date
        FROM parcels
        WHERE corridor_id = :corridor_id
    """
    parcel_params: dict[str, Any] = {"corridor_id": corridor_id}
    if session.role == UserRole.GATEKEEPER:
        parcel_query += " AND supply_gate_id = :assigned_gate_id"
        parcel_params["assigned_gate_id"] = session.assigned_gate_id or ""
    parcel_query += " ORDER BY id ASC"
    parcel_rows = db.execute(text(parcel_query), parcel_params).mappings().all()

    cluster_rows = (
        db.execute(
            text(
                """
                SELECT id, zone_id, name, unit_count, overlap_status,
                       exposure_threshold_pct, method, source, effective_date, origin
                FROM economic_clusters
                WHERE corridor_id = :corridor_id
                ORDER BY id ASC
                """
            ),
            {"corridor_id": corridor_id},
        )
        .mappings()
        .all()
    )

    # Resolve weather snapshot (refresh if requested, or ephemeral fixture in DEMO/SANDBOX)
    is_demo_like = session.mode in (SessionMode.DEMO, SessionMode.SANDBOX)
    weather: WeatherSnapshotOut | None = None
    if refresh_weather:
        weather = fetch_and_store_weather(
            db,
            corridor_id=corridor_id,
            tz_name=tz_name,
            horizon_date=horizon_date,
            use_fixture=is_demo_like,
            allow_fixture_fallback=True,
            http_client=http_client,
            now=captured_at,
        )
    else:
        weather = get_latest_weather_snapshot(
            db,
            corridor_id=corridor_id,
            tz_name=tz_name,
            now=captured_at,
            frozen_through=captured_at,
            allow_synthetic_fresh=is_demo_like,
            horizon_date=horizon_date,
        )
        if weather is None and is_demo_like:
            weather = build_ephemeral_fixture_weather(
                corridor_id=corridor_id,
                tz_name=tz_name,
                horizon_date=horizon_date or DEFAULT_DEMO_HORIZON_DATE,
                now=captured_at,
                frozen_through=captured_at,
            )

    if weather is None:
        weather = WeatherSnapshotOut(
            weatherSnapshotId=None,
            source="NONE",
            sourceVariable="precipitation",
            fetchedAt=None,
            freshness=WeatherFreshness.UNAVAILABLE,
            staleThresholdMinutes=settings.weather_stale_threshold_minutes,
            completeness=WeatherCompleteness.MISSING,
            fallbackReason=(
                "NO_WEATHER_FOR_HORIZON" if horizon_date is not None else "NO_WEATHER_SNAPSHOT"
            ),
            locations=[],
            series=[],
        )

    # Horizon derived from requested horizon_date, weather series, or captured_at
    if horizon_date is not None:
        resolved_date = horizon_date
    elif weather.series:
        resolved_date = weather.series[0].slot_start.astimezone(tz).date()
    elif session.mode in (SessionMode.DEMO, SessionMode.SANDBOX):
        resolved_date = DEFAULT_DEMO_HORIZON_DATE
    else:
        resolved_date = captured_at.date()

    horizon_start = datetime.combine(resolved_date, time(0, 0), tzinfo=tz)
    horizon_end = horizon_start + timedelta(days=1)

    # Build topology objects
    unit_basis = (
        UnitBasis(zone_rows[0]["unit_basis"]) if zone_rows else UnitBasis.SYNTHETIC_MODEL
    )
    default_flow_unit = "m3/s" if unit_basis == UnitBasis.PHYSICAL_CALIBRATED else "sm"
    default_vol_unit = "m3" if unit_basis == UnitBasis.PHYSICAL_CALIBRATED else "sm*slot"

    zones_out: list[SnapshotZoneOut] = []
    has_verified_geojson = False
    for r in zone_rows:
        is_retention = r["zone_type"] == "RETENTION_BASIN"
        safe_cap = _qty(r["safe_capacity"], r["capacity_unit"], default_flow_unit)
        base_flow = _qty(r["base_flow"], r["capacity_unit"], default_flow_unit)

        retention_out: ZoneRetentionOut | None = None
        missing_reason: str | None = None
        if is_retention:
            ret_vol = _qty(r["retention_volume"], default_vol_unit, default_vol_unit)
            init_vol = _qty(r["initial_volume"], default_vol_unit, default_vol_unit)
            rel_lim = _qty(r["release_limit"], default_flow_unit, default_flow_unit)
            ret_missing = (
                "INSUFFICIENT_DATA"
                if (ret_vol is None or init_vol is None or rel_lim is None)
                else None
            )
            retention_out = ZoneRetentionOut(
                retentionVolume=ret_vol,
                initialVolume=init_vol,
                releaseLimit=rel_lim,
                missingReason=ret_missing,
            )
        elif safe_cap is None:
            missing_reason = "INSUFFICIENT_DATA"

        if r["geometry_geojson"] is not None and r["geometry_source"] != "NONE":
            has_verified_geojson = True

        zones_out.append(
            SnapshotZoneOut(
                zoneId=r["id"],
                name=r["name"],
                zoneType=r["zone_type"],
                safeCapacity=safe_cap,
                baseFlow=base_flow,
                retention=retention_out,
                missingReason=missing_reason,
                geometry=r["geometry_geojson"],
                geometrySource=r["geometry_source"],
            )
        )

    gates_out: list[SnapshotGateOut] = []
    initial_openings: dict[str, int | None] = {}
    for r in gate_rows:
        max_disc = _qty(r["max_discharge"], default_flow_unit, default_flow_unit)
        gates_out.append(
            SnapshotGateOut(
                gateId=r["id"],
                name=r["name"],
                fromZoneId=r["from_zone_id"],
                toZoneId=r["to_zone_id"],
                maxDischarge=max_disc,
                actualOpeningPct=r["actual_opening_pct"],
                observedAt=r["observed_at"],
                condition=GateCondition(r["condition"]),
                missingReason="INSUFFICIENT_DATA" if max_disc is None else None,
            )
        )
        initial_openings[r["id"]] = r["actual_opening_pct"]

    parcels_out: list[SnapshotParcelOut] = []
    for r in parcel_rows:
        min_d = _qty(r["min_demand"], r["demand_unit"], default_vol_unit)
        max_d = _qty(r["max_demand"], r["demand_unit"], default_vol_unit)
        parcels_out.append(
            SnapshotParcelOut(
                parcelId=r["id"],
                name=r["name"],
                supplyGateId=r["supply_gate_id"],
                zoneId=r["zone_id"],
                phase=ParcelPhase(r["phase"]),
                areaHa=_to_float(r["area_ha"]),
                minDemand=min_d,
                maxDemand=max_d,
                effectiveDate=r["effective_date"],
                missingReason=(
                    "INSUFFICIENT_DATA" if (min_d is None or max_d is None) else None
                ),
            )
        )

    clusters_out = [
        SnapshotClusterOut(
            clusterId=r["id"],
            name=r["name"],
            zoneId=r["zone_id"],
            unitCount=int(r["unit_count"]),
            overlapStatus=OverlapStatus(r["overlap_status"]),
            exposureThresholdPct=int(r["exposure_threshold_pct"]),
            method=r["method"],
            source=r["source"],
            effectiveDate=r["effective_date"],
            origin=r["origin"],
        )
        for r in cluster_rows
    ]

    topology_out = SnapshotTopologyOut(
        geometryMode="GEOJSON_VERIFIED" if has_verified_geojson else "SCHEMATIC_ONLY",
        unitBasis=unit_basis,
        decisionStepPct=10,
        zones=zones_out,
        gates=gates_out,
        parcels=parcels_out,
        clusters=clusters_out,
    )

    corridor_out = SnapshotCorridorOut(
        corridorId=corridor["id"],
        name=corridor["name"],
        publicSlug=corridor["public_slug"],
        timezone=tz_name,
        mode=session.mode,
        origin=corridor["origin"],
        masterVersion=int(corridor["master_version"]),
        alertStatus=corridor["alert_status"],
        alertSource=corridor["alert_source"],
    )

    horizon_out = HorizonOut(
        kind="CALENDAR_DAY",
        start=horizon_start,
        end=horizon_end,
        intervalMinutes=60,
        slotCount=24,
        frozenThrough=captured_at,
    )

    baseline_out = BaselinePolicyOut(
        kind="HOLD_INITIAL_OPENING",
        version="baseline-v1",
        source="CAPTURED_ACTUAL_OPENINGS",
        initialOpenings=initial_openings,
    )

    data_issues = _evaluate_data_issues(
        weather=weather,
        zones=zones_out,
        gates=gates_out,
        parcels=parcels_out,
        clusters=clusters_out,
    )

    wx_tag = weather.weather_snapshot_id or "nowx"
    snapshot_id = f"snap_{corridor['id']}_v{corridor['master_version']}_{wx_tag}"

    hash_basis = {
        "corridor": corridor_out.model_dump(by_alias=True, mode="json"),
        "horizon": {
            "start": horizon_start.isoformat(),
            "end": horizon_end.isoformat(),
            "intervalMinutes": 60,
        },
        "baselinePolicy": baseline_out.model_dump(by_alias=True, mode="json"),
        "weatherSnapshotId": weather.weather_snapshot_id,
        "weatherSeries": [s.model_dump(by_alias=True, mode="json") for s in weather.series],
        "topology": topology_out.model_dump(by_alias=True, mode="json"),
    }
    input_snapshot_hash = _compute_snapshot_hash(hash_basis)

    return CorridorSnapshotResponse(
        schemaVersion="0.3.0",
        snapshotId=snapshot_id,
        inputSnapshotHash=input_snapshot_hash,
        corridor=corridor_out,
        capturedAt=captured_at,
        horizon=horizon_out,
        baselinePolicy=baseline_out,
        locks=[],
        weather=weather,
        topology=topology_out,
        dataIssues=data_issues,
    )
