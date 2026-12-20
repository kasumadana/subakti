"""Open-Meteo weather adapter, persistence to weather_snapshots, and local fixture fallback."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from subakti_api.config import settings
from subakti_api.schemas.snapshot import (
    QuantityOut,
    WeatherCompleteness,
    WeatherFreshness,
    WeatherLocationOut,
    WeatherSlotOut,
    WeatherSnapshotOut,
)


@dataclass(frozen=True, slots=True)
class WeatherLocationPoint:
    location_id: str
    role: str  # UPSTREAM | DOWNSTREAM
    label: str
    latitude: float
    longitude: float


# Representative corridor weather observation points (Denpasar / Tukad Badung basin).
CORRIDOR_WEATHER_POINTS: dict[str, tuple[WeatherLocationPoint, WeatherLocationPoint]] = {
    "cor-tukad-badung": (
        WeatherLocationPoint(
            location_id="loc-hulu",
            role="UPSTREAM",
            label="Hulu Penatih",
            latitude=-8.618,
            longitude=115.238,
        ),
        WeatherLocationPoint(
            location_id="loc-hilir",
            role="DOWNSTREAM",
            label="Gajah Mada",
            latitude=-8.656,
            longitude=115.213,
        ),
    ),
}

# 24-hour synthetic rainfall fixture aligned with apps/web/fixtures/hujan-hulu.ts (mm per hour).
# Index 0..23 corresponds to 00:00..23:00 local time: (upstream_mm, downstream_mm).
HUJAN_HULU_FIXTURE_MM: tuple[tuple[float, float], ...] = (
    (0.0, 0.0),
    (0.0, 0.0),
    (1.0, 0.0),
    (0.0, 0.0),
    (0.0, 0.0),
    (2.0, 1.0),
    (4.0, 1.0),
    (5.0, 2.0),
    (3.0, 2.0),
    (2.0, 1.0),
    (1.0, 0.0),
    (3.0, 0.0),
    (6.0, 2.0),
    (11.0, 4.0),
    (19.0, 7.0),
    (29.0, 10.0),
    (35.0, 14.0),
    (26.0, 13.0),
    (14.0, 9.0),
    (8.0, 6.0),
    (5.0, 4.0),
    (3.0, 2.0),
    (1.0, 0.0),
    (0.0, 0.0),
)

DEFAULT_DEMO_HORIZON_DATE = date(2026, 12, 15)


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _corridor_locations(corridor_id: str, *, synthetic: bool = False) -> list[WeatherLocationOut]:
    points = CORRIDOR_WEATHER_POINTS.get(corridor_id)
    if not points:
        suffix = " (Sintetis)" if synthetic else ""
        return [
            WeatherLocationOut(
                locationId=f"loc-{corridor_id}-up",
                role="UPSTREAM",
                label=f"Titik Hulu{suffix}",
            ),
            WeatherLocationOut(
                locationId=f"loc-{corridor_id}-down",
                role="DOWNSTREAM",
                label=f"Titik Hilir{suffix}",
            ),
        ]
    suffix = " (Sintetis)" if synthetic else ""
    return [
        WeatherLocationOut(
            locationId=pt.location_id,
            role=pt.role,
            label=f"{pt.label}{suffix}",
        )
        for pt in points
    ]


def _calendar_day_slots(horizon_date: date, tz_name: str) -> list[tuple[datetime, datetime]]:
    tz = ZoneInfo(tz_name)
    start_of_day = datetime.combine(horizon_date, time(0, 0), tzinfo=tz)
    return [
        (start_of_day + timedelta(hours=h), start_of_day + timedelta(hours=h + 1))
        for h in range(24)
    ]


def parse_open_meteo_preceding_hour_series(
    payload: dict[str, Any],
    *,
    horizon_date: date,
    tz_name: str,
) -> list[tuple[datetime, datetime, float | None, str | None]]:
    """Map Open-Meteo hourly precipitation (preceding-hour sum) onto calendar-day slots.

    Per Open-Meteo docs and docs/contracts/MODEL.md (C05):
    - A timestamp `T` (e.g. `2026-12-15T17:00`) represents precipitation during `[T-1h, T)`.
    - Therefore slot `[slot_start, slot_end)` reads the provider entry labeled `slot_end`.
    - Missing or null entries stay `None` with `missing_reason = 'PROVIDER_SLOT_MISSING'`.
    """
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise ValueError("Respons Open-Meteo tidak memuat objek 'hourly'.")
    times = hourly.get("time")
    values = hourly.get("precipitation")
    if not isinstance(times, list) or not isinstance(values, list) or len(times) != len(values):
        raise ValueError("Array 'hourly.time' dan 'hourly.precipitation' tidak selaras.")

    tz = ZoneInfo(tz_name)
    by_end_time: dict[datetime, float | None] = {}
    for raw_t, raw_v in zip(times, values, strict=True):
        if not isinstance(raw_t, str):
            raise ValueError("Format timestamp Open-Meteo tidak valid.")
        parsed = datetime.fromisoformat(raw_t)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=tz)
        else:
            parsed = parsed.astimezone(tz)

        if parsed in by_end_time:
            raise ValueError(f"Timestamp duplikat (jam ganda) pada respons Open-Meteo: {raw_t}")

        if raw_v is None:
            by_end_time[parsed] = None
        else:
            try:
                num = float(raw_v)
            except (TypeError, ValueError):
                by_end_time[parsed] = None
                continue
            if math.isnan(num) or math.isinf(num) or num < 0:
                by_end_time[parsed] = None
            else:
                by_end_time[parsed] = round(num, 3)

    aligned: list[tuple[datetime, datetime, float | None, str | None]] = []
    for slot_start, slot_end in _calendar_day_slots(horizon_date, tz_name):
        if slot_end not in by_end_time or by_end_time[slot_end] is None:
            aligned.append((slot_start, slot_end, None, "PROVIDER_SLOT_MISSING"))
        else:
            aligned.append((slot_start, slot_end, by_end_time[slot_end], None))
    return aligned


def _fetch_point_from_open_meteo(
    point: WeatherLocationPoint,
    *,
    horizon_date: date,
    tz_name: str,
    http_client: httpx.Client | None = None,
) -> list[tuple[datetime, datetime, float | None, str | None]]:
    params = {
        "latitude": point.latitude,
        "longitude": point.longitude,
        "hourly": "precipitation",
        "timezone": tz_name,
        "start_date": horizon_date.isoformat(),
        "end_date": (horizon_date + timedelta(days=1)).isoformat(),
    }
    if http_client is not None:
        resp = http_client.get(
            settings.open_meteo_base_url,
            params=params,
            timeout=settings.open_meteo_timeout_seconds,
        )
        resp.raise_for_status()
        payload = resp.json()
    else:
        with httpx.Client(timeout=settings.open_meteo_timeout_seconds) as client:
            resp = client.get(settings.open_meteo_base_url, params=params)
            resp.raise_for_status()
            payload = resp.json()

    return parse_open_meteo_preceding_hour_series(
        payload,
        horizon_date=horizon_date,
        tz_name=tz_name,
    )


def _compute_completeness(
    upstream_slots: list[tuple[datetime, datetime, float | None, str | None]],
    downstream_slots: list[tuple[datetime, datetime, float | None, str | None]],
) -> WeatherCompleteness:
    all_vals = [s[2] for s in upstream_slots] + [s[2] for s in downstream_slots]
    present = sum(1 for v in all_vals if v is not None)
    if present == 0:
        return WeatherCompleteness.MISSING
    if present == len(all_vals) and len(upstream_slots) == 24 and len(downstream_slots) == 24:
        return WeatherCompleteness.COMPLETE
    return WeatherCompleteness.PARTIAL


def _build_fixture_slots(
    horizon_date: date,
    tz_name: str,
) -> tuple[
    list[tuple[datetime, datetime, float | None, str | None]],
    list[tuple[datetime, datetime, float | None, str | None]],
]:
    day_slots = _calendar_day_slots(horizon_date, tz_name)
    upstream: list[tuple[datetime, datetime, float | None, str | None]] = []
    downstream: list[tuple[datetime, datetime, float | None, str | None]] = []
    for (slot_start, slot_end), (up_mm, down_mm) in zip(
        day_slots, HUJAN_HULU_FIXTURE_MM, strict=True
    ):
        upstream.append((slot_start, slot_end, up_mm, None))
        downstream.append((slot_start, slot_end, down_mm, None))
    return upstream, downstream


def _persist_weather_snapshot(
    db: Session,
    *,
    corridor_id: str,
    source: str,
    fetched_at: datetime,
    db_freshness: str,
    completeness: WeatherCompleteness,
    upstream_slots: list[tuple[datetime, datetime, float | None, str | None]],
    downstream_slots: list[tuple[datetime, datetime, float | None, str | None]],
) -> str:
    snapshot_id = f"wx_{uuid4().hex[:16]}"
    db.execute(
        text(
            """
            INSERT INTO weather_snapshots (
                id, corridor_id, source, source_variable, fetched_at, freshness, completeness
            )
            VALUES (
                :id, :corridor_id, :source, 'precipitation', :fetched_at,
                :freshness, :completeness
            )
            """
        ),
        {
            "id": snapshot_id,
            "corridor_id": corridor_id,
            "source": source,
            "fetched_at": fetched_at,
            "freshness": db_freshness,
            "completeness": completeness.value,
        },
    )

    slot_rows = []
    for role, slots in (("UPSTREAM", upstream_slots), ("DOWNSTREAM", downstream_slots)):
        for slot_start, slot_end, precip, missing_reason in slots:
            slot_rows.append(
                {
                    "weather_snapshot_id": snapshot_id,
                    "location_role": role,
                    "slot_start": slot_start,
                    "slot_end": slot_end,
                    "precipitation_mm": precip,
                    "missing_reason": missing_reason,
                }
            )

    if slot_rows:
        db.execute(
            text(
                """
                INSERT INTO weather_snapshot_slots (
                    weather_snapshot_id, location_role, slot_start, slot_end,
                    precipitation_mm, missing_reason
                )
                VALUES (
                    :weather_snapshot_id, :location_role, :slot_start, :slot_end,
                    :precipitation_mm, :missing_reason
                )
                """
            ),
            slot_rows,
        )

    db.commit()
    return snapshot_id


def _assemble_weather_out(
    *,
    corridor_id: str,
    tz_name: str,
    weather_snapshot_id: str,
    source: str,
    source_variable: str,
    fetched_at: datetime,
    db_freshness: str,
    completeness: WeatherCompleteness,
    slots_by_role: dict[str, list[dict[str, Any]]],
    now: datetime,
    frozen_through: datetime,
) -> WeatherSnapshotOut:
    tz = ZoneInfo(tz_name)
    fetched_local = fetched_at.astimezone(tz)
    age = now.astimezone(UTC) - fetched_at.astimezone(UTC)
    stale_limit = timedelta(minutes=settings.weather_stale_threshold_minutes)

    fallback_reason: str | None = None
    if db_freshness == "UNKNOWN":
        effective_freshness = WeatherFreshness.UNAVAILABLE
        if source == "SYNTHETIC_FIXTURE":
            fallback_reason = "UPSTREAM_WEATHER_UNAVAILABLE"
    elif db_freshness == "STALE" or age > stale_limit:
        effective_freshness = WeatherFreshness.STALE
    else:
        effective_freshness = WeatherFreshness.FRESH

    up_map = {
        row["slot_start"].astimezone(tz): row for row in slots_by_role.get("UPSTREAM", [])
    }
    down_map = {
        row["slot_start"].astimezone(tz): row for row in slots_by_role.get("DOWNSTREAM", [])
    }
    all_starts = sorted(set(up_map.keys()) | set(down_map.keys()))

    series: list[WeatherSlotOut] = []
    for slot_start in all_starts:
        up_row = up_map.get(slot_start)
        down_row = down_map.get(slot_start)
        slot_end = (
            up_row["slot_end"].astimezone(tz)
            if up_row is not None
            else down_row["slot_end"].astimezone(tz)
        )
        up_val = _to_float(up_row["precipitation_mm"]) if up_row is not None else None
        down_val = _to_float(down_row["precipitation_mm"]) if down_row is not None else None

        missing_reason: str | None = None
        if up_val is None or down_val is None:
            missing_reason = (
                (up_row["missing_reason"] if up_row is not None else None)
                or (down_row["missing_reason"] if down_row is not None else None)
                or "PROVIDER_SLOT_MISSING"
            )

        series.append(
            WeatherSlotOut(
                slotStart=slot_start,
                slotEnd=slot_end,
                isPastObservation=slot_end <= frozen_through,
                upstreamPrecipitation=(
                    QuantityOut(value=up_val, unit="mm") if up_val is not None else None
                ),
                downstreamPrecipitation=(
                    QuantityOut(value=down_val, unit="mm") if down_val is not None else None
                ),
                missingReason=missing_reason,
            )
        )

    return WeatherSnapshotOut(
        weatherSnapshotId=weather_snapshot_id,
        source=source,
        sourceVariable=source_variable,
        fetchedAt=fetched_local,
        freshness=effective_freshness,
        staleThresholdMinutes=settings.weather_stale_threshold_minutes,
        completeness=completeness,
        fallbackReason=fallback_reason,
        locations=_corridor_locations(corridor_id, synthetic=(source == "SYNTHETIC_FIXTURE")),
        series=series,
    )


def fetch_and_store_weather(
    db: Session,
    *,
    corridor_id: str,
    tz_name: str = "Asia/Makassar",
    horizon_date: date | None = None,
    use_fixture: bool = False,
    allow_fixture_fallback: bool = True,
    http_client: httpx.Client | None = None,
    now: datetime | None = None,
) -> WeatherSnapshotOut:
    """Fetch weather from Open-Meteo and store in `weather_snapshots`.

    - When `use_fixture=True` (explicit demo/simulation mode): stores `SYNTHETIC_FIXTURE`
      with `FRESH` status.
    - When Open-Meteo fails or corridor coordinates are unavailable and
      `allow_fixture_fallback=True`: stores `SYNTHETIC_FIXTURE` with DB `freshness='UNKNOWN'`
      which maps to API `freshness='UNAVAILABLE'` and `fallbackReason` set to
      `'UPSTREAM_WEATHER_UNAVAILABLE'` so callers NEVER assume weather is safe.
    """
    tz = ZoneInfo(tz_name)
    current_time = (now or datetime.now(tz)).astimezone(tz)
    target_date = horizon_date or (
        DEFAULT_DEMO_HORIZON_DATE if use_fixture else current_time.date()
    )

    if use_fixture:
        upstream_slots, downstream_slots = _build_fixture_slots(target_date, tz_name)
        completeness = WeatherCompleteness.COMPLETE
        snapshot_id = _persist_weather_snapshot(
            db,
            corridor_id=corridor_id,
            source="SYNTHETIC_FIXTURE",
            fetched_at=current_time,
            db_freshness="FRESH",
            completeness=completeness,
            upstream_slots=upstream_slots,
            downstream_slots=downstream_slots,
        )
        return _assemble_weather_out(
            corridor_id=corridor_id,
            tz_name=tz_name,
            weather_snapshot_id=snapshot_id,
            source="SYNTHETIC_FIXTURE",
            source_variable="precipitation",
            fetched_at=current_time,
            db_freshness="FRESH",
            completeness=completeness,
            slots_by_role={
                "UPSTREAM": [
                    {
                        "slot_start": s[0],
                        "slot_end": s[1],
                        "precipitation_mm": s[2],
                        "missing_reason": s[3],
                    }
                    for s in upstream_slots
                ],
                "DOWNSTREAM": [
                    {
                        "slot_start": s[0],
                        "slot_end": s[1],
                        "precipitation_mm": s[2],
                        "missing_reason": s[3],
                    }
                    for s in downstream_slots
                ],
            },
            now=current_time,
            frozen_through=current_time,
        )

    points = CORRIDOR_WEATHER_POINTS.get(corridor_id)
    try:
        if points is None:
            raise ValueError(f"Koordinat cuaca belum dikonfigurasi untuk koridor '{corridor_id}'.")
        upstream_pt, downstream_pt = points
        upstream_slots = _fetch_point_from_open_meteo(
            upstream_pt,
            horizon_date=target_date,
            tz_name=tz_name,
            http_client=http_client,
        )
        downstream_slots = _fetch_point_from_open_meteo(
            downstream_pt,
            horizon_date=target_date,
            tz_name=tz_name,
            http_client=http_client,
        )
        completeness = _compute_completeness(upstream_slots, downstream_slots)
        db_freshness = "FRESH" if completeness != WeatherCompleteness.MISSING else "UNKNOWN"
        snapshot_id = _persist_weather_snapshot(
            db,
            corridor_id=corridor_id,
            source="OPEN_METEO",
            fetched_at=current_time,
            db_freshness=db_freshness,
            completeness=completeness,
            upstream_slots=upstream_slots,
            downstream_slots=downstream_slots,
        )
        return _assemble_weather_out(
            corridor_id=corridor_id,
            tz_name=tz_name,
            weather_snapshot_id=snapshot_id,
            source="OPEN_METEO",
            source_variable="precipitation",
            fetched_at=current_time,
            db_freshness=db_freshness,
            completeness=completeness,
            slots_by_role={
                "UPSTREAM": [
                    {
                        "slot_start": s[0],
                        "slot_end": s[1],
                        "precipitation_mm": s[2],
                        "missing_reason": s[3],
                    }
                    for s in upstream_slots
                ],
                "DOWNSTREAM": [
                    {
                        "slot_start": s[0],
                        "slot_end": s[1],
                        "precipitation_mm": s[2],
                        "missing_reason": s[3],
                    }
                    for s in downstream_slots
                ],
            },
            now=current_time,
            frozen_through=current_time,
        )
    except (httpx.HTTPError, ValueError):
        if not allow_fixture_fallback:
            raise
        upstream_slots, downstream_slots = _build_fixture_slots(target_date, tz_name)
        completeness = WeatherCompleteness.COMPLETE
        snapshot_id = _persist_weather_snapshot(
            db,
            corridor_id=corridor_id,
            source="SYNTHETIC_FIXTURE",
            fetched_at=current_time,
            db_freshness="UNKNOWN",
            completeness=completeness,
            upstream_slots=upstream_slots,
            downstream_slots=downstream_slots,
        )
        return _assemble_weather_out(
            corridor_id=corridor_id,
            tz_name=tz_name,
            weather_snapshot_id=snapshot_id,
            source="SYNTHETIC_FIXTURE",
            source_variable="precipitation",
            fetched_at=current_time,
            db_freshness="UNKNOWN",
            completeness=completeness,
            slots_by_role={
                "UPSTREAM": [
                    {
                        "slot_start": s[0],
                        "slot_end": s[1],
                        "precipitation_mm": s[2],
                        "missing_reason": s[3],
                    }
                    for s in upstream_slots
                ],
                "DOWNSTREAM": [
                    {
                        "slot_start": s[0],
                        "slot_end": s[1],
                        "precipitation_mm": s[2],
                        "missing_reason": s[3],
                    }
                    for s in downstream_slots
                ],
            },
            now=current_time,
            frozen_through=current_time,
        )


def build_ephemeral_fixture_weather(
    *,
    corridor_id: str,
    tz_name: str,
    horizon_date: date,
    now: datetime,
    frozen_through: datetime,
) -> WeatherSnapshotOut:
    """Build a read-only SYNTHETIC_FIXTURE weather snapshot without writing to the DB."""
    upstream_slots, downstream_slots = _build_fixture_slots(horizon_date, tz_name)
    return _assemble_weather_out(
        corridor_id=corridor_id,
        tz_name=tz_name,
        weather_snapshot_id=f"wx_demo_{corridor_id}_{horizon_date.isoformat()}",
        source="SYNTHETIC_FIXTURE",
        source_variable="precipitation",
        fetched_at=now,
        db_freshness="FRESH",
        completeness=WeatherCompleteness.COMPLETE,
        slots_by_role={
            "UPSTREAM": [
                {
                    "slot_start": s[0],
                    "slot_end": s[1],
                    "precipitation_mm": s[2],
                    "missing_reason": s[3],
                }
                for s in upstream_slots
            ],
            "DOWNSTREAM": [
                {
                    "slot_start": s[0],
                    "slot_end": s[1],
                    "precipitation_mm": s[2],
                    "missing_reason": s[3],
                }
                for s in downstream_slots
            ],
        },
        now=now,
        frozen_through=frozen_through,
    )


def get_latest_weather_snapshot(
    db: Session,
    *,
    corridor_id: str,
    tz_name: str,
    now: datetime,
    frozen_through: datetime,
    allow_synthetic_fresh: bool = True,
    horizon_date: date | None = None,
) -> WeatherSnapshotOut | None:
    conditions = ["ws.corridor_id = :corridor_id"]
    params: dict[str, Any] = {"corridor_id": corridor_id}
    if not allow_synthetic_fresh:
        conditions.append("NOT (ws.source = 'SYNTHETIC_FIXTURE' AND ws.freshness = 'FRESH')")
    if horizon_date is not None:
        tz = ZoneInfo(tz_name)
        horizon_start = datetime.combine(horizon_date, time(0, 0), tzinfo=tz)
        horizon_end = horizon_start + timedelta(days=1)
        conditions.append(
            """
            EXISTS (
                SELECT 1
                FROM weather_snapshot_slots wss
                WHERE wss.weather_snapshot_id = ws.id
                  AND wss.slot_start >= :horizon_start
                  AND wss.slot_start < :horizon_end
            )
            """
        )
        params["horizon_start"] = horizon_start
        params["horizon_end"] = horizon_end

    where_clause = " AND ".join(conditions)
    header = (
        db.execute(
            text(
                f"""
                SELECT ws.id, ws.corridor_id, ws.source, ws.source_variable, ws.fetched_at,
                       ws.freshness, ws.completeness
                FROM weather_snapshots ws
                WHERE {where_clause}
                ORDER BY ws.fetched_at DESC, ws.id DESC
                LIMIT 1
                """
            ),
            params,
        )
        .mappings()
        .first()
    )
    if not header:
        return None

    slot_rows = (
        db.execute(
            text(
                """
                SELECT location_role, slot_start, slot_end, precipitation_mm, missing_reason
                FROM weather_snapshot_slots
                WHERE weather_snapshot_id = :snapshot_id
                ORDER BY slot_start ASC
                """
            ),
            {"snapshot_id": header["id"]},
        )
        .mappings()
        .all()
    )

    slots_by_role: dict[str, list[dict[str, Any]]] = {"UPSTREAM": [], "DOWNSTREAM": []}
    for row in slot_rows:
        slots_by_role.setdefault(row["location_role"], []).append(dict(row))

    return _assemble_weather_out(
        corridor_id=corridor_id,
        tz_name=tz_name,
        weather_snapshot_id=header["id"],
        source=header["source"],
        source_variable=header["source_variable"],
        fetched_at=header["fetched_at"],
        db_freshness=header["freshness"],
        completeness=WeatherCompleteness(header["completeness"]),
        slots_by_role=slots_by_role,
        now=now,
        frozen_through=frozen_through,
    )
