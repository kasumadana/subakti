import { apiRequestJson } from "./auth";

export type PublicPublicationState = "PUBLISHED" | "UNPUBLISHED";
export type WeatherFreshness = "FRESH" | "STALE" | "UNAVAILABLE" | "UNKNOWN";

export interface PublicCorridorInfo {
  name: string;
  publicSlug: string;
  timezone: string;
}

export interface PublicModelStatus {
  code: string;
  note: string;
}

export interface PublicScheduleSlot {
  slotStart: string;
  slotEnd: string;
  openings: Record<string, number>;
}

export interface PublicCorridorResponse {
  schemaVersion: string;
  corridor: PublicCorridorInfo;
  publicationState: PublicPublicationState;
  versionNumber: number | null;
  effectiveFrom: string | null;
  publishedAt: string | null;
  source: string;
  executionKind: string;
  freshness: WeatherFreshness;
  modelStatus: PublicModelStatus;
  geometryMode: string;
  schedule: PublicScheduleSlot[] | null;
  curatedSummary: string | null;
  usageNotice: string;
}

function invalid(): never {
  throw new Error("Format status publik tidak sesuai kontrak BE-03.");
}

function asObject(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) return invalid();
  return value as Record<string, unknown>;
}

function asText(value: unknown): string {
  return typeof value === "string" && value.trim() ? value : invalid();
}

function asOptionalText(value: unknown): string | null {
  if (value == null) return null;
  return typeof value === "string" && value.trim() ? value : invalid();
}

function asOptionalIso(value: unknown): string | null {
  if (value == null) return null;
  const iso = asText(value);
  if (!Number.isFinite(Date.parse(iso))) invalid();
  return iso;
}

function asFreshness(value: unknown): WeatherFreshness {
  const text = asText(value);
  if (text === "FRESH" || text === "STALE" || text === "UNAVAILABLE" || text === "UNKNOWN") {
    return text;
  }
  return invalid();
}

function asSchedule(value: unknown): PublicScheduleSlot[] {
  if (!Array.isArray(value)) return invalid();
  return value.map((raw) => {
    const slot = asObject(raw);
    const slotStart = asText(slot.slotStart);
    const slotEnd = asText(slot.slotEnd);
    if (!Number.isFinite(Date.parse(slotStart)) || !Number.isFinite(Date.parse(slotEnd))) invalid();
    const rawOpenings = asObject(slot.openings);
    const openings: Record<string, number> = {};
    for (const [gateId, opening] of Object.entries(rawOpenings)) {
      if (typeof opening !== "number" || !Number.isInteger(opening) || opening < 0 || opening > 100)
        invalid();
      openings[gateId] = opening;
    }
    return { slotStart, slotEnd, openings };
  });
}

/** Strictly decode anonymous BE-03 public corridor projection (GET /api/v1/public/corridors/{slug}). */
export function decodePublicCorridor(payload: unknown): PublicCorridorResponse {
  const root = asObject(payload);
  const schemaVersion = asText(root.schemaVersion);
  if (schemaVersion !== "0.3.0" && schemaVersion !== "0.3.0-draft") invalid();

  const corridorRaw = asObject(root.corridor);
  const modelStatusRaw = asObject(root.modelStatus);
  const state = asText(root.publicationState);
  if (state !== "PUBLISHED" && state !== "UNPUBLISHED") invalid();

  const versionRaw = root.versionNumber;
  const versionNumber =
    versionRaw == null
      ? null
      : typeof versionRaw === "number" && Number.isSafeInteger(versionRaw) && versionRaw >= 1
        ? versionRaw
        : invalid();

  const schedule =
    state === "PUBLISHED"
      ? asSchedule(root.schedule)
      : root.schedule == null
        ? null
        : asSchedule(root.schedule);

  return {
    schemaVersion,
    corridor: {
      name: asText(corridorRaw.name),
      publicSlug: asText(corridorRaw.publicSlug),
      timezone: asText(corridorRaw.timezone),
    },
    publicationState: state,
    versionNumber,
    effectiveFrom: asOptionalIso(root.effectiveFrom),
    publishedAt: asOptionalIso(root.publishedAt),
    source: asText(root.source),
    executionKind: asText(root.executionKind),
    freshness: asFreshness(root.freshness),
    modelStatus: {
      code: asText(modelStatusRaw.code),
      note: asText(modelStatusRaw.note),
    },
    geometryMode: asText(root.geometryMode),
    schedule,
    curatedSummary: asOptionalText(root.curatedSummary),
    usageNotice: asText(root.usageNotice),
  };
}

export async function fetchPublicCorridor(
  slug: string,
  signal?: AbortSignal,
): Promise<PublicCorridorResponse> {
  const payload = await apiRequestJson<unknown>(
    `/api/v1/public/corridors/${encodeURIComponent(slug)}`,
    {
      signal,
      cache: "no-cache",
      credentials: "omit",
    },
  );
  return decodePublicCorridor(payload);
}
