"""Pemeriksa independen kandidat jadwal.

Jalur perhitungan sengaja terpisah dari solver: tidak mengimpor `ortools` maupun `solver`, memakai
aritmetika bilangan bulat/pecahan eksak dan tidak menerima status benar/salah dari pihak lain.
Hanya `contracts` yang dibagi. Semua besaran dalam skala 10 satuan model (`SM_X10`).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from typing import Literal, NamedTuple

from subakti_api.planning.contracts import (
    Allocation,
    FrozenSnapshot,
    ValidationResult,
    Violation,
    candidate_hash,
    snapshot_hash,
)

VALIDATOR_VERSION = "validator-0.1.0"
UNIT = "SM_X10"
GRID_STEP = 10


def _dec(value: Fraction | int) -> Decimal:
    frac = Fraction(value)
    return Decimal(frac.numerator) / Decimal(frac.denominator)


def _finish(
    snapshot: FrozenSnapshot,
    allocations: tuple[Allocation, ...],
    violations: list[Violation],
    *,
    unavailable: bool = False,
) -> ValidationResult:
    if unavailable:
        status = "UNAVAILABLE"
    else:
        status = "INVALID" if violations else "VALID"
    return ValidationResult(
        status=status,
        violations=tuple(violations),
        validator_version=VALIDATOR_VERSION,
        input_snapshot_hash=snapshot_hash(snapshot),
        candidate_hash=candidate_hash(allocations),
    )


def data_problems(snapshot: FrozenSnapshot) -> list[Violation]:
    """Masukan yang membuat penilaian mustahil. Nilai kosong tidak pernah dianggap 0."""
    out: list[Violation] = []
    slots = snapshot.slot_starts
    for zone in snapshot.zones:
        cap = zone.capacity.value
        if cap is None:
            out.append(Violation(code="INSUFFICIENT_DATA", zone_id=zone.id, unit=UNIT))
        elif cap <= 0:
            out.append(
                Violation(
                    code="INVALID_CAPACITY",
                    zone_id=zone.id,
                    value=_dec(cap),
                    threshold=_dec(1),
                    unit=UNIT,
                )
            )
        for index, flow in enumerate(zone.base_flow):
            if flow.value is None:
                out.append(
                    Violation(
                        code="INSUFFICIENT_DATA",
                        zone_id=zone.id,
                        slot_start=slots[index],
                        unit=UNIT,
                    )
                )
    for gate in snapshot.gates:
        if gate.max_discharge.value is None:
            out.append(Violation(code="INSUFFICIENT_DATA", gate_id=gate.id, unit=UNIT))
    for parcel in snapshot.parcels:
        for index, demand in enumerate(parcel.demand_min):
            if demand.value is None:
                out.append(
                    Violation(
                        code="INSUFFICIENT_DATA",
                        parcel_id=parcel.id,
                        slot_start=slots[index],
                        unit=UNIT,
                    )
                )
    for state in snapshot.gate_states:
        if state.blocked and state.actual_opening is None:
            out.append(
                Violation(
                    code="INSUFFICIENT_DATA",
                    gate_id=state.gate_id,
                    slot_start=slots[state.slot_index],
                    unit="PCT",
                )
            )
    return out


class InputBlocker(NamedTuple):
    """Sebab tunggal masukan tak dapat diproses, beserta pelanggaran yang menjelaskannya."""

    reason: Literal["MODEL_INVALID", "INVALID_CAPACITY", "INSUFFICIENT_DATA"]
    violations: tuple[Violation, ...]


def input_blocker(snapshot: FrozenSnapshot) -> InputBlocker | None:
    """Triase masukan bersama validator, solver dan metrik. `None` berarti layak diproses.

    Kapasitas tidak sah didahulukan dari data kosong agar ketiganya menyebut sebab yang sama.
    """
    if not snapshot.gates or not snapshot.slot_starts:
        return InputBlocker("MODEL_INVALID", (Violation(code="MODEL_INVALID"),))
    problems = data_problems(snapshot)
    if not problems:
        return None
    invalid_capacity = any(v.code == "INVALID_CAPACITY" for v in problems)
    return InputBlocker(
        "INVALID_CAPACITY" if invalid_capacity else "INSUFFICIENT_DATA", tuple(problems)
    )


def _on_grid(opening: int) -> bool:
    return 0 <= opening <= 100 and opening % GRID_STEP == 0


def validate(snapshot: FrozenSnapshot, allocations: Iterable[Allocation]) -> ValidationResult:
    """Periksa kandidat terhadap masukan beku. Mengembalikan semua pelanggaran."""
    candidate = tuple(allocations)

    blocker = input_blocker(snapshot)
    if blocker is not None:
        return _finish(snapshot, candidate, list(blocker.violations), unavailable=True)

    violations: list[Violation] = []
    slots = snapshot.slot_starts
    gate_ids = {g.id for g in snapshot.gates}
    slot_set = set(slots)

    # Kelengkapan: tepat satu alokasi PROPOSED per (pintu, slot).
    keyed: dict[tuple[str, datetime], list[Allocation]] = {}
    for alloc in candidate:
        known = alloc.gate_id in gate_ids and alloc.slot_start in slot_set
        if alloc.kind != "PROPOSED" or not known:
            violations.append(
                Violation(
                    code="UNEXPECTED_ALLOCATION", gate_id=alloc.gate_id, slot_start=alloc.slot_start
                )
            )
            continue
        keyed.setdefault((alloc.gate_id, alloc.slot_start), []).append(alloc)

    counts = Counter({key: len(rows) for key, rows in keyed.items()})
    for gate in snapshot.gates:
        for slot in slots:
            n = counts[(gate.id, slot)]
            if n == 0:
                violations.append(
                    Violation(code="MISSING_ALLOCATION", gate_id=gate.id, slot_start=slot)
                )
            elif n > 1:
                violations.append(
                    Violation(code="DUPLICATE_ALLOCATION", gate_id=gate.id, slot_start=slot)
                )

    # Rentang, grid, kunci dan pintu terhambat per pintu per slot.
    states = {(s.gate_id, s.slot_index): s for s in snapshot.gate_states}
    usable: dict[tuple[str, int], int] = {}
    for gate in snapshot.gates:
        for index, slot in enumerate(slots):
            rows = keyed.get((gate.id, slot), [])
            if len(rows) != 1:
                continue
            opening = rows[0].opening_pct
            state = states.get((gate.id, index))
            locked_in_snapshot = state is not None and state.lock is not None
            if rows[0].is_locked != locked_in_snapshot:
                violations.append(
                    Violation(code="LOCK_FLAG_MISMATCH", gate_id=gate.id, slot_start=slot)
                )
            if not 0 <= opening <= 100:
                violations.append(
                    Violation(
                        code="RANGE_VIOLATION",
                        gate_id=gate.id,
                        slot_start=slot,
                        value=_dec(opening),
                        threshold=_dec(100),
                        unit="PCT",
                    )
                )
                continue
            if opening % GRID_STEP:
                violations.append(
                    Violation(
                        code="GRID_VIOLATION",
                        gate_id=gate.id,
                        slot_start=slot,
                        value=_dec(opening),
                        threshold=_dec(GRID_STEP),
                        unit="PCT",
                    )
                )
                continue
            usable[(gate.id, index)] = opening

            if state is None:
                continue
            if state.lock is not None and opening != state.lock:
                violations.append(
                    Violation(
                        code="LOCK_VIOLATION",
                        gate_id=gate.id,
                        slot_start=slot,
                        value=_dec(opening),
                        threshold=_dec(state.lock),
                        unit="PCT",
                    )
                )
            if state.blocked and state.actual_opening is not None:
                if not _on_grid(state.actual_opening):
                    violations.append(
                        Violation(
                            code="ACTUAL_OFF_GRID",
                            gate_id=gate.id,
                            slot_start=slot,
                            value=_dec(state.actual_opening),
                            threshold=_dec(GRID_STEP),
                            unit="PCT",
                        )
                    )
                elif opening != state.actual_opening:
                    violations.append(
                        Violation(
                            code="BLOCKED_GATE_VIOLATION",
                            gate_id=gate.id,
                            slot_start=slot,
                            value=_dec(opening),
                            threshold=_dec(state.actual_opening),
                            unit="PCT",
                        )
                    )

    # Kapasitas zona. Dilewati bila ada pintu penyuplai tanpa bukaan yang dapat dinilai.
    max_discharge = {g.id: g.max_discharge.value for g in snapshot.gates}
    for zone in snapshot.zones:
        feeders = [g.id for g in snapshot.gates if g.zone_id == zone.id]
        for index, slot in enumerate(slots):
            if any((gid, index) not in usable for gid in feeders):
                continue
            load = Fraction(zone.base_flow[index].value or 0) + sum(
                Fraction(max_discharge[gid] or 0) * usable[(gid, index)] / 100 for gid in feeders
            )
            capacity = zone.capacity.value or 0
            if load > capacity:
                violations.append(
                    Violation(
                        code="CAPACITY_EXCEEDED",
                        zone_id=zone.id,
                        slot_start=slot,
                        value=_dec(load),
                        threshold=_dec(capacity),
                        unit=UNIT,
                    )
                )

    # Kebutuhan petak: seluruh rilis pintu penyuplai diterima petak (asumsi MVP).
    for parcel in snapshot.parcels:
        for index, slot in enumerate(slots):
            opening = usable.get((parcel.gate_id, index))
            if opening is None:
                continue
            received = Fraction(max_discharge[parcel.gate_id] or 0) * opening / 100
            minimum = parcel.demand_min[index].value or 0
            if received < minimum:
                violations.append(
                    Violation(
                        code="DEMAND_UNMET",
                        parcel_id=parcel.id,
                        gate_id=parcel.gate_id,
                        slot_start=slot,
                        value=_dec(received),
                        threshold=_dec(minimum),
                        unit=UNIT,
                    )
                )
            cap = parcel.demand_max[index]
            if cap is not None and received > cap:
                violations.append(
                    Violation(
                        code="DEMAND_EXCEEDS_CAP",
                        parcel_id=parcel.id,
                        gate_id=parcel.gate_id,
                        slot_start=slot,
                        value=_dec(received),
                        threshold=_dec(cap),
                        unit=UNIT,
                    )
                )

    return _finish(snapshot, candidate, violations)
