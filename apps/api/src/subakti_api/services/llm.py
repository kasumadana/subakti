"""LLM provider adapters implementing `PlannerModelPort` (D02).

Supports Google AI Studio REST API (`gemini-3.5-flash-lite` by default via `httpx`, no extra SDK)
and a zero-cost deterministic fallback when `GEMINI_API_KEY` is unset.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from subakti_api.config import settings
from subakti_api.planning.agent_contracts import (
    Clarification,
    DecisionFacts,
    GateRationale,
    Goal,
    GoalContext,
    ModelUnavailableError,
)
from subakti_api.planning.ports import PlannerModelPort

_CORRIDOR_ID_RE = re.compile(r"\bcor-[a-z0-9-]+\b", re.IGNORECASE)
_NON_CORRIDOR_PREFIX_RE = re.compile(
    r"\b(?:pintu|gate|zona|zone|petak|parcel|klaster|cluster)\s+$",
    re.IGNORECASE,
)
_HOUR_RE = re.compile(r"\b([01]?\d|2[0-3])[:.]00\b")

_GOAL_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "kind": {"type": "STRING", "enum": ["GOAL", "CLARIFICATION"]},
        "corridorId": {"type": "STRING"},
        "targetTime": {"type": "STRING"},
        "question": {"type": "STRING"},
    },
    "required": ["kind"],
}

_RATIONALES_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "rationales": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "gateId": {"type": "STRING"},
                    "text": {"type": "STRING"},
                },
                "required": ["gateId", "text"],
            },
        }
    },
    "required": ["rationales"],
}


class DeterministicPlannerModel:
    """Zero-network rule-based `PlannerModelPort` fallback (used when no LLM key is configured)."""

    def parse_goal(self, instruction: str, context: GoalContext) -> Goal | Clarification:
        text = instruction.strip()
        if not text:
            return Clarification(question="Mohon jelaskan tujuan perencanaan koridor.")

        lowered = text.lower()
        allowed_ids = {c.id for c in context.allowed_corridors}

        # Check explicit corridor IDs first so unauthorized IDs trigger Refusal in resolve_goal.
        # Ignore IDs preceded by object labels like "pintu cor-xxx-g1" so gate IDs do not collide.
        mentioned_ids = [
            m.group(0).lower()
            for m in _CORRIDOR_ID_RE.finditer(text)
            if not _NON_CORRIDOR_PREFIX_RE.search(text[: m.start()])
        ]
        corridor_id: str | None = None
        for cid in mentioned_ids:
            if cid not in allowed_ids:
                corridor_id = cid
                break
            corridor_id = cid

        if corridor_id is None:
            for ref in context.allowed_corridors:
                if ref.id.lower() in lowered or ref.name.lower() in lowered:
                    corridor_id = ref.id
                    break

        if corridor_id is None:
            if len(context.allowed_corridors) == 1:
                corridor_id = context.allowed_corridors[0].id
            else:
                return Clarification(question="Mohon sebutkan nama atau ID koridor yang dimaksud.")

        tz = context.horizon_start.tzinfo or ZoneInfo("Asia/Makassar")
        target_time: datetime
        hour_match = _HOUR_RE.search(text)
        if hour_match:
            hour = int(hour_match.group(1))
            local_start = context.horizon_start.astimezone(tz)
            target_time = local_start.replace(hour=hour, minute=0, second=0, microsecond=0)
        else:
            if context.horizon_start <= context.now < context.horizon_end:
                target_time = context.now
            else:
                target_time = context.horizon_start

        return Goal(trigger="COMMAND", corridor_id=corridor_id, target_time=target_time)

    def draft_rationales(self, facts: DecisionFacts) -> tuple[GateRationale, ...]:
        # Force deterministic template rationales with verified system numbers.
        raise ModelUnavailableError("DETERMINISTIC_TEMPLATE_ONLY")


class GeminiPlannerModel:
    """Google AI Studio REST adapter implementing `PlannerModelPort` without extra SDKs."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        timeout_seconds: float = 10.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._client = client

    def _generate_json(
        self,
        *,
        system_prompt: str,
        user_payload: dict[str, Any],
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        url = f"{self._base_url}/models/{self._model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": json.dumps(user_payload, ensure_ascii=True)}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
                "responseSchema": schema,
            },
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }
        try:
            if self._client is not None:
                resp = self._client.post(
                    url, headers=headers, json=body, timeout=self._timeout_seconds
                )
            else:
                with httpx.Client(timeout=self._timeout_seconds) as client:
                    resp = client.post(url, headers=headers, json=body)
        except httpx.HTTPError as exc:
            raise ModelUnavailableError(f"GEMINI_HTTP_ERROR: {type(exc).__name__}") from exc

        if resp.status_code != 200:
            raise ModelUnavailableError(f"GEMINI_STATUS_{resp.status_code}")

        try:
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ModelUnavailableError("GEMINI_INVALID_JSON") from exc

        if not isinstance(parsed, dict):
            raise ModelUnavailableError("GEMINI_NON_OBJECT_JSON")
        return parsed

    def parse_goal(self, instruction: str, context: GoalContext) -> Goal | Clarification:
        # Strict privacy allowlist: only instruction, allowed corridor IDs/names, and time bounds.
        user_payload = {
            "instruction": instruction,
            "allowedCorridors": [{"id": c.id, "name": c.name} for c in context.allowed_corridors],
            "horizonStart": context.horizon_start.isoformat(),
            "horizonEnd": context.horizon_end.isoformat(),
            "now": context.now.isoformat(),
        }
        system_prompt = (
            "Translate the coordinator's water-control instruction into a structured goal JSON. "
            "Pick corridorId from allowedCorridors (or the exact unauthorized ID if requested). "
            "targetTime must be an ISO-8601 offset timestamp inside [horizonStart, horizonEnd). "
            "If ambiguous, return kind='CLARIFICATION' with a short Indonesian question."
        )
        raw = self._generate_json(
            system_prompt=system_prompt,
            user_payload=user_payload,
            schema=_GOAL_SCHEMA,
        )
        kind = raw.get("kind")
        if kind == "CLARIFICATION":
            question = str(raw.get("question") or "").strip()
            if not question:
                raise ModelUnavailableError("GEMINI_EMPTY_CLARIFICATION")
            return Clarification(question=question)
        if kind == "GOAL":
            corridor_id = raw.get("corridorId")
            target_time = raw.get("targetTime")
            if not isinstance(corridor_id, str) or not isinstance(target_time, str):
                raise ModelUnavailableError("GEMINI_MISSING_GOAL_FIELDS")
            try:
                return Goal(
                    trigger="COMMAND",
                    corridor_id=corridor_id,
                    target_time=datetime.fromisoformat(target_time),
                )
            except ValueError as exc:
                raise ModelUnavailableError("GEMINI_INVALID_TARGET_TIME") from exc
        raise ModelUnavailableError("GEMINI_UNKNOWN_GOAL_KIND")

    def draft_rationales(self, facts: DecisionFacts) -> tuple[GateRationale, ...]:
        system_prompt = (
            "Write ONE concise Indonesian trade-off rationale sentence per gateId in facts.gates. "
            "HARD RULES: Do NOT include ANY digits (0-9). Do NOT use the words: "
            "optimal, setuju, final, terbit, publik, otomatis. Single line, max 200 chars each."
        )
        raw = self._generate_json(
            system_prompt=system_prompt,
            user_payload=facts.model_dump(mode="json"),
            schema=_RATIONALES_SCHEMA,
        )
        items = raw.get("rationales")
        if not isinstance(items, list):
            raise ModelUnavailableError("GEMINI_INVALID_RATIONALES")
        out: list[GateRationale] = []
        for item in items:
            if not isinstance(item, dict):
                raise ModelUnavailableError("GEMINI_INVALID_RATIONALE_ITEM")
            gate_id = item.get("gateId")
            text = item.get("text")
            if not isinstance(gate_id, str) or not isinstance(text, str):
                raise ModelUnavailableError("GEMINI_INVALID_RATIONALE_FIELDS")
            out.append(GateRationale(gate_id=gate_id, text=text.strip()))
        return tuple(out)


def build_planner_model() -> tuple[PlannerModelPort, str, str]:
    """Select Google AI Studio when GEMINI_API_KEY is configured, else deterministic fallback."""
    api_key = settings.gemini_api_key.strip()
    if api_key:
        return (
            GeminiPlannerModel(
                api_key=api_key,
                model=settings.gemini_model,
                base_url=settings.gemini_base_url,
                timeout_seconds=settings.gemini_timeout_seconds,
            ),
            "google-ai-studio",
            settings.gemini_model,
        )
    return DeterministicPlannerModel(), "deterministic", "rule-based"
