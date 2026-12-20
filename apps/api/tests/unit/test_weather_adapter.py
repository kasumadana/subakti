"""Unit tests for Open-Meteo preceding-hour alignment and missing-slot rules (C05 / MODEL.md)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import get_args
from zoneinfo import ZoneInfo

import pytest

from subakti_api.planning.contracts import SolveStatus
from subakti_api.planning.contracts import ViolationCode as PlanningViolationCode
from subakti_api.schemas.common import SolverStatus
from subakti_api.schemas.common import ViolationCode as CommonViolationCode
from subakti_api.services.weather import parse_open_meteo_preceding_hour_series


def test_open_meteo_preceding_hour_mapping_and_midnight_boundary() -> None:
    tz = ZoneInfo("Asia/Makassar")
    horizon = date(2026, 12, 15)

    # Open-Meteo timestamps 2026-12-15T01:00 .. 2026-12-16T00:00 (24 preceding-hour entries)
    start = datetime(2026, 12, 15, 1, 0, tzinfo=tz)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(24)]
    values = [float(i + 1) for i in range(24)]  # 01:00 -> 1.0, ..., 17:00 -> 17.0, 00:00 -> 24.0

    aligned = parse_open_meteo_preceding_hour_series(
        {"hourly": {"time": times, "precipitation": values}},
        horizon_date=horizon,
        tz_name="Asia/Makassar",
    )

    assert len(aligned) == 24
    # Slot 00:00-01:00 reads timestamp 01:00 -> 1.0 mm
    assert aligned[0][0] == datetime(2026, 12, 15, 0, 0, tzinfo=tz)
    assert aligned[0][1] == datetime(2026, 12, 15, 1, 0, tzinfo=tz)
    assert aligned[0][2] == 1.0
    assert aligned[0][3] is None

    # Slot 16:00-17:00 reads timestamp 17:00 -> 17.0 mm (per MODEL.md)
    assert aligned[16][0] == datetime(2026, 12, 15, 16, 0, tzinfo=tz)
    assert aligned[16][1] == datetime(2026, 12, 15, 17, 0, tzinfo=tz)
    assert aligned[16][2] == 17.0
    assert aligned[16][3] is None

    # Slot 23:00-00:00 (next day) reads timestamp 2026-12-16T00:00 -> 24.0 mm
    assert aligned[23][0] == datetime(2026, 12, 15, 23, 0, tzinfo=tz)
    assert aligned[23][1] == datetime(2026, 12, 16, 0, 0, tzinfo=tz)
    assert aligned[23][2] == 24.0
    assert aligned[23][3] is None


def test_open_meteo_missing_and_null_slots_never_become_zero() -> None:
    horizon = date(2026, 12, 15)
    payload = {
        "hourly": {
            "time": ["2026-12-15T01:00", "2026-12-15T02:00", "2026-12-15T03:00"],
            "precipitation": [0.0, None, -5.0],
        }
    }
    aligned = parse_open_meteo_preceding_hour_series(
        payload,
        horizon_date=horizon,
        tz_name="Asia/Makassar",
    )
    assert len(aligned) == 24
    # Explicit 0.0 stays 0.0
    assert aligned[0][2] == 0.0
    assert aligned[0][3] is None
    # Explicit None -> None + PROVIDER_SLOT_MISSING
    assert aligned[1][2] is None
    assert aligned[1][3] == "PROVIDER_SLOT_MISSING"
    # Invalid negative value -> None + PROVIDER_SLOT_MISSING
    assert aligned[2][2] is None
    assert aligned[2][3] == "PROVIDER_SLOT_MISSING"
    # Missing timestamp -> None + PROVIDER_SLOT_MISSING
    assert aligned[16][2] is None
    assert aligned[16][3] == "PROVIDER_SLOT_MISSING"


def test_open_meteo_malformed_payload_raises() -> None:
    with pytest.raises(ValueError):
        parse_open_meteo_preceding_hour_series(
            {"hourly": {"time": ["2026-12-15T01:00"], "precipitation": []}},
            horizon_date=date(2026, 12, 15),
            tz_name="Asia/Makassar",
        )


def test_open_meteo_duplicate_timestamp_raises() -> None:
    with pytest.raises(ValueError, match="duplikat"):
        parse_open_meteo_preceding_hour_series(
            {
                "hourly": {
                    "time": ["2026-12-15T17:00", "2026-12-15T17:00"],
                    "precipitation": [10.0, 20.0],
                }
            },
            horizon_date=date(2026, 12, 15),
            tz_name="Asia/Makassar",
        )


def test_common_enums_cover_planning_contracts() -> None:
    planning_statuses = set(get_args(SolveStatus))
    common_statuses = {member.value for member in SolverStatus}
    assert planning_statuses <= common_statuses, planning_statuses - common_statuses

    planning_violations = set(get_args(PlanningViolationCode))
    common_violations = {member.value for member in CommonViolationCode}
    assert planning_violations <= common_violations, planning_violations - common_violations
