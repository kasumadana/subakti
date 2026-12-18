"""Tipe murni planning: nilai kosong wajib beralasan, snapshot beku, hash kanonis."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from subakti_api.planning.contracts import (
    Allocation,
    Cluster,
    FrozenSnapshot,
    Gate,
    GateSlotState,
    Measured,
    Parcel,
    Zone,
    candidate_hash,
    snapshot_hash,
)

WITA = timezone(timedelta(hours=8))
S1 = datetime(2026, 12, 15, 16, 0, tzinfo=WITA)


def mini_snapshot(**overrides) -> FrozenSnapshot:
    """Kasus mini AI-01: satu zona, satu pintu, satu slot. Skala 10, satuan model."""
    data = {
        "snapshot_id": "mini-1",
        "slot_starts": (S1,),
        "zones": (
            Zone(
                id="Z-HILIR",
                capacity=Measured(value=100),
                base_flow=(Measured(value=40),),
            ),
        ),
        "gates": (Gate(id="G-1", zone_id="Z-HILIR", max_discharge=Measured(value=100)),),
        "gate_states": (GateSlotState(gate_id="G-1", slot_index=0),),
        "parcels": (),
    }
    data.update(overrides)
    return FrozenSnapshot(**data)


def test_measured_with_value_needs_no_reason() -> None:
    assert Measured(value=0).value == 0


def test_measured_null_without_reason_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Measured(value=None)


def test_measured_value_with_reason_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Measured(value=5, missing_reason="SENSOR_DOWN")


def test_measured_null_with_reason_is_kept_as_missing_not_zero() -> None:
    m = Measured(value=None, missing_reason="SENSOR_DOWN")
    assert m.value is None
    assert m.missing_reason == "SENSOR_DOWN"


def test_snapshot_is_frozen() -> None:
    snap = mini_snapshot()
    with pytest.raises(ValidationError):
        snap.snapshot_id = "other"  # type: ignore[misc]


def test_snapshot_rejects_naive_slot_start() -> None:
    with pytest.raises(ValidationError):
        mini_snapshot(slot_starts=(datetime(2026, 12, 15, 16, 0),))


def test_snapshot_rejects_base_flow_length_different_from_slot_count() -> None:
    zone = Zone(id="Z-HILIR", capacity=Measured(value=100), base_flow=())
    with pytest.raises(ValidationError):
        mini_snapshot(zones=(zone,))


def test_snapshot_rejects_gate_pointing_to_unknown_zone() -> None:
    with pytest.raises(ValidationError):
        mini_snapshot(gates=(Gate(id="G-1", zone_id="NOPE", max_discharge=Measured(value=100)),))


def test_snapshot_hash_is_stable_and_prefixed() -> None:
    a, b = mini_snapshot(), mini_snapshot()
    assert snapshot_hash(a) == snapshot_hash(b)
    assert snapshot_hash(a).startswith("sha256:")


def test_snapshot_hash_changes_when_an_input_changes() -> None:
    changed = mini_snapshot(
        zones=(Zone(id="Z-HILIR", capacity=Measured(value=90), base_flow=(Measured(value=40),)),)
    )
    assert snapshot_hash(changed) != snapshot_hash(mini_snapshot())


def alloc(gate: str, opening: int, *, locked: bool = False, kind: str = "PROPOSED") -> Allocation:
    return Allocation(kind=kind, gate_id=gate, slot_start=S1, opening_pct=opening, is_locked=locked)


def test_candidate_hash_ignores_allocation_order() -> None:
    a = [alloc("G-1", 60), alloc("G-2", 30)]
    assert candidate_hash(a) == candidate_hash(list(reversed(a)))


def test_candidate_hash_changes_with_opening_lock_and_kind() -> None:
    base = candidate_hash([alloc("G-1", 60)])
    assert candidate_hash([alloc("G-1", 50)]) != base
    assert candidate_hash([alloc("G-1", 60, locked=True)]) != base
    assert candidate_hash([alloc("G-1", 60, kind="BASELINE")]) != base


def test_candidate_hash_is_the_same_for_equal_instants_in_different_offsets() -> None:
    utc = S1.astimezone(UTC)
    a = Allocation(kind="PROPOSED", gate_id="G-1", slot_start=utc, opening_pct=60, is_locked=False)
    assert candidate_hash([a]) == candidate_hash([alloc("G-1", 60)])


def test_snapshot_rejects_gate_state_with_unknown_gate_or_slot_out_of_range() -> None:
    with pytest.raises(ValidationError):
        mini_snapshot(gate_states=(GateSlotState(gate_id="NOPE", slot_index=0),))
    with pytest.raises(ValidationError):
        mini_snapshot(gate_states=(GateSlotState(gate_id="G-1", slot_index=1),))


def test_snapshot_rejects_parcel_with_unknown_gate_or_wrong_demand_length() -> None:
    with pytest.raises(ValidationError):
        mini_snapshot(
            parcels=(
                Parcel(
                    id="P-1", gate_id="NOPE", demand_min=(Measured(value=0),), demand_max=(None,)
                ),
            )
        )
    with pytest.raises(ValidationError):
        mini_snapshot(parcels=(Parcel(id="P-1", gate_id="G-1", demand_min=(), demand_max=(None,)),))


def test_snapshot_rejects_duplicate_ids_and_duplicate_gate_state() -> None:
    zone = Zone(id="Z-HILIR", capacity=Measured(value=100), base_flow=(Measured(value=40),))
    with pytest.raises(ValidationError):
        mini_snapshot(zones=(zone, zone))
    state = GateSlotState(gate_id="G-1", slot_index=0)
    with pytest.raises(ValidationError):
        mini_snapshot(gate_states=(state, state))


def test_snapshot_rejects_cluster_with_unknown_zone() -> None:
    with pytest.raises(ValidationError):
        mini_snapshot(clusters=(Cluster(id="K-1", zone_id="NOPE"),))


def test_snapshot_rejects_duplicate_slot_starts_including_equal_instants_in_other_offsets() -> None:
    with pytest.raises(ValidationError):
        mini_snapshot(
            slot_starts=(S1, S1),
            zones=(
                Zone(
                    id="Z-HILIR",
                    capacity=Measured(value=100),
                    base_flow=(Measured(value=40),) * 2,
                ),
            ),
        )
    with pytest.raises(ValidationError):
        mini_snapshot(
            slot_starts=(S1, S1.astimezone(UTC)),
            zones=(
                Zone(
                    id="Z-HILIR",
                    capacity=Measured(value=100),
                    base_flow=(Measured(value=40),) * 2,
                ),
            ),
        )


def test_snapshot_rejects_duplicate_cluster_ids() -> None:
    cluster = Cluster(id="K-1", zone_id="Z-HILIR", unit_ids=("U-1",))
    with pytest.raises(ValidationError):
        mini_snapshot(clusters=(cluster, cluster))


def test_zone_rejects_negative_base_flow_but_keeps_zero_and_missing() -> None:
    with pytest.raises(ValidationError):
        Zone(id="Z", capacity=Measured(value=100), base_flow=(Measured(value=-1),))
    zone = Zone(
        id="Z",
        capacity=Measured(value=100),
        base_flow=(Measured(value=0), Measured(value=None, missing_reason="NOT_REPORTED")),
    )
    assert zone.base_flow[0].value == 0


def test_gate_rejects_negative_max_discharge_but_keeps_zero() -> None:
    with pytest.raises(ValidationError):
        Gate(id="G-1", zone_id="Z-HILIR", max_discharge=Measured(value=-1))
    assert (
        Gate(id="G-1", zone_id="Z-HILIR", max_discharge=Measured(value=0)).max_discharge.value == 0
    )


def test_parcel_rejects_negative_demand_but_keeps_zero_and_open_ended_max() -> None:
    with pytest.raises(ValidationError):
        Parcel(id="P-1", gate_id="G-1", demand_min=(Measured(value=-1),), demand_max=(None,))
    with pytest.raises(ValidationError):
        Parcel(id="P-1", gate_id="G-1", demand_min=(Measured(value=0),), demand_max=(-1,))
    parcel = Parcel(id="P-1", gate_id="G-1", demand_min=(Measured(value=0),), demand_max=(None,))
    assert parcel.demand_max == (None,)
