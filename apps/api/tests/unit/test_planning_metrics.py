"""Metrik dampak: beban puncak, pemenuhan, Jain dan eksposur. Definisi MODEL.md, angka AI-01 §3."""

from __future__ import annotations

from decimal import Decimal

import pytest
from conftest import S1, mini, proposed

from subakti_api.planning.contracts import Allocation, Cluster, Measured, Parcel
from subakti_api.planning.metrics import METRIC_DEFINITION_VERSION, compare_impact, jain_index


def baseline(opening: int) -> Allocation:
    return proposed(opening).model_copy(update={"kind": "BASELINE"})


def compare(snap, base, prop, **kw):
    return compare_impact(snap, base, snap, prop, baseline_ref="KEEP_INITIAL_40", **kw)


# --- Indeks Jain (C06) -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("vector", "expected"),
    [([1, 1], "1"), ([1, 0], "0.5"), ([Decimal("0.5"), Decimal("0.5")], "1"), ([1], "1")],
)
def test_jain_matches_hand_computed_vectors(vector: list, expected: str) -> None:
    result = jain_index(vector)
    assert result.value == Decimal(expected)
    assert result.unavailable_reason is None


def test_jain_of_empty_population_is_unavailable_not_zero_or_one() -> None:
    result = jain_index([])
    assert result.value is None
    assert result.unavailable_reason == "EMPTY_POPULATION"


def test_jain_with_zero_denominator_is_unavailable_not_zero() -> None:
    result = jain_index([0, 0])
    assert result.value is None
    assert result.unavailable_reason == "ZERO_DENOMINATOR"


# --- Perbandingan B2 -------------------------------------------------------------------------


def test_b2_comparison_peak_load_rises_20_points_and_fulfilment_goes_to_one() -> None:
    snap = mini(demand_min=Measured(value=60))
    m = compare(snap, [baseline(40)], [proposed(60)])
    assert m.status == "AVAILABLE"
    assert m.definition_version == METRIC_DEFINITION_VERSION
    assert m.baseline_ref == "KEEP_INITIAL_40"
    (peak,) = m.zone_peaks
    assert (peak.baseline_pct, peak.proposed_pct, peak.delta_points) == (
        Decimal("80"),
        Decimal("100"),
        Decimal("20"),
    )
    (parcel,) = m.parcel_fulfilment
    assert parcel.baseline_ratio == Decimal("0.6667")
    assert parcel.proposed_ratio == Decimal("1")
    assert parcel.baseline_excess == parcel.proposed_excess == Decimal("0")
    assert m.underserved_baseline == ("P-1",)
    assert m.underserved_proposed == ()


def test_single_parcel_jain_is_one_so_adequacy_must_be_shown_beside_it() -> None:
    snap = mini(demand_min=Measured(value=60))
    m = compare(snap, [baseline(40)], [proposed(60)])
    assert m.jain_baseline.value == Decimal("1")
    assert m.underserved_baseline == ("P-1",)


def test_excess_is_reported_separately_and_ratio_is_capped_at_one() -> None:
    snap = mini(demand_min=Measured(value=40))
    m = compare(snap, [baseline(40)], [proposed(100)])
    (parcel,) = m.parcel_fulfilment
    assert parcel.proposed_ratio == Decimal("1")
    assert parcel.proposed_excess == Decimal("60")


def test_zero_demand_parcel_is_excluded_from_jain_population_and_listed() -> None:
    snap = mini(demand_min=Measured(value=0))
    m = compare(snap, [baseline(40)], [proposed(60)])
    assert m.parcel_fulfilment == ()
    assert m.excluded_zero_demand_parcels == ("P-1",)
    assert m.jain_baseline.value is None
    assert m.jain_baseline.unavailable_reason == "EMPTY_POPULATION"


def test_parcels_fed_by_one_gate_share_ratio_so_fairness_is_one_but_both_underserved() -> None:
    snap = mini(demand_min=Measured(value=60))
    second = Parcel(
        id="P-2",
        gate_id="G-1",
        demand_min=(Measured(value=60),),
        demand_max=(None,),
    )
    snap = snap.model_copy(update={"parcels": (*snap.parcels, second)})
    # Dengan satu pintu kedua petak menerima rilis sama. Pemerataan 1, kecukupan 4/6 keduanya.
    m = compare(snap, [baseline(40)], [proposed(60)])
    assert m.jain_baseline.value == Decimal("1")
    assert m.underserved_baseline == ("P-1", "P-2")


