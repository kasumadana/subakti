import { apiRequestJson } from "./auth";

export interface CreateSandboxSessionRequest {
  corridorId: string;
  scenarioKey?: string | null;
}

export interface SandboxSessionResponse {
  sandboxSessionId: string;
  corridorId: string;
  mode: "SANDBOX";
  scenarioKey: string | null;
  status: string;
  resetCount: number;
  createdAt: string;
  lastResetAt: string | null;
  expiresAt: string;
  accessToken?: string | null;
  tokenType?: "Bearer" | null;
}

export interface SandboxResetRequest {
  idempotencyKey?: string | null;
}

export interface SandboxResetResponse {
  sandboxSessionId: string;
  status: string;
  resetCount: number;
  lastResetAt: string;
  deletedCounts: Record<string, number>;
  deduplicated: boolean;
}

export function createSandboxSession(
  req: CreateSandboxSessionRequest,
): Promise<SandboxSessionResponse> {
  return apiRequestJson<SandboxSessionResponse>("/api/v1/sandbox/sessions", {
    method: "POST",
    body: JSON.stringify(req),
  });
}

export function fetchCurrentSandboxSession(signal?: AbortSignal): Promise<SandboxSessionResponse> {
  return apiRequestJson<SandboxSessionResponse>("/api/v1/sandbox/sessions/current", {
    signal,
    cache: "no-store",
  });
}

export function resetCurrentSandboxSession(
  req: SandboxResetRequest = {},
): Promise<SandboxResetResponse> {
  return apiRequestJson<SandboxResetResponse>("/api/v1/sandbox/sessions/current/reset", {
    method: "POST",
    body: JSON.stringify(req),
  });
}
