"""Unit tests for Open-Meteo preceding-hour alignment and missing-slot rules (C05 / MODEL.md)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from subakti_api.schemas.snapshot import WeatherFreshness
from subakti_api.services.weather import (
    HUJAN_HULU_FIXTURE_MM,
    AlignedWeatherSlot,
    build_ephemeral_fixture_weather,
    evaluate_weather_freshness,
    parse_open_meteo_preceding_hour_series,
)


def test_open_meteo_preceding_hour_mapping_and_midnight_boundary() -> None:
    tz = ZoneInfo("Asia/Makassar")
    horizon = date(2026, 12, 15)

    # Open-Meteo timestamps 2026-12-15T01:00 .. 2026-12-16T00:00 (24 preceding-hour entries)
    start = datetime(2026, 12, 15, 1, 0, tzinfo=tz)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(24)]
    values = [float(i + 1) for i in range(24)]  # 01:00 -> 1.0, ..., 17:00 -> 17.0, 00:00 -> 24.0

    aligned = parse_open_meteo_preceding_hour_series(
        {
            "hourly_units": {"precipitation": "mm"},
            "hourly": {"time": times, "precipitation": values},
        },
        horizon_date=horizon,
        tz_name="Asia/Makassar",
    )

    assert len(aligned) == 24
    assert all(isinstance(slot, AlignedWeatherSlot) for slot in aligned)

    # Slot 00:00-01:00 reads timestamp 01:00 -> 1.0 mm
    assert aligned[0].slot_start == datetime(2026, 12, 15, 0, 0, tzinfo=tz)
    assert aligned[0].slot_end == datetime(2026, 12, 15, 1, 0, tzinfo=tz)
    assert aligned[0].precipitation_mm == 1.0
    assert aligned[0].missing_reason is None

    # Slot 16:00-17:00 reads timestamp 17:00 -> 17.0 mm (per MODEL.md)
    assert aligned[16].slot_start == datetime(2026, 12, 15, 16, 0, tzinfo=tz)
    assert aligned[16].slot_end == datetime(2026, 12, 15, 17, 0, tzinfo=tz)
    assert aligned[16].precipitation_mm == 17.0
    assert aligned[16].missing_reason is None

    # Slot 23:00-00:00 (next day) reads timestamp 2026-12-16T00:00 -> 24.0 mm
    assert aligned[23].slot_start == datetime(2026, 12, 15, 23, 0, tzinfo=tz)
    assert aligned[23].slot_end == datetime(2026, 12, 16, 0, 0, tzinfo=tz)
    assert aligned[23].precipitation_mm == 24.0
    assert aligned[23].missing_reason is None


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
    assert aligned[0].precipitation_mm == 0.0
    assert aligned[0].missing_reason is None
    # Explicit None -> None + PROVIDER_SLOT_MISSING
    assert aligned[1].precipitation_mm is None
    assert aligned[1].missing_reason == "PROVIDER_SLOT_MISSING"
    # Invalid negative value -> None + PROVIDER_SLOT_MISSING
    assert aligned[2].precipitation_mm is None
    assert aligned[2].missing_reason == "PROVIDER_SLOT_MISSING"
    # Missing timestamp -> None + PROVIDER_SLOT_MISSING
    assert aligned[16].precipitation_mm is None
    assert aligned[16].missing_reason == "PROVIDER_SLOT_MISSING"


def test_open_meteo_malformed_and_non_dict_payload_raises_value_error() -> None:
    with pytest.raises(ValueError, match="tidak selaras"):
        parse_open_meteo_preceding_hour_series(
            {"hourly": {"time": ["2026-12-15T01:00"], "precipitation": []}},
            horizon_date=date(2026, 12, 15),
            tz_name="Asia/Makassar",
        )

    for bad_payload in (["not-an-object"], None, "error", 42):
        with pytest.raises(ValueError, match="bukan objek JSON"):
            parse_open_meteo_preceding_hour_series(
                bad_payload,
                horizon_date=date(2026, 12, 15),
                tz_name="Asia/Makassar",
            )


def test_open_meteo_rejects_unexpected_precipitation_unit() -> None:
    with pytest.raises(ValueError, match="bukan 'mm'"):
        parse_open_meteo_preceding_hour_series(
            {
                "hourly_units": {"precipitation": "inch"},
                "hourly": {"time": ["2026-12-15T17:00"], "precipitation": [1.5]},
            },
            horizon_date=date(2026, 12, 15),
            tz_name="Asia/Makassar",
        )

    with pytest.raises(ValueError, match="hourly_units"):
        parse_open_meteo_preceding_hour_series(
            {
                "hourly_units": "mm",
                "hourly": {"time": ["2026-12-15T17:00"], "precipitation": [1.5]},
            },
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


def test_evaluate_weather_freshness_boundaries() -> None:
    now = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)

    assert evaluate_weather_freshness(
        db_freshness="FRESH",
        fetched_at=now - timedelta(minutes=30),
        now=now,
    ) == (WeatherFreshness.FRESH, None)

    assert evaluate_weather_freshness(
        db_freshness="FRESH",
        fetched_at=now - timedelta(minutes=90),
        now=now,
    ) == (WeatherFreshness.FRESH, None)

    assert evaluate_weather_freshness(
        db_freshness="FRESH",
        fetched_at=now - timedelta(minutes=91),
        now=now,
    ) == (WeatherFreshness.STALE, None)

    assert evaluate_weather_freshness(
        db_freshness="STALE",
        fetched_at=now - timedelta(minutes=5),
        now=now,
    ) == (WeatherFreshness.STALE, None)

    assert evaluate_weather_freshness(
        db_freshness="UNKNOWN",
        fetched_at=now,
        now=now,
        source="SYNTHETIC_FIXTURE",
    ) == (WeatherFreshness.UNAVAILABLE, "UPSTREAM_WEATHER_UNAVAILABLE")

    assert evaluate_weather_freshness(
        db_freshness="UNKNOWN",
        fetched_at=now,
        now=now,
        source="OPEN_METEO",
    ) == (WeatherFreshness.UNAVAILABLE, None)


def test_hujan_hulu_fixture_alignment_and_corridor_guard() -> None:
    tz = ZoneInfo("Asia/Makassar")
    horizon = date(2026, 12, 15)
    frozen = datetime(2026, 12, 15, 14, 0, tzinfo=tz)

    assert len(HUJAN_HULU_FIXTURE_MM) == 24
    assert HUJAN_HULU_FIXTURE_MM[16] == (35.0, 14.0)

    wx = build_ephemeral_fixture_weather(
        corridor_id="cor-tukad-badung",
        tz_name="Asia/Makassar",
        horizon_date=horizon,
        now=frozen,
        frozen_through=frozen,
    )
    assert wx is not None
    assert len(wx.series) == 24
    assert wx.series[13].is_past_observation is True
    assert wx.series[16].is_past_observation is False
    assert wx.series[16].upstream_precipitation is not None
    assert wx.series[16].upstream_precipitation.value == 35.0
    assert wx.series[16].downstream_precipitation is not None
    assert wx.series[16].downstream_precipitation.value == 14.0

    # Unsupported corridors must never receive the Tukad Badung fixture.
    assert (
        build_ephemeral_fixture_weather(
            corridor_id="cor-other",
            tz_name="Asia/Makassar",
            horizon_date=horizon,
            now=frozen,
            frozen_through=frozen,
        )
        is None
    )
