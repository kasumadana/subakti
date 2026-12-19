"""Tipe data murni modul perencanaan: snapshot beku masukan dan kandidat keluaran.

Semua besaran bilangan bulat dalam skala tetap dan satuan model yang dinyatakan snapshot
(`unit_basis`). Nilai kosong selalu `Measured(value=None, missing_reason=...)`, tidak pernah 0.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator
from pydantic.alias_generators import to_camel

AllocationKind = Literal["ACTUAL", "BASELINE", "PROPOSED", "APPROVED"]

ViolationCode = Literal[
    "CAPACITY_EXCEEDED",
    "GRID_VIOLATION",
    "RANGE_VIOLATION",
    "LOCK_VIOLATION",
    "LOCK_FLAG_MISMATCH",
    "BLOCKED_GATE_VIOLATION",
    "ACTUAL_OFF_GRID",
    "DEMAND_UNMET",
    "DEMAND_EXCEEDS_CAP",
    "MISSING_ALLOCATION",
    "DUPLICATE_ALLOCATION",
    "UNEXPECTED_ALLOCATION",
    "INSUFFICIENT_DATA",
    "INVALID_CAPACITY",
    "MODEL_INVALID",
]


class FrozenModel(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        alias_generator=to_camel,
        populate_by_name=True,
    )


def _require_null_iff_reason(value: object | None, reason: str | None, reason_field: str) -> None:
    """Nilai kosong wajib beralasan, dan alasan hanya boleh ada bila nilai kosong."""
    if (value is None) == (reason is None):
        raise ValueError(f"value kosong wajib {reason_field}, dan sebaliknya")


def _require_unique(label: str, keys: Iterable[object]) -> None:
    seen = list(keys)
    if len(set(seen)) != len(seen):
        raise ValueError(f"{label} harus unik")


def _require_non_negative(label: str, values: Iterable[int | None]) -> None:
    """Besaran fisik tidak boleh negatif. `None` (kosong atau tanpa batas) bukan negatif."""
    if any(v is not None and v < 0 for v in values):
        raise ValueError(f"{label} tidak boleh negatif")


class Measured(FrozenModel):
    """Nilai terukur atau kosong beralasan. `value=None` bukan 0 dan bukan tak terbatas."""

    value: int | None = None
    missing_reason: str | None = None

    @model_validator(mode="after")
    def _null_iff_reason(self) -> Self:
        _require_null_iff_reason(self.value, self.missing_reason, "missing_reason")
        return self


class Zone(FrozenModel):
    id: str
    capacity: Measured
    base_flow: tuple[Measured, ...]

    @model_validator(mode="after")
    def _non_negative(self) -> Self:
        _require_non_negative(f"base_flow zona {self.id}", (f.value for f in self.base_flow))
        return self


class Gate(FrozenModel):
    id: str
    zone_id: str
    max_discharge: Measured

    @model_validator(mode="after")
    def _non_negative(self) -> Self:
        _require_non_negative(f"max_discharge pintu {self.id}", (self.max_discharge.value,))
        return self


class GateSlotState(FrozenModel):
    """Status pintu pada satu slot: aktual hasil observasi, hambatan dan kunci koordinator."""

    gate_id: str
    slot_index: int
    actual_opening: int | None = None
    blocked: bool = False
    lock: int | None = None
    baseline_opening: int | None = None


class Parcel(FrozenModel):
    """Petak yang menerima seluruh rilis `gate_id` (asumsi MVP, tanpa kehilangan dan tanpa tunda).

    `demand_max` per slot: `None` berarti tidak ada batas atas yang dinyatakan (bukan data hilang).
    """

    id: str
    gate_id: str
    demand_min: tuple[Measured, ...]
    demand_max: tuple[int | None, ...]

    @model_validator(mode="after")
    def _non_negative(self) -> Self:
        _require_non_negative(f"demand_min petak {self.id}", (d.value for d in self.demand_min))
        _require_non_negative(f"demand_max petak {self.id}", self.demand_max)
        return self


class Cluster(FrozenModel):
    """Klaster usaha di hilir. `unit_ids=None` berarti hanya agregat yang diketahui."""

    id: str
    zone_id: str
    unit_ids: tuple[str, ...] | None = None


class FrozenSnapshot(FrozenModel):
    snapshot_id: str
    unit_basis: Literal["SYNTHETIC_MODEL"] = "SYNTHETIC_MODEL"
    slot_starts: tuple[AwareDatetime, ...]
    zones: tuple[Zone, ...]
    gates: tuple[Gate, ...]
    gate_states: tuple[GateSlotState, ...]
    parcels: tuple[Parcel, ...] = ()
    clusters: tuple[Cluster, ...] = ()

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        n = len(self.slot_starts)
        zone_ids = {z.id for z in self.zones}
        gate_ids = {g.id for g in self.gates}
        _require_unique("slot_starts", self.slot_starts)
        _require_unique("ID zona", (z.id for z in self.zones))
        _require_unique("ID pintu", (g.id for g in self.gates))
        _require_unique("ID petak", (p.id for p in self.parcels))
        _require_unique("ID klaster", (c.id for c in self.clusters))
        for zone in self.zones:
            if len(zone.base_flow) != n:
                raise ValueError(f"base_flow zona {zone.id} harus sepanjang jumlah slot")
        for gate in self.gates:
            if gate.zone_id not in zone_ids:
                raise ValueError(f"pintu {gate.id} merujuk zona tak dikenal {gate.zone_id}")
        keys = [(s.gate_id, s.slot_index) for s in self.gate_states]
        if len(set(keys)) != len(keys):
            raise ValueError("status pintu per slot tidak boleh ganda")
        for state in self.gate_states:
            if state.gate_id not in gate_ids or not 0 <= state.slot_index < n:
                raise ValueError(f"status pintu merujuk objek/slot tak dikenal: {state.gate_id}")
        for cluster in self.clusters:
            if cluster.zone_id not in zone_ids:
                raise ValueError(f"klaster {cluster.id} merujuk zona tak dikenal")
        for parcel in self.parcels:
            if parcel.gate_id not in gate_ids:
                raise ValueError(f"petak {parcel.id} merujuk pintu tak dikenal {parcel.gate_id}")
            if len(parcel.demand_min) != n or len(parcel.demand_max) != n:
                raise ValueError(f"kebutuhan petak {parcel.id} harus sepanjang jumlah slot")
        return self


class Allocation(FrozenModel):
    kind: AllocationKind
    gate_id: str
    slot_start: AwareDatetime
    opening_pct: int
    is_locked: bool


class Violation(FrozenModel):
    """Pelanggaran yang dapat dijelaskan: kode, objek, slot, nilai, ambang dan satuan."""

    code: ViolationCode
    gate_id: str | None = None
    zone_id: str | None = None
    parcel_id: str | None = None
    slot_start: AwareDatetime | None = None
    value: Decimal | None = None
    threshold: Decimal | None = None
    unit: str | None = None


class ValidationResult(FrozenModel):
    """`UNAVAILABLE` berarti pemeriksa tidak dapat menilai (data kurang atau model tidak sah)."""

    status: Literal["VALID", "INVALID", "UNAVAILABLE"]
    violations: tuple[Violation, ...]
    validator_version: str
    input_snapshot_hash: str
    candidate_hash: str


class MetricValue(FrozenModel):
    """Metrik yang boleh tidak tersedia. Nilai kosong selalu beralasan dan bukan 0."""

    value: Decimal | None = None
    unavailable_reason: str | None = None

    @model_validator(mode="after")
    def _null_iff_reason(self) -> Self:
        _require_null_iff_reason(self.value, self.unavailable_reason, "unavailable_reason")
        return self


class ZonePeak(FrozenModel):
    """Beban puncak zona, persen kapasitas (4 desimal). Bukan probabilitas banjir."""

    zone_id: str
    baseline_pct: Decimal
    proposed_pct: Decimal
    delta_points: Decimal


class ParcelFulfilment(FrozenModel):
    """Pemenuhan akumulasi horizon: `min(1, diterima/kebutuhan)` dan kelebihan terpisah."""

    parcel_id: str
    baseline_ratio: Decimal
    proposed_ratio: Decimal
    baseline_excess: Decimal
    proposed_excess: Decimal


class ImpactMetrics(FrozenModel):
    status: Literal["AVAILABLE", "UNAVAILABLE"]
    reason: str | None = None
    definition_version: str
    baseline_ref: str
    input_snapshot_hash: str
    zone_peaks: tuple[ZonePeak, ...] = ()
    parcel_fulfilment: tuple[ParcelFulfilment, ...] = ()
    excluded_zero_demand_parcels: tuple[str, ...] = ()
    underserved_baseline: tuple[str, ...] = ()
    underserved_proposed: tuple[str, ...] = ()
    jain_baseline: MetricValue
    jain_proposed: MetricValue
    exposed_units_baseline: MetricValue
    exposed_units_proposed: MetricValue


SolveStatus = Literal["OPTIMAL", "FEASIBLE", "INFEASIBLE", "MODEL_INVALID", "UNKNOWN", "NOT_RUN"]

SolveReason = Literal[
    "INSUFFICIENT_DATA",
    "INVALID_CAPACITY",
    "ACTUAL_OFF_GRID",
    "MODEL_INVALID",
    "INFEASIBLE_CAPACITY",
    "INFEASIBLE_LOCK_CONFLICT",
    "INFEASIBLE_BLOCKED_GATE",
    "INFEASIBLE_CONSTRAINTS_CONFLICT",
    "INFEASIBLE_DEMAND_VS_CAPACITY",
    "TIME_LIMIT",
]


class SolveResult(FrozenModel):
    """Keluaran solver. `allocations` hanya terisi bila status OPTIMAL atau FEASIBLE.

    `NOT_RUN` berarti solver tidak dijalankan karena masukan belum layak diproses, dan bukan bukti
    bahwa masalahnya tidak layak. Kandidat tetap wajib diperiksa `validator` sebelum diajukan.
    """

    status: SolveStatus
    reason: SolveReason | None = None
    allocations: tuple[Allocation, ...] = ()
    objective_value: int | None = None
    ortools_version: str
    num_workers: int
    time_limit_sec: float
    random_seed: int
    change_weight: int
    margin_weight: int


def digest(payload: object) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _instant(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def snapshot_hash(snapshot: FrozenSnapshot) -> str:
    """Hash kanonis masukan beku. Menjadi `input_snapshot_hash` pada revisi jadwal."""
    return digest(snapshot.model_dump(mode="json", by_alias=True))


def candidate_hash(allocations: Iterable[Allocation]) -> str:
    """Hash kanonis kandidat: urut `(kind, gate_id, slot_start, opening_pct, is_locked)`.

    A2 menghitung ulang dengan rumus yang sama dari baris `schedule_allocations`.
    """
    rows = sorted(
        (a.kind, a.gate_id, _instant(a.slot_start), a.opening_pct, a.is_locked) for a in allocations
    )
    return digest(rows)
