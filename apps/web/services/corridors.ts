import { apiRequestJson, type SessionMode } from "./auth";
import type { GateCondition, OverlapStatus, ParcelPhase, UnitBasis } from "./master";
import type { WeatherFreshness } from "./public";
import { decodeCorridorSnapshot } from "./snapshot";

export type WeatherCompleteness = "COMPLETE" | "PARTIAL" | "MISSING";
export type DataIssueSeverity = "BLOCKING_FOR_PLANNING" | "WARNING";

export interface QuantityOut {
  value: number;
  unit: string;
}

export interface NullableQuantityOut {
  value: number | null;
  unit: string;
  missingReason: string | null;
}

export interface SourceSupplyOut {
  zoneId: string;
  inflowBySlot: number[] | null;
  missingReason: string | null;
}

export interface ZoneBaseFlowOut {
  value: number | null;
  unit: string;
  includesRunoff: boolean;
  missingReason: string | null;
}

export interface CorridorSummaryOut {
  corridorId: string;
  name: string;
  publicSlug: string;
  timezone: string;
  alertStatus: string;
  alertSource: string;
  masterVersion: number;
  origin: string;
  zoneCount: number;
  gateCount: number;
  parcelCount: number;
  clusterCount: number;
  hasPublishedSchedule: boolean;
  updatedAt: string;
}

export interface CorridorListResponse {
  mode: SessionMode;
  items: CorridorSummaryOut[];
}

export interface SnapshotCorridorOut {
  corridorId: string;
  name: string;
  publicSlug: string;
  timezone: string;
  mode: SessionMode;
  origin: string;
  masterVersion: number;
  alertStatus: string;
  alertSource: string;
}

export interface HorizonOut {
  kind: string;
  start: string;
  end: string;
  intervalMinutes: number;
  slotCount: number;
  frozenThrough: string;
}

export interface BaselinePolicyOut {
  kind: string;
  version: string;
  source: string;
  initialOpenings: Record<string, number | null>;
}

export interface GateLockOut {
  gateId: string;
  slotStart: string;
  openingPct: number;
  lockedBy: string | null;
}

export interface WeatherLocationOut {
  locationId: string;
  role: string;
  label: string;
}

export interface WeatherSlotOut {
  slotStart: string;
  slotEnd: string;
  isPastObservation: boolean;
  upstreamPrecipitation: QuantityOut | null;
  downstreamPrecipitation: QuantityOut | null;
  missingReason: string | null;
}

export interface WeatherSnapshotOut {
  weatherSnapshotId: string | null;
  source: string;
  sourceVariable: string;
  fetchedAt: string | null;
  freshness: WeatherFreshness;
  staleThresholdMinutes: number;
  completeness: WeatherCompleteness;
  fallbackReason: string | null;
  locations: WeatherLocationOut[];
  series: WeatherSlotOut[];
}

export interface ZoneRetentionOut {
  retentionVolume: QuantityOut | null;
  initialVolume: QuantityOut | null;
  releaseLimit: QuantityOut | null;
  missingReason: string | null;
}

export interface SnapshotZoneOut {
  zoneId: string;
  name: string;
  zoneType: string;
  safeCapacity: QuantityOut | null;
  baseFlow: ZoneBaseFlowOut | null;
  retention: ZoneRetentionOut | null;
  missingReason: string | null;
  geometry: Record<string, unknown> | null;
  geometrySource: string;
}

export interface SnapshotGateOut {
  gateId: string;
  name: string;
  fromZoneId: string;
  toZoneId: string;
  maxDischarge: QuantityOut | null;
  actualOpeningPct: number | null;
  observedAt: string | null;
  condition: GateCondition;
  missingReason: string | null;
}

export interface SnapshotParcelOut {
  parcelId: string;
  name: string;
  supplyGateId: string;
  zoneId: string;
  phase: ParcelPhase;
  areaHa: number | null;
  minDemand: QuantityOut | null;
  maxDemand: QuantityOut | null;
  effectiveDate: string | null;
  missingReason: string | null;
}

export interface SnapshotClusterOut {
  clusterId: string;
  name: string;
  zoneId: string;
  unitCount: number;
  overlapStatus: OverlapStatus;
  exposureThresholdPct: number;
  method: string;
  source: string;
  effectiveDate: string | null;
  origin: string;
}

