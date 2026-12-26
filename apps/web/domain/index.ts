// View models for the Command Center. Wire types remain open pending team review.
export interface Segment {
  id: string;
  name: string;
  capacity: number | null; // Synthetic model units (sm)
  description: string;
}

export interface Gate {
  id: string;
  name: string;
  segmentId: string;
  actual: number;
}

export interface Slot {
  timestamp: string; // ISO 8601 start of the one-hour interval
  isPastObservation: boolean;
  rain: number | null;
  downstreamRain: number | null;
  loads: Record<string, number | null>; // % of safe capacity, keyed by segment
  openings: Record<string, number>; // % opening, keyed by gate
  parcelStatus: Record<string, string>;
}

export interface Network {
  name: string;
  version: string;
  source: string;
  updatedAt: string;
  stale: boolean;
  segments: Segment[];
  gates: Gate[];
  baseline: Slot[];
  parcels: { id: string; name: string; segmentId: string; phase: string }[];
  clusters: { name: string; units: number; segmentId: string }[];
}

export interface MetricValue {
  value: string | number | null;
  unavailableReason: string | null;
}

export interface ZonePeakMetric {
  zoneId: string;
  baselinePct: string | number;
  proposedPct: string | number;
  deltaPoints: string | number;
}

export interface PlanImpactMetrics {
  status: string;
  reason: string | null;
  zonePeaks: ZonePeakMetric[];
  jainBaseline: MetricValue;
  jainProposed: MetricValue;
  exposedUnitsBaseline: MetricValue;
  exposedUnitsProposed: MetricValue;
}

export interface PlanRationale {
  gateId: string;
  text: string;
}

export interface PlanViolation {
  code: string;
  gateId?: string | null;
  zoneId?: string | null;
  parcelId?: string | null;
  slotStart?: string | null;
}

export interface Plan {
  version: number;
  revision: number;
  status: "running" | "draft" | "invalid" | "pending" | "replanning" | "final";
  proposed: Slot[];
  ready: string[];
  blocked: string | null;
  locked: string[];
  trace: string[];
  issue: string | null;
  live?: boolean;
  versionId?: string;
  runId?: string | null;
  candidateHash?: string;
  solverStatus?: string;
  validationStatus?: string;
  impactMetrics?: PlanImpactMetrics | null;
  rationales?: PlanRationale[];
  violations?: PlanViolation[];
  requiredGates?: string[];
  publicSlug?: string;
}

export type PlanAction =
  | { type: "start" | "review" | "approve" | "reject" | "reset" }
  | { type: "ready" | "block"; gateId: string }
  | { type: "edit"; gateId: string; timestamp: string; opening: number; locked: boolean };

export interface PublicPlan {
  version: number;
  slots: Pick<Slot, "timestamp" | "openings">[];
}

export function lockKey(gateId: string, timestamp: string) {
  return `${gateId}@${timestamp}`;
}

const timeFormatter = new Intl.DateTimeFormat("id-ID", {
  timeZone: "Asia/Makassar",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const dateFormatter = new Intl.DateTimeFormat("id-ID", {
  timeZone: "Asia/Makassar",
  day: "numeric",
  month: "short",
  year: "numeric",
});

export function formatTime(timestamp: string) {
  return timeFormatter.format(new Date(timestamp));
}

export function formatDate(timestamp: string) {
  return dateFormatter.format(new Date(timestamp));
}

// Visual bands only. Never use these to infer the public alert or flood probability.
export function band(load: number | null | undefined) {
  if (load == null || !Number.isFinite(load)) return "unknown";
  if (load > 100) return "limit";
  return load >= 80 ? "watch" : "safe";
}
