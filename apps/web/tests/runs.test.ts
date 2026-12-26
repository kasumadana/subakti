import { expect, it, vi } from "vitest";
import type { CorridorSnapshotResponse } from "../services/corridors";
import { draftToPlan, snapshotToNetwork } from "../services/live-adapter";
import {
  openRunStream,
  patchDraft,
  startAgentRun,
  type DraftDetailResponse,
} from "../services/runs";

const slots = Array.from({ length: 24 }, (_, hour) => {
  const iso = (h: number) =>
    `2026-12-${h === 24 ? "16" : "15"}T${String(h % 24).padStart(2, "0")}:00:00+08:00`;
  return {
    slotStart: iso(hour),
    slotEnd: iso(hour + 1),
    isPastObservation: hour < 14,
    upstreamPrecipitation: hour === 16 ? null : { value: 12, unit: "mm" },
    downstreamPrecipitation: { value: 5, unit: "mm" },
    missingReason: hour === 16 ? "PROVIDER_SLOT_MISSING" : null,
  };
});

const sampleSnapshot: CorridorSnapshotResponse = {
  schemaVersion: "0.3.0",
  snapshotId: "snap_demo",
  inputSnapshotHash: "sha256:abc",
  corridor: {
    corridorId: "cor-tukad-badung",
    name: "Tukad Badung — Gajah Mada",
    publicSlug: "tukad-badung-gajah-mada",
    timezone: "Asia/Makassar",
    mode: "DEMO",
    origin: "SYNTHETIC_DEMO",
    masterVersion: 2,
    alertStatus: "WATCH",
    alertSource: "SYNTHETIC_DEMO",
  },
  capturedAt: slots[14].slotStart,
  horizon: {
    kind: "CALENDAR_DAY",
    start: slots[0].slotStart,
    end: slots[23].slotEnd,
    intervalMinutes: 60,
    slotCount: 24,
    frozenThrough: slots[14].slotStart,
  },
  baselinePolicy: {
    kind: "HOLD_INITIAL_OPENING",
    version: "v1",
    source: "CAPTURED_ACTUAL_OPENINGS",
    initialOpenings: { "T-04": 60 },
  },
  locks: [],
  weather: {
    weatherSnapshotId: "wx_1",
    source: "SYNTHETIC_FIXTURE",
    sourceVariable: "precipitation",
    fetchedAt: slots[14].slotStart,
    freshness: "FRESH",
    staleThresholdMinutes: 90,
    completeness: "PARTIAL",
    fallbackReason: null,
    locations: [],
    series: slots,
  },
  topology: {
    geometryMode: "SCHEMATIC_ONLY",
    unitBasis: "SYNTHETIC_MODEL",
    decisionStepPct: 10,
    sourceSupply: null,
    runoffCoefficient: { value: null, unit: "sm/mm", missingReason: "PENDING" },
    zones: [
      {
        zoneId: "hilir",
        name: "Gajah Mada",
        zoneType: "DOWNSTREAM_DRAINAGE",
        safeCapacity: { value: 10, unit: "sm" },
        baseFlow: null,
        retention: null,
        missingReason: null,
        geometry: null,
        geometrySource: "NONE",
      },
    ],
    gates: [
      {
        gateId: "T-04",
        name: "Gajah Mada",
        fromZoneId: "induk",
        toZoneId: "hilir",
        maxDischarge: null,
        actualOpeningPct: 60,
        observedAt: slots[13].slotStart,
        condition: "OPERATIONAL",
        missingReason: null,
      },
    ],
    parcels: [],
    clusters: [],
  },
  dataIssues: [],
};

it("maps BE-03 snapshot honestly without fabricating missing rain or zone loads", () => {
  const network = snapshotToNetwork(sampleSnapshot);
  expect(network.stale).toBe(false);
  expect(network.baseline[16].rain).toBeNull();
  expect(network.baseline[16].loads.hilir).toBeNull();

  const stale = snapshotToNetwork({
    ...sampleSnapshot,
    weather: { ...sampleSnapshot.weather, freshness: "STALE" },
  });
  expect(stale.stale).toBe(true);
});

