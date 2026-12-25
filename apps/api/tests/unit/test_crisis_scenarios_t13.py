"""Deterministic 3-scenario crisis tests running the real LangGraph + CP-SAT + validator stack.

No PostgreSQL connection is required: topology mirrors `migrations/seeds/demo_hujan_hulu.py`
and weather uses `build_ephemeral_fixture_weather` (`HUJAN_HULU_FIXTURE_MM`).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from migrations.seeds.demo_hujan_hulu import (
    CLUSTERS,
    CORRIDOR_ID,
    GATES,
    PARCELS,
    PUBLIC_SLUG,
    ZONES,
)

from subakti_api.planning.agent_contracts import (
    AgentResult,
    CorridorRef,
    GoalContext,
    ToolError,
    WeatherForecast,
)
from subakti_api.planning.graph import AgentDeps, build_graph, start_run
from subakti_api.planning.ports import DraftReceipt, DraftSubmission
from subakti_api.schemas.auth import SessionMode
from subakti_api.schemas.common import OverlapStatus
from subakti_api.schemas.master import GateCondition, ParcelPhase, UnitBasis
from subakti_api.schemas.snapshot import (
    BaselinePolicyOut,
    CorridorSnapshotResponse,
    HorizonOut,
    NullableQuantityOut,
    QuantityOut,
    SnapshotClusterOut,
    SnapshotCorridorOut,
    SnapshotGateOut,
    SnapshotParcelOut,
    SnapshotTopologyOut,
    SnapshotZoneOut,
)
from subakti_api.services.llm import DeterministicPlannerModel
from subakti_api.services.planning_adapters import (
    DbSnapshotReaderPort,
    DbWeatherPort,
    InMemoryCheckpointerPort,
    build_frozen_snapshot_dict,
)
from subakti_api.services.weather import (
    DEFAULT_DEMO_HORIZON_DATE,
    DEFAULT_DEMO_REFERENCE_HOUR,
    build_ephemeral_fixture_weather,
)

WITA = ZoneInfo("Asia/Makassar")
FIXED_NOW = datetime.combine(
    DEFAULT_DEMO_HORIZON_DATE,
    time(DEFAULT_DEMO_REFERENCE_HOUR, 0),
    tzinfo=WITA,
)


class _RecordingDraftWriter:
    def __init__(self) -> None:
        self.submissions: list[DraftSubmission] = []

    def create_draft(self, submission: DraftSubmission) -> DraftReceipt:
        self.submissions.append(submission)
        return DraftReceipt(
            version_id=f"ver_t13_{len(self.submissions)}",
            revision=1,
            deduplicated=False,
        )


class _UnavailableWeatherPort:
    def get_forecast(
        self, *, corridor_id: str, slot_starts: tuple[datetime, ...]
    ) -> WeatherForecast:
        raise ToolError("WEATHER_UNAVAILABLE")


def build_demo_snapshot_response() -> CorridorSnapshotResponse:
    """Build a `CorridorSnapshotResponse` mirroring seeded `demo_hujan_hulu` without DB access."""
    horizon_start = datetime.combine(DEFAULT_DEMO_HORIZON_DATE, time(0, 0), tzinfo=WITA)
    horizon_end = horizon_start + timedelta(days=1)
    weather = build_ephemeral_fixture_weather(
        corridor_id=CORRIDOR_ID,
        tz_name="Asia/Makassar",
        horizon_date=DEFAULT_DEMO_HORIZON_DATE,
        now=FIXED_NOW,
        frozen_through=FIXED_NOW,
    )
    assert weather is not None

    zones = [
        SnapshotZoneOut(
            zoneId=zid,
            name=name,
            zoneType=ztype,
            safeCapacity=QuantityOut(value=cap, unit=unit) if cap is not None else None,
            baseFlow=None,
            retention=None,
            missingReason=None,
            geometry=None,
            geometrySource="NONE",
        )
        for zid, name, ztype, cap, unit in ZONES
    ]
    gates = [
        SnapshotGateOut(
            gateId=gid,
            name=name,
            fromZoneId=from_z,
            toZoneId=to_z,
            maxDischarge=None,
            actualOpeningPct=actual_pct,
            observedAt=FIXED_NOW,
            condition=GateCondition.OPERATIONAL,
            missingReason=None,
        )
        for gid, name, from_z, to_z, actual_pct in GATES
    ]
    parcels = [
        SnapshotParcelOut(
            parcelId=pid,
            name=name,
            supplyGateId=gate_id,
            zoneId=zid,
            phase=ParcelPhase(phase),
            areaHa=None,
            minDemand=None,
            maxDemand=None,
            effectiveDate=date(2026, 12, 15),
            missingReason=None,
        )
        for pid, name, gate_id, zid, phase in PARCELS
    ]
    clusters = [
        SnapshotClusterOut(
            clusterId=cid,
            name=name,
            zoneId=zid,
            unitCount=units,
            overlapStatus=OverlapStatus.UNKNOWN,
            exposureThresholdPct=100,
            method="UNIQUE_UNITS_AT_LEAST_ONCE",
            source="SYNTHETIC_DEMO",
            effectiveDate=date(2026, 12, 15),
            origin="SYNTHETIC_DEMO",
        )
        for cid, name, zid, units in CLUSTERS
    ]

    return CorridorSnapshotResponse(
        schemaVersion="0.3.0",
        snapshotId="snap_t13_demo_hujan_hulu",
        inputSnapshotHash="sha256:t13-demo-hujan-hulu",
        corridor=SnapshotCorridorOut(
            corridorId=CORRIDOR_ID,
            name="Tukad Badung — Gajah Mada",
            publicSlug=PUBLIC_SLUG,
            timezone="Asia/Makassar",
            mode=SessionMode.DEMO,
            origin="SYNTHETIC_DEMO",
            masterVersion=1,
            alertStatus="WATCH",
            alertSource="SYNTHETIC_DEMO",
        ),
        capturedAt=FIXED_NOW.astimezone(UTC),
        horizon=HorizonOut(
            kind="CALENDAR_DAY",
            start=horizon_start,
            end=horizon_end,
            intervalMinutes=60,
            slotCount=24,
            frozenThrough=FIXED_NOW,
        ),
        baselinePolicy=BaselinePolicyOut(
            kind="HOLD_INITIAL_OPENING",
            version="baseline-v1",
            source="CAPTURED_ACTUAL_OPENINGS",
            initialOpenings={gid: actual_pct for gid, _, _, _, actual_pct in GATES},
        ),
        locks=[],
        weather=weather,
        topology=SnapshotTopologyOut(
            geometryMode="SCHEMATIC_ONLY",
            unitBasis=UnitBasis.SYNTHETIC_MODEL,
            decisionStepPct=10,
            sourceSupply=None,
            runoffCoefficient=NullableQuantityOut(
                value=None, unit="sm/mm", missingReason="PENDING_C03_SCENARIO"
            ),
            zones=zones,
            gates=gates,
            parcels=parcels,
            clusters=clusters,
        ),
        dataIssues=[],
    )


def execute_crisis_scenario(
    *,
    instruction: str,
    rainfall_multiplier: float = 1.0,
    blocked_gate_ids: tuple[str, ...] = (),
    weather_unavailable: bool = False,
) -> tuple[AgentResult, _RecordingDraftWriter]:
    """Execute one crisis scenario end-to-end through the real LangGraph orchestrator."""
    snap_out = build_demo_snapshot_response()
    mode = SessionMode.SANDBOX if rainfall_multiplier != 1.0 else SessionMode.DEMO
    frozen_dict = build_frozen_snapshot_dict(
        snap_out,
        mode=mode,
        blocked_gate_ids=blocked_gate_ids,
        rainfall_multiplier=rainfall_multiplier,
    )
    writer = _RecordingDraftWriter()
    weather_port = (
        _UnavailableWeatherPort()
        if weather_unavailable
        else DbWeatherPort(snap_out, mode=mode, rainfall_multiplier=rainfall_multiplier)
    )
    deps = AgentDeps(
        reader=DbSnapshotReaderPort(frozen_dict),
        weather=weather_port,
        writer=writer,
        model=DeterministicPlannerModel(),
        checkpointer=InMemoryCheckpointerPort(),
        clock=lambda: snap_out.captured_at,
        allow_demo_weather=True,
    )
    graph = build_graph(deps)
    context = GoalContext(
        allowed_corridors=(CorridorRef(id=CORRIDOR_ID, name=snap_out.corridor.name),),
        horizon_start=snap_out.horizon.start,
        horizon_end=snap_out.horizon.end,
        now=snap_out.horizon.frozen_through,
    )
    result = start_run(
        graph,
        run_id=f"run_t13_{uuid4().hex[:10]}",
        instruction=instruction,
        snapshot_id=snap_out.snapshot_id,
        context=context,
    )
    return result, writer


def test_scenario_1_extreme_upstream_rain() -> None:
    result, writer = execute_crisis_scenario(
        instruction="Kurangi beban hilir Gajah Mada saat hujan hulu puncak pukul 16:00.",
        rainfall_multiplier=1.0,
        blocked_gate_ids=(),
    )
    assert result.outcome == "AWAITING_HUMAN_APPROVAL"
    assert len(writer.submissions) == 1
    assert result.budget.tool_calls <= 10
    assert result.budget.solver_attempts <= 3

    sub = writer.submissions[0]
    assert sub.solver_status in ("OPTIMAL", "FEASIBLE")
    assert sub.validation_status == "VALID"
    assert sub.impact_metrics is not None

    peaks = {z["zoneId"]: z for z in sub.impact_metrics["zonePeaks"]}
    assert float(peaks["hilir"]["baselinePct"]) > 100.0
    assert float(peaks["hilir"]["proposedPct"]) <= 100.0
    assert sub.impact_metrics["jainBaseline"]["value"] is not None
    assert sub.impact_metrics["jainProposed"]["value"] is not None
    assert (
        sub.impact_metrics["exposedUnitsBaseline"]["unavailableReason"]
        == "CLUSTER_UNITS_UNKNOWN"
    )


def test_scenario_2_blocked_gate_replanning() -> None:
    result, writer = execute_crisis_scenario(
        instruction="Susun ulang jadwal koridor karena pintu T-03 terhambat.",
        rainfall_multiplier=1.0,
        blocked_gate_ids=("T-03",),
    )
    assert result.outcome == "AWAITING_HUMAN_APPROVAL"
    assert len(writer.submissions) == 1

    sub = writer.submissions[0]
    assert sub.validation_status == "VALID"
    t03_slots = [a for a in sub.allocations if a["gateId"] == "T-03"]
    assert len(t03_slots) == 24
    assert all(a["openingPct"] == 30 for a in t03_slots)

    assert sub.impact_metrics is not None
    peaks = {z["zoneId"]: z for z in sub.impact_metrics["zonePeaks"]}
    assert float(peaks["hilir"]["proposedPct"]) <= 100.0


def test_scenario_3a_infeasible_extreme_rainfall_escalates_safely() -> None:
    result, writer = execute_crisis_scenario(
        instruction="Susun jadwal pada hujan ekstrem 3x lipat.",
        rainfall_multiplier=3.0,
        blocked_gate_ids=(),
    )
    assert result.outcome == "NO_VALID_PLAN"
    assert result.reason == "INFEASIBLE_CAPACITY"
    assert len(writer.submissions) == 0


def test_scenario_3b_missing_weather_escalates_safely() -> None:
    result, writer = execute_crisis_scenario(
        instruction="Susun jadwal saat prakiraan cuaca tidak tersedia.",
        weather_unavailable=True,
    )
    assert result.outcome == "DATA_UNAVAILABLE"
    assert result.reason == "WEATHER_UNAVAILABLE"
    assert len(writer.submissions) == 0
