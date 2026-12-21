import type { SnapshotWeather } from "./contracts";
import type {
  CorridorSnapshotResponse,
  NullableQuantityOut,
  QuantityOut,
  SnapshotZoneOut,
  SourceSupplyOut,
  ZoneBaseFlowOut,
} from "./corridors";
import type { GateCondition, OverlapStatus, ParcelPhase, UnitBasis } from "./master";
import type { WeatherFreshness } from "./public";
import type { SessionMode } from "./auth";

function invalid(): never {
  throw new Error("Format data jaringan tidak sesuai kontrak BE-01/BE-03.");
}
function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) return invalid();
  return value as Record<string, unknown>;
}
function text(value: unknown) {
  return typeof value === "string" && value.trim() ? value : invalid();
}
function optionalText(value: unknown): string | null {
  if (value == null) return null;
  return text(value);
}
function instant(value: unknown) {
  const iso = text(value);
  if (!iso.endsWith("+08:00") || !Number.isFinite(Date.parse(iso))) invalid();
  return iso;
}
function optionalNumber(value: unknown): number | null {
  if (value == null) return null;
  return typeof value === "number" && Number.isFinite(value) ? value : invalid();
}
function optionalQuantity(input: unknown): QuantityOut | null {
  if (input == null) return null;
  const item = object(input);
  const value = optionalNumber(item.value);
  if (value == null) return null;
  return { value, unit: text(item.unit) };
}
function nullableQuantity(input: unknown): NullableQuantityOut {
  const item = object(input);
  return {
    value: optionalNumber(item.value),
    unit: text(item.unit),
    missingReason: optionalText(item.missingReason),
  };
}
function precipitation(input: unknown) {
  if (input === null) return null;
  const item = object(input);
  if (item.unit !== "mm") invalid();
  if (item.value === null) return null;
  return typeof item.value === "number" && Number.isFinite(item.value) && item.value >= 0
    ? item.value
    : invalid();
}

function decodeBaseFlow(input: unknown): ZoneBaseFlowOut | null {
  if (input == null) return null;
  const item = object(input);
  if (typeof item.includesRunoff !== "boolean") invalid();
  return {
    value: optionalNumber(item.value),
    unit: text(item.unit),
    includesRunoff: item.includesRunoff,
    missingReason: optionalText(item.missingReason),
  };
}

function decodeSourceSupply(input: unknown): SourceSupplyOut | null {
  if (input == null) return null;
  const item = object(input);
  const inflow = item.inflowBySlot;
  let inflowBySlot: number[] | null = null;
  if (inflow != null) {
    if (!Array.isArray(inflow)) invalid();
    inflowBySlot = inflow.map((v) => (typeof v === "number" && Number.isFinite(v) ? v : invalid()));
  }
  return {
    zoneId: text(item.zoneId),
    inflowBySlot,
    missingReason: optionalText(item.missingReason),
  };
}

function asFreshness(value: unknown): WeatherFreshness {
  const raw = text(value);
  if (raw === "FRESH" || raw === "STALE" || raw === "UNAVAILABLE" || raw === "UNKNOWN") return raw;
  return invalid();
}

function asMode(value: unknown): SessionMode {
  const raw = text(value);
  if (raw === "OPERATIONAL" || raw === "DEMO" || raw === "SANDBOX") return raw;
  return invalid();
}

// Strictly decode the snapshot fields consumed by the weather panel. No fallback to fixtures.
export function decodeWeather(payload: unknown): SnapshotWeather {
  const root = object(payload),
    corridor = object(root.corridor),
    weather = object(root.weather);
  if (
    (root.schemaVersion !== "0.3.0-draft" && root.schemaVersion !== "0.3.0") ||
    root.exampleKind === "SHAPE_ONLY" ||
    corridor.timezone !== "Asia/Makassar" ||
    !Array.isArray(weather.series) ||
    !Array.isArray(root.dataIssues)
  )
    invalid();
  const version = corridor.masterVersion;
  if (typeof version !== "number" || !Number.isSafeInteger(version) || version < 1) invalid();
  const completeness = text(weather.completeness);
  const complete = completeness === "COMPLETE";
  if ((complete && weather.series.length !== 24) || weather.series.length > 24) invalid();
  let first: number | undefined;
  const seen = new Set<number>();
  const series = weather.series.map((raw, index) => {
    const row = object(raw),
      slotStart = instant(row.slotStart),
      slotEnd = instant(row.slotEnd);
    const start = Date.parse(slotStart);
    if (seen.has(start) || start % 3600000 !== 0 || Date.parse(slotEnd) - start !== 3600000)
      invalid();
    first ??= start;
    seen.add(start);
    const upstreamMm = precipitation(row.upstreamPrecipitation),
      downstreamMm = precipitation(row.downstreamPrecipitation);
    const past = row.isPastObservation;
    if (past != null && typeof past !== "boolean") invalid();
    if (
      complete &&
      (past == null ||
        upstreamMm === null ||
        downstreamMm === null ||
        Number(slotStart.slice(11, 13)) !== index ||
        start !== first + index * 3600000)
    )
      invalid();
    const reason =
      row.missingReason ??
      object(row.upstreamPrecipitation ?? {}).missingReason ??
      object(row.downstreamPrecipitation ?? {}).missingReason;
    return {
      slotStart,
      slotEnd,
      upstreamMm,
      downstreamMm,
      isPastObservation: past ?? null,
      missingReason: reason == null ? null : text(reason),
    };
  });
  const dataIssues = root.dataIssues.map((raw) => {
    const issue = object(raw);
    return {
      code: text(issue.code),
      target: text(issue.target),
      message: text(issue.message),
      severity: text(issue.severity),
    };
  });
  return {
    snapshotId: text(root.snapshotId),
    corridorId: text(corridor.corridorId),
    masterVersion: version,
    capturedAt: instant(root.capturedAt),
    freshness: text(weather.freshness),
    source: text(weather.source),
    fetchedAt: weather.fetchedAt == null ? null : instant(weather.fetchedAt),
    completeness,
    dataIssues,
    series,
  };
}