it("maps BE-04 draft status, locks, violations, metrics, and rationales", () => {
  const network = snapshotToNetwork(sampleSnapshot);
  const draft: DraftDetailResponse = {
    versionId: "ver_1",
    corridorId: "cor-tukad-badung",
    runId: "run_1",
    versionNumber: 1,
    currentRevision: 2,
    mode: "DEMO",
    planStatus: "DRAFT",
    validationStatus: "INVALID",
    solverStatus: "OPTIMAL",
    inputSnapshotHash: "sha256:in",
    candidateHash: "sha256:cand",
    validatorVersion: "validator-0.1.0",
    allocations: [
      {
        kind: "PROPOSED",
        gateId: "T-04",
        slotStart: slots[16].slotStart,
        openingPct: 55,
        isLocked: true,
        lockedBy: "usr_1",
      },
    ],
    baselineAllocations: [],
    violations: [{ code: "GRID_VIOLATION", gateId: "T-04" }],
    impactMetrics: {
      status: "AVAILABLE",
      reason: null,
      zonePeaks: [
        { zoneId: "hilir", baselinePct: "132.0", proposedPct: "92.0", deltaPoints: "-40" },
      ],
      jainBaseline: { value: "0.75", unavailableReason: null },
      jainProposed: { value: "0.95", unavailableReason: null },
      exposedUnitsBaseline: { value: null, unavailableReason: "OVERLAP_UNKNOWN" },
      exposedUnitsProposed: { value: null, unavailableReason: "OVERLAP_UNKNOWN" },
    },
    rationales: [{ gateId: "T-04", text: "Menjaga kapasitas saluran hilir." }],
    readiness: [],
    approvedRevision: null,
    approvedCandidateHash: null,
    approvedBy: null,
    approvedAt: null,
    finalizedAt: null,
    supersededByVersionId: null,
    createdAt: slots[14].slotStart,
  };

  const plan = draftToPlan(draft, network.baseline, ["step 1"]);
  expect(plan.live).toBe(true);
  expect(plan.status).toBe("invalid");
  expect(plan.locked).toContain(`T-04@${slots[16].slotStart}`);
  expect(plan.issue).toContain("GRID_VIOLATION");
  expect(plan.impactMetrics?.jainProposed.value).toBe("0.95");
  expect(plan.rationales?.[0].gateId).toBe("T-04");

  const withMissingDelta = draftToPlan(
    {
      ...draft,
      planStatus: "REJECTED",
      validationStatus: "VALID",
      violations: [],
      readiness: [
        {
          id: "rd_1",
          gateId: "T-04",
          state: "PENDING",
          reportedBy: null,
          issueType: null,
          note: null,
          reportedAt: slots[14].slotStart,
          isEffective: true,
        },
      ],
      impactMetrics: {
        status: "AVAILABLE",
        reason: null,
        zonePeaks: [{ zoneId: "hilir", baselinePct: "132.0", proposedPct: "100.0" }],
      },
    },
    network.baseline,
    [],
    "tukad-badung-gajah-mada",
  );
  expect(withMissingDelta.status).toBe("invalid");
  expect(withMissingDelta.issue).toContain("ditolak");
  expect(withMissingDelta.requiredGates).toEqual(["T-04"]);
  expect(withMissingDelta.publicSlug).toBe("tukad-badung-gajah-mada");
  expect(withMissingDelta.impactMetrics?.zonePeaks[0].deltaPoints).toBe("—");
});

it("deduplicates SSE frames by seq and reports sequence gaps", () => {
  const listeners = new Map<string, (ev: MessageEvent<string>) => void>();
  class FakeEventSource {
    closed = false;
    onerror: (() => void) | null = null;
    constructor() {}
    addEventListener(type: string, cb: (ev: MessageEvent<string>) => void) {
      listeners.set(type, cb);
    }
    close() {
      this.closed = true;
    }
  }
  vi.stubGlobal("EventSource", FakeEventSource);

  const seen: number[] = [];
  const gaps: number[] = [];
  const close = openRunStream("run_sse_1", {
    onEvent: (ev) => seen.push(ev.seq),
    onGap: (seq) => gaps.push(seq),
  });

  const emit = (type: string, seq: number) =>
    listeners.get(type)?.({
      data: JSON.stringify({
        seq,
        eventType: type,
        kind: "TOOL",
        name: type,
        status: "OK",
        summary: `ev ${seq}`,
        durationMs: 0,
        createdAt: slots[14].slotStart,
        data: {},
      }),
    } as MessageEvent<string>);

  emit("run_started", 1);
  emit("tool_step", 1); // duplicate ignored
  emit("tool_step", 3); // gap (expected 2)
  emit("run_finished", 4);
  close();

  expect(seen).toEqual([1, 3, 4]);
  expect(gaps).toEqual([3]);
  vi.unstubAllGlobals();
});

it("sends BE-04 run/patch contracts and surfaces 409 REVISION_CONFLICT", async () => {
  const spy = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(
      Response.json(
        {
          runId: "run_1",
          corridorId: "cor-tukad-badung",
          mode: "DEMO",
          status: "RUNNING",
          streamUrl: "/api/v1/runs/run_1/stream",
          createdAt: slots[14].slotStart,
          deduplicated: false,
        },
        { status: 202 },
      ),
    )
    .mockResolvedValueOnce(
      Response.json(
        {
          error: {
            code: "REVISION_CONFLICT",
            message: "Rencana berubah.",
            correlationId: "req_1",
            currentRevision: 3,
            violations: [],
            retryable: false,
          },
        },
        { status: 409 },
      ),
    );

  const accepted = await startAgentRun({ corridorId: "cor-tukad-badung" });
  expect(accepted.runId).toBe("run_1");

  await expect(
    patchDraft("ver_1", {
      expectedRevision: 1,
      changes: [{ gateId: "T-04", slotStart: slots[16].slotStart, openingPct: 20 }],
    }),
  ).rejects.toMatchObject({ status: 409, code: "REVISION_CONFLICT", currentRevision: 3 });

  spy.mockRestore();
});
