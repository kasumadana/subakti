"""Pengganti port untuk tes agen. Tanpa jaringan, basis data, maupun penyedia model."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from subakti_api.planning.agent_contracts import (
    Clarification,
    DecisionFacts,
    GateRationale,
    Goal,
    GoalContext,
    ToolError,
    WeatherForecast,
    WeatherPoint,
)
from subakti_api.planning.contracts import (
    Allocation,
    FrozenSnapshot,
    SolveReason,
    SolveResult,
    SolveStatus,
)
from subakti_api.planning.ports import DraftReceipt, DraftSubmission
from subakti_api.planning.solver import SolverPolicy


class FakeReader:
    """`SnapshotReaderPort`: mengembalikan dict JSON tetap dan mencatat panggilan."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload
        self.calls: list[tuple[str, str]] = []

    def get_frozen_snapshot(self, *, corridor_id: str, snapshot_id: str) -> dict[str, Any]:
        self.calls.append((corridor_id, snapshot_id))
        return self.payload


class FakeWeather:
    """`WeatherPort`: mengembalikan prakiraan tetap atau melempar `ToolError`."""

    def __init__(
        self, forecast: WeatherForecast | None = None, error: ToolError | None = None
    ) -> None:
        self.forecast = forecast
        self.error = error
        self.calls = 0

    def get_forecast(
        self, *, corridor_id: str, slot_starts: tuple[datetime, ...]
    ) -> WeatherForecast:
        self.calls += 1
        if self.error is not None:
            raise self.error
        assert self.forecast is not None
        return self.forecast


def snapshot_payload(snapshot: FrozenSnapshot) -> dict[str, Any]:
    """Bentuk JSON yang dikirim A2 lewat `SnapshotReaderPort`."""
    return snapshot.model_dump(mode="json", by_alias=True)


def forecast_for(
    snapshot: FrozenSnapshot,
    fetched_at: datetime,
    *,
    is_demo: bool = False,
    missing: tuple[int, ...] = (),
) -> WeatherForecast:
    """Satu titik per slot. Indeks di `missing` tidak tersedia (`None`, bukan 0)."""
    points = tuple(
        WeatherPoint(
            slot_start=start,
            upstream_mm=None if i in missing else Decimal("1.5"),
            downstream_mm=None if i in missing else Decimal("0.5"),
        )
        for i, start in enumerate(snapshot.slot_starts)
    )
    return WeatherForecast(
        corridor_id="C-1",
        source="open-meteo-test",
        fetched_at=fetched_at,
        is_demo=is_demo,
        points=points,
    )


def solve_result(
    status: SolveStatus,
    allocations: tuple[Allocation, ...] = (),
    reason: SolveReason | None = None,
) -> SolveResult:
    return SolveResult(
        status=status,
        reason=reason,
        allocations=allocations,
        objective_value=None,
        ortools_version="test",
        num_workers=1,
        time_limit_sec=10.0,
        random_seed=0,
        change_weight=2,
        margin_weight=1,
    )


class ScriptedSolver:
    """`solve_fn` palsu: hasil berurutan (yang terakhir diulang) dan catatan tiap panggilan."""

    def __init__(self, *results: SolveResult) -> None:
        self.results = results
        self.calls: list[dict[str, Any]] = []

    def __call__(
        self,
        snapshot: FrozenSnapshot,
        *,
        time_limit_sec: float,
        seed: int,
        policy: SolverPolicy,
    ) -> SolveResult:
        self.calls.append(
            {"time_limit_sec": time_limit_sec, "seed": seed, "policy": policy, "snapshot": snapshot}
        )
        return self.results[min(len(self.calls), len(self.results)) - 1]


class ScriptedModel:
    """`PlannerModelPort` palsu. Tanpa penyedia nyata, tanpa jaringan."""

    def __init__(
        self,
        goal: Goal | Clarification | None = None,
        rationales: tuple[GateRationale, ...] | None = None,
        goal_error: Exception | None = None,
        rationale_error: Exception | None = None,
    ) -> None:
        self.goal = goal
        self.rationales = rationales
        self.goal_error = goal_error
        self.rationale_error = rationale_error
        self.parse_calls: list[tuple[str, GoalContext]] = []
        self.rationale_calls: list[DecisionFacts] = []

    def parse_goal(self, instruction: str, context: GoalContext) -> Goal | Clarification:
        self.parse_calls.append((instruction, context))
        if self.goal_error is not None:
            raise self.goal_error
        assert self.goal is not None
        return self.goal

    def draft_rationales(self, facts: DecisionFacts) -> tuple[GateRationale, ...]:
        self.rationale_calls.append(facts)
        if self.rationale_error is not None:
            raise self.rationale_error
        if self.rationales is not None:
            return self.rationales
        return tuple(
            GateRationale(gate_id=g.gate_id, text="Bukaan dijaga agar zona hilir tetap aman.")
            for g in facts.gates
        )


class FakeWriter:
    """`DraftWriterPort` palsu dengan idempotensi `(run_id, draft_key)` seperti implementasi A2."""

    def __init__(self) -> None:
        self.submissions: list[DraftSubmission] = []
        self._versions: dict[tuple[str, str], str] = {}

    @property
    def drafts_created(self) -> int:
        return len(self._versions)

    def create_draft(self, submission: DraftSubmission) -> DraftReceipt:
        self.submissions.append(submission)
        key = (submission.run_id, submission.draft_key)
        if key in self._versions:
            return DraftReceipt(version_id=self._versions[key], revision=1, deduplicated=True)
        version_id = f"V-{len(self._versions) + 1}"
        self._versions[key] = version_id
        return DraftReceipt(version_id=version_id, revision=1, deduplicated=False)


class FakeCheckpointerPort:
    """`CheckpointerPort` palsu. Objek yang sama dipakai ulang oleh graf yang dibangun ulang."""

    def __init__(self) -> None:
        self.saver = InMemorySaver()

    def get_checkpointer(self) -> InMemorySaver:
        return self.saver
