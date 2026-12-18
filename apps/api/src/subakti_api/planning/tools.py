"""Tujuh alat bertipe agen sebagai fungsi murni. Tidak mengimpor `langgraph`.

Alat tidak memutuskan alur dan tidak menghitung anggaran: graf yang melakukannya. Kegagalan bisnis
yang boleh dijelaskan ke koordinator dilempar sebagai `ToolError`.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from fractions import Fraction

from pydantic import ValidationError

from subakti_api.planning.agent_contracts import (
    ParcelBalance,
    RiskAssessment,
    SlotZoneLoad,
    ToolError,
    WeatherForecast,
)
from subakti_api.planning.contracts import FrozenSnapshot
from subakti_api.planning.metrics import dec4, gate_releases, zone_loads
from subakti_api.planning.ports import SnapshotReaderPort, WeatherPort
from subakti_api.planning.validator import input_blocker


def get_corridor_snapshot(
    reader: SnapshotReaderPort, *, corridor_id: str, snapshot_id: str
) -> FrozenSnapshot:
    raw = reader.get_frozen_snapshot(corridor_id=corridor_id, snapshot_id=snapshot_id)
    try:
        return FrozenSnapshot.model_validate(raw)
    except ValidationError as exc:
        raise ToolError("SNAPSHOT_INVALID") from exc


def fetch_micro_weather(
    port: WeatherPort,
    *,
    corridor_id: str,
    snapshot: FrozenSnapshot,
    now: datetime,
    max_age: timedelta,
) -> WeatherForecast:
    forecast = port.get_forecast(corridor_id=corridor_id, slot_starts=snapshot.slot_starts)
    if now - forecast.fetched_at > max_age:
        raise ToolError("WEATHER_STALE")
    return forecast


def baseline_openings(snapshot: FrozenSnapshot) -> dict[tuple[str, int], int] | None:
    """Bukaan awal per (pintu, slot), atau `None` bila ada pasangan tanpa `baseline_opening`."""
    states = {(s.gate_id, s.slot_index): s for s in snapshot.gate_states}
    openings: dict[tuple[str, int], int] = {}
    for gate in snapshot.gates:
        for t in range(len(snapshot.slot_starts)):
            state = states.get((gate.id, t))
            if state is None or state.baseline_opening is None:
                return None
            openings[(gate.id, t)] = state.baseline_opening
    return openings


def assess_flood_and_crop_risk(
    snapshot: FrozenSnapshot, weather: WeatherForecast
) -> RiskAssessment:
    """Proyeksi beban zona dan neraca petak dari bukaan awal.

    Cuaca dicatat sebagai asal data. Debit dasar diasumsikan sudah ada pada `base_flow` snapshot
    karena koefisien hujan ke limpasan belum tersedia (`docs/contracts/MODEL.md`).
    """
    meta = {
        "weather_source": weather.source,
        "weather_fetched_at": weather.fetched_at,
        "weather_is_demo": weather.is_demo,
    }
    blocker = input_blocker(snapshot)
    if blocker is not None:
        return RiskAssessment(status="UNAVAILABLE", reason=blocker.reason, **meta)
    openings = baseline_openings(snapshot)
    if openings is None:
        return RiskAssessment(status="UNAVAILABLE", reason="BASELINE_INCOMPLETE", **meta)

    releases = gate_releases(snapshot, openings)
    loads = zone_loads(snapshot, releases)
    capacity = {z.id: Fraction(z.capacity.value or 0) for z in snapshot.zones}
    zone_rows = tuple(
        SlotZoneLoad(
            zone_id=zone.id,
            slot_start=start,
            load_pct=dec4(100 * loads[(zone.id, t)] / capacity[zone.id]),
            exceeds=loads[(zone.id, t)] > capacity[zone.id],
        )
        for zone in snapshot.zones
        for t, start in enumerate(snapshot.slot_starts)
    )
    zero = Fraction(0)
    parcel_rows = tuple(
        ParcelBalance(
            parcel_id=parcel.id,
            slot_start=start,
            shortfall=dec4(max(zero, Fraction(parcel.demand_min[t].value or 0) - received)),
            excess=dec4(
                zero
                if parcel.demand_max[t] is None
                else max(zero, received - Fraction(parcel.demand_max[t] or 0))
            ),
        )
        for parcel in snapshot.parcels
        for t, start in enumerate(snapshot.slot_starts)
        for received in (releases[(parcel.gate_id, t)],)
    )
    return RiskAssessment(
        status="AVAILABLE", zone_loads=zone_rows, parcel_balances=parcel_rows, **meta
    )
