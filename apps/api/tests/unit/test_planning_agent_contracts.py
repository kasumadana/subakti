"""Tipe agen: anggaran 10 panggilan alat / 3 percobaan solver, sidik jari parameter, tujuan."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest
from conftest import S1
from pydantic import ValidationError

from subakti_api.planning.agent_contracts import (
    Budget,
    Goal,
    SolverParams,
    WeatherPoint,
)


def test_budget_allows_two_full_solver_pairs_and_refuses_third() -> None:
    budget = Budget()
    for _ in range(3):  # snapshot, cuaca, risiko
        budget = budget.spend()
    budget = budget.start_attempt("a").spend()  # optimasi + validasi
    assert budget.may_attempt_solver()  # 5 + 4 = 9 <= 10
    budget = budget.start_attempt("b").spend()
    assert not budget.may_attempt_solver()  # 7 + 4 = 11 > 10
    assert budget.tool_calls == 7
    assert budget.solver_attempts == 2


def test_budget_allows_three_attempts_when_none_reach_validation() -> None:
    budget = Budget()
    for _ in range(3):
        budget = budget.spend()
    for name in ("a", "b", "c"):
        assert budget.may_attempt_solver()
        budget = budget.start_attempt(name)
    assert budget.tool_calls == 6
    assert budget.solver_attempts == 3
    assert not budget.may_attempt_solver()


def test_budget_rejects_identical_solver_params() -> None:
    budget = Budget().start_attempt("a")
    with pytest.raises(ValueError, match="REPEATED_SOLVER_PARAMS"):
        budget.start_attempt("a")


def test_budget_spend_refuses_eleventh_call() -> None:
    budget = Budget()
    for _ in range(10):
        budget = budget.spend()
    with pytest.raises(ValueError, match="BUDGET_EXHAUSTED"):
        budget.spend()


def test_budget_start_attempt_refuses_when_reserve_is_gone() -> None:
    budget = Budget(tool_calls=7)
    with pytest.raises(ValueError, match="BUDGET_EXHAUSTED"):
        budget.start_attempt("x")


def test_solver_params_fingerprint_changes_with_every_field_and_snapshot_hash() -> None:
    base = SolverParams()
    seen = {base.fingerprint("sha256:a")}
    for changed in (
        SolverParams(time_limit_sec=20.0),
        SolverParams(seed=1),
        SolverParams(change_weight=3),
        SolverParams(margin_weight=2),
    ):
        seen.add(changed.fingerprint("sha256:a"))
    seen.add(base.fingerprint("sha256:b"))
    assert len(seen) == 6
    assert base.fingerprint("sha256:a") == SolverParams().fingerprint("sha256:a")
    assert base.fingerprint("sha256:a").startswith("sha256:")


def test_goal_requires_aware_time_and_forbids_extra_fields() -> None:
    assert Goal(corridor_id="C-1", target_time=S1).trigger == "COMMAND"
    with pytest.raises(ValidationError):
        Goal(corridor_id="C-1", target_time=datetime(2026, 12, 15, 16, 0))
    with pytest.raises(ValidationError):
        Goal(corridor_id="C-1", target_time=S1, role="ADMIN")  # type: ignore[call-arg]


def test_weather_point_keeps_missing_value_as_none() -> None:
    point = WeatherPoint(slot_start=S1, upstream_mm=None, downstream_mm=Decimal("0"))
    assert point.upstream_mm is None
    assert point.downstream_mm == Decimal("0")
