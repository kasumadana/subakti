"""Port (Protocol) murni batas layanan antara A1 (planning) dan A2 (backend/services).

Tipe data murni (snapshot, kandidat, hasil validasi) ada di `contracts.py`.

Modul ini sengaja tidak mengimpor FastAPI, SQLAlchemy, psycopg, router, auth, atau config.
A2 menyuntikkan implementasi konkretnya dari lapisan `subakti_api.services`.
"""

from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from pydantic import AwareDatetime

from subakti_api.planning.agent_contracts import (
    Clarification,
    DecisionFacts,
    GateRationale,
    Goal,
    GoalContext,
    WeatherForecast,
)


@dataclass(frozen=True, slots=True)
class DraftSubmission:
    """Kandidat draf yang telah diperiksa validator independen untuk disimpan A2."""

    run_id: str
    draft_key: str
    input_snapshot_hash: str
    solver_status: str
    candidate_hash: str
    validation_status: str
    validator_version: str
    metric_definition_version: str
    baseline_ref: str
    allocations: tuple[dict[str, Any], ...]
    violations: tuple[dict[str, Any], ...]
    impact_metrics: dict[str, Any] | None
    # Ringkasan alasan per pintu (tersaring). Aditif: default kosong agar A2 tidak patah.
    rationales: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True, slots=True)
class DraftReceipt:
    """Tanda terima penyimpanan draf dari A2."""

    version_id: str
    revision: int
    deduplicated: bool


@runtime_checkable
class SnapshotReaderPort(Protocol):
    """Port baca-saja untuk mengambil frozen snapshot koridor dari A2."""

    def get_frozen_snapshot(self, *, corridor_id: str, snapshot_id: str) -> dict[str, Any]:
        """Mengembalikan snapshot beku bertipe dict/JSON yang siap diproses solver."""
        ...


@runtime_checkable
class WeatherPort(Protocol):
    """Port baca-saja prakiraan cuaca hulu dan hilir (disuntikkan A2 dari adaptor Open-Meteo)."""

    def get_forecast(
        self, *, corridor_id: str, slot_starts: tuple[AwareDatetime, ...]
    ) -> WeatherForecast:
        """Satu titik per slot. Nilai tidak tersedia `None`, bukan 0.

        Gagal dengan `ToolError("WEATHER_UNAVAILABLE")` bila sumber tidak dapat dibaca.
        """
        ...


@runtime_checkable
class PlannerModelPort(Protocol):
    """Port model bahasa. A2 menyuntikkan adaptor penyedia (D02) dari luar `planning/`.

    Adaptor membungkus semua galat penyedia menjadi `ModelUnavailableError`. Masukan hanya tipe
    di bawah ini: tidak ada kredensial, ID pengguna, atau data mentah yang boleh ikut ke prompt.
    """

    def parse_goal(self, instruction: str, context: GoalContext) -> Goal | Clarification:
        """Terjemahkan instruksi menjadi tujuan terstruktur, atau minta klarifikasi."""
        ...

    def draft_rationales(self, facts: DecisionFacts) -> tuple[GateRationale, ...]:
        """Satu alasan trade-off per pintu. Angka tidak boleh dikarang di dalam teks."""
        ...


@runtime_checkable
class DraftWriterPort(Protocol):
    """Port tulis terbatas milik agen.

    Sesuai D01 & 05-AI-SPEC.md: port ini HANYA menyediakan `create_draft`.
    Tidak ada metode `approve`, `finalize`, atau `publish` yang boleh dipanggil agen.
    """

    def create_draft(self, submission: DraftSubmission) -> DraftReceipt:
        """Menyimpan draf secara sinkron dan idempoten berdasarkan `(run_id, draft_key)`.

        Aturan implementasi A2 (disepakati A1 + A2):
        - Antarmuka bersifat sinkron (solver OR-Tools memblokir; graf menjalankannya di thread).
        - Implementasi A2 menghitung ulang `candidate_hash` kanonis dari `allocations`
          terurut `(kind, gate_id, slot_start, opening_pct, is_locked)` dan menolak bila beda.
        - Bila `(run_id, draft_key)` sudah ada dengan `candidate_hash` identik, kembalikan
          `DraftReceipt(..., deduplicated=True)`.
        - Bila `(run_id, draft_key)` sudah ada dengan `candidate_hash` berbeda, WAJIB
          melempar galat `IDEMPOTENCY_PAYLOAD_MISMATCH` (bukan `deduplicated=True`).
        """
        ...


@runtime_checkable
class CheckpointerPort(Protocol):
    """Port persistensi titik jeda graf agen (disuntikkan A2, skema terpisah `langgraph`)."""

    def get_checkpointer(self) -> Any:
        """Mengembalikan instance checkpointer siap pakai untuk graf LangGraph."""
        ...
