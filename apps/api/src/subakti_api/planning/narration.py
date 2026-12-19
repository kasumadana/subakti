"""Semua yang menyentuh teks LLM: penerjemahan tujuan, alasan per pintu, sanitasi dan cadangan.

Model hanya menulis kata-kata. Angka dan keputusan berasal dari solver, validator dan metrik, jadi
teks model yang memuat digit, menyebut pintu tak dikenal, atau berbentuk lain ditolak dan diganti
templat deterministik. Kegagalan model tidak pernah menghalangi jalur aman.
"""

from __future__ import annotations

import re

from pydantic import ValidationError

from subakti_api.planning.agent_contracts import (
    Clarification,
    DecisionFacts,
    GateFact,
    GateRationale,
    GoalContext,
    GoalDecision,
    ModelUnavailableError,
    Refusal,
    ValidatedCandidate,
    WeatherForecast,
)
from subakti_api.planning.contracts import FrozenSnapshot, ImpactMetrics
from subakti_api.planning.ports import PlannerModelPort
from subakti_api.planning.tools import baseline_openings

MAX_RATIONALE_CHARS = 280
DEFAULT_CLARIFICATION_QUESTION = "Mohon perjelas koridor atau waktu perencanaan."
# Klaim yang hanya boleh datang dari sistem: kandidat berlabel layak/optimal, persetujuan, terbit.
_CLAIM = re.compile(r"optimal|setuju|final|terbit|publik|otomatis", re.IGNORECASE)


def sanitize_clarification(question: str) -> str:
    """Bersihkan teks pertanyaan model sebelum masuk ke jejak."""
    clean = " ".join(question.split())
    if not clean or _CLAIM.search(clean):
        return DEFAULT_CLARIFICATION_QUESTION
    return clean[:MAX_RATIONALE_CHARS]


def resolve_goal(model: PlannerModelPort, instruction: str, context: GoalContext) -> GoalDecision:
    """Terjemahkan instruksi, lalu periksa koridor berizin dan waktu dalam horizon.

    Keputusan izin ada di sini, bukan di teks: koridor di luar daftar ditolak sebelum alat apa pun.
    `ModelUnavailableError` merambat ke pemanggil.
    """
    parsed = model.parse_goal(instruction, context)
    if isinstance(parsed, Clarification):
        return parsed
    if parsed.corridor_id not in {c.id for c in context.allowed_corridors}:
        return Refusal(reason="CORRIDOR_NOT_ALLOWED")
    if not context.horizon_start <= parsed.target_time < context.horizon_end:
        return Clarification(question="Waktu yang dimaksud berada di luar horizon perencanaan.")
    return parsed


def build_decision_facts(
    snapshot: FrozenSnapshot,
    candidate: ValidatedCandidate,
    impact: ImpactMetrics,
    weather: WeatherForecast,
) -> DecisionFacts:
    states = {(s.gate_id, s.slot_index): s for s in snapshot.gate_states}
    slot_index = {start: i for i, start in enumerate(snapshot.slot_starts)}
    baseline = baseline_openings(snapshot)
    peaks = {p.zone_id: p.proposed_pct for p in impact.zone_peaks}

    gates = []
    for gate in snapshot.gates:
        rows = [
            (slot_index[a.slot_start], a) for a in candidate.allocations if a.gate_id == gate.id
        ]
        openings = [a.opening_pct for _, a in rows]
        blocked = sum(
            1 for t, _ in rows if (s := states.get((gate.id, t))) is not None and s.blocked
        )
        changed = (
            None
            if baseline is None
            else sum(1 for t, a in rows if a.opening_pct != baseline[(gate.id, t)])
        )
        gates.append(
            GateFact(
                gate_id=gate.id,
                zone_id=gate.zone_id,
                min_opening_pct=min(openings),
                max_opening_pct=max(openings),
                locked_slots=sum(1 for _, a in rows if a.is_locked),
                blocked_slots=blocked,
                changed_slots=changed,
                zone_peak_pct=peaks.get(gate.zone_id),
            )
        )
    return DecisionFacts(
        solver_status=candidate.solver_status,
        weather_is_demo=weather.is_demo,
        gates=tuple(gates),
    )


def template_rationales(facts: DecisionFacts) -> tuple[GateRationale, ...]:
    """Alasan deterministik dari fakta. Tidak mengarang sebab di luar yang diketahui sistem."""
    return tuple(GateRationale(gate_id=g.gate_id, text=_template(g, facts)) for g in facts.gates)


def _template(gate: GateFact, facts: DecisionFacts) -> str:
    parts = [
        f"Pintu {gate.gate_id} dijaga {gate.min_opening_pct}%-{gate.max_opening_pct}% "
        f"untuk zona {gate.zone_id}."
    ]
    if gate.locked_slots:
        parts.append(f"{gate.locked_slots} slot dikunci koordinator dan dipatuhi.")
    if gate.blocked_slots:
        parts.append(f"{gate.blocked_slots} slot terhambat, bukaan mengikuti kondisi aktual.")
    if gate.zone_peak_pct is not None:
        parts.append(f"Puncak beban zona {gate.zone_peak_pct}% dari kapasitas.")
    return " ".join([*parts, *_disclosures(facts)])


def _disclosures(facts: DecisionFacts) -> list[str]:
    """Pengungkapan wajib yang tidak boleh hilang dari alasan, apa pun penulisnya."""
    notes = []
    if facts.solver_status == "FEASIBLE":
        notes.append("Kandidat layak, belum terbukti optimal.")
    if facts.weather_is_demo:
        notes.append("Prakiraan cuaca berlabel DEMO.")
    return notes


def _acceptable(drafted: tuple[GateRationale, ...], facts: DecisionFacts) -> bool:
    if sorted(r.gate_id for r in drafted) != sorted(g.gate_id for g in facts.gates):
        return False
    suffix_len = sum(len(note) + 1 for note in _disclosures(facts))
    return all(
        0 < len(r.text.strip())
        and len(r.text) + suffix_len <= MAX_RATIONALE_CHARS
        and "\n" not in r.text
        and "\r" not in r.text
        and not any(ch.isdigit() for ch in r.text)
        and not _CLAIM.search(r.text)
        for r in drafted
    )


def compose_rationales(model: PlannerModelPort, facts: DecisionFacts) -> tuple[GateRationale, ...]:
    """Alasan model bila lolos semua syarat bentuk. Selain itu, templat untuk seluruh pintu."""
    try:
        drafted = model.draft_rationales(facts)
    except (ModelUnavailableError, ValidationError):
        return template_rationales(facts)
    if not _acceptable(drafted, facts):
        return template_rationales(facts)
    by_id = {r.gate_id: r for r in drafted}
    notes = _disclosures(facts)
    return tuple(
        GateRationale(gate_id=g.gate_id, text=" ".join([by_id[g.gate_id].text, *notes]))
        for g in facts.gates
    )
