"""Tujuh alat bertipe agen sebagai fungsi murni: data, solver, validator, dampak, persetujuan."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from agent_fakes import (
    FakeReader,
    FakeWeather,
    FakeWriter,
    ScriptedSolver,
    forecast_for,
    snapshot_payload,
    solve_result,
)
from conftest import WITA, MissingCapacity, mini, proposed

from subakti_api.planning.agent_contracts import (
    GateRationale,
    SolverParams,
    ToolError,
    ValidatedCandidate,
)
from subakti_api.planning.contracts import Allocation, Measured, candidate_hash, snapshot_hash
from subakti_api.planning.tools import (
    BASELINE_REF,
    assess_flood_and_crop_risk,
    baseline_openings,
    evaluate_economic_and_fairness_impact,
    fetch_micro_weather,
    get_corridor_snapshot,
    next_solver_params,
    optimize_gate_schedule,
    request_human_approval,
    validate_hydraulic_plan,
)

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=WITA)
MAX_AGE = timedelta(hours=3)


# --- get_corridor_snapshot --------------------------------------------------------------------


def test_valid_snapshot_payload_round_trips_to_a_frozen_snapshot() -> None:
    snapshot = mini(baseline=40)
    reader = FakeReader(snapshot_payload(snapshot))
    got = get_corridor_snapshot(reader, corridor_id="C-1", snapshot_id="mini-1")
    assert got == snapshot
    assert reader.calls == [("C-1", "mini-1")]


def test_snapshot_with_negative_base_flow_becomes_snapshot_invalid_tool_error() -> None:
    payload = snapshot_payload(mini())
    payload["zones"][0]["baseFlow"][0]["value"] = -1
    with pytest.raises(ToolError) as caught:
        get_corridor_snapshot(FakeReader(payload), corridor_id="C-1", snapshot_id="mini-1")
    assert caught.value.code == "SNAPSHOT_INVALID"


# --- fetch_micro_weather ----------------------------------------------------------------------


def test_weather_older_than_max_age_is_stale_and_exactly_max_age_is_fresh() -> None:
    snapshot = mini()
    stale = FakeWeather(forecast_for(snapshot, NOW - timedelta(hours=4)))
    with pytest.raises(ToolError) as caught:
        fetch_micro_weather(stale, corridor_id="C-1", snapshot=snapshot, now=NOW, max_age=MAX_AGE)
    assert caught.value.code == "WEATHER_STALE"

    edge = FakeWeather(forecast_for(snapshot, NOW - MAX_AGE))
    assert (
        fetch_micro_weather(
            edge, corridor_id="C-1", snapshot=snapshot, now=NOW, max_age=MAX_AGE
        ).source
        == "open-meteo-test"
    )


def test_fresh_weather_keeps_missing_points_as_none_not_zero() -> None:
    snapshot = mini()
    port = FakeWeather(forecast_for(snapshot, NOW - timedelta(hours=1), missing=(0,)))
    got = fetch_micro_weather(port, corridor_id="C-1", snapshot=snapshot, now=NOW, max_age=MAX_AGE)
    assert got.points[0].upstream_mm is None
    assert got.points[0].downstream_mm is None


def test_forecast_for_another_corridor_or_other_slots_is_not_usable() -> None:
    snapshot = mini()
    fresh = NOW - timedelta(hours=1)
    other_corridor = forecast_for(snapshot, fresh).model_copy(update={"corridor_id": "C-9"})
    shifted = forecast_for(snapshot, fresh)
    shifted = shifted.model_copy(
        update={
            "points": tuple(
                p.model_copy(update={"slot_start": p.slot_start + timedelta(hours=1)})
                for p in shifted.points
            )
        }
    )
    for forecast in (other_corridor, shifted):
        with pytest.raises(ToolError) as caught:
            fetch_micro_weather(
                FakeWeather(forecast),
                corridor_id="C-1",
                snapshot=snapshot,
                now=NOW,
                max_age=MAX_AGE,
            )
        assert caught.value.code == "WEATHER_UNAVAILABLE"


def test_weather_port_failure_propagates_as_tool_error() -> None:
    port = FakeWeather(error=ToolError("WEATHER_UNAVAILABLE"))
    with pytest.raises(ToolError) as caught:
        fetch_micro_weather(port, corridor_id="C-1", snapshot=mini(), now=NOW, max_age=MAX_AGE)
    assert caught.value.code == "WEATHER_UNAVAILABLE"


def test_weather_rejects_demo_when_disallowed_future_fetch_and_negative_mm() -> None:
    snapshot = mini()
    fresh = NOW - timedelta(hours=1)
    demo = forecast_for(snapshot, fresh, is_demo=True)
    with pytest.raises(ToolError) as caught:
        fetch_micro_weather(
            FakeWeather(demo),
            corridor_id="C-1",
            snapshot=snapshot,
            now=NOW,
            max_age=MAX_AGE,
            allow_demo=False,
        )
    assert caught.value.code == "WEATHER_UNAVAILABLE"

    future = forecast_for(snapshot, NOW + timedelta(minutes=5))
    with pytest.raises(ToolError) as caught:
        fetch_micro_weather(
            FakeWeather(future), corridor_id="C-1", snapshot=snapshot, now=NOW, max_age=MAX_AGE
        )
    assert caught.value.code == "WEATHER_UNAVAILABLE"

    neg_up = forecast_for(snapshot, fresh)
    neg_up = neg_up.model_copy(
        update={
            "points": (
                neg_up.points[0].model_copy(update={"upstream_mm": Decimal("-1")}),
                *neg_up.points[1:],
            )
        }
    )
    neg_down = forecast_for(snapshot, fresh)
    neg_down = neg_down.model_copy(
        update={
            "points": (
                neg_down.points[0].model_copy(update={"downstream_mm": Decimal("-0.5")}),
                *neg_down.points[1:],
            )
        }
    )
    for bad in (neg_up, neg_down):
        with pytest.raises(ToolError) as caught:
            fetch_micro_weather(
                FakeWeather(bad), corridor_id="C-1", snapshot=snapshot, now=NOW, max_age=MAX_AGE
            )
        assert caught.value.code == "WEATHER_UNAVAILABLE"


# --- assess_flood_and_crop_risk ---------------------------------------------------------------


def _risk(snapshot):
    forecast = forecast_for(snapshot, NOW - timedelta(hours=1), is_demo=True)
    return assess_flood_and_crop_risk(snapshot, forecast)


def test_baseline_openings_is_none_when_any_gate_slot_lacks_a_baseline() -> None:
    assert baseline_openings(mini()) is None
    assert baseline_openings(mini(baseline=40)) == {("G-1", 0): 40}


def test_risk_flags_capacity_exceeded_from_baseline() -> None:
    over = _risk(mini(baseline=70))
    (load,) = over.zone_loads
    assert over.status == "AVAILABLE"
    assert load.load_pct == Decimal("110.0000")
    assert load.exceeds is True
    assert over.weather_source == "open-meteo-test"
    assert over.weather_is_demo is True

    at_limit = _risk(mini(baseline=60))
    assert at_limit.zone_loads[0].load_pct == Decimal("100.0000")
    assert at_limit.zone_loads[0].exceeds is False


def test_risk_is_unavailable_when_baseline_is_incomplete() -> None:
    risk = _risk(mini())
    assert risk.status == "UNAVAILABLE"
    assert risk.reason == "BASELINE_INCOMPLETE"
    assert risk.zone_loads == ()
    assert risk.parcel_balances == ()


def test_risk_is_unavailable_when_input_is_blocked_instead_of_dividing_by_missing_capacity() -> (
    None
):
    risk = _risk(mini(capacity=MissingCapacity, baseline=40))
    assert risk.status == "UNAVAILABLE"
    assert risk.reason == "INSUFFICIENT_DATA"


def test_risk_reports_parcel_shortfall_and_excess_per_slot() -> None:
    short = _risk(mini(baseline=30, demand_min=Measured(value=40), demand_max=50))
    (balance,) = short.parcel_balances
    assert balance.shortfall == Decimal("10.0000")
    assert balance.excess == Decimal("0.0000")

    surplus = _risk(mini(baseline=60, demand_min=Measured(value=40), demand_max=50))
    (balance,) = surplus.parcel_balances
    assert balance.shortfall == Decimal("0.0000")
    assert balance.excess == Decimal("10.0000")


# --- optimize / validate / candidate ----------------------------------------------------------


def _checked(snapshot, status="FEASIBLE", opening=60) -> ValidatedCandidate:
    solved = solve_result(status, (proposed(opening),))
    return ValidatedCandidate.from_checked(solved, validate_hydraulic_plan(snapshot, solved))


def test_optimize_echoes_params_into_result() -> None:
    params = SolverParams(seed=7, time_limit_sec=5.0)
    result = optimize_gate_schedule(mini(), params)
    assert result.status == "OPTIMAL"
    assert result.random_seed == 7
    assert result.time_limit_sec == 5.0


def test_optimize_passes_params_to_the_injected_solver() -> None:
    solver = ScriptedSolver(solve_result("UNKNOWN", reason="TIME_LIMIT"))
    optimize_gate_schedule(
        mini(),
        SolverParams(time_limit_sec=2.0, seed=3, change_weight=4, margin_weight=5),
        solve_fn=solver,
    )
    (call,) = solver.calls
    assert (call["time_limit_sec"], call["seed"]) == (2.0, 3)
    assert (call["policy"].change_weight, call["policy"].margin_weight) == (4, 5)


def test_feasible_candidate_keeps_feasible_label() -> None:
    candidate = _checked(mini(), status="FEASIBLE")
    assert candidate.solver_status == "FEASIBLE"
    assert candidate.validation.status == "VALID"


def test_from_checked_rejects_invalid_validation() -> None:
    solved = solve_result("FEASIBLE", (proposed(70),))
    validation = validate_hydraulic_plan(mini(), solved)
    assert validation.status == "INVALID"
    with pytest.raises(ValueError, match="VALIDATION_NOT_VALID"):
        ValidatedCandidate.from_checked(solved, validation)


def test_from_checked_rejects_validation_of_a_different_candidate() -> None:
    validated_other = validate_hydraulic_plan(mini(), solve_result("FEASIBLE", (proposed(50),)))
    with pytest.raises(ValueError, match="CANDIDATE_HASH_MISMATCH"):
        ValidatedCandidate.from_checked(solve_result("FEASIBLE", (proposed(60),)), validated_other)


def test_from_checked_rejects_a_solve_result_that_is_not_a_candidate() -> None:
    solved = solve_result("INFEASIBLE", (proposed(60),), reason="INFEASIBLE_CAPACITY")
    validation = validate_hydraulic_plan(mini(), solved)
    with pytest.raises(ValueError, match="SOLVER_STATUS_NOT_CANDIDATE"):
        ValidatedCandidate.from_checked(solved, validation)


# --- next_solver_params -----------------------------------------------------------------------


def test_next_solver_params_table() -> None:
    prev = SolverParams(time_limit_sec=3.0, seed=3)
    snapshot = mini()
    unknown = solve_result("UNKNOWN", reason="TIME_LIMIT")
    assert next_solver_params(prev, solved=unknown, validation=None) == SolverParams(
        time_limit_sec=6.0, seed=4
    )
    capped = next_solver_params(
        SolverParams(time_limit_sec=6.0, seed=4), solved=unknown, validation=None
    )
    assert capped == SolverParams(time_limit_sec=6.0, seed=5)

    rejected = solve_result("FEASIBLE", (proposed(70),))
    invalid = validate_hydraulic_plan(snapshot, rejected)
    assert next_solver_params(prev, solved=rejected, validation=invalid) == SolverParams(
        time_limit_sec=3.0, seed=4
    )

    accepted = solve_result("OPTIMAL", (proposed(60),))
    valid = validate_hydraulic_plan(snapshot, accepted)
    assert next_solver_params(prev, solved=accepted, validation=valid) is None

    for status in ("INFEASIBLE", "MODEL_INVALID", "NOT_RUN"):
        solved = solve_result(status, reason="INFEASIBLE_CAPACITY")
        assert next_solver_params(prev, solved=solved, validation=None) is None


# --- evaluate_economic_and_fairness_impact ----------------------------------------------------


def test_impact_is_available_with_baseline_40_vs_proposed_60() -> None:
    snapshot = mini(baseline=40)
    impact = evaluate_economic_and_fairness_impact(snapshot, _checked(snapshot))
    assert impact.status == "AVAILABLE"
    assert impact.baseline_ref == BASELINE_REF == "SNAPSHOT_BASELINE_OPENING"
    (peak,) = impact.zone_peaks
    assert peak.baseline_pct == Decimal("80.0000")
    assert peak.proposed_pct == Decimal("100.0000")
    assert peak.delta_points == Decimal("20.0000")


def test_impact_is_unavailable_not_zero_without_baseline() -> None:
    snapshot = mini()
    impact = evaluate_economic_and_fairness_impact(snapshot, _checked(snapshot))
    assert impact.status == "UNAVAILABLE"
    assert impact.reason == "BASELINE_INCOMPLETE"
    assert impact.jain_baseline.value is None
    assert impact.exposed_units_proposed.value is None


# --- request_human_approval -------------------------------------------------------------------

RATIONALES = (GateRationale(gate_id="G-1", text="Bukaan dijaga di batas aman zona hilir."),)


def _ask(writer, snapshot=None, *, run_id="run-1", status="FEASIBLE"):
    snapshot = snapshot or mini(baseline=40)
    candidate = _checked(snapshot, status=status)
    impact = evaluate_economic_and_fairness_impact(snapshot, candidate)
    receipt = request_human_approval(
        writer,
        run_id=run_id,
        snapshot=snapshot,
        candidate=candidate,
        impact=impact,
        rationales=RATIONALES,
    )
    return receipt, candidate, impact


def test_submission_carries_validated_fields_and_feasible_label() -> None:
    writer = FakeWriter()
    snapshot = mini(baseline=40)
    receipt, candidate, impact = _ask(writer, snapshot, status="FEASIBLE")
    (sub,) = writer.submissions
    assert receipt.version_id == "V-1"
    assert sub.run_id == "run-1"
    assert sub.draft_key == candidate.validation.candidate_hash == sub.candidate_hash
    assert sub.input_snapshot_hash == snapshot_hash(snapshot)
    assert sub.solver_status == "FEASIBLE"
    assert sub.validation_status == "VALID"
    assert sub.validator_version == candidate.validation.validator_version
    assert sub.metric_definition_version == impact.definition_version
    assert sub.baseline_ref == BASELINE_REF
    assert sub.violations == ()
    assert sub.impact_metrics is not None and sub.impact_metrics["status"] == "AVAILABLE"
    assert sub.rationales[0]["gateId"] == "G-1"


def test_submitted_allocations_rehash_to_candidate_hash() -> None:
    writer = FakeWriter()
    _ask(writer)
    (sub,) = writer.submissions
    rebuilt = [Allocation.model_validate(row) for row in sub.allocations]
    assert candidate_hash(rebuilt) == sub.candidate_hash


def test_same_candidate_twice_is_deduplicated_not_a_second_draft() -> None:
    writer = FakeWriter()
    first, _, _ = _ask(writer)
    second, _, _ = _ask(writer)
    assert first.deduplicated is False
    assert second.deduplicated is True
    assert second.version_id == first.version_id
    assert writer.drafts_created == 1


def test_snapshot_mismatch_is_refused_before_calling_writer() -> None:
    writer = FakeWriter()
    snapshot = mini(baseline=40)
    candidate = _checked(snapshot)
    impact = evaluate_economic_and_fairness_impact(snapshot, candidate)
    other = mini(capacity=Measured(value=110), baseline=40)
    with pytest.raises(ValueError, match="SNAPSHOT_MISMATCH"):
        request_human_approval(
            writer, run_id="r", snapshot=other, candidate=candidate, impact=impact, rationales=()
        )
    other_impact = evaluate_economic_and_fairness_impact(other, _checked(other))
    with pytest.raises(ValueError, match="SNAPSHOT_MISMATCH"):
        request_human_approval(
            writer,
            run_id="r",
            snapshot=snapshot,
            candidate=candidate,
            impact=other_impact,
            rationales=(),
        )
    assert writer.submissions == []