export interface SnapshotTopologyOut {
  geometryMode: string;
  unitBasis: UnitBasis;
  decisionStepPct: number;
  sourceSupply: SourceSupplyOut | null;
  runoffCoefficient: NullableQuantityOut;
  zones: SnapshotZoneOut[];
  gates: SnapshotGateOut[];
  parcels: SnapshotParcelOut[];
  clusters: SnapshotClusterOut[];
}

export interface SnapshotDataIssueOut {
  code: string;
  severity: DataIssueSeverity | string;
  target: string;
  message: string;
}

export interface CorridorSnapshotResponse {
  schemaVersion: string;
  snapshotId: string;
  inputSnapshotHash: string;
  corridor: SnapshotCorridorOut;
  capturedAt: string;
  horizon: HorizonOut;
  baselinePolicy: BaselinePolicyOut;
  locks: GateLockOut[];
  weather: WeatherSnapshotOut;
  topology: SnapshotTopologyOut;
  dataIssues: SnapshotDataIssueOut[];
}

/**
 * Per BE-03 contract:
 * - On non-PANEN phases, `maxDemand: null` means unbounded (NOT missing).
 * - On PANEN phase, `maxDemand: null` means missing harvest-protection bound.
 */
export function isParcelMaxDemandMissing(phase: ParcelPhase, maxDemand: unknown): boolean {
  return phase === "PANEN" && maxDemand == null;
}

const INVALID_CONTRACT = "Format data jaringan tidak sesuai kontrak BE-01/BE-03.";
const FRESHNESS_SET = new Set<string>(["FRESH", "STALE", "UNAVAILABLE", "UNKNOWN"]);
const COMPLETENESS_SET = new Set<string>(["COMPLETE", "PARTIAL", "MISSING"]);

export async function fetchCorridors(signal?: AbortSignal): Promise<CorridorListResponse> {
  const payload = await apiRequestJson<unknown>("/api/v1/corridors", {
    signal,
    cache: "no-store",
  });
  // ponytail: minimal boundary check; expand to item decoder if UI consumes new fields
  if (
    !payload ||
    typeof payload !== "object" ||
    !("mode" in payload) ||
    typeof payload.mode !== "string" ||
    !("items" in payload) ||
    !Array.isArray(payload.items)
  ) {
    throw new Error(INVALID_CONTRACT);
  }
  return payload as CorridorListResponse;
}

/** Strictly read-only snapshot fetch (never triggers weather mutation). */
export async function fetchCorridorSnapshot(
  corridorId: string,
  options: { horizonDate?: string } = {},
  signal?: AbortSignal,
): Promise<CorridorSnapshotResponse> {
  const params = new URLSearchParams();
  if (options.horizonDate) params.set("horizonDate", options.horizonDate);
  const query = params.size ? `?${params.toString()}` : "";
  const payload = await apiRequestJson<unknown>(
    `/api/v1/corridors/${encodeURIComponent(corridorId)}/snapshot${query}`,
    { signal, cache: "no-store" },
  );
  return decodeCorridorSnapshot(payload);
}

/** Explicit POST endpoint for COORDINATOR weather refresh. */
export async function refreshCorridorWeather(
  corridorId: string,
  options: { horizonDate?: string; useFixture?: boolean } = {},
): Promise<WeatherSnapshotOut> {
  const params = new URLSearchParams();
  if (options.horizonDate) params.set("horizonDate", options.horizonDate);
  if (options.useFixture !== undefined) params.set("useFixture", String(options.useFixture));
  const query = params.size ? `?${params.toString()}` : "";
  const payload = await apiRequestJson<unknown>(
    `/api/v1/corridors/${encodeURIComponent(corridorId)}/weather/refresh${query}`,
    { method: "POST" },
  );
  // ponytail: minimal boundary check; reuse full weather decoder if refresh drives chart directly
  if (
    !payload ||
    typeof payload !== "object" ||
    !("freshness" in payload) ||
    typeof payload.freshness !== "string" ||
    !FRESHNESS_SET.has(payload.freshness) ||
    !("completeness" in payload) ||
    typeof payload.completeness !== "string" ||
    !COMPLETENESS_SET.has(payload.completeness) ||
    !("series" in payload) ||
    !Array.isArray(payload.series)
  ) {
    throw new Error(INVALID_CONTRACT);
  }
  return payload as WeatherSnapshotOut;
}
