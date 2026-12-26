import { it, expect, vi } from "vitest";
import { decodeCorridorSnapshot, decodeWeather } from "../services/snapshot";
import { decodePublicCorridor } from "../services/public";
import { fetchCorridorSnapshot, isParcelMaxDemandMissing } from "../services/corridors";
import { ApiError, createHttpSource } from "../services/http";
import { createMockGateway } from "../services/mock";
const slots = Array.from({ length: 24 }, (_, hour) => {
  const iso = (h: number) =>
    "2026-12-" + (h === 24 ? "16" : "15") + "T" + String(h % 24).padStart(2, "0") + ":00:00+08:00";
  return {
    slotStart: iso(hour),
    slotEnd: iso(hour + 1),
    isPastObservation: hour < 14,
    upstreamPrecipitation: { value: 0, unit: "mm" },
    downstreamPrecipitation: { value: 14, unit: "mm" },
  };
});
const snapshot = {
  schemaVersion: "0.3.0",
  snapshotId: "example",
  corridor: { corridorId: "cor-tukad-badung", masterVersion: 1, timezone: "Asia/Makassar" },
  capturedAt: slots[14].slotStart,
  weather: {
    fetchedAt: slots[14].slotStart,
    source: "SYNTHETIC_FIXTURE",
    freshness: "FRESH",
    completeness: "COMPLETE",
    series: slots,
  },
  dataIssues: [],
};
it("accepts 24 consecutive WITA slots and rejects abbreviated examples", () => {
  expect(decodeWeather(snapshot).series).toHaveLength(24);
  expect(() =>
    decodeWeather({ ...snapshot, weather: { ...snapshot.weather, series: slots.slice(0, 1) } }),
  ).toThrow();
  expect(() =>
    decodeWeather({
      ...snapshot,
      weather: { ...snapshot.weather, series: slots.map((row, i) => (i === 12 ? slots[11] : row)) },
    }),
  ).toThrow();
});
it("keeps missing values, explicit zero and blocking issues distinct", async () => {
  const partial = {
    ...snapshot,
    weather: {
      ...snapshot.weather,
      completeness: "PARTIAL",
      series: [
        { ...slots[16], downstreamPrecipitation: null, missingReason: "PROVIDER_SLOT_MISSING" },
      ],
    },
    dataIssues: [
      {
        target: "weather",
        code: "INSUFFICIENT_DATA",
        severity: "BLOCKING_FOR_PLANNING",
        message: "Prakiraan belum lengkap.",
      },
    ],
  };
  const result = await createHttpSource(async () => Response.json(partial), decodeWeather).load();
  expect(result?.series[0]).toMatchObject({
    upstreamMm: 0,
    downstreamMm: null,
    missingReason: "PROVIDER_SLOT_MISSING",
  });
  expect(result?.dataIssues).toEqual(partial.dataIssues);
});
it.each([
  [409, "REVISION_CONFLICT"],
  [422, "VALIDATION_FAILED"],
] as const)("keeps %i details", async (status, code) => {
  const error = {
    code,
    currentRevision: 3,
    correlationId: "demo",
    violations: [{ objectId: "T-04" }],
  };
  await expect(
    createHttpSource(async () => Response.json({ error }, { status }), decodeWeather).load(),
  ).rejects.toMatchObject({ status, ...error });
});
it("prevents edits to past observations even outside the UI", () => {
  const api = createMockGateway();
  const draft = api.transition(api.transition(null, { type: "start" }), { type: "review" })!;
  expect(
    api.transition(draft, {
      type: "edit",
      timestamp: draft.proposed[13].timestamp,
      gateId: "T-01",
      opening: 80,
      locked: true,
    }),
  ).toBe(draft);
});
it("accepts BE-03 0.3.0 unavailable weather with null fetchedAt and rejects unknown schemaVersion", () => {
  const unavailable = {
    ...snapshot,
    schemaVersion: "0.3.0",
    weather: {
      fetchedAt: null,
      source: "OPEN_METEO",
      freshness: "UNAVAILABLE",
      completeness: "MISSING",
      series: [],
    },
    dataIssues: [
      {
        target: "weather",
        code: "WEATHER_DATA_UNAVAILABLE",
        severity: "BLOCKING_FOR_PLANNING",
        message: "Data cuaca belum tersedia.",
      },
    ],
  };
  expect(decodeWeather(unavailable)).toMatchObject({
    fetchedAt: null,
    freshness: "UNAVAILABLE",
    completeness: "MISSING",
    series: [],
  });
  expect(() => decodeWeather({ ...unavailable, schemaVersion: "9.9.9" })).toThrow();
});
it("handles BE-02 MASTER_VERSION_CONFLICT and preserves backend error messages", async () => {
  await expect(
    createHttpSource(
      async () =>
        Response.json(
          {
            error: {
              code: "MASTER_VERSION_CONFLICT",
              message: "Versi master koridor telah berubah.",
              currentRevision: 3,
              correlationId: "req_abc",
            },
          },
          { status: 409 },
        ),
      decodeWeather,
    ).load(),
  ).rejects.toMatchObject({
    status: 409,
    code: "MASTER_VERSION_CONFLICT",
    message: "Data master berubah. Muat versi terbaru sebelum menyimpan.",
    currentRevision: 3,
    correlationId: "req_abc",
  });

  await expect(
    createHttpSource(
      async () =>
        Response.json(
          {
            error: {
              code: "VALIDATION_ERROR",
              message: "Nilai maxDemand harus >= minDemand.",
              correlationId: "req_def",
            },
          },
          { status: 422 },
        ),
      decodeWeather,
    ).load(),
  ).rejects.toMatchObject({
    status: 422,
    code: "VALIDATION_ERROR",
    message: "Nilai maxDemand harus >= minDemand.",
    correlationId: "req_def",
  });

  await expect(
    createHttpSource(
      async () =>
        Response.json(
          {
            error: {
              code: "SESSION_REVOKED",
              message: "Sesi telah dicabut. Silakan masuk kembali.",
              correlationId: "req_ghi",
            },
          },
          { status: 401 },
        ),
      decodeWeather,
    ).load(),
  ).rejects.toMatchObject({
    status: 401,
    code: "SESSION_REVOKED",
    message: "Sesi telah dicabut. Silakan masuk kembali.",
    correlationId: "req_ghi",
  });
});

