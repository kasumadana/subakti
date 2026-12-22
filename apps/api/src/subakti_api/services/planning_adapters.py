"""Concrete implementations of `subakti_api.planning.ports` outside `planning/`."""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from pydantic import AwareDatetime
from sqlalchemy import text
from sqlalchemy.orm import Session

from subakti_api.errors import ApiError
from subakti_api.planning.agent_contracts import ToolError, WeatherForecast, WeatherPoint
from subakti_api.planning.contracts import (
    Allocation,
    Cluster,
    FrozenSnapshot,
    Gate,
    GateSlotState,
    Measured,
    Parcel,
    Zone,
)
from subakti_api.planning.contracts import candidate_hash as compute_candidate_hash
from subakti_api.planning.ports import DraftReceipt, DraftSubmission
from subakti_api.schemas.auth import SessionMode
from subakti_api.schemas.common import OverlapStatus
from subakti_api.schemas.master import GateCondition, ParcelPhase
from subakti_api.schemas.snapshot import (
    CorridorSnapshotResponse,
    WeatherCompleteness,
    WeatherFreshness,
)

# Documented synthetic hydraulic defaults ONLY for DEMO/SANDBOX on seeded cor-tukad-badung
# when DB master columns are NULL (never used in OPERATIONAL mode). Units: SM_X10.
_DEMO_CORRIDOR_ID = "cor-tukad-badung"
_DEMO_ZONE_DEFAULTS: dict[str, tuple[int, int]] = {
    "hulu": (250, 40),
    "subak": (80, 10),
    "induk": (200, 40),
    "retensi": (120, 0),
    "hilir": (100, 30),
}
_DEMO_GATE_MAX_DISCHARGE: dict[str, int] = {
    "T-01": 60,
    "T-02": 80,
    "T-03": 100,
    "T-04": 100,
}
_DEMO_PARCEL_DEMAND_DEFAULTS: dict[ParcelPhase, tuple[int, int | None]] = {
    ParcelPhase.PERSEMAIAN: (10, None),
    ParcelPhase.VEGETATIF: (15, None),
    ParcelPhase.GENERATIF: (15, None),
    ParcelPhase.PANEN: (0, 50),
    ParcelPhase.BERA: (0, None),
}

# ponytail: InMemorySaver for single-process MVP; swap to PostgresSaver for multi-worker deployment
_GLOBAL_SAVER = InMemorySaver()


def _to_sm10(value: float | None) -> int | None:
    if value is None:
        return None
    return round(value * 10)


def _norm_utc_key(dt: datetime) -> datetime:
    return dt.astimezone(UTC).replace(microsecond=0)