# --- Perbandingan tidak sah ------------------------------------------------------------------


def test_comparison_across_different_assumptions_is_rejected() -> None:
    a = mini(base_flow=Measured(value=40))
    b = mini(base_flow=Measured(value=30))
    m = compare_impact(a, [baseline(40)], b, [proposed(60)], baseline_ref="KEEP_INITIAL_40")
    assert m.status == "UNAVAILABLE"
    assert m.reason == "ASSUMPTION_MISMATCH"
    assert m.zone_peaks == ()


def test_incomplete_side_is_rejected_not_treated_as_zero() -> None:
    snap = mini()
    assert compare(snap, [], [proposed(60)]).reason == "BASELINE_INCOMPLETE"
    assert compare(snap, [baseline(40)], []).reason == "PROPOSED_INCOMPLETE"


def test_missing_input_data_makes_metrics_unavailable() -> None:
    snap = mini(capacity=Measured(value=None, missing_reason="NOT_REPORTED"))
    m = compare(snap, [baseline(40)], [proposed(60)])
    assert (m.status, m.reason) == ("UNAVAILABLE", "INSUFFICIENT_DATA")


# --- Eksposur klaster (C06): unit unik, bukan jumlah klaster ----------------------------------


def with_clusters(snap, *clusters: Cluster):
    return snap.model_copy(update={"clusters": clusters})


def test_overlapping_clusters_are_deduplicated_by_unit_id() -> None:
    snap = with_clusters(
        mini(),
        Cluster(id="K-1", zone_id="Z-HILIR", unit_ids=("u1", "u2", "u3")),
        Cluster(id="K-2", zone_id="Z-HILIR", unit_ids=("u3", "u4")),
    )
    # Bukaan 70 melebihi kapasitas (beban 110%). Bukaan 40 tidak (beban 80%).
    m = compare(snap, [baseline(70)], [proposed(40)])
    assert m.exposed_units_baseline.value == Decimal("4")
    assert m.exposed_units_proposed.value == Decimal("0")


def test_aggregate_only_cluster_blocks_exposure_figure_instead_of_guessing() -> None:
    snap = with_clusters(mini(), Cluster(id="K-1", zone_id="Z-HILIR", unit_ids=None))
    m = compare(snap, [baseline(70)], [proposed(40)])
    assert m.exposed_units_baseline.value is None
    assert m.exposed_units_baseline.unavailable_reason == "CLUSTER_UNITS_UNKNOWN"
    # Tidak ada klaster yang terpapar di sisi usulan, jadi 0 sah dan bukan tebakan.
    assert m.exposed_units_proposed.value == Decimal("0")


def test_exposure_threshold_is_a_named_parameter() -> None:
    snap = with_clusters(mini(), Cluster(id="K-1", zone_id="Z-HILIR", unit_ids=("u1",)))
    m = compare(snap, [baseline(40)], [proposed(60)], exposure_threshold_pct=Decimal("90"))
    assert m.exposed_units_baseline.value == Decimal("0")  # 80% <= 90%
    assert m.exposed_units_proposed.value == Decimal("1")  # 100% > 90%


def test_allocation_helper_uses_the_shared_slot() -> None:
    assert proposed(60).slot_start == S1


def test_load_exactly_at_threshold_is_not_exposure() -> None:
    snap = with_clusters(mini(), Cluster(id="K-1", zone_id="Z-HILIR", unit_ids=("u1",)))
    m = compare(snap, [baseline(60)], [proposed(60)])  # beban 100% = kapasitas, bukan melebihi
    assert m.exposed_units_baseline.value == Decimal("0")
    assert m.exposed_units_proposed.value == Decimal("0")


def test_snapshot_without_slots_or_gates_is_model_invalid_not_a_crash() -> None:
    for snap in (mini(slots=False), mini(gates=False)):
        m = compare(snap, [], [])
        assert (m.status, m.reason) == ("UNAVAILABLE", "MODEL_INVALID")
        assert m.zone_peaks == ()
