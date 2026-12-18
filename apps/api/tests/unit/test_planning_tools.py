"""Tujuh alat bertipe agen sebagai fungsi murni: data, solver, validator, dampak, persetujuan."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from agent_fakes import FakeReader, FakeWeather, forecast_for, snapshot_payload
from conftest import WITA, MissingCapacity, mini

from subakti_api.planning.agent_contracts import ToolError
from subakti_api.planning.contracts import Measured
from subakti_api.planning.tools import (
    assess_flood_and_crop_risk,
    baseline_openings,
    fetch_micro_weather,
    get_corridor_snapshot,
)

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=WITA)
MAX_AGE = timedelta(hours=3)


# --- get_corridor_snapshot --------------------------------------------------------------------


def test_valid_snapshot_payload_round_trips_to_a_frozen_snapshot() -> None:
    snapshot = mini(baseline=40)
    reader = FakeReader(snapshot_payload(snapshot))
    got = get_corridor_snapshot(reader, corridor_id="C-1", snapshot_id="mini-1")
    assert got == snapshot
    assert reader.calls == [("C-1", "mini-1")]


def test_snapshot_with_negative_base_flow_becomes_snapshot_invalid_tool_error() -> None:
    payload = snapshot_payload(mini())
    payload["zones"][0]["baseFlow"][0]["value"] = -1
    with pytest.raises(ToolError) as caught:
        get_corridor_snapshot(FakeReader(payload), corridor_id="C-1", snapshot_id="mini-1")
    assert caught.value.code == "SNAPSHOT_INVALID"


# --- fetch_micro_weather ----------------------------------------------------------------------


def test_weather_older_than_max_age_is_stale_and_exactly_max_age_is_fresh() -> None:
    snapshot = mini()
    stale = FakeWeather(forecast_for(snapshot, NOW - timedelta(hours=4)))
    with pytest.raises(ToolError) as caught:
        fetch_micro_weather(stale, corridor_id="C-1", snapshot=snapshot, now=NOW, max_age=MAX_AGE)
    assert caught.value.code == "WEATHER_STALE"

    edge = FakeWeather(forecast_for(snapshot, NOW - MAX_AGE))
    assert (
        fetch_micro_weather(
            edge, corridor_id="C-1", snapshot=snapshot, now=NOW, max_age=MAX_AGE
        ).source
        == "open-meteo-test"
    )


def test_fresh_weather_keeps_missing_points_as_none_not_zero() -> None:
    snapshot = mini()
    port = FakeWeather(forecast_for(snapshot, NOW - timedelta(hours=1), missing=(0,)))
    got = fetch_micro_weather(port, corridor_id="C-1", snapshot=snapshot, now=NOW, max_age=MAX_AGE)
    assert got.points[0].upstream_mm is None
    assert got.points[0].downstream_mm is None


def test_weather_port_failure_propagates_as_tool_error() -> None:
    port = FakeWeather(error=ToolError("WEATHER_UNAVAILABLE"))
    with pytest.raises(ToolError) as caught:
        fetch_micro_weather(port, corridor_id="C-1", snapshot=mini(), now=NOW, max_age=MAX_AGE)
    assert caught.value.code == "WEATHER_UNAVAILABLE"


# --- assess_flood_and_crop_risk ---------------------------------------------------------------


def _risk(snapshot):
    forecast = forecast_for(snapshot, NOW - timedelta(hours=1), is_demo=True)
    return assess_flood_and_crop_risk(snapshot, forecast)


def test_baseline_openings_is_none_when_any_gate_slot_lacks_a_baseline() -> None:
    assert baseline_openings(mini()) is None
    assert baseline_openings(mini(baseline=40)) == {("G-1", 0): 40}


def test_risk_flags_capacity_exceeded_from_baseline() -> None:
    over = _risk(mini(baseline=70))
    (load,) = over.zone_loads
    assert over.status == "AVAILABLE"
    assert load.load_pct == Decimal("110.0000")
    assert load.exceeds is True
    assert over.weather_source == "open-meteo-test"
    assert over.weather_is_demo is True

    at_limit = _risk(mini(baseline=60))
    assert at_limit.zone_loads[0].load_pct == Decimal("100.0000")
    assert at_limit.zone_loads[0].exceeds is False


def test_risk_is_unavailable_when_baseline_is_incomplete() -> None:
    risk = _risk(mini())
    assert risk.status == "UNAVAILABLE"
    assert risk.reason == "BASELINE_INCOMPLETE"
    assert risk.zone_loads == ()
    assert risk.parcel_balances == ()


def test_risk_is_unavailable_when_input_is_blocked_instead_of_dividing_by_missing_capacity() -> (
    None
):
    risk = _risk(mini(capacity=MissingCapacity, baseline=40))
    assert risk.status == "UNAVAILABLE"
    assert risk.reason == "INSUFFICIENT_DATA"


def test_risk_reports_parcel_shortfall_and_excess_per_slot() -> None:
    short = _risk(mini(baseline=30, demand_min=Measured(value=40), demand_max=50))
    (balance,) = short.parcel_balances
    assert balance.shortfall == Decimal("10.0000")
    assert balance.excess == Decimal("0.0000")

    surplus = _risk(mini(baseline=60, demand_min=Measured(value=40), demand_max=50))
    (balance,) = surplus.parcel_balances
    assert balance.shortfall == Decimal("0.0000")
    assert balance.excess == Decimal("10.0000")
