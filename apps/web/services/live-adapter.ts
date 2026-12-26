import {
  lockKey,
  type MetricValue,
  type Network,
  type Plan,
  type PlanImpactMetrics,
  type PlanRationale,
  type PlanViolation,
  type Slot,
} from "../domain";
import type { CorridorSnapshotResponse } from "./corridors";
import type { DraftDetailResponse } from "./runs";

const ZONE_DESCRIPTIONS: Record<string, string> = {
  UPSTREAM_INFLOW: "Sumber aliran masuk hulu koridor.",
  IRRIGATION_CHANNEL: "Saluran irigasi pertanian zona hulu atau penyangga.",
  MAIN_CHANNEL: "Saluran pembagi utama koridor.",
  RETENTION_BASIN: "Kolam tampungan retensi sementara.",
  DOWNSTREAM_DRAINAGE: "Saluran drainase kawasan hilir.",
};

function asMetric(raw: unknown): MetricValue {
  const obj = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const val = obj.value;
  return {
    value: typeof val === "string" || typeof val === "number" ? val : null,
    unavailableReason: typeof obj.unavailableReason === "string" ? obj.unavailableReason : null,
  };
}

function parseImpactMetrics(raw: Record<string, unknown> | null): PlanImpactMetrics | null {
  if (!raw) return null;
  const peaksRaw = Array.isArray(raw.zonePeaks) ? raw.zonePeaks : [];
  return {
    status: typeof raw.status === "string" ? raw.status : "UNAVAILABLE",
    reason: typeof raw.reason === "string" ? raw.reason : null,
    zonePeaks: peaksRaw.map((item) => {
      const p = item && typeof item === "object" ? (item as Record<string, unknown>) : {};
      return {
        zoneId: String(p.zoneId ?? ""),
        baselinePct:
          typeof p.baselinePct === "string" || typeof p.baselinePct === "number"
            ? p.baselinePct
            : "—",
        proposedPct:
          typeof p.proposedPct === "string" || typeof p.proposedPct === "number"
            ? p.proposedPct
            : "—",
        deltaPoints:
          typeof p.deltaPoints === "string" || typeof p.deltaPoints === "number"
            ? p.deltaPoints
            : "—",
      };
    }),
    jainBaseline: asMetric(raw.jainBaseline),
    jainProposed: asMetric(raw.jainProposed),
    exposedUnitsBaseline: asMetric(raw.exposedUnitsBaseline),
    exposedUnitsProposed: asMetric(raw.exposedUnitsProposed),
  };
}

function parseRationales(raw: Record<string, unknown>[]): PlanRationale[] {
  return raw
    .filter((item) => typeof item.gateId === "string" && typeof item.text === "string")
    .map((item) => ({ gateId: String(item.gateId), text: String(item.text) }));
}

function parseViolations(raw: Record<string, unknown>[]): PlanViolation[] {
  return raw.map((item) => ({
    code: typeof item.code === "string" ? item.code : "VALIDATION_ERROR",
    gateId: typeof item.gateId === "string" ? item.gateId : null,
    zoneId: typeof item.zoneId === "string" ? item.zoneId : null,
    parcelId: typeof item.parcelId === "string" ? item.parcelId : null,
    slotStart: typeof item.slotStart === "string" ? item.slotStart : null,
  }));
}

