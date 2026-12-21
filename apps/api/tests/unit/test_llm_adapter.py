"""Unit tests for Google AI Studio (Gemini) and deterministic PlannerModelPort adapters."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import httpx
import pytest

from subakti_api.planning.agent_contracts import (
    Clarification,
    CorridorRef,
    DecisionFacts,
    GateFact,
    Goal,
    GoalContext,
    ModelUnavailableError,
)
from subakti_api.services.llm import DeterministicPlannerModel, GeminiPlannerModel

WITA = ZoneInfo("Asia/Makassar")


def _context(multi: bool = False) -> GoalContext:
    corridors = (
        (
            CorridorRef(id="cor-tukad-badung", name="Tukad Badung — Gajah Mada"),
            CorridorRef(id="cor-other", name="Koridor Lain"),
        )
        if multi
        else (CorridorRef(id="cor-tukad-badung", name="Tukad Badung — Gajah Mada"),)
    )
    return GoalContext(
        allowed_corridors=corridors,
        horizon_start=datetime(2026, 12, 15, 0, 0, tzinfo=WITA),
        horizon_end=datetime(2026, 12, 16, 0, 0, tzinfo=WITA),
        now=datetime(2026, 12, 15, 14, 0, tzinfo=WITA),
    )


def _facts() -> DecisionFacts:
    return DecisionFacts(
        solver_status="OPTIMAL",
        weather_is_demo=True,
        gates=(
            GateFact(
                gate_id="T-01",
                zone_id="subak",
                min_opening_pct=40,
                max_opening_pct=50,
                locked_slots=0,
                blocked_slots=0,
                changed_slots=2,
                zone_peak_pct=Decimal("45.0000"),
            ),
        ),
    )


def test_deterministic_parse_goal_and_template_fallback() -> None:
    model = DeterministicPlannerModel()
    goal = model.parse_goal("Optimalkan Tukad Badung pukul 16:00", _context())
    assert isinstance(goal, Goal)
    assert goal.corridor_id == "cor-tukad-badung"
    assert goal.target_time.hour == 16

    ambiguous = model.parse_goal("Optimalkan jadwal besok", _context(multi=True))
    assert isinstance(ambiguous, Clarification)

    unauth = model.parse_goal("Atur cor-rahasia sekarang", _context())
    assert isinstance(unauth, Goal)
    assert unauth.corridor_id == "cor-rahasia"

    with pytest.raises(ModelUnavailableError):
        model.draft_rationales(_facts())


def test_gemini_parse_goal_and_rationales_with_mock_transport() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        if len(captured) == 1:
            payload = {
                "kind": "GOAL",
                "corridorId": "cor-tukad-badung",
                "targetTime": "2026-12-15T16:00:00+08:00",
            }
        else:
            payload = {
                "rationales": [
                    {
                        "gateId": "T-01",
                        "text": "Aliran irigasi dijaga seimbang agar zona hilir tetap aman.",
                    }
                ]
            }
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    model = GeminiPlannerModel(
        api_key="test-key-secret",
        model="gemini-3.5-flash-lite",
        base_url="https://generativelanguage.googleapis.com/v1beta",
        client=client,
    )

    goal = model.parse_goal("Optimalkan hilir jam 16.00", _context())
    assert isinstance(goal, Goal)
    assert goal.corridor_id == "cor-tukad-badung"
    assert goal.target_time.hour == 16

    rationales = model.draft_rationales(_facts())
    assert len(rationales) == 1
    assert rationales[0].gate_id == "T-01"

    assert len(captured) == 2
    for req in captured:
        assert "gemini-3.5-flash-lite:generateContent" in str(req.url)
        assert req.headers["x-goog-api-key"] == "test-key-secret"
        assert "test-key-secret" not in req.content.decode("utf-8")
        assert "user_id" not in req.content.decode("utf-8")


def test_gemini_wraps_http_and_json_errors() -> None:
    def fail_500(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="upstream error")

    def bad_json(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "not-json"}]}}]},
        )

    m_500 = GeminiPlannerModel(
        api_key="k",
        model="gemini-3.5-flash-lite",
        base_url="https://example.invalid/v1beta",
        client=httpx.Client(transport=httpx.MockTransport(fail_500)),
    )
    with pytest.raises(ModelUnavailableError, match="GEMINI_STATUS_500"):
        m_500.parse_goal("Cek", _context())

    m_bad = GeminiPlannerModel(
        api_key="k",
        model="gemini-3.5-flash-lite",
        base_url="https://example.invalid/v1beta",
        client=httpx.Client(transport=httpx.MockTransport(bad_json)),
    )
    with pytest.raises(ModelUnavailableError, match="GEMINI_INVALID_JSON"):
        m_bad.draft_rationales(_facts())