it("decodes full BE-03 v0.3.0 snapshot including baseFlow object, locks, and maxDemand rule", () => {
  const full = {
    schemaVersion: "0.3.0",
    snapshotId: "snap_cor-tukad-badung_v1_abc123def456",
    inputSnapshotHash: "sha256:abc123",
    corridor: {
      corridorId: "cor-tukad-badung",
      name: "Tukad Badung — Gajah Mada",
      publicSlug: "tukad-badung-gajah-mada",
      timezone: "Asia/Makassar",
      mode: "DEMO",
      origin: "SYNTHETIC_DEMO",
      masterVersion: 1,
      alertStatus: "NORMAL",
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
      version: "baseline-v1",
      source: "CAPTURED_ACTUAL_OPENINGS",
      initialOpenings: { "T-01": 40, "T-04": 60 },
    },
    locks: [
      { gateId: "T-04", slotStart: slots[16].slotStart, openingPct: 30, lockedBy: "coord-demo-1" },
    ],
    weather: {
      weatherSnapshotId: "wx_1",
      source: "SYNTHETIC_FIXTURE",
      sourceVariable: "precipitation",
      fetchedAt: slots[14].slotStart,
      freshness: "FRESH",
      staleThresholdMinutes: 120,
      completeness: "COMPLETE",
      fallbackReason: null,
      locations: [{ locationId: "loc-hulu", role: "UPSTREAM", label: "Hulu Penatih" }],
      series: slots,
    },
    topology: {
      geometryMode: "SCHEMATIC_ONLY",
      unitBasis: "SYNTHETIC_MODEL",
      decisionStepPct: 10,
      sourceSupply: {
        zoneId: "hulu",
        inflowBySlot: null,
        missingReason: "PENDING_C03_SCENARIO",
      },
      runoffCoefficient: {
        value: null,
        unit: "sm/mm",
        missingReason: "PENDING_C03_SCENARIO",
      },
      zones: [
        {
          zoneId: "hilir",
          name: "Gajah Mada",
          zoneType: "DOWNSTREAM_DRAINAGE",
          safeCapacity: { value: 10, unit: "sm" },
          baseFlow: {
            value: null,
            unit: "sm",
            includesRunoff: false,
            missingReason: "MISSING_ZONE_BASE_FLOW",
          },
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
      parcels: [
        {
          parcelId: "P-01",
          name: "Tempek A",
          supplyGateId: "T-01",
          zoneId: "subak",
          phase: "VEGETATIF",
          areaHa: 1.5,
          minDemand: { value: 2, unit: "sm*slot" },
          maxDemand: null,
          effectiveDate: "2026-12-15",
          missingReason: null,
        },
        {
          parcelId: "P-03",
          name: "Tempek C",
          supplyGateId: "T-01",
          zoneId: "subak",
          phase: "PANEN",
          areaHa: 1.0,
          minDemand: { value: 0, unit: "sm*slot" },
          maxDemand: null,
          effectiveDate: "2026-12-15",
          missingReason: "MISSING_HARVEST_BOUND",
        },
      ],
      clusters: [],
    },
    dataIssues: [
      {
        code: "MISSING_ZONE_BASE_FLOW",
        severity: "WARNING",
        target: "zone:hilir",
        message: "Debit dasar zona hilir belum tersedia.",
      },
    ],
  };

  const decoded = decodeCorridorSnapshot(full);
  expect(decoded.horizon.frozenThrough).toBe(slots[14].slotStart);
  expect(decoded.locks).toHaveLength(1);
  expect(decoded.topology.zones[0].baseFlow).toEqual({
    value: null,
    unit: "sm",
    includesRunoff: false,
    missingReason: "MISSING_ZONE_BASE_FLOW",
  });
  expect(isParcelMaxDemandMissing("VEGETATIF", null)).toBe(false);
  expect(isParcelMaxDemandMissing("PANEN", null)).toBe(true);
});

it("decodes BE-03 public corridor responses and rejects invalid shapes", () => {
  const published = {
    schemaVersion: "0.3.0",
    corridor: {
      name: "Tukad Badung — Gajah Mada",
      publicSlug: "tukad-badung-gajah-mada",
      timezone: "Asia/Makassar",
    },
    publicationState: "PUBLISHED",
    versionNumber: 1,
    effectiveFrom: slots[0].slotStart,
    publishedAt: slots[14].slotStart,
    source: "SYNTHETIC_DEMO_FIXTURE",
    executionKind: "ILLUSTRATIVE_SEED",
    freshness: "FRESH",
    modelStatus: { code: "ADVISORY_ONLY", note: "Contoh jadwal demo." },
    geometryMode: "SCHEMATIC_ONLY",
    schedule: [
      {
        slotStart: slots[16].slotStart,
        slotEnd: slots[16].slotEnd,
        openings: { "T-01": 50, "T-04": 20 },
      },
    ],
    curatedSummary: "Ilustrasi pengalihan sementara.",
    usageNotice: "Hanya untuk informasi demonstrasi.",
  };
  expect(decodePublicCorridor(published).publicationState).toBe("PUBLISHED");

  const unpublished = {
    ...published,
    publicationState: "UNPUBLISHED",
    versionNumber: null,
    effectiveFrom: null,
    publishedAt: null,
    schedule: null,
    curatedSummary: null,
  };
  expect(decodePublicCorridor(unpublished).schedule).toBeNull();

  expect(() => decodePublicCorridor({ ...published, schedule: null })).toThrow();
  expect(() => decodePublicCorridor({ ...published, schemaVersion: "1.0.0" })).toThrow();
  expect(() => decodePublicCorridor({ ...published, schemaVersion: "0.3.0-draft" })).toThrow();
});

it("rejects draft schema, accepts UTC timestamps, wires snapshot decoding, and maps FORBIDDEN_SCOPE", async () => {
  expect(() => decodeWeather({ ...snapshot, schemaVersion: "0.3.0-draft" })).toThrow();

  const utcFetched = decodeWeather({
    ...snapshot,
    capturedAt: "2026-12-15T06:00:00Z",
    weather: { ...snapshot.weather, fetchedAt: "2026-12-15T06:00:00Z" },
  });
  expect(utcFetched.fetchedAt).toBe("2026-12-15T06:00:00Z");

  const fetchSpy = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ broken: true }, { status: 200 }));
  await expect(fetchCorridorSnapshot("cor-tukad-badung")).rejects.toThrow(/kontrak/i);
  fetchSpy.mockRestore();

  const forbidden = await ApiError.from(
    Response.json({ error: { code: "FORBIDDEN_SCOPE" } }, { status: 403 }),
  );
  expect(forbidden.code).toBe("FORBIDDEN_SCOPE");
  expect(forbidden.message).toMatch(/cakupan/i);
});