/** Strictly decode a full BE-03 v0.3.0 corridor snapshot response. */
export function decodeCorridorSnapshot(payload: unknown): CorridorSnapshotResponse {
  const weatherView = decodeWeather(payload);
  const root = object(payload);
  const corridor = object(root.corridor);
  const horizon = object(root.horizon);
  const baselinePolicy = object(root.baselinePolicy);
  const weather = object(root.weather);
  const topology = object(root.topology);

  if (
    !Array.isArray(root.locks) ||
    !Array.isArray(topology.zones) ||
    !Array.isArray(topology.gates) ||
    !Array.isArray(topology.parcels) ||
    !Array.isArray(topology.clusters)
  )
    invalid();

  const initialOpeningsRaw = object(baselinePolicy.initialOpenings);
  const initialOpenings: Record<string, number | null> = {};
  for (const [gateId, value] of Object.entries(initialOpeningsRaw)) {
    initialOpenings[gateId] = optionalNumber(value);
  }

  const zones: SnapshotZoneOut[] = topology.zones.map((raw) => {
    const z = object(raw);
    const retentionRaw = z.retention == null ? null : object(z.retention);
    return {
      zoneId: text(z.zoneId),
      name: text(z.name),
      zoneType: text(z.zoneType),
      safeCapacity: optionalQuantity(z.safeCapacity),
      baseFlow: decodeBaseFlow(z.baseFlow),
      retention: retentionRaw
        ? {
            retentionVolume: optionalQuantity(retentionRaw.retentionVolume),
            initialVolume: optionalQuantity(retentionRaw.initialVolume),
            releaseLimit: optionalQuantity(retentionRaw.releaseLimit),
            missingReason: optionalText(retentionRaw.missingReason),
          }
        : null,
      missingReason: optionalText(z.missingReason),
      geometry: z.geometry == null ? null : object(z.geometry),
      geometrySource: text(z.geometrySource),
    };
  });

  const gates = topology.gates.map((raw) => {
    const g = object(raw);
    const condition = text(g.condition);
    if (condition !== "OPERATIONAL" && condition !== "BLOCKED" && condition !== "MAINTENANCE")
      invalid();
    return {
      gateId: text(g.gateId),
      name: text(g.name),
      fromZoneId: text(g.fromZoneId),
      toZoneId: text(g.toZoneId),
      maxDischarge: optionalQuantity(g.maxDischarge),
      actualOpeningPct: optionalNumber(g.actualOpeningPct),
      observedAt: g.observedAt == null ? null : text(g.observedAt),
      condition: condition as GateCondition,
      missingReason: optionalText(g.missingReason),
    };
  });

  const parcels = topology.parcels.map((raw) => {
    const p = object(raw);
    const phase = text(p.phase);
    if (
      phase !== "PERSEMAIAN" &&
      phase !== "VEGETATIF" &&
      phase !== "GENERATIF" &&
      phase !== "PANEN" &&
      phase !== "BERA"
    )
      invalid();
    return {
      parcelId: text(p.parcelId),
      name: text(p.name),
      supplyGateId: text(p.supplyGateId),
      zoneId: text(p.zoneId),
      phase: phase as ParcelPhase,
      areaHa: optionalNumber(p.areaHa),
      minDemand: optionalQuantity(p.minDemand),
      maxDemand: optionalQuantity(p.maxDemand),
      effectiveDate: optionalText(p.effectiveDate),
      missingReason: optionalText(p.missingReason),
    };
  });

  const clusters = topology.clusters.map((raw) => {
    const c = object(raw);
    const overlap = text(c.overlapStatus);
    if (overlap !== "DISJOINT_VERIFIED" && overlap !== "UNKNOWN") invalid();
    const unitCount = optionalNumber(c.unitCount);
    const exposureThresholdPct = optionalNumber(c.exposureThresholdPct);
    if (unitCount == null || exposureThresholdPct == null) invalid();
    return {
      clusterId: text(c.clusterId),
      name: text(c.name),
      zoneId: text(c.zoneId),
      unitCount,
      overlapStatus: overlap as OverlapStatus,
      exposureThresholdPct,
      method: text(c.method),
      source: text(c.source),
      effectiveDate: optionalText(c.effectiveDate),
      origin: text(c.origin),
    };
  });

  const locks = root.locks.map((raw) => {
    const l = object(raw);
    const openingPct = optionalNumber(l.openingPct);
    if (openingPct == null || !Number.isInteger(openingPct) || openingPct < 0 || openingPct > 100)
      invalid();
    return {
      gateId: text(l.gateId),
      slotStart: instant(l.slotStart),
      openingPct,
      lockedBy: optionalText(l.lockedBy),
    };
  });

  const intervalMinutes = optionalNumber(horizon.intervalMinutes);
  const slotCount = optionalNumber(horizon.slotCount);
  const staleThresholdMinutes = optionalNumber(weather.staleThresholdMinutes);
  const decisionStepPct = optionalNumber(topology.decisionStepPct);
  if (
    intervalMinutes == null ||
    slotCount == null ||
    staleThresholdMinutes == null ||
    decisionStepPct == null
  )
    invalid();

  const unitBasis = text(topology.unitBasis);
  if (unitBasis !== "SYNTHETIC_MODEL" && unitBasis !== "PHYSICAL_CALIBRATED") invalid();

  const completeness = weatherView.completeness;
  if (completeness !== "COMPLETE" && completeness !== "PARTIAL" && completeness !== "MISSING")
    invalid();

  return {
    schemaVersion: text(root.schemaVersion),
    snapshotId: weatherView.snapshotId,
    inputSnapshotHash: text(root.inputSnapshotHash),
    corridor: {
      corridorId: weatherView.corridorId,
      name: text(corridor.name),
      publicSlug: text(corridor.publicSlug),
      timezone: "Asia/Makassar",
      mode: asMode(corridor.mode),
      origin: text(corridor.origin),
      masterVersion: weatherView.masterVersion,
      alertStatus: text(corridor.alertStatus),
      alertSource: text(corridor.alertSource),
    },
    capturedAt: weatherView.capturedAt,
    horizon: {
      kind: text(horizon.kind),
      start: instant(horizon.start),
      end: instant(horizon.end),
      intervalMinutes,
      slotCount,
      frozenThrough: instant(horizon.frozenThrough),
    },
    baselinePolicy: {
      kind: text(baselinePolicy.kind),
      version: text(baselinePolicy.version),
      source: text(baselinePolicy.source),
      initialOpenings,
    },
    locks,
    weather: {
      weatherSnapshotId: optionalText(weather.weatherSnapshotId),
      source: weatherView.source,
      sourceVariable: text(weather.sourceVariable),
      fetchedAt: weatherView.fetchedAt,
      freshness: asFreshness(weatherView.freshness),
      staleThresholdMinutes,
      completeness,
      fallbackReason: optionalText(weather.fallbackReason),
      locations: Array.isArray(weather.locations)
        ? weather.locations.map((loc) => {
            const l = object(loc);
            return {
              locationId: text(l.locationId),
              role: text(l.role),
              label: text(l.label),
            };
          })
        : [],
      series: weatherView.series.map((s) => ({
        slotStart: s.slotStart,
        slotEnd: s.slotEnd,
        isPastObservation: s.isPastObservation ?? false,
        upstreamPrecipitation: s.upstreamMm == null ? null : { value: s.upstreamMm, unit: "mm" },
        downstreamPrecipitation:
          s.downstreamMm == null ? null : { value: s.downstreamMm, unit: "mm" },
        missingReason: s.missingReason,
      })),
    },
    topology: {
      geometryMode: text(topology.geometryMode),
      unitBasis: unitBasis as UnitBasis,
      decisionStepPct,
      sourceSupply: decodeSourceSupply(topology.sourceSupply),
      runoffCoefficient: nullableQuantity(topology.runoffCoefficient),
      zones,
      gates,
      parcels,
      clusters,
    },
    dataIssues: weatherView.dataIssues,
  };
}