def build_frozen_snapshot_dict(
    snapshot_out: CorridorSnapshotResponse,
    *,
    mode: SessionMode,
    blocked_gate_ids: Iterable[str] = (),
    rainfall_multiplier: float = 1.0,
) -> dict[str, Any]:
    """Convert BE-03 `CorridorSnapshotResponse` into A1 `FrozenSnapshot` JSON dict (`SM_X10`).

    - In `OPERATIONAL` mode, NULL values are NEVER fabricated.
    - In `DEMO`/`SANDBOX` mode on `cor-tukad-badung`, documented synthetic defaults fill NULLs only.
    """
    use_demo_defaults = (
        mode in (SessionMode.DEMO, SessionMode.SANDBOX)
        and snapshot_out.corridor.corridor_id == _DEMO_CORRIDOR_ID
        and snapshot_out.corridor.origin == "SYNTHETIC_DEMO"
    )

    series = snapshot_out.weather.series
    if not series:
        slot_starts: tuple[datetime, ...] = ()
        downstream_by_slot: list[float | None] = []
    else:
        slot_starts = tuple(s.slot_start for s in series)
        downstream_by_slot = [
            s.downstream_precipitation.value if s.downstream_precipitation is not None else None
            for s in series
        ]

    n_slots = len(slot_starts)
    zones: list[Zone] = []
    for z in snapshot_out.topology.zones:
        demo_cap, demo_base = _DEMO_ZONE_DEFAULTS.get(z.zone_id, (100, 0))
        raw_cap = z.safe_capacity.value if z.safe_capacity is not None else None
        cap_val = _to_sm10(raw_cap)
        if cap_val is None and use_demo_defaults:
            cap_val = demo_cap
        cap_measured = (
            Measured(value=cap_val)
            if cap_val is not None
            else Measured(value=None, missing_reason="INSUFFICIENT_DATA")
        )

        raw_base = z.base_flow.value if z.base_flow is not None else None
        base_int = _to_sm10(raw_base)
        base_flows: list[Measured] = []
        for idx in range(n_slots):
            if base_int is not None:
                if (
                    mode == SessionMode.SANDBOX
                    and rainfall_multiplier != 1.0
                    and z.zone_id == "hilir"
                ):
                    rain_mm = downstream_by_slot[idx] if idx < len(downstream_by_slot) else None
                    delta_runoff = round((rain_mm or 0.0) * 3.0 * (rainfall_multiplier - 1.0))
                    val = max(0, base_int + delta_runoff)
                else:
                    val = base_int
            elif use_demo_defaults:
                rain_mm = downstream_by_slot[idx] if idx < len(downstream_by_slot) else None
                runoff = (
                    round((rain_mm or 0.0) * 3.0 * rainfall_multiplier)
                    if z.zone_id == "hilir"
                    else 0
                )
                val = demo_base + runoff
            else:
                val = None
            base_flows.append(
                Measured(value=val)
                if val is not None
                else Measured(value=None, missing_reason="INSUFFICIENT_DATA")
            )
        zones.append(Zone(id=z.zone_id, capacity=cap_measured, base_flow=tuple(base_flows)))

    gates: list[Gate] = []
    for g in snapshot_out.topology.gates:
        raw_max = g.max_discharge.value if g.max_discharge is not None else None
        max_val = _to_sm10(raw_max)
        if max_val is None and use_demo_defaults:
            max_val = _DEMO_GATE_MAX_DISCHARGE.get(g.gate_id, 100)
        gates.append(
            Gate(
                id=g.gate_id,
                zone_id=g.to_zone_id,
                max_discharge=(
                    Measured(value=max_val)
                    if max_val is not None
                    else Measured(value=None, missing_reason="INSUFFICIENT_DATA")
                ),
            )
        )

    parcels: list[Parcel] = []
    for p in snapshot_out.topology.parcels:
        demo_min, demo_max = _DEMO_PARCEL_DEMAND_DEFAULTS.get(p.phase, (0, None))
        raw_min = p.min_demand.value if p.min_demand is not None else None
        raw_max = p.max_demand.value if p.max_demand is not None else None
        min_val = _to_sm10(raw_min)
        max_val = _to_sm10(raw_max)

        if min_val is None and use_demo_defaults:
            min_val = demo_min
        if max_val is None and use_demo_defaults and p.phase == ParcelPhase.PANEN:
            max_val = demo_max

        # On PANEN phase in OPERATIONAL mode, missing maxDemand invalidates demand bounds.
        if not use_demo_defaults and p.phase == ParcelPhase.PANEN and max_val is None:
            min_measured = Measured(value=None, missing_reason="MISSING_HARVEST_BOUND")
        elif min_val is None:
            min_measured = Measured(value=None, missing_reason="INSUFFICIENT_DATA")
        else:
            min_measured = Measured(value=min_val)

        parcels.append(
            Parcel(
                id=p.parcel_id,
                gate_id=p.supply_gate_id,
                demand_min=tuple(min_measured for _ in range(n_slots)),
                demand_max=tuple(max_val for _ in range(n_slots)),
            )
        )

    lock_map: dict[tuple[str, datetime], int] = {
        (lock.gate_id, _norm_utc_key(lock.slot_start)): lock.opening_pct
        for lock in snapshot_out.locks
    }
    forced_blocked = set(blocked_gate_ids)
    gate_states: list[GateSlotState] = []
    for g in snapshot_out.topology.gates:
        is_blocked = g.condition == GateCondition.BLOCKED or g.gate_id in forced_blocked
        baseline_opening = snapshot_out.baseline_policy.initial_openings.get(g.gate_id)
        for idx, slot_start in enumerate(slot_starts):
            lock_val = lock_map.get((g.gate_id, _norm_utc_key(slot_start)))
            gate_states.append(
                GateSlotState(
                    gate_id=g.gate_id,
                    slot_index=idx,
                    actual_opening=g.actual_opening_pct,
                    blocked=is_blocked,
                    lock=lock_val,
                    baseline_opening=baseline_opening,
                )
            )

    clusters: list[Cluster] = []
    for c in snapshot_out.topology.clusters:
        if c.overlap_status == OverlapStatus.DISJOINT_VERIFIED:
            unit_ids: tuple[str, ...] | None = tuple(
                f"{c.cluster_id}:u{i}" for i in range(c.unit_count)
            )
        else:
            unit_ids = None
        clusters.append(Cluster(id=c.cluster_id, zone_id=c.zone_id, unit_ids=unit_ids))

    snapshot = FrozenSnapshot(
        snapshot_id=snapshot_out.snapshot_id,
        unit_basis="SYNTHETIC_MODEL",
        slot_starts=slot_starts,
        zones=tuple(zones),
        gates=tuple(gates),
        gate_states=tuple(gate_states),
        parcels=tuple(parcels),
        clusters=tuple(clusters),
    )
    return snapshot.model_dump(mode="json", by_alias=True)


