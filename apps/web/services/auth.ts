import { ApiError } from "./http";

export type UserRole = "COORDINATOR" | "GATEKEEPER";
export type SessionMode = "OPERATIONAL" | "DEMO" | "SANDBOX";
export type DemoPersona = "coord_1" | "coord_2" | "gate_t01" | "gate_t04";

export interface SessionUserInfo {
  userId: string;
  username: string | null;
  displayName: string;
  role: UserRole;
  allowedCorridorIds: string[];
  assignedGateId: string | null;
  isDemo: boolean;
}

export interface SessionInfoResponse {
  sessionId: string;
  mode: SessionMode;
  isolationSessionId: string;
  expiresAt: string;
  user: SessionUserInfo;
  logoutEndpoint: string;
}

export interface AuthLoginResponse extends SessionInfoResponse {
  accessToken: string;
  tokenType: "Bearer";
}

export interface LogoutResponse {
  sessionId: string;
  revoked: boolean;
}

function unavailableError() {
  return new ApiError(
    0,
    "API_UNAVAILABLE",
    "Layanan API belum terhubung. Jalankan FastAPI (apps/api) dan atur SUBAKTI_API_ORIGIN sebelum membangun atau menjalankan frontend.",
    null,
    null,
    [],
    true,
  );
}

/** Shared same-origin JSON fetch helper. Never falls back to mock data. */
export async function apiRequestJson<T>(url: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      credentials: "include",
      headers: {
        Accept: "application/json",
        ...(init.body ? { "Content-Type": "application/json" } : {}),
        ...init.headers,
      },
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw unavailableError();
  }

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");

  if (!response.ok) {
    if (!isJson) throw unavailableError();
    throw await ApiError.from(response);
  }

  if (!isJson) throw unavailableError();
  return (await response.json()) as T;
}

const UNAUTH_CODES = new Set(["UNAUTHENTICATED", "SESSION_EXPIRED", "SESSION_REVOKED"]);

export async function fetchSession(signal?: AbortSignal): Promise<SessionInfoResponse | null> {
  try {
    return await apiRequestJson<SessionInfoResponse>("/api/v1/auth/me", { signal });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401 && UNAUTH_CODES.has(error.code)) {
      return null;
    }
    throw error;
  }
}

export async function loginDemo(persona: DemoPersona): Promise<AuthLoginResponse> {
  return apiRequestJson<AuthLoginResponse>("/api/v1/auth/demo", {
    method: "POST",
    body: JSON.stringify({ persona }),
  });
}

export async function loginPassword(
  username: string,
  password: string,
): Promise<AuthLoginResponse> {
  return apiRequestJson<AuthLoginResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export async function logoutSession(): Promise<LogoutResponse> {
  return apiRequestJson<LogoutResponse>("/api/v1/auth/logout", {
    method: "POST",
  });
}
