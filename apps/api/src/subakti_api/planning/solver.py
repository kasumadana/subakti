"""Solver CP-SAT untuk bukaan pintu `x(g,t)`: kelipatan 10 pada 0-100% per slot.

Kendala wajib (tidak pernah dilonggarkan oleh sasaran): grid dan rentang, kunci, pintu terhambat
ditahan pada aktual, kapasitas zona, kebutuhan minimum dan batas atas petak. Aritmetika bulat
eksak tanpa pembulatan: `100 * aliran_dasar + sum(debit_maks * bukaan) <= 100 * kapasitas`.

Sasaran (bobot asumsi, belum disepakati C06/C08, dicatat pada hasil): minimalkan
`margin_weight * beban hilir + change_weight * |bukaan - bukaan awal|`. Bukaan awal kosong tidak
menambah biaya.
"""

from __future__ import annotations

from dataclasses import dataclass

import ortools
from ortools.sat.python import cp_model

from subakti_api.planning.contracts import (
    Allocation,
    FrozenSnapshot,
    SolveReason,
    SolveResult,
    SolveStatus,
)
from subakti_api.planning.validator import data_problems

GRID = tuple(range(0, 101, 10))

_STATUS: dict[int, SolveStatus] = {
    cp_model.OPTIMAL: "OPTIMAL",
    cp_model.FEASIBLE: "FEASIBLE",
    cp_model.INFEASIBLE: "INFEASIBLE",
    cp_model.MODEL_INVALID: "MODEL_INVALID",
    cp_model.UNKNOWN: "UNKNOWN",
}


@dataclass(frozen=True, slots=True)
class SolverPolicy:
    change_weight: int = 2
    margin_weight: int = 1


def _map_status(raw: int) -> SolveStatus:
    """Satu-satu dengan status CP-SAT. FEASIBLE tidak pernah dinaikkan menjadi OPTIMAL."""
    return _STATUS[raw]


@dataclass(frozen=True, slots=True)
class _Switches:
    locks: bool = True
    blocked: bool = True
    demand: bool = True


def _build(
    snapshot: FrozenSnapshot, policy: SolverPolicy, switches: _Switches
) -> tuple[cp_model.CpModel, dict[tuple[str, int], cp_model.IntVar]]:
    model = cp_model.CpModel()
    slots = range(len(snapshot.slot_starts))
    states = {(s.gate_id, s.slot_index): s for s in snapshot.gate_states}
    grid_domain = cp_model.Domain.FromValues(list(GRID))
    x = {
        (g.id, t): model.new_int_var_from_domain(grid_domain, f"x_{g.id}_{t}")
        for g in snapshot.gates
        for t in slots
    }
    max_discharge = {g.id: g.max_discharge.value or 0 for g in snapshot.gates}

    for (gate_id, t), var in x.items():
        state = states.get((gate_id, t))
        if state is None:
            continue
        if switches.locks and state.lock is not None:
            model.add(var == state.lock)
        if switches.blocked and state.blocked and state.actual_opening is not None:
            model.add(var == state.actual_opening)

    objective = []
    for zone in snapshot.zones:
        feeders = [g.id for g in snapshot.gates if g.zone_id == zone.id]
        for t in slots:
            release = sum(max_discharge[gid] * x[(gid, t)] for gid in feeders)
            base = zone.base_flow[t].value or 0
            model.add(100 * base + release <= 100 * (zone.capacity.value or 0))
            objective.append(policy.margin_weight * release)

    if switches.demand:
        for parcel in snapshot.parcels:
            for t in slots:
                release = max_discharge[parcel.gate_id] * x[(parcel.gate_id, t)]
                model.add(release >= 100 * (parcel.demand_min[t].value or 0))
                cap = parcel.demand_max[t]
                if cap is not None:
                    model.add(release <= 100 * cap)

    for (gate_id, t), var in x.items():
        state = states.get((gate_id, t))
        if state is not None and state.baseline_opening is not None:
            dev = model.new_int_var(0, 100, f"dev_{gate_id}_{t}")
            model.add_abs_equality(dev, var - state.baseline_opening)
            objective.append(policy.change_weight * 100 * dev)

    model.minimize(sum(objective))
    return model, x


