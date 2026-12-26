import { apiRequestJson, type SessionMode } from "./auth";

export interface SandboxScenarioOverride {
  rainfallMultiplier?: number;
  blockedGateIds?: string[];
}

export interface CreateRunRequest {
  corridorId: string;
  instruction?: string;
  horizonDate?: string | null;
  triggerType?: "COMMAND" | "WEATHER_UPDATE" | "GATE_BLOCKED";
  parentRunId?: string | null;
  idempotencyKey?: string | null;
  sandboxScenario?: SandboxScenarioOverride | null;
}

export interface RunAcceptedResponse {
  runId: string;
  corridorId: string;
  mode: SessionMode;
  status: string;
  streamUrl: string;
  createdAt: string;
  deduplicated: boolean;
}

export interface RunTraceEventOut {
  seq: number;
  eventType: string;
  kind: string | null;
  name: string | null;
  status: string | null;
  summary: string | null;
  durationMs: number | null;
  createdAt: string;
  data: Record<string, unknown>;
}

export interface RunDetailResponse {
  runId: string;
  corridorId: string;
  mode: SessionMode;
  triggerType: string;
  parentRunId: string | null;
  status: string;
  outcome: string | null;
  reason: string | null;
  toolCalls: number;
  solverAttempts: number;
  inputSnapshotId: string;
  draftVersionId: string | null;
  draftRevision: number | null;
  llmProvider: string | null;
  llmModel: string | null;
  lastEventSeq: number;
  trace: RunTraceEventOut[];
  createdAt: string;
  finishedAt: string | null;
}

export interface AllocationItemOut {
  kind: string;
  gateId: string;
  slotStart: string;
  openingPct: number;
  isLocked: boolean;
  lockedBy: string | null;
}

export interface GateReadinessItemOut {
  id: string;
  gateId: string;
  state: "PENDING" | "READY" | "BLOCKED";
  reportedBy: string | null;
  issueType: string | null;
  note: string | null;
  reportedAt: string;
  isEffective: boolean;
}

export interface DraftDetailResponse {
  versionId: string;
  corridorId: string;
  runId: string | null;
  versionNumber: number;
  currentRevision: number;
  mode: SessionMode;
  planStatus: string;
  validationStatus: string;
  solverStatus: string;
  inputSnapshotHash: string;
  candidateHash: string;
  validatorVersion: string;
  allocations: AllocationItemOut[];
  baselineAllocations: AllocationItemOut[];
  violations: Record<string, unknown>[];
  impactMetrics: Record<string, unknown> | null;
  rationales: Record<string, unknown>[];
  readiness: GateReadinessItemOut[];
  approvedRevision: number | null;
  approvedCandidateHash: string | null;
  approvedBy: string | null;
  approvedAt: string | null;
  finalizedAt: string | null;
  supersededByVersionId: string | null;
  createdAt: string;
}

export interface AllocationOverrideItem {
  gateId: string;
  slotStart: string;
  openingPct: number;
  isLocked?: boolean | null;
}

export interface PatchDraftRequest {
  expectedRevision: number;
  changes: AllocationOverrideItem[];
}

export interface ApproveDraftRequest {
  expectedRevision: number;
  candidateHash: string;
  idempotencyKey?: string | null;
}

export interface RejectDraftRequest {
  expectedRevision: number;
  reason?: string | null;
}

export interface GateReadinessRequest {
  gateId: string;
  state: "READY" | "BLOCKED";
  issueType?: string | null;
  note?: string | null;
  idempotencyKey?: string | null;
}

export interface GateReadinessResponse {
  draft: DraftDetailResponse;
  finalized: boolean;
  published: boolean;
  replanRunId: string | null;
}

export function startAgentRun(req: CreateRunRequest): Promise<RunAcceptedResponse> {
  return apiRequestJson<RunAcceptedResponse>("/api/v1/runs", {
    method: "POST",
    body: JSON.stringify(req),
  });
}

export function fetchRuns(corridorId?: string, signal?: AbortSignal): Promise<RunDetailResponse[]> {
  const query = corridorId ? `?corridorId=${encodeURIComponent(corridorId)}` : "";
  return apiRequestJson<RunDetailResponse[]>(`/api/v1/runs${query}`, {
    signal,
    cache: "no-store",
  });
}

export function fetchRunDetail(runId: string, signal?: AbortSignal): Promise<RunDetailResponse> {
  return apiRequestJson<RunDetailResponse>(`/api/v1/runs/${encodeURIComponent(runId)}`, {
    signal,
    cache: "no-store",
  });
}

