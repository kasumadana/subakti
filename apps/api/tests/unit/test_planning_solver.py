"""Solver CP-SAT. Empat kasus DoD T-04 ditambah B2/B-07..B-09 dari AI-01-MINI-CASE.

Data sintetis (sm, skala 10). Kasus "hujan hulu" terinspirasi `hujan-hulu-v1`, tetapi BUKAN hasil
fixture UI: fixture tidak memuat masukan yang dibutuhkan solver.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from conftest import S1, MissingCapacity, mini
from ortools.sat.python import cp_model

from subakti_api.planning.contracts import FrozenSnapshot, Gate, GateSlotState, Measured, Zone
from subakti_api.planning.solver import _map_status, solve
from subakti_api.planning.validator import validate

RAIN_SLOTS = {15, 16, 17}


def rain_day(*, lock_slot: int | None = None, lock: int = 50) -> FrozenSnapshot:
    """24 slot, satu zona hilir (kapasitas 100), satu pintu (maks 100), bukaan awal 60."""
    starts = tuple(S1.replace(hour=0) + timedelta(hours=h) for h in range(24))
    base = tuple(Measured(value=70 if h in RAIN_SLOTS else 40) for h in range(24))
    return FrozenSnapshot(
        snapshot_id="rain-day",
        slot_starts=starts,
        zones=(Zone(id="Z-HILIR", capacity=Measured(value=100), base_flow=base),),
        gates=(Gate(id="G-T04", zone_id="Z-HILIR", max_discharge=Measured(value=100)),),
        gate_states=tuple(
            GateSlotState(
                gate_id="G-T04",
                slot_index=h,
                baseline_opening=60,
                lock=lock if h == lock_slot else None,
            )
            for h in range(24)
        ),
    )


def openings(result) -> list[int]:
    return [a.opening_pct for a in sorted(result.allocations, key=lambda a: a.slot_start)]


# --- DoD 1: hujan hulu feasible --------------------------------------------------------------


def test_rain_day_is_optimal_respects_capacity_and_passes_independent_validator() -> None:
    snap = rain_day()
    result = solve(snap)
    assert result.status == "OPTIMAL"
    assert len(result.allocations) == 24
    # Jam hujan: beban dasar 70, jadi bukaan maksimum 30. Di luar itu tetap pada bukaan awal 60.
    got = openings(result)
    assert [got[h] for h in RAIN_SLOTS] == [30, 30, 30]
    assert all(v == 60 for h, v in enumerate(got) if h not in RAIN_SLOTS)
    assert validate(snap, result.allocations).status == "VALID"


def test_solver_is_deterministic_for_same_input() -> None:
    assert openings(solve(rain_day())) == openings(solve(rain_day()))


def test_result_records_reproducibility_metadata() -> None:
    result = solve(rain_day(), time_limit_sec=5, seed=7)
    assert result.ortools_version
    assert result.num_workers == 1
    assert result.time_limit_sec == 5
    assert result.random_seed == 7


# --- DoD 2: kapasitas tidak cukup ------------------------------------------------------------


def test_base_flow_above_capacity_is_infeasible_not_zero_schedule() -> None:
    result = solve(mini(base_flow=Measured(value=110)))
    assert result.status == "INFEASIBLE"
    assert result.reason == "INFEASIBLE_CAPACITY"
    assert result.allocations == ()


# --- DoD 3: data hilang ----------------------------------------------------------------------


def test_missing_capacity_does_not_run_solver_and_is_not_infeasible() -> None:
    result = solve(mini(capacity=MissingCapacity))
    assert result.status == "NOT_RUN"
    assert result.reason == "INSUFFICIENT_DATA"
    assert result.allocations == ()


def test_non_positive_capacity_does_not_run_solver() -> None:
    result = solve(mini(capacity=Measured(value=0)))
    assert (result.status, result.reason) == ("NOT_RUN", "INVALID_CAPACITY")


# --- DoD 4: slot terkunci dihormati ----------------------------------------------------------


def test_locked_slot_is_honoured_and_flagged() -> None:
    snap = rain_day(lock_slot=3, lock=50)
    result = solve(snap)
    assert result.status == "OPTIMAL"
    locked = [a for a in result.allocations if a.is_locked]
    assert [(a.slot_start, a.opening_pct) for a in locked] == [(snap.slot_starts[3], 50)]
    assert validate(snap, result.allocations).status == "VALID"


def test_lock_that_conflicts_with_capacity_is_never_dropped() -> None:
    result = solve(mini(lock=70))
    assert (result.status, result.reason) == ("INFEASIBLE", "INFEASIBLE_LOCK_CONFLICT")


# --- B-08, B-09, B-15 ------------------------------------------------------------------------


def test_b08_blocked_gate_at_70_is_infeasible_and_not_shifted() -> None:
    result = solve(mini(blocked=True, actual=70))
    assert (result.status, result.reason) == ("INFEASIBLE", "INFEASIBLE_BLOCKED_GATE")


def test_blocked_gate_is_held_at_actual() -> None:
    result = solve(mini(blocked=True, actual=40))
    assert result.status == "OPTIMAL"
    assert openings(result) == [40]


def test_b09_blocked_actual_off_grid_is_not_rounded_or_solved() -> None:
    result = solve(mini(blocked=True, actual=55))
    assert (result.status, result.reason) == ("NOT_RUN", "ACTUAL_OFF_GRID")


def test_b15_network_without_gates_is_model_invalid() -> None:
    result = solve(mini(gates=False))
    assert result.status == "MODEL_INVALID"
    assert result.allocations == ()


# --- B2: petak agar semua-nol tidak lolos ----------------------------------------------------


def test_b2_01_demand_6_forces_opening_exactly_60() -> None:
    result = solve(mini(demand_min=Measured(value=60)))
    assert result.status == "OPTIMAL"
    assert openings(result) == [60]


def test_b2_02_demand_7_is_infeasible_with_explainable_reason_not_all_zero() -> None:
    result = solve(mini(demand_min=Measured(value=70)))
    assert (result.status, result.reason) == ("INFEASIBLE", "INFEASIBLE_DEMAND_VS_CAPACITY")
    assert result.allocations == ()


def test_b2_04_harvest_cap_below_demand_is_a_constraint_conflict() -> None:
    result = solve(mini(demand_min=Measured(value=60), demand_max=50))
    assert (result.status, result.reason) == ("INFEASIBLE", "INFEASIBLE_CONSTRAINTS_CONFLICT")


def test_harvest_cap_is_respected() -> None:
    snap = mini(demand_min=Measured(value=0), demand_max=30)
    result = solve(snap)
    assert result.status == "OPTIMAL"
    assert max(openings(result)) <= 30
    assert validate(snap, result.allocations).status == "VALID"


# --- Status CP-SAT tidak boleh dinaikkan -----------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (cp_model.OPTIMAL, "OPTIMAL"),
        (cp_model.FEASIBLE, "FEASIBLE"),
        (cp_model.INFEASIBLE, "INFEASIBLE"),
        (cp_model.MODEL_INVALID, "MODEL_INVALID"),
        (cp_model.UNKNOWN, "UNKNOWN"),
    ],
)
def test_status_mapping_keeps_feasible_distinct_from_optimal(raw: int, expected: str) -> None:
    assert _map_status(raw) == expected