class DbSnapshotReaderPort:
    """In-run `SnapshotReaderPort` returning the frozen snapshot captured when the run started."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def get_frozen_snapshot(self, *, corridor_id: str, snapshot_id: str) -> dict[str, Any]:
        return self._payload


class DbWeatherPort:
    """`WeatherPort` backed by the frozen `CorridorSnapshotResponse.weather` payload."""

    def __init__(
        self,
        snapshot_out: CorridorSnapshotResponse,
        *,
        mode: SessionMode,
        rainfall_multiplier: float = 1.0,
    ) -> None:
        self._snapshot_out = snapshot_out
        self._mode = mode
        self._rainfall_multiplier = rainfall_multiplier

    def get_forecast(
        self, *, corridor_id: str, slot_starts: tuple[AwareDatetime, ...]
    ) -> WeatherForecast:
        wx = self._snapshot_out.weather
        if (
            wx.freshness == WeatherFreshness.UNAVAILABLE
            or wx.completeness == WeatherCompleteness.MISSING
            or not wx.series
        ):
            raise ToolError("WEATHER_UNAVAILABLE")
        if wx.freshness == WeatherFreshness.STALE:
            raise ToolError("WEATHER_STALE")

        scale = (
            Decimal(str(self._rainfall_multiplier))
            if self._mode == SessionMode.SANDBOX and self._rainfall_multiplier != 1.0
            else None
        )
        points_by_start = {_norm_utc_key(s.slot_start): s for s in wx.series}
        points: list[WeatherPoint] = []
        for start in slot_starts:
            slot = points_by_start.get(_norm_utc_key(start))
            if slot is None:
                raise ToolError("WEATHER_UNAVAILABLE")
            up = (
                Decimal(str(slot.upstream_precipitation.value))
                if slot.upstream_precipitation is not None
                else None
            )
            down = (
                Decimal(str(slot.downstream_precipitation.value))
                if slot.downstream_precipitation is not None
                else None
            )
            if scale is not None:
                if up is not None:
                    up = max(Decimal(0), up * scale)
                if down is not None:
                    down = max(Decimal(0), down * scale)
            points.append(WeatherPoint(slot_start=start, upstream_mm=up, downstream_mm=down))

        fetched_at = wx.fetched_at or self._snapshot_out.captured_at
        is_demo = wx.source == "SYNTHETIC_FIXTURE" or self._mode != SessionMode.OPERATIONAL
        return WeatherForecast(
            corridor_id=corridor_id,
            source=wx.source,
            fetched_at=fetched_at,
            is_demo=is_demo,
            points=tuple(points),
        )


class DbDraftWriterPort:
    """Strict `DraftWriterPort` with only `create_draft` (idempotent on `(run_id, draft_key)`)."""

    def __init__(
        self,
        db: Session,
        *,
        corridor_id: str,
        mode: SessionMode,
        isolation_session_id: str,
        baseline_openings: dict[str, int | None],
        slot_starts: tuple[datetime, ...],
        created_by: str,
    ) -> None:
        self._db = db
        self._corridor_id = corridor_id
        self._mode = mode
        self._isolation_session_id = isolation_session_id
        self._baseline_openings = baseline_openings
        self._slot_starts = slot_starts
        self._created_by = created_by

    def create_draft(self, submission: DraftSubmission) -> DraftReceipt:
        allocations = tuple(Allocation.model_validate(a) for a in submission.allocations)
        recomputed = compute_candidate_hash(allocations)
        if recomputed != submission.candidate_hash:
            raise ValueError("CANDIDATE_HASH_MISMATCH")

        # Serialize version_number allocation and idempotent (run_id, draft_key) checks per corridor
        self._db.execute(
            text("SELECT 1 FROM corridors WHERE id = :corridor_id FOR UPDATE"),
            {"corridor_id": self._corridor_id},
        )

        existing = (
            self._db.execute(
                text(
                    """
                    SELECT sv.id, sv.current_revision, sr.candidate_hash
                    FROM schedule_versions sv
                    JOIN schedule_revisions sr
                      ON sr.version_id = sv.id AND sr.revision = 1
                    WHERE sv.run_id = :run_id AND sv.draft_key = :draft_key
                    LIMIT 1
                    """
                ),
                {"run_id": submission.run_id, "draft_key": submission.draft_key},
            )
            .mappings()
            .first()
        )
        if existing is not None:
            if existing["candidate_hash"] != submission.candidate_hash:
                raise ApiError(
                    status_code=409,
                    code="IDEMPOTENCY_PAYLOAD_MISMATCH",
                    message="Kunci draf sudah dipakai dengan isi kandidat berbeda.",
                )
            return DraftReceipt(
                version_id=str(existing["id"]),
                revision=int(existing["current_revision"]),
                deduplicated=True,
            )

        next_version_number = int(
            self._db.execute(
                text(
                    """
                    SELECT COALESCE(MAX(version_number), 0) + 1
                    FROM schedule_versions
                    WHERE corridor_id = :corridor_id
                      AND mode = :mode
                      AND isolation_session_id = :isolation_session_id
                    """
                ),
                {
                    "corridor_id": self._corridor_id,
                    "mode": self._mode.value,
                    "isolation_session_id": self._isolation_session_id,
                },
            ).scalar_one()
        )
        version_id = f"ver_{uuid4().hex[:16]}"

        self._db.execute(
            text(
                """
                INSERT INTO schedule_versions (
                    id, corridor_id, run_id, draft_key, version_number, current_revision,
                    mode, isolation_session_id, status
                )
                VALUES (
                    :id, :corridor_id, :run_id, :draft_key, :version_number, 1,
                    :mode, :isolation_session_id, 'DRAFT'
                )
                """
            ),
            {
                "id": version_id,
                "corridor_id": self._corridor_id,
                "run_id": submission.run_id,
                "draft_key": submission.draft_key,
                "version_number": next_version_number,
                "mode": self._mode.value,
                "isolation_session_id": self._isolation_session_id,
            },
        )
        self._db.execute(
            text(
                """
                INSERT INTO schedule_revisions (
                    version_id, revision, input_snapshot_hash, solver_status, candidate_hash,
                    validation_status, validator_version, violations_json, impact_metrics_json,
                    metric_definition_version, baseline_ref, rationales_json, created_by
                )
                VALUES (
                    :version_id, 1, :input_snapshot_hash, :solver_status, :candidate_hash,
                    :validation_status, :validator_version,
                    CAST(:violations_json AS jsonb), CAST(:impact_metrics_json AS jsonb),
                    :metric_definition_version, :baseline_ref,
                    CAST(:rationales_json AS jsonb), :created_by
                )
                """
            ),
            {
                "version_id": version_id,
                "input_snapshot_hash": submission.input_snapshot_hash,
                "solver_status": submission.solver_status,
                "candidate_hash": submission.candidate_hash,
                "validation_status": submission.validation_status,
                "validator_version": submission.validator_version,
                "violations_json": json.dumps(list(submission.violations)),
                "impact_metrics_json": (
                    json.dumps(submission.impact_metrics)
                    if submission.impact_metrics is not None
                    else None
                ),
                "metric_definition_version": submission.metric_definition_version,
                "baseline_ref": submission.baseline_ref,
                "rationales_json": json.dumps(list(submission.rationales)),
                "created_by": self._created_by,
            },
        )

        for alloc in allocations:
            self._db.execute(
                text(
                    """
                    INSERT INTO schedule_allocations (
                        version_id, revision, kind, gate_id, slot_start, opening_pct,
                        is_locked, locked_by
                    )
                    VALUES (
                        :version_id, 1, :kind, :gate_id, :slot_start, :opening_pct,
                        :is_locked, :locked_by
                    )
                    """
                ),
                {
                    "version_id": version_id,
                    "kind": alloc.kind,
                    "gate_id": alloc.gate_id,
                    "slot_start": alloc.slot_start,
                    "opening_pct": alloc.opening_pct,
                    "is_locked": alloc.is_locked,
                    "locked_by": self._created_by if alloc.is_locked else None,
                },
            )

        for gate_id, opening in self._baseline_openings.items():
            if opening is None:
                continue
            for slot_start in self._slot_starts:
                self._db.execute(
                    text(
                        """
                        INSERT INTO schedule_allocations (
                            version_id, revision, kind, gate_id, slot_start, opening_pct,
                            is_locked, locked_by
                        )
                        VALUES (
                            :version_id, 1, 'BASELINE', :gate_id, :slot_start, :opening_pct,
                            false, NULL
                        )
                        ON CONFLICT DO NOTHING
                        """
                    ),
                    {
                        "version_id": version_id,
                        "gate_id": gate_id,
                        "slot_start": slot_start,
                        "opening_pct": opening,
                    },
                )

        self._db.commit()
        return DraftReceipt(version_id=version_id, revision=1, deduplicated=False)


class InMemoryCheckpointerPort:
    """Singleton `CheckpointerPort` wrapping LangGraph `InMemorySaver`."""

    def get_checkpointer(self) -> InMemorySaver:
        return _GLOBAL_SAVER