/** Map BE-03 read-only snapshot into the Atlas Tata Air `Network` view model. Never invents loads. */
export function snapshotToNetwork(snapshot: CorridorSnapshotResponse): Network {
  const { topology, weather, baselinePolicy } = snapshot;
  const nullLoads = Object.fromEntries(topology.zones.map((z) => [z.zoneId, null]));
  const baselineOpenings = Object.fromEntries(
    topology.gates.map((g) => [
      g.gateId,
      baselinePolicy.initialOpenings[g.gateId] ?? g.actualOpeningPct ?? 0,
    ]),
  );

  const baseline: Slot[] = weather.series.map((row) => ({
    timestamp: row.slotStart,
    isPastObservation: row.isPastObservation,
    rain: row.upstreamPrecipitation?.value ?? null,
    downstreamRain: row.downstreamPrecipitation?.value ?? null,
    // ponytail: per-slot loads stay null until backend exposes slot-level load projections
    loads: { ...nullLoads },
    openings: { ...baselineOpenings },
    parcelStatus: {},
  }));

  return {
    name: snapshot.corridor.name,
    version: `v${snapshot.corridor.masterVersion}`,
    source: `${weather.source} · ${snapshot.corridor.mode}`,
    updatedAt: weather.fetchedAt ?? snapshot.capturedAt,
    stale: weather.freshness === "STALE" || weather.freshness === "UNAVAILABLE",
    segments: topology.zones.map((z) => ({
      id: z.zoneId,
      name: z.name,
      capacity: z.safeCapacity?.value ?? null,
      description: ZONE_DESCRIPTIONS[z.zoneType] ?? z.zoneType,
    })),
    gates: topology.gates.map((g) => ({
      id: g.gateId,
      name: g.name,
      segmentId: g.toZoneId,
      actual: g.actualOpeningPct ?? 0,
    })),
    baseline,
    parcels: topology.parcels.map((p) => ({
      id: p.parcelId,
      name: p.name,
      segmentId: p.zoneId,
      phase: p.phase,
    })),
    clusters: topology.clusters.map((c) => ({
      name: c.name,
      units: c.unitCount,
      segmentId: c.zoneId,
    })),
  };
}

/** Map BE-04 `DraftDetailResponse` into the Atlas Tata Air `Plan` view model. */
export function draftToPlan(
  draft: DraftDetailResponse,
  baseline: Slot[],
  trace: string[],
  publicSlug?: string,
): Plan {
  const bySlot = new Map<string, Record<string, number>>();
  const locked: string[] = [];
  for (const a of draft.allocations) {
    const ms = Date.parse(a.slotStart);
    const key = Number.isFinite(ms) ? new Date(ms).toISOString() : a.slotStart;
    const row = bySlot.get(key) ?? {};
    row[a.gateId] = a.openingPct;
    bySlot.set(key, row);
    if (a.isLocked) {
      const matched = baseline.find((b) => Date.parse(b.timestamp) === ms);
      locked.push(lockKey(a.gateId, matched ? matched.timestamp : a.slotStart));
    }
  }

  const proposed: Slot[] = baseline.map((base) => {
    const ms = Date.parse(base.timestamp);
    const key = Number.isFinite(ms) ? new Date(ms).toISOString() : base.timestamp;
    const openings = bySlot.get(key) ?? { ...base.openings };
    return {
      ...base,
      openings: { ...openings },
      loads: { ...base.loads },
      parcelStatus: {},
    };
  });

  const status: Plan["status"] =
    draft.planStatus === "FINAL"
      ? "final"
      : draft.planStatus === "APPROVED_PENDING_READINESS"
        ? "pending"
        : draft.planStatus === "SUPERSEDED"
          ? "replanning"
          : draft.planStatus === "REJECTED"
            ? "invalid"
            : draft.validationStatus !== "VALID"
              ? "invalid"
              : "draft";

  const ready = draft.readiness.filter((r) => r.state === "READY").map((r) => r.gateId);
  const blocked = draft.readiness.find((r) => r.state === "BLOCKED")?.gateId ?? null;
  const requiredGates = draft.readiness.length ? draft.readiness.map((r) => r.gateId) : undefined;
  const violations = parseViolations(draft.violations);
  const issue =
    draft.planStatus === "REJECTED"
      ? "Draf ini telah ditolak koordinator dan tidak dapat disetujui."
      : draft.validationStatus !== "VALID"
        ? violations.length > 0
          ? `Validasi server gagal (${Array.from(new Set(violations.map((v) => v.code))).join(", ")}).`
          : "Validasi server belum lolos. Perbaiki bukaan sebelum menyetujui."
        : null;

  return {
    version: draft.versionNumber,
    revision: draft.currentRevision,
    status,
    proposed,
    ready,
    blocked,
    locked,
    trace,
    issue,
    live: true,
    versionId: draft.versionId,
    runId: draft.runId,
    candidateHash: draft.candidateHash,
    solverStatus: draft.solverStatus,
    validationStatus: draft.validationStatus,
    impactMetrics: parseImpactMetrics(draft.impactMetrics),
    rationales: parseRationales(draft.rationales),
    violations,
    requiredGates,
    publicSlug,
  };
}
