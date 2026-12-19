"""Pemeriksa independen: Kasus B (B-01..B-16) dan B2 dari docs/contracts/AI-01-MINI-CASE.md.

Seluruh angka sintetis, hanya untuk menguji aritmetika. Bukan data lapangan.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from conftest import MissingCapacity, mini, proposed

from subakti_api.planning.contracts import Measured, candidate_hash, snapshot_hash
from subakti_api.planning.validator import input_blocker, validate


def codes(result) -> list[str]:
    return [v.code for v in result.violations]


# --- Kasus B: satu zona, satu pintu, satu slot ------------------------------------------------


def test_b01_opening_60_is_exactly_at_capacity_and_valid() -> None:
    result = validate(mini(), [proposed(60)])
    assert result.status == "VALID"
    assert result.violations == ()


def test_b02_opening_70_exceeds_capacity_by_one_model_unit() -> None:
    result = validate(mini(), [proposed(70)])
    assert result.status == "INVALID"
    (v,) = result.violations
    assert v.code == "CAPACITY_EXCEEDED"
    assert v.zone_id == "Z-HILIR"
    assert v.slot_start == proposed(70).slot_start
    # beban 11 sm = 110 pada skala 10; ambang 100
    assert v.value == Decimal("110")
    assert v.threshold == Decimal("100")


def test_b03_opening_55_is_rejected_on_grid_even_though_load_is_below_capacity() -> None:
    result = validate(mini(), [proposed(55)])
    assert codes(result) == ["GRID_VIOLATION"]


@pytest.mark.parametrize("opening", [110, -10])
def test_b04_opening_outside_0_100_is_range_violation(opening: int) -> None:
    result = validate(mini(), [proposed(opening)])
    assert codes(result) == ["RANGE_VIOLATION"]


def test_b05_candidate_that_ignores_lock_is_rejected_even_when_load_is_fine() -> None:
    result = validate(mini(lock=50), [proposed(40, locked=True)])
    assert codes(result) == ["LOCK_VIOLATION"]


def test_b06_candidate_equal_to_lock_is_valid() -> None:
    assert validate(mini(lock=50), [proposed(50, locked=True)]).status == "VALID"


def test_is_locked_flag_must_match_the_lock_in_the_snapshot() -> None:
    # is_locked masuk candidate_hash dan disimpan di schedule_allocations, jadi harus jujur.
    unflagged = validate(mini(lock=50), [proposed(50, locked=False)])
    assert unflagged.status == "INVALID"
    assert codes(unflagged) == ["LOCK_FLAG_MISMATCH"]
    spurious = validate(mini(), [proposed(60, locked=True)])
    assert spurious.status == "INVALID"
    assert codes(spurious) == ["LOCK_FLAG_MISMATCH"]
    assert spurious.violations[0].gate_id == "G-1"
    assert spurious.violations[0].slot_start == proposed(60).slot_start


def test_b07_lock_that_conflicts_with_capacity_is_still_reported_not_dropped() -> None:
    result = validate(mini(lock=70), [proposed(70, locked=True)])
    assert codes(result) == ["CAPACITY_EXCEEDED"]
    assert codes(validate(mini(lock=70), [proposed(60, locked=True)])) == ["LOCK_VIOLATION"]


def test_b08_blocked_gate_held_at_actual_70_exceeds_capacity() -> None:
    snap = mini(blocked=True, actual=70)
    assert codes(validate(snap, [proposed(70)])) == ["CAPACITY_EXCEEDED"]
    assert codes(validate(snap, [proposed(60)])) == ["BLOCKED_GATE_VIOLATION"]


def test_blocked_gate_candidate_must_equal_actual() -> None:
    assert validate(mini(blocked=True, actual=40), [proposed(40)]).status == "VALID"
    assert codes(validate(mini(blocked=True, actual=40), [proposed(50)])) == [
        "BLOCKED_GATE_VIOLATION"
    ]


def test_b09_blocked_actual_off_grid_is_reported_not_rounded() -> None:
    result = validate(mini(blocked=True, actual=55), [proposed(60)])
    assert result.status == "INVALID"
    assert "ACTUAL_OFF_GRID" in codes(result)


def test_blocked_gate_without_actual_is_insufficient_data() -> None:
    result = validate(mini(blocked=True, actual=None), [proposed(60)])
    assert result.status == "UNAVAILABLE"
    assert codes(result) == ["INSUFFICIENT_DATA"]


def test_b10_missing_capacity_is_unavailable_not_zero_and_not_infeasible() -> None:
    result = validate(mini(capacity=MissingCapacity), [proposed(60)])
    assert result.status == "UNAVAILABLE"
    assert codes(result) == ["INSUFFICIENT_DATA"]


@pytest.mark.parametrize("capacity", [0, -5])
def test_b11_non_positive_capacity_is_rejected_without_dividing(capacity: int) -> None:
    result = validate(mini(capacity=Measured(value=capacity)), [proposed(60)])
    assert result.status == "UNAVAILABLE"
    assert codes(result) == ["INVALID_CAPACITY"]


def test_b12_missing_allocation() -> None:
    other = proposed(60, gate="G-2")
    result = validate(mini(), [other])
    assert "MISSING_ALLOCATION" in codes(result)
    assert "UNEXPECTED_ALLOCATION" in codes(result)


@pytest.mark.parametrize("second", [60, 50])
def test_b13_duplicate_allocation_is_rejected_whether_equal_or_not(second: int) -> None:
    result = validate(mini(), [proposed(60), proposed(second)])
    assert codes(result) == ["DUPLICATE_ALLOCATION"]


def test_b14_empty_candidate_is_missing_allocation_not_all_zero() -> None:
    result = validate(mini(), [])
    assert result.status == "INVALID"
    assert codes(result) == ["MISSING_ALLOCATION"]


def test_b15_network_without_gates_or_without_slots_is_model_invalid() -> None:
    for snap in (mini(gates=False), mini(slots=False)):
        result = validate(snap, [])
        assert result.status == "UNAVAILABLE"
        assert codes(result) == ["MODEL_INVALID"]


def test_b16_missing_base_flow_is_insufficient_data_not_zero() -> None:
    result = validate(mini(base_flow=MissingCapacity), [proposed(0)])
    assert result.status == "UNAVAILABLE"
    assert codes(result) == ["INSUFFICIENT_DATA"]


def test_non_proposed_allocation_kind_is_not_silently_accepted() -> None:
    baseline = proposed(60).model_copy(update={"kind": "BASELINE"})
    result = validate(mini(), [baseline])
    assert "UNEXPECTED_ALLOCATION" in codes(result)


# --- B2: petak P-1 agar semua-nol tidak lolos -------------------------------------------------


def test_b2_01_demand_6_is_met_only_at_opening_60() -> None:
    snap = mini(demand_min=Measured(value=60))
    assert validate(snap, [proposed(60)]).status == "VALID"
    assert codes(validate(snap, [proposed(50)])) == ["DEMAND_UNMET"]


def test_b2_03_all_zero_candidate_is_rejected_even_though_load_is_far_below_capacity() -> None:
    result = validate(mini(demand_min=Measured(value=60)), [proposed(0)])
    (v,) = result.violations
    assert v.code == "DEMAND_UNMET"
    assert v.parcel_id == "P-1"
    assert (v.value, v.threshold) == (Decimal("0"), Decimal("60"))


def test_harvest_cap_is_a_hard_upper_bound() -> None:
    snap = mini(demand_min=Measured(value=0), demand_max=30)
    assert validate(snap, [proposed(30)]).status == "VALID"
    assert codes(validate(snap, [proposed(40)])) == ["DEMAND_EXCEEDS_CAP"]


def test_missing_demand_is_insufficient_data_not_zero_demand() -> None:
    snap = mini(demand_min=Measured(value=None, missing_reason="NOT_SURVEYED"))
    result = validate(snap, [proposed(60)])
    assert result.status == "UNAVAILABLE"
    assert codes(result) == ["INSUFFICIENT_DATA"]


# --- Bukti ikat ke masukan dan kandidat ------------------------------------------------------


def test_result_carries_hashes_of_what_was_checked() -> None:
    snap, cand = mini(), [proposed(60)]
    result = validate(snap, cand)
    assert result.input_snapshot_hash == snapshot_hash(snap)
    assert result.candidate_hash == candidate_hash(cand)
    assert result.validator_version


# --- Triase masukan bersama (dipakai validator, solver dan metrik) ----------------------------


def test_input_blocker_is_none_for_a_processable_snapshot() -> None:
    assert input_blocker(mini()) is None


def test_input_blocker_reports_model_invalid_for_snapshot_without_gates_or_slots() -> None:
    for snapshot in (mini(gates=False), mini(slots=False)):
        blocker = input_blocker(snapshot)
        assert blocker is not None
        assert blocker.reason == "MODEL_INVALID"
        assert [v.code for v in blocker.violations] == ["MODEL_INVALID"]


def test_input_blocker_prefers_invalid_capacity_over_missing_data() -> None:
    missing_flow = Measured(value=None, missing_reason="NOT_REPORTED")
    blocker = input_blocker(mini(capacity=Measured(value=0), base_flow=missing_flow))
    assert blocker is not None
    assert blocker.reason == "INVALID_CAPACITY"
    assert {v.code for v in blocker.violations} == {"INVALID_CAPACITY", "INSUFFICIENT_DATA"}


def test_input_blocker_reports_insufficient_data_for_missing_value() -> None:
    blocker = input_blocker(mini(capacity=MissingCapacity))
    assert blocker is not None
    assert blocker.reason == "INSUFFICIENT_DATA"
