"""Metrik dampak pasangan awal/usulan (definisi `docs/contracts/MODEL.md`).

Versi definisi dikirim bersama nilai. Perbandingan hanya sah bila kedua sisi memakai masukan beku
yang sama (hash sama). Pembanding bernama lewat `baseline_ref`. Nilai yang tidak dapat dihitung
dikirim kosong beserta alasan, tidak pernah 0. Bobot, populasi dan ambang eksposur masih asumsi
sampai C06 disepakati.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from fractions import Fraction

from subakti_api.planning.contracts import (
    Allocation,
    FrozenSnapshot,
    ImpactMetrics,
    MetricValue,
    ParcelFulfilment,
    ZonePeak,
    snapshot_hash,
)
from subakti_api.planning.validator import input_blocker

METRIC_DEFINITION_VERSION = "metrics-0.1.0"
_Q = Decimal("0.0001")


def dec4(value: Fraction | int) -> Decimal:
    frac = Fraction(value)
    return (Decimal(frac.numerator) / Decimal(frac.denominator)).quantize(_Q)


def _ok(value: Fraction | int) -> MetricValue:
    return MetricValue(value=dec4(value))


def _na(reason: str) -> MetricValue:
    return MetricValue(unavailable_reason=reason)


def jain_index(values: Iterable[Fraction | Decimal | int]) -> MetricValue:
    """`J = (sum d)^2 / (n * sum d^2)`. Kosong atau penyebut nol: tidak tersedia, bukan 0 atau 1."""
    d = [Fraction(str(v)) if isinstance(v, Decimal) else Fraction(v) for v in values]
    if not d:
        return _na("EMPTY_POPULATION")
    denominator = len(d) * sum(x * x for x in d)
    if denominator == 0:
        return _na("ZERO_DENOMINATOR")
    return _ok(sum(d) ** 2 / denominator)


def _unavailable(snapshot: FrozenSnapshot, baseline_ref: str, reason: str) -> ImpactMetrics:
    return ImpactMetrics(
        status="UNAVAILABLE",
        reason=reason,
        definition_version=METRIC_DEFINITION_VERSION,
        baseline_ref=baseline_ref,
        input_snapshot_hash=snapshot_hash(snapshot),
        jain_baseline=_na(reason),
        jain_proposed=_na(reason),
        exposed_units_baseline=_na(reason),
        exposed_units_proposed=_na(reason),
    )


def _openings(
    snapshot: FrozenSnapshot, allocations: Sequence[Allocation], kind: str
) -> dict[tuple[str, int], int] | None:
    """Satu bukaan per (pintu, slot) bertipe `kind`, atau None bila tidak lengkap."""
    index = {slot: i for i, slot in enumerate(snapshot.slot_starts)}
    got: dict[tuple[str, int], int] = {}
    for a in allocations:
        slot = index.get(a.slot_start)
        if a.kind != kind or slot is None:
            return None
        key = (a.gate_id, slot)
        if key in got:
            return None
        got[key] = a.opening_pct
    expected = {(g.id, t) for g in snapshot.gates for t in range(len(snapshot.slot_starts))}
    return got if set(got) == expected else None


def gate_releases(
    snapshot: FrozenSnapshot, openings: Mapping[tuple[str, int], int]
) -> dict[tuple[str, int], Fraction]:
    """Rilis per (pintu, slot) dalam satuan model: `debit_maks * bukaan / 100`."""
    return {
        (g.id, t): Fraction(g.max_discharge.value or 0) * openings[(g.id, t)] / 100
        for g in snapshot.gates
        for t in range(len(snapshot.slot_starts))
    }


def zone_loads(
    snapshot: FrozenSnapshot, releases: Mapping[tuple[str, int], Fraction]
) -> dict[tuple[str, int], Fraction]:
    """Beban per (zona, slot): aliran dasar ditambah rilis semua pintu penyuplai zona."""
    return {
        (zone.id, t): Fraction(zone.base_flow[t].value or 0)
        + sum(releases[(g.id, t)] for g in snapshot.gates if g.zone_id == zone.id)
        for zone in snapshot.zones
        for t in range(len(snapshot.slot_starts))
    }


class _Side:
    """Hasil hitung satu sisi (awal atau usulan) dari bukaan yang lengkap."""

    def __init__(self, snapshot: FrozenSnapshot, openings: dict[tuple[str, int], int]) -> None:
        slots = range(len(snapshot.slot_starts))
        releases = gate_releases(snapshot, openings)
        loads = zone_loads(snapshot, releases)
        self.peak: dict[str, Fraction] = {
            z.id: max(100 * loads[(z.id, t)] / Fraction(z.capacity.value or 0) for t in slots)
            for z in snapshot.zones
        }
        self.received: dict[str, Fraction] = {
            p.id: sum(releases[(p.gate_id, t)] for t in slots) for p in snapshot.parcels
        }


def compare_impact(
    baseline_snapshot: FrozenSnapshot,
    baseline: Sequence[Allocation],
    proposed_snapshot: FrozenSnapshot,
    proposed: Sequence[Allocation],
    *,
    baseline_ref: str,
    exposure_threshold_pct: Decimal = Decimal(100),
) -> ImpactMetrics:
    """Bandingkan pembanding bernama dengan usulan pada masukan beku yang sama."""
    snap = proposed_snapshot
    if snapshot_hash(baseline_snapshot) != snapshot_hash(proposed_snapshot):
        return _unavailable(snap, baseline_ref, "ASSUMPTION_MISMATCH")
    blocker = input_blocker(snap)
    if blocker is not None:
        return _unavailable(snap, baseline_ref, blocker.reason)
    base_open = _openings(snap, baseline, "BASELINE")
    if base_open is None:
        return _unavailable(snap, baseline_ref, "BASELINE_INCOMPLETE")
    prop_open = _openings(snap, proposed, "PROPOSED")
    if prop_open is None:
        return _unavailable(snap, baseline_ref, "PROPOSED_INCOMPLETE")

    before, after = _Side(snap, base_open), _Side(snap, prop_open)

    peaks = tuple(
        ZonePeak(
            zone_id=z.id,
            baseline_pct=dec4(before.peak[z.id]),
            proposed_pct=dec4(after.peak[z.id]),
            delta_points=dec4(after.peak[z.id] - before.peak[z.id]),
        )
        for z in snap.zones
    )

    demand = {p.id: Fraction(sum(m.value or 0 for m in p.demand_min)) for p in snap.parcels}
    included = [p.id for p in snap.parcels if demand[p.id] > 0]
    excluded = tuple(p.id for p in snap.parcels if demand[p.id] == 0)

    def ratio(side: _Side, pid: str) -> Fraction:
        return min(Fraction(1), side.received[pid] / demand[pid])

    def excess(side: _Side, pid: str) -> Fraction:
        return max(Fraction(0), side.received[pid] - demand[pid])

    fulfilment = tuple(
        ParcelFulfilment(
            parcel_id=pid,
            baseline_ratio=dec4(ratio(before, pid)),
            proposed_ratio=dec4(ratio(after, pid)),
            baseline_excess=dec4(excess(before, pid)),
            proposed_excess=dec4(excess(after, pid)),
        )
        for pid in included
    )

    threshold = Fraction(str(exposure_threshold_pct))

    def exposure(side: _Side) -> MetricValue:
        hot = {zid for zid, pct in side.peak.items() if pct > threshold}
        exposed = [c for c in snap.clusters if c.zone_id in hot]
        if any(c.unit_ids is None for c in exposed):
            return _na("CLUSTER_UNITS_UNKNOWN")
        return _ok(len({u for c in exposed for u in (c.unit_ids or ())}))

    return ImpactMetrics(
        status="AVAILABLE",
        definition_version=METRIC_DEFINITION_VERSION,
        baseline_ref=baseline_ref,
        input_snapshot_hash=snapshot_hash(snap),
        zone_peaks=peaks,
        parcel_fulfilment=fulfilment,
        excluded_zero_demand_parcels=excluded,
        underserved_baseline=tuple(p for p in included if ratio(before, p) < 1),
        underserved_proposed=tuple(p for p in included if ratio(after, p) < 1),
        jain_baseline=jain_index(ratio(before, p) for p in included),
        jain_proposed=jain_index(ratio(after, p) for p in included),
        exposed_units_baseline=exposure(before),
        exposed_units_proposed=exposure(after),
    )
