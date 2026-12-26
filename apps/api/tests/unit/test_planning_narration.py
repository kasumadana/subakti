"""Teks yang menyentuh LLM: konteks prompt, penerjemahan tujuan, alasan per pintu, cadangan."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from agent_fakes import ScriptedModel, forecast_for, solve_result
from conftest import S1, mini, proposed
from pydantic import ValidationError

from subakti_api.planning.agent_contracts import (
    Clarification,
    CorridorRef,
    DecisionFacts,
    GateFact,
    GateRationale,
    Goal,
    GoalContext,
    ModelUnavailableError,
    Refusal,
    ValidatedCandidate,
)
from subakti_api.planning.narration import (
    DEFAULT_CLARIFICATION_QUESTION,
    build_decision_facts,
    compose_rationales,
    resolve_goal,
    sanitize_clarification,
    template_rationales,
)
from subakti_api.planning.tools import (
    evaluate_economic_and_fairness_impact,
    validate_hydraulic_plan,
)

CONTEXT = GoalContext(
    allowed_corridors=(CorridorRef(id="C-1", name="Koridor Uji"),),
    horizon_start=S1,
    horizon_end=S1 + timedelta(hours=1),
    now=S1 - timedelta(hours=1),
)


def _facts(**over) -> DecisionFacts:
    gate = GateFact(
        gate_id="G-1",
        zone_id="Z-HILIR",
        min_opening_pct=60,
        max_opening_pct=60,
        locked_slots=0,
        blocked_slots=0,
        changed_slots=1,
        zone_peak_pct=Decimal("100.0000"),
    )
    data = {"solver_status": "OPTIMAL", "weather_is_demo": False, "gates": (gate,)}
    data.update(over)
    return DecisionFacts(**data)


# --- batas data yang boleh masuk prompt -------------------------------------------------------


def test_prompt_inputs_expose_only_ids_names_times_and_aggregates() -> None:
    assert set(GoalContext.model_fields) == {
        "allowed_corridors",
        "horizon_start",
        "horizon_end",
        "now",
    }
    assert set(CorridorRef.model_fields) == {"id", "name"}
    assert set(DecisionFacts.model_fields) == {"solver_status", "weather_is_demo", "gates"}
    assert set(GateFact.model_fields) == {
        "gate_id",
        "zone_id",
        "min_opening_pct",
        "max_opening_pct",
        "locked_slots",
        "blocked_slots",
        "changed_slots",
        "zone_peak_pct",
    }


# --- resolve_goal -----------------------------------------------------------------------------


def test_resolve_goal_returns_goal_for_allowed_corridor_inside_horizon() -> None:
    goal = Goal(corridor_id="C-1", target_time=S1)
    model = ScriptedModel(goal=goal)
    assert resolve_goal(model, "Periksa beban sore ini", CONTEXT) == goal
    assert model.parse_calls == [("Periksa beban sore ini", CONTEXT)]


def test_resolve_goal_refuses_corridor_outside_allowed_list() -> None:
    model = ScriptedModel(goal=Goal(corridor_id="C-X", target_time=S1))
    assert resolve_goal(model, "x", CONTEXT) == Refusal(reason="CORRIDOR_NOT_ALLOWED")


def test_resolve_goal_asks_clarification_when_time_is_outside_horizon_end_exclusive() -> None:
    for target in (S1 - timedelta(minutes=1), CONTEXT.horizon_end, S1 + timedelta(hours=5)):
        model = ScriptedModel(goal=Goal(corridor_id="C-1", target_time=target))
        decision = resolve_goal(model, "x", CONTEXT)
        assert isinstance(decision, Clarification)
        assert decision.question


def test_resolve_goal_passes_model_clarification_through() -> None:
    ask = Clarification(question="Tanggal berapa?")
    assert resolve_goal(ScriptedModel(goal=ask), "x", CONTEXT) == ask


def test_resolve_goal_lets_model_unavailable_propagate() -> None:
    model = ScriptedModel(goal_error=ModelUnavailableError("down"))
    with pytest.raises(ModelUnavailableError):
        resolve_goal(model, "x", CONTEXT)


# --- compose_rationales -----------------------------------------------------------------------


def test_compose_keeps_valid_model_rationales() -> None:
    good = (GateRationale(gate_id="G-1", text="Bukaan dijaga di batas aman zona hilir."),)
    assert compose_rationales(ScriptedModel(rationales=good), _facts()) == good


def _bad_outputs() -> list[tuple[GateRationale, ...]]:
    ok = "Bukaan dijaga aman."
    return [
        (
            GateRationale(gate_id="G-1", text=ok),
            GateRationale(gate_id="G-9", text=ok),
        ),  # tak dikenal
        (GateRationale(gate_id="G-9", text=ok),),  # pintu hilang
        (),  # kosong
        (GateRationale(gate_id="G-1", text=ok), GateRationale(gate_id="G-1", text=ok)),  # ganda
        (GateRationale(gate_id="G-1", text="Bukaan 60 persen aman."),),  # angka karangan
        (GateRationale(gate_id="G-1", text="a" * 281),),  # terlalu panjang
        (GateRationale(gate_id="G-1", text="baris satu\nbaris dua"),),  # banyak baris
        (GateRationale(gate_id="G-1", text=""),),  # kosong
        (GateRationale(gate_id="G-1", text="   "),),  # spasi saja
    ]


@pytest.mark.parametrize("bad", _bad_outputs())
def test_compose_falls_back_to_template_for_unacceptable_model_output(bad) -> None:
    facts = _facts()
    assert compose_rationales(ScriptedModel(rationales=bad), facts) == template_rationales(facts)


def test_compose_falls_back_when_model_is_unavailable_or_returns_bad_shape() -> None:
    facts = _facts()
    with pytest.raises(ValidationError) as shape:
        GateRationale.model_validate({})
    for error in (ModelUnavailableError("down"), shape.value):
        model = ScriptedModel(rationale_error=error)
        assert compose_rationales(model, facts) == template_rationales(facts)


def test_template_is_deterministic_single_line_and_within_length() -> None:
    facts = _facts()
    first = template_rationales(facts)
    assert first == template_rationales(facts)
    (item,) = first
    assert item.gate_id == "G-1"
    assert "G-1" in item.text
    assert "\n" not in item.text
    assert 0 < len(item.text) <= 280


def test_template_mentions_locks_blocked_slots_feasible_and_demo_weather() -> None:
    gate = GateFact(
        gate_id="G-1",
        zone_id="Z-HILIR",
        min_opening_pct=50,
        max_opening_pct=50,
        locked_slots=1,
        blocked_slots=1,
        changed_slots=None,
        zone_peak_pct=None,
    )
    (item,) = template_rationales(
        _facts(solver_status="FEASIBLE", weather_is_demo=True, gates=(gate,))
    )
    for word in ("dikunci", "terhambat", "belum terbukti optimal", "DEMO"):
        assert word in item.text
    assert "%" in item.text and "Puncak" not in item.text


# --- build_decision_facts ---------------------------------------------------------------------


def _candidate_and_impact(snapshot, allocation):
    solved = solve_result("OPTIMAL", (allocation,))
    candidate = ValidatedCandidate.from_checked(solved, validate_hydraulic_plan(snapshot, solved))
    return candidate, evaluate_economic_and_fairness_impact(snapshot, candidate)


def test_build_decision_facts_counts_locked_blocked_and_changed_slots() -> None:
    snapshot = mini(lock=60, baseline=40)
    candidate, impact = _candidate_and_impact(snapshot, proposed(60, locked=True))
    weather = forecast_for(snapshot, S1 - timedelta(hours=1), is_demo=True)
    facts = build_decision_facts(snapshot, candidate, impact, weather)
    (gate,) = facts.gates
    assert facts.solver_status == "OPTIMAL"
    assert facts.weather_is_demo is True
    assert (gate.gate_id, gate.zone_id) == ("G-1", "Z-HILIR")
    assert (gate.min_opening_pct, gate.max_opening_pct) == (60, 60)
    assert (gate.locked_slots, gate.blocked_slots, gate.changed_slots) == (1, 0, 1)
    assert gate.zone_peak_pct == Decimal("100.0000")


def test_build_decision_facts_marks_unknown_comparison_as_none_not_zero() -> None:
    snapshot = mini()
    candidate, impact = _candidate_and_impact(snapshot, proposed(60))
    facts = build_decision_facts(snapshot, candidate, impact, forecast_for(snapshot, S1))
    (gate,) = facts.gates
    assert gate.changed_slots is None
    assert gate.zone_peak_pct is None


def test_build_decision_facts_counts_blocked_slots() -> None:
    snapshot = mini(blocked=True, actual=50, baseline=40)
    candidate, impact = _candidate_and_impact(snapshot, proposed(50))
    facts = build_decision_facts(snapshot, candidate, impact, forecast_for(snapshot, S1))
    assert facts.gates[0].blocked_slots == 1


@pytest.mark.parametrize(
    "text",
    [
        "Jadwal ini optimal dan aman.",
        "Draf ini sudah disetujui koordinator.",
        "Rencana final dan siap diterbitkan.",
        "Dijalankan otomatis tanpa tinjauan.",
        "Dibuka untuk publik.",
    ],
)
def test_compose_rejects_model_text_that_claims_optimal_approved_or_published(text) -> None:
    facts = _facts()
    hostile = (GateRationale(gate_id="G-1", text=text),)
    assert compose_rationales(ScriptedModel(rationales=hostile), facts) == template_rationales(
        facts
    )


def test_compose_appends_feasible_and_demo_disclosures_to_accepted_model_text() -> None:
    facts = _facts(solver_status="FEASIBLE", weather_is_demo=True)
    good = (GateRationale(gate_id="G-1", text="Bukaan dijaga di batas aman zona hilir."),)
    (item,) = compose_rationales(ScriptedModel(rationales=good), facts)
    assert item.text.startswith("Bukaan dijaga di batas aman zona hilir.")
    assert "belum terbukti optimal" in item.text
    assert "DEMO" in item.text


def test_compose_falls_back_when_disclosures_push_rationale_over_limit() -> None:
    facts = _facts(solver_status="FEASIBLE", weather_is_demo=True)
    too_long_with_notes = (GateRationale(gate_id="G-1", text="a" * 260),)
    assert compose_rationales(
        ScriptedModel(rationales=too_long_with_notes), facts
    ) == template_rationales(facts)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("   \n\t  ", DEFAULT_CLARIFICATION_QUESTION),
        ("Sudah optimal dan siap diterbitkan?", DEFAULT_CLARIFICATION_QUESTION),
        ("  Tanggal   berapa?  ", "Tanggal berapa?"),
    ],
)
def test_sanitize_clarification(raw: str, expected: str) -> None:
    assert sanitize_clarification(raw) == expected
