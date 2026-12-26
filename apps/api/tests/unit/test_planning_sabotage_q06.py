"""Q06: hasil solver 24 jam dirusak di luar solver. Pemeriksa kedua wajib menolak tiap kasus
dengan kode, pintu dan jam yang tepat. Data sintetis, bukan data lapangan."""

from __future__ import annotations

from datetime import timedelta

import pytest
from conftest import S1

from subakti_api.planning.contracts import (
    Allocation,
    FrozenSnapshot,
    Gate,
    GateSlotState,
    Measured,
    Parcel,
    Zone,
)
from subakti_api.planning.solver import solve
from subakti_api.planning.validator import validate

RAIN = {15, 16, 17}
LOCK_SLOT, BLOCK_SLOT, CAP_SLOT = 3, 5, 10


def day() -> FrozenSnapshot:
    starts = tuple(S1.replace(hour=0) + timedelta(hours=h) for h in range(24))
    states = []
    for h in range(24):
        states.append(
            GateSlotState(
                gate_id="G-A",
                slot_index=h,
                baseline_opening=60,
                lock=50 if h == LOCK_SLOT else None,
            )
        )
        states.append(
            GateSlotState(
                gate_id="G-B",
                slot_index=h,
                baseline_opening=40,
                blocked=h == BLOCK_SLOT,
                actual_opening=40 if h == BLOCK_SLOT else None,
            )
        )
    return FrozenSnapshot(
        snapshot_id="day-q06",
        slot_starts=starts,
        zones=(
            Zone(
                id="Z-HILIR",
                capacity=Measured(value=100),
                base_flow=tuple(Measured(value=50 if h in RAIN else 20) for h in range(24)),
            ),
        ),
        gates=(
            Gate(id="G-A", zone_id="Z-HILIR", max_discharge=Measured(value=100)),
            Gate(id="G-B", zone_id="Z-HILIR", max_discharge=Measured(value=50)),
        ),
        gate_states=tuple(states),
        parcels=(
            Parcel(
                id="P-1",
                gate_id="G-A",
                demand_min=tuple(Measured(value=20) for _ in range(24)),
                demand_max=tuple(30 if h == CAP_SLOT else None for h in range(24)),
            ),
        ),
    )


@pytest.fixture(scope="module")
def solved() -> tuple[FrozenSnapshot, tuple[Allocation, ...]]:
    snap = day()
    result = solve(snap)
    assert result.status == "OPTIMAL"
    return snap, result.allocations


def at(allocs: tuple[Allocation, ...], gate: str, slot: int) -> Allocation:
    return next(a for a in allocs if a.gate_id == gate and a.slot_start == day().slot_starts[slot])


def replaced(allocs, target: Allocation, **changes) -> list[Allocation]:
    return [a.model_copy(update=changes) if a is target else a for a in allocs]


def test_untouched_solver_output_is_valid(solved) -> None:
    snap, allocs = solved
    assert validate(snap, allocs).status == "VALID"
    assert len(allocs) == 48  # semua kombinasi pintu x slot terisi sekali


def test_locked_and_blocked_slots_hold_their_values(solved) -> None:
    _, allocs = solved
    assert at(allocs, "G-A", LOCK_SLOT).opening_pct == 50
    assert at(allocs, "G-A", LOCK_SLOT).is_locked
    assert at(allocs, "G-B", BLOCK_SLOT).opening_pct == 40


@pytest.mark.parametrize(
    ("gate", "slot", "change", "code"),
    [
        ("G-A", 0, {"opening_pct": 55}, "GRID_VIOLATION"),
        ("G-A", 0, {"opening_pct": 110}, "RANGE_VIOLATION"),
        ("G-A", LOCK_SLOT, {"opening_pct": 40}, "LOCK_VIOLATION"),
        ("G-B", BLOCK_SLOT, {"opening_pct": 60}, "BLOCKED_GATE_VIOLATION"),
        ("G-A", CAP_SLOT, {"opening_pct": 100}, "DEMAND_EXCEEDS_CAP"),
        ("G-A", 16, {"opening_pct": 100}, "CAPACITY_EXCEEDED"),
        ("G-A", 0, {"opening_pct": 0}, "DEMAND_UNMET"),
    ],
)
def test_each_sabotage_is_rejected_with_gate_slot_and_code(
    solved, gate, slot, change, code
) -> None:
    snap, allocs = solved
    target = at(allocs, gate, slot)
    result = validate(snap, replaced(allocs, target, **change))
    assert result.status == "INVALID"
    hits = [v for v in result.violations if v.code == code]
    assert hits, [v.code for v in result.violations]
    assert hits[0].slot_start == snap.slot_starts[slot]
    assert hits[0].gate_id == gate or hits[0].zone_id == "Z-HILIR"


def test_removed_slot_is_missing_not_zero(solved) -> None:
    snap, allocs = solved
    target = at(allocs, "G-A", 7)
    result = validate(snap, [a for a in allocs if a is not target])
    assert [(v.code, v.gate_id, v.slot_start) for v in result.violations] == [
        ("MISSING_ALLOCATION", "G-A", snap.slot_starts[7])
    ]


def test_duplicated_slot_is_rejected_even_when_values_match(solved) -> None:
    snap, allocs = solved
    result = validate(snap, [*allocs, at(allocs, "G-B", 9)])
    assert [(v.code, v.gate_id) for v in result.violations] == [("DUPLICATE_ALLOCATION", "G-B")]


def test_changing_input_after_solving_invalidates_the_old_candidate_hash(solved) -> None:
    snap, allocs = solved
    hot = snap.model_copy(
        update={"zones": (snap.zones[0].model_copy(update={"capacity": Measured(value=60)}),)}
    )
    result = validate(hot, allocs)
    assert result.status == "INVALID"
    assert result.input_snapshot_hash != validate(snap, allocs).input_snapshot_hash
