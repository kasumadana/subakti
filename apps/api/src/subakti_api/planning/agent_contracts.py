"""Tipe murni orkestrator agen: tujuan, anggaran alat, jejak dan hasil proses.

Tidak mengimpor `langgraph` maupun `ports`. Semua besaran tetap bilangan bulat atau `Decimal`,
dan nilai kosong tetap `None` (bukan 0).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal, Self

from pydantic import AwareDatetime, model_validator

from subakti_api.planning.contracts import (
    Allocation,
    FrozenModel,
    SolveResult,
    ValidationResult,
    candidate_hash,
    digest,
)

MAX_TOOL_CALLS = 10
MAX_SOLVER_ATTEMPTS = 3
MAX_SOLVER_TIME_LIMIT_SEC = 6.0
# Setelah optimasi masih wajib: validasi, dampak dan permintaan persetujuan.
RESERVED_AFTER_OPTIMIZE = 3


class CorridorRef(FrozenModel):
    id: str
    name: str


class GoalContext(FrozenModel):
    """Satu-satunya konteks yang boleh masuk prompt: ID, nama, dan waktu. Tanpa data pengguna."""

    allowed_corridors: tuple[CorridorRef, ...]
    horizon_start: AwareDatetime
    horizon_end: AwareDatetime
    now: AwareDatetime


class Goal(FrozenModel):
    """Tujuan terstruktur. Teks bebas tak dapat menetapkan peran, mode, atau melonggarkan batas."""

    trigger: Literal["COMMAND"] = "COMMAND"
    corridor_id: str
    target_time: AwareDatetime


class Clarification(FrozenModel):
    question: str


class Refusal(FrozenModel):
    reason: Literal["CORRIDOR_NOT_ALLOWED"]


GoalDecision = Goal | Clarification | Refusal


class WeatherPoint(FrozenModel):
    """Presipitasi mm per interval. `None` berarti tidak tersedia, bukan tidak hujan."""

    slot_start: AwareDatetime
    upstream_mm: Decimal | None
    downstream_mm: Decimal | None


class WeatherForecast(FrozenModel):
    corridor_id: str
    source: str
    fetched_at: AwareDatetime
    is_demo: bool
    points: tuple[WeatherPoint, ...]


class GateFact(FrozenModel):
    """Ringkasan satu pintu untuk prompt. Hanya ID, bukaan dan hitungan: tanpa data pengguna."""

    gate_id: str
    zone_id: str
    min_opening_pct: int
    max_opening_pct: int
    locked_slots: int
    blocked_slots: int
    changed_slots: int | None
    zone_peak_pct: Decimal | None


class DecisionFacts(FrozenModel):
    """Fakta tersaring yang boleh dilihat model saat menulis alasan. Angka berasal dari sistem."""

    solver_status: Literal["OPTIMAL", "FEASIBLE"]
    weather_is_demo: bool
    gates: tuple[GateFact, ...]


class GateRationale(FrozenModel):
    gate_id: str
    text: str


class SlotZoneLoad(FrozenModel):
    """Beban zona pada satu slot, persen kapasitas (4 desimal). Bukan probabilitas banjir."""

    zone_id: str
    slot_start: AwareDatetime
    load_pct: Decimal
    exceeds: bool


class ParcelBalance(FrozenModel):
    """Kekurangan dari kebutuhan minimum dan kelebihan di atas batas atas, per petak per slot."""

    parcel_id: str
    slot_start: AwareDatetime
    shortfall: Decimal
    excess: Decimal


class RiskAssessment(FrozenModel):
    """Proyeksi dari jadwal awal. `UNAVAILABLE` bila masukan kurang, tidak pernah 0 karangan."""

    status: Literal["AVAILABLE", "UNAVAILABLE"]
    reason: str | None = None
    zone_loads: tuple[SlotZoneLoad, ...] = ()
    parcel_balances: tuple[ParcelBalance, ...] = ()
    weather_source: str
    weather_fetched_at: AwareDatetime
    weather_is_demo: bool


class SolverParams(FrozenModel):
    time_limit_sec: float = 3.0
    seed: int = 0
    change_weight: int = 2
    margin_weight: int = 1

    def fingerprint(self, snapshot_hash: str) -> str:
        """Sidik jari percobaan: parameter solver dan masukan beku, unik per percobaan."""
        return digest([self.model_dump(mode="json"), snapshot_hash])


class Budget(FrozenModel):
    """Batas per proses. Setiap metode mengembalikan salinan baru."""

    tool_calls: int = 0
    solver_attempts: int = 0
    seen_params: tuple[str, ...] = ()

    def spend(self) -> Self:
        if self.tool_calls >= MAX_TOOL_CALLS:
            raise ValueError("BUDGET_EXHAUSTED")
        return self.model_copy(update={"tool_calls": self.tool_calls + 1})

    def may_attempt_solver(self) -> bool:
        """Percobaan baru hanya bila langkah wajib sesudahnya (validasi, dampak, izin) muat."""
        return (
            self.solver_attempts < MAX_SOLVER_ATTEMPTS
            and self.tool_calls + 1 + RESERVED_AFTER_OPTIMIZE <= MAX_TOOL_CALLS
        )

    def start_attempt(self, fingerprint: str) -> Self:
        """Catat satu panggilan `optimize_gate_schedule`: satu panggilan dan satu percobaan."""
        if not self.may_attempt_solver():
            raise ValueError("BUDGET_EXHAUSTED")
        if fingerprint in self.seen_params:
            raise ValueError("REPEATED_SOLVER_PARAMS")
        return self.model_copy(
            update={
                "tool_calls": self.tool_calls + 1,
                "solver_attempts": self.solver_attempts + 1,
                "seen_params": (*self.seen_params, fingerprint),
            }
        )


class ValidatedCandidate(FrozenModel):
    """Kandidat yang lolos pemeriksa independen. Satu-satunya masukan permintaan persetujuan.

    Invarian dijaga di konstruktor, jadi kandidat yang ditolak tidak dapat dibangun, termasuk saat
    dimuat ulang dari checkpoint.
    """

    solver_status: Literal["OPTIMAL", "FEASIBLE"]
    allocations: tuple[Allocation, ...]
    validation: ValidationResult

    @model_validator(mode="after")
    def _checked(self) -> Self:
        if self.validation.status != "VALID":
            raise ValueError("VALIDATION_NOT_VALID")
        if candidate_hash(self.allocations) != self.validation.candidate_hash:
            raise ValueError("CANDIDATE_HASH_MISMATCH")
        return self

    @classmethod
    def from_checked(cls, solve_result: SolveResult, validation: ValidationResult) -> Self:
        if solve_result.status not in ("OPTIMAL", "FEASIBLE"):
            raise ValueError("SOLVER_STATUS_NOT_CANDIDATE")
        return cls(
            solver_status=solve_result.status,
            allocations=solve_result.allocations,
            validation=validation,
        )


class ToolError(Exception):
    """Kegagalan bisnis alat yang boleh dijelaskan ke koordinator (bukan galat infrastruktur)."""

    def __init__(
        self, code: Literal["SNAPSHOT_INVALID", "WEATHER_UNAVAILABLE", "WEATHER_STALE"]
    ) -> None:
        super().__init__(code)
        self.code = code


class ModelUnavailableError(Exception):
    """Penyedia model gagal. Adaptor port membungkus semua galat penyedia menjadi ini."""


class TraceEvent(FrozenModel):
    """Satu baris jejak untuk UI. `summary` aman: tanpa prompt, instruksi, atau penalaran privat."""

    seq: int
    kind: Literal["TOOL", "DECISION"]
    name: str
    status: Literal["OK", "FAILED", "STOPPED"]
    summary: str
    duration_ms: int


AgentOutcome = Literal[
    "AWAITING_HUMAN_APPROVAL",
    "HUMAN_APPROVED",
    "HUMAN_REJECTED",
    "NEEDS_CLARIFICATION",
    "REFUSED",
    "DATA_UNAVAILABLE",
    "NO_VALID_PLAN",
    "BUDGET_EXHAUSTED",
    "PROVIDER_UNAVAILABLE",
]


class HumanDecision(FrozenModel):
    kind: Literal["APPROVE", "REJECT"]
    version_id: str


class AgentResult(FrozenModel):
    run_id: str
    outcome: AgentOutcome
    reason: str | None = None
    trace: tuple[TraceEvent, ...] = ()
    budget: Budget
    draft_version_id: str | None = None
    draft_revision: int | None = None
