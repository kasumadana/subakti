"""Tujuh alat bertipe agen sebagai fungsi murni. Tidak mengimpor `langgraph`.

Alat tidak memutuskan alur dan tidak menghitung anggaran: graf yang melakukannya. Kegagalan bisnis
yang boleh dijelaskan ke koordinator dilempar sebagai `ToolError`.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from fractions import Fraction

from pydantic import ValidationError

from subakti_api.planning.agent_contracts import (
    MAX_SOLVER_TIME_LIMIT_SEC,
    GateRationale,
    ParcelBalance,
    RiskAssessment,
    SlotZoneLoad,
    SolverParams,
    ToolError,
    ValidatedCandidate,
    WeatherForecast,
)
from subakti_api.planning.contracts import (
    Allocation,
    FrozenSnapshot,
    ImpactMetrics,
    SolveResult,
    ValidationResult,
    snapshot_hash,
)
from subakti_api.planning.metrics import compare_impact, dec4, gate_releases, zone_loads
from subakti_api.planning.ports import (
    DraftReceipt,
    DraftSubmission,
    DraftWriterPort,
    SnapshotReaderPort,
    WeatherPort,
)
from subakti_api.planning.solver import SolverPolicy, solve
from subakti_api.planning.validator import input_blocker, validate

# Pembanding dampak sampai C04 disepakati: bukaan awal yang tertulis pada snapshot.
BASELINE_REF = "SNAPSHOT_BASELINE_OPENING"


def get_corridor_snapshot(
    reader: SnapshotReaderPort, *, corridor_id: str, snapshot_id: str
) -> FrozenSnapshot:
    raw = reader.get_frozen_snapshot(corridor_id=corridor_id, snapshot_id=snapshot_id)
    try:
        return FrozenSnapshot.model_validate(raw)
    except ValidationError as exc:
        raise ToolError("SNAPSHOT_INVALID") from exc


def fetch_micro_weather(
    port: WeatherPort,
    *,
    corridor_id: str,
    snapshot: FrozenSnapshot,
    now: datetime,
    max_age: timedelta,
    allow_demo: bool = True,
) -> WeatherForecast:
    forecast = port.get_forecast(corridor_id=corridor_id, slot_starts=snapshot.slot_starts)
    covered = tuple(p.slot_start for p in forecast.points)
    has_negative = any(
        (p.upstream_mm is not None and p.upstream_mm < 0)
        or (p.downstream_mm is not None and p.downstream_mm < 0)
        for p in forecast.points
    )
    if (
        forecast.corridor_id != corridor_id
        or covered != snapshot.slot_starts
        or (forecast.is_demo and not allow_demo)
        or forecast.fetched_at > now
        or has_negative
    ):
        raise ToolError("WEATHER_UNAVAILABLE")
    if now - forecast.fetched_at > max_age:
        raise ToolError("WEATHER_STALE")
    return forecast


def baseline_openings(snapshot: FrozenSnapshot) -> dict[tuple[str, int], int] | None:
    """Bukaan awal per (pintu, slot), atau `None` bila ada pasangan tanpa `baseline_opening`."""
    states = {(s.gate_id, s.slot_index): s for s in snapshot.gate_states}
    openings: dict[tuple[str, int], int] = {}
    for gate in snapshot.gates:
        for t in range(len(snapshot.slot_starts)):
            state = states.get((gate.id, t))
            if state is None or state.baseline_opening is None:
                return None
            openings[(gate.id, t)] = state.baseline_opening
    return openings


def assess_flood_and_crop_risk(
    snapshot: FrozenSnapshot, weather: WeatherForecast
) -> RiskAssessment:
    """Proyeksi beban zona dan neraca petak dari bukaan awal.

    Cuaca dicatat sebagai asal data. Debit dasar diasumsikan sudah ada pada `base_flow` snapshot
    karena koefisien hujan ke limpasan belum tersedia (`docs/contracts/MODEL.md`).
    """
    meta = {
        "weather_source": weather.source,
        "weather_fetched_at": weather.fetched_at,
        "weather_is_demo": weather.is_demo,
    }
    blocker = input_blocker(snapshot)
    if blocker is not None:
        return RiskAssessment(status="UNAVAILABLE", reason=blocker.reason, **meta)
    openings = baseline_openings(snapshot)
    if openings is None:
        return RiskAssessment(status="UNAVAILABLE", reason="BASELINE_INCOMPLETE", **meta)

    releases = gate_releases(snapshot, openings)
    loads = zone_loads(snapshot, releases)
    capacity = {z.id: Fraction(z.capacity.value or 0) for z in snapshot.zones}
    zone_rows = tuple(
        SlotZoneLoad(
            zone_id=zone.id,
            slot_start=start,
            load_pct=dec4(100 * loads[(zone.id, t)] / capacity[zone.id]),
            exceeds=loads[(zone.id, t)] > capacity[zone.id],
        )
        for zone in snapshot.zones
        for t, start in enumerate(snapshot.slot_starts)
    )
    zero = Fraction(0)
    parcel_rows = tuple(
        ParcelBalance(
            parcel_id=parcel.id,
            slot_start=start,
            shortfall=dec4(max(zero, Fraction(parcel.demand_min[t].value or 0) - received)),
            excess=dec4(
                zero
                if parcel.demand_max[t] is None
                else max(zero, received - Fraction(parcel.demand_max[t] or 0))
            ),
        )
        for parcel in snapshot.parcels
        for t, start in enumerate(snapshot.slot_starts)
        for received in (releases[(parcel.gate_id, t)],)
    )
    return RiskAssessment(
        status="AVAILABLE", zone_loads=zone_rows, parcel_balances=parcel_rows, **meta
    )


def optimize_gate_schedule(
    snapshot: FrozenSnapshot, params: SolverParams, *, solve_fn: Callable[..., SolveResult] = solve
) -> SolveResult:
    return solve_fn(
        snapshot,
        time_limit_sec=params.time_limit_sec,
        seed=params.seed,
        policy=SolverPolicy(change_weight=params.change_weight, margin_weight=params.margin_weight),
    )


def next_solver_params(
    prev: SolverParams, *, solved: SolveResult, validation: ValidationResult | None
) -> SolverParams | None:
    """Alternatif sah untuk percobaan berikut, atau `None` bila mengulang tidak akan mengubah hasil.

    `INFEASIBLE`, `MODEL_INVALID` dan `NOT_RUN` tidak bergantung pada parameter. Kunci dan pintu
    terhambat tidak pernah dilonggarkan.
    """
    if solved.status == "UNKNOWN":
        return prev.model_copy(
            update={
                "time_limit_sec": min(prev.time_limit_sec * 2, MAX_SOLVER_TIME_LIMIT_SEC),
                "seed": prev.seed + 1,
            }
        )
    if validation is not None and validation.status == "INVALID":
        return prev.model_copy(update={"seed": prev.seed + 1})
    return None


def validate_hydraulic_plan(snapshot: FrozenSnapshot, solved: SolveResult) -> ValidationResult:
    return validate(snapshot, solved.allocations)


def evaluate_economic_and_fairness_impact(
    snapshot: FrozenSnapshot, candidate: ValidatedCandidate
) -> ImpactMetrics:
    openings = baseline_openings(snapshot) or {}
    baseline = tuple(
        Allocation(
            kind="BASELINE",
            gate_id=gate_id,
            slot_start=snapshot.slot_starts[t],
            opening_pct=opening,
            is_locked=False,
        )
        for (gate_id, t), opening in openings.items()
    )
    return compare_impact(
        snapshot, baseline, snapshot, candidate.allocations, baseline_ref=BASELINE_REF
    )


def request_human_approval(
    writer: DraftWriterPort,
    *,
    run_id: str,
    snapshot: FrozenSnapshot,
    candidate: ValidatedCandidate,
    impact: ImpactMetrics,
    rationales: tuple[GateRationale, ...],
) -> DraftReceipt:
    """Simpan draf yang sudah divalidasi. Tidak menyetujui apa pun dan tidak menerbitkan.

    `draft_key` adalah hash kandidat, sehingga pengulangan atau pemulihan proses menghasilkan
    `(run_id, draft_key)` yang sama dan A2 mengembalikan draf yang sama (`deduplicated=True`).
    """
    current = snapshot_hash(snapshot)
    if not candidate.validation.input_snapshot_hash == impact.input_snapshot_hash == current:
        raise ValueError("SNAPSHOT_MISMATCH")
    dump = {"mode": "json", "by_alias": True}
    return writer.create_draft(
        DraftSubmission(
            run_id=run_id,
            draft_key=candidate.validation.candidate_hash,
            input_snapshot_hash=current,
            solver_status=candidate.solver_status,
            candidate_hash=candidate.validation.candidate_hash,
            validation_status=candidate.validation.status,
            validator_version=candidate.validation.validator_version,
            metric_definition_version=impact.definition_version,
            baseline_ref=impact.baseline_ref,
            allocations=tuple(a.model_dump(**dump) for a in candidate.allocations),
            violations=tuple(v.model_dump(**dump) for v in candidate.validation.violations),
            impact_metrics=impact.model_dump(**dump),
            rationales=tuple(r.model_dump(**dump) for r in rationales),
        )
    )