def _run(
    model: cp_model.CpModel, time_limit_sec: float, seed: int
) -> tuple[SolveStatus, cp_model.CpSolver]:
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_sec
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = seed
    return _map_status(solver.solve(model)), solver


def _diagnose(
    snapshot: FrozenSnapshot, policy: SolverPolicy, time_limit_sec: float, seed: int
) -> SolveReason:
    """Cari sebab tidak layak dengan melonggarkan kelompok kendala satu per satu."""

    def infeasible(**kw: bool) -> bool:
        model, _ = _build(snapshot, policy, _Switches(**kw))
        return _run(model, time_limit_sec, seed)[0] == "INFEASIBLE"

    if infeasible(locks=False, blocked=False, demand=False):
        return "INFEASIBLE_CAPACITY"
    if infeasible(locks=True, blocked=False, demand=False):
        return "INFEASIBLE_LOCK_CONFLICT"
    if infeasible(locks=False, blocked=True, demand=False) or infeasible(demand=False):
        return "INFEASIBLE_BLOCKED_GATE"
    for parcel in snapshot.parcels:
        for t, cap in enumerate(parcel.demand_max):
            if cap is not None and (parcel.demand_min[t].value or 0) > cap:
                return "INFEASIBLE_CONSTRAINTS_CONFLICT"
    return "INFEASIBLE_DEMAND_VS_CAPACITY"


def solve(
    snapshot: FrozenSnapshot,
    *,
    time_limit_sec: float = 10.0,
    seed: int = 0,
    policy: SolverPolicy | None = None,
) -> SolveResult:
    policy = policy or SolverPolicy()

    def result(
        status: SolveStatus,
        reason: SolveReason | None = None,
        allocations: tuple[Allocation, ...] = (),
        objective: int | None = None,
    ) -> SolveResult:
        return SolveResult(
            status=status,
            reason=reason,
            allocations=allocations,
            objective_value=objective,
            ortools_version=ortools.__version__,
            num_workers=1,
            time_limit_sec=time_limit_sec,
            random_seed=seed,
            change_weight=policy.change_weight,
            margin_weight=policy.margin_weight,
        )

    if not snapshot.gates or not snapshot.slot_starts:
        return result("MODEL_INVALID", "MODEL_INVALID")

    problems = {v.code for v in data_problems(snapshot)}
    if "INVALID_CAPACITY" in problems:
        return result("NOT_RUN", "INVALID_CAPACITY")
    if "INSUFFICIENT_DATA" in problems:
        return result("NOT_RUN", "INSUFFICIENT_DATA")
    for state in snapshot.gate_states:
        if state.blocked and state.actual_opening not in GRID:
            return result("NOT_RUN", "ACTUAL_OFF_GRID")

    model, x = _build(snapshot, policy, _Switches())
    status, solver = _run(model, time_limit_sec, seed)

    if status in ("OPTIMAL", "FEASIBLE"):
        locked = {(s.gate_id, s.slot_index) for s in snapshot.gate_states if s.lock is not None}
        allocations = tuple(
            Allocation(
                kind="PROPOSED",
                gate_id=gate_id,
                slot_start=snapshot.slot_starts[t],
                opening_pct=solver.value(var),
                is_locked=(gate_id, t) in locked,
            )
            for (gate_id, t), var in x.items()
        )
        return result(status, None, allocations, round(solver.objective_value))
    if status == "INFEASIBLE":
        return result(status, _diagnose(snapshot, policy, time_limit_sec, seed))
    if status == "UNKNOWN":
        return result(status, "TIME_LIMIT")
    return result(status, "MODEL_INVALID")
