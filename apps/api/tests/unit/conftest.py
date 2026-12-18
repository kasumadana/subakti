"""Pembangun snapshot kasus mini AI-01 untuk tes planning. Seluruh angka sintetis (sm, skala 10)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import pytest

from subakti_api.planning.contracts import (
    Allocation,
    FrozenSnapshot,
    Gate,
    GateSlotState,
    Measured,
    Parcel,
    Zone,
)

WITA = timezone(timedelta(hours=8))
S1 = datetime(2026, 12, 15, 16, 0, tzinfo=WITA)

MissingCapacity = Measured(value=None, missing_reason="NOT_REPORTED")
_CAPACITY = Measured(value=100)
_BASE_FLOW = Measured(value=40)
_MAX_DISCHARGE = Measured(value=100)


def mini(
    *,
    capacity: Measured = _CAPACITY,
    base_flow: Measured = _BASE_FLOW,
    max_discharge: Measured = _MAX_DISCHARGE,
    lock: int | None = None,
    blocked: bool = False,
    actual: int | None = None,
    baseline: int | None = None,
    demand_min: Measured | None = None,
    demand_max: int | None = None,
    gates: bool = True,
    slots: bool = True,
) -> FrozenSnapshot:
    """Satu zona `Z-HILIR` (kapasitas 100), satu pintu `G-1` (maks 100), satu slot `S1`."""
    starts = (S1,) if slots else ()
    parcels: tuple[Parcel, ...] = ()
    if demand_min is not None:
        parcels = (
            Parcel(
                id="P-1",
                gate_id="G-1",
                demand_min=(demand_min,) * len(starts),
                demand_max=(demand_max,) * len(starts),
            ),
        )
    return FrozenSnapshot(
        snapshot_id="mini-1",
        slot_starts=starts,
        zones=(Zone(id="Z-HILIR", capacity=capacity, base_flow=(base_flow,) * len(starts)),),
        gates=((Gate(id="G-1", zone_id="Z-HILIR", max_discharge=max_discharge),) if gates else ()),
        gate_states=(
            (
                GateSlotState(
                    gate_id="G-1",
                    slot_index=0,
                    actual_opening=actual,
                    blocked=blocked,
                    lock=lock,
                    baseline_opening=baseline,
                ),
            )
            if gates and slots
            else ()
        ),
        parcels=parcels,
    )


def proposed(opening: int, *, gate: str = "G-1", locked: bool = False) -> Allocation:
    return Allocation(
        kind="PROPOSED", gate_id=gate, slot_start=S1, opening_pct=opening, is_locked=locked
    )


@pytest.fixture
def make_mini() -> Callable[..., FrozenSnapshot]:
    return mini
