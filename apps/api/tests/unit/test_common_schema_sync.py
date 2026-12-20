"""Unit test ensuring shared API enums cover planning contract literals."""

from __future__ import annotations

from typing import get_args

from subakti_api.planning.contracts import SolveStatus
from subakti_api.planning.contracts import ViolationCode as PlanningViolationCode
from subakti_api.schemas.common import SolverStatus
from subakti_api.schemas.common import ViolationCode as CommonViolationCode


def test_common_enums_cover_planning_contracts() -> None:
    planning_statuses = set(get_args(SolveStatus))
    common_statuses = {member.value for member in SolverStatus}
    assert planning_statuses <= common_statuses, planning_statuses - common_statuses

    planning_violations = set(get_args(PlanningViolationCode))
    common_violations = {member.value for member in CommonViolationCode}
    assert planning_violations <= common_violations, planning_violations - common_violations
