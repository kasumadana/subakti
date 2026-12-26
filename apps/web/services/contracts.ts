import type { Network, Plan, PlanAction } from "../domain";

/** Draft frontend boundary. No endpoint paths or server enums are assumed. */
export interface NetworkSource {
  load(signal?: AbortSignal): Promise<Network | null>;
}

// Only the isolated demo can step between predefined states synchronously.
// Server mutations will require version references and confirmed responses.
export interface MockGateway extends NetworkSource {
  transition(plan: Plan | null, action: PlanAction): Plan | null;
}

// BE-01 v0.3.0-draft. Do not derive publication or approval from one status.
// Run labels and the aggregate readiness envelope are pending BE-04/05.
export interface DecisionStatus {
  runStatus: string;
  validationStatus: "PENDING" | "VALID" | "INVALID" | "UNAVAILABLE";
  planStatus: "DRAFT" | "REJECTED" | "APPROVED_PENDING_READINESS" | "FINAL" | "SUPERSEDED";
  readinessStatus: "PENDING" | "READY" | "BLOCKED"; // one gate
  solverStatus:
    "OPTIMAL" | "FEASIBLE" | "INFEASIBLE" | "MODEL_INVALID" | "UNKNOWN" | "NOT_RUN" | null;
}
export interface DataIssue {
  code: string;
  severity: string;
  target: string;
  message: string;
}
export interface SnapshotWeather {
  snapshotId: string;
  corridorId: string;
  masterVersion: number;
  capturedAt: string;
  source: string;
  fetchedAt: string | null;
  freshness: string;
  completeness: string;
  dataIssues: DataIssue[];
  series: {
    slotStart: string;
    slotEnd: string;
    isPastObservation: boolean | null;
    upstreamMm: number | null;
    downstreamMm: number | null;
    missingReason: string | null;
  }[];
}
// Weather is not a hydraulic projection. Do not fabricate zone loads from rainfall.