const STREAM_EVENT_TYPES = [
  "run_started",
  "tool_step",
  "decision_step",
  "draft_created",
  "run_finished",
  "run_failed",
  "human_decision",
  "replan_triggered",
] as const;

export interface RunStreamHandlers {
  onEvent: (event: RunTraceEventOut) => void;
  onDraftCreated?: (versionId: string, revision: number) => void;
  onTerminal?: (event: RunTraceEventOut) => void;
  onGap?: (receivedSeq: number) => void;
  onError?: () => void;
  maxRetries?: number;
}

/**
 * Subscribe to BE-04 SSE run trace via native browser EventSource.
 * Deduplicates by `seq`, reports sequence gaps, caps reconnect retries,
 * and closes automatically on terminal `run_finished` / `run_failed`.
 */
export function openRunStream(runId: string, handlers: RunStreamHandlers): () => void {
  const source = new EventSource(`/api/v1/runs/${encodeURIComponent(runId)}/stream`, {
    withCredentials: true,
  });
  let closed = false;
  let lastSeq = 0;
  let retries = 0;
  const maxRetries = handlers.maxRetries ?? 3;
  const close = () => {
    if (closed) return;
    closed = true;
    source.close();
  };

  for (const type of STREAM_EVENT_TYPES) {
    source.addEventListener(type, (raw) => {
      try {
        const parsed = JSON.parse((raw as MessageEvent<string>).data) as RunTraceEventOut;
        if (typeof parsed.seq === "number") {
          if (parsed.seq <= lastSeq) return;
          if (parsed.seq > lastSeq + 1) handlers.onGap?.(parsed.seq);
          lastSeq = parsed.seq;
        }
        retries = 0;
        handlers.onEvent(parsed);
        if (type === "draft_created" && typeof parsed.data?.versionId === "string") {
          handlers.onDraftCreated?.(
            parsed.data.versionId,
            typeof parsed.data.revision === "number" ? parsed.data.revision : 1,
          );
        }
        if (type === "run_finished" || type === "run_failed") {
          handlers.onTerminal?.(parsed);
          close();
        }
      } catch {
        // Ignore malformed frame without crashing the stream.
      }
    });
  }

  source.onerror = () => {
    if (closed) return;
    retries += 1;
    if (retries >= maxRetries) {
      close();
      handlers.onError?.();
    }
  };

  return close;
}

export function fetchDrafts(
  corridorId?: string,
  signal?: AbortSignal,
): Promise<DraftDetailResponse[]> {
  const query = corridorId ? `?corridorId=${encodeURIComponent(corridorId)}` : "";
  return apiRequestJson<DraftDetailResponse[]>(`/api/v1/drafts${query}`, {
    signal,
    cache: "no-store",
  });
}

export function fetchDraftDetail(
  versionId: string,
  signal?: AbortSignal,
): Promise<DraftDetailResponse> {
  return apiRequestJson<DraftDetailResponse>(`/api/v1/drafts/${encodeURIComponent(versionId)}`, {
    signal,
    cache: "no-store",
  });
}

export function patchDraft(
  versionId: string,
  req: PatchDraftRequest,
): Promise<DraftDetailResponse> {
  return apiRequestJson<DraftDetailResponse>(`/api/v1/drafts/${encodeURIComponent(versionId)}`, {
    method: "PATCH",
    body: JSON.stringify(req),
  });
}

export function approveDraft(
  versionId: string,
  req: ApproveDraftRequest,
): Promise<DraftDetailResponse> {
  return apiRequestJson<DraftDetailResponse>(
    `/api/v1/drafts/${encodeURIComponent(versionId)}/approve`,
    {
      method: "POST",
      body: JSON.stringify(req),
    },
  );
}

export function rejectDraft(
  versionId: string,
  req: RejectDraftRequest,
): Promise<DraftDetailResponse> {
  return apiRequestJson<DraftDetailResponse>(
    `/api/v1/drafts/${encodeURIComponent(versionId)}/reject`,
    {
      method: "POST",
      body: JSON.stringify(req),
    },
  );
}

export function submitGateReadiness(
  versionId: string,
  req: GateReadinessRequest,
): Promise<GateReadinessResponse> {
  return apiRequestJson<GateReadinessResponse>(
    `/api/v1/drafts/${encodeURIComponent(versionId)}/readiness`,
    {
      method: "POST",
      body: JSON.stringify(req),
    },
  );
}
