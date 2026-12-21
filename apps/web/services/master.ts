import { apiRequestJson } from "./auth";

export type GateCondition = "OPERATIONAL" | "BLOCKED" | "MAINTENANCE";
export type ParcelPhase = "PERSEMAIAN" | "VEGETATIF" | "GENERATIF" | "PANEN" | "BERA";
export type UnitBasis = "SYNTHETIC_MODEL" | "PHYSICAL_CALIBRATED";
export type OverlapStatus = "DISJOINT_VERIFIED" | "UNKNOWN";

export interface ZoneOut {
  id: string;
  corridorId: string;
  name: string;
  zoneType: string;
  safeCapacity: number | null;
  capacityUnit: string | null;
  unitBasis: UnitBasis;
  baseFlow: number | null;
  retentionVolume: number | null;
  initialVolume: number | null;
  releaseLimit: number | null;
  geometrySource: string;
  origin: string;
}

export interface GateOut {
  id: string;
  corridorId: string;
  name: string;
  fromZoneId: string;
  toZoneId: string;
  maxDischarge: number | null;
  actualOpeningPct: number | null;
  observedAt: string | null;
  condition: GateCondition;
  origin: string;
}

export interface ParcelOut {
  id: string;
  corridorId: string;
  supplyGateId: string;
  zoneId: string;
  name: string;
  areaHa: number | null;
  phase: ParcelPhase;
  minDemand: number | null;
  maxDemand: number | null;
  demandUnit: string | null;
  effectiveDate: string | null;
  origin: string;
}

export interface EconomicClusterOut {
  id: string;
  corridorId: string;
  zoneId: string;
  name: string;
  unitCount: number;
  overlapStatus: OverlapStatus;
  exposureThresholdPct: number;
  method: string;
  source: string;
  effectiveDate: string | null;
  origin: string;
}

export interface CorridorMasterResponse {
  corridorId: string;
  name: string;
  publicSlug: string;
  timezone: string;
  alertStatus: string;
  alertSource: string;
  masterVersion: number;
  origin: string;
  updatedAt: string;
  impactedDraftCount: number;
  zones: ZoneOut[];
  gates: GateOut[];
  parcels: ParcelOut[];
  economicClusters: EconomicClusterOut[];
}

export interface MasterImpactSummary {
  affectedDraftCount: number;
  requiresRevalidation: boolean;
}

export interface ZoneUpdateRequest {
  expectedMasterVersion: number;
  safeCapacity?: number;
  capacityUnit?: string;
  baseFlow?: number;
  retentionVolume?: number;
  initialVolume?: number;
  releaseLimit?: number;
  reason?: string;
}

export interface GateUpdateRequest {
  expectedMasterVersion: number;
  condition?: GateCondition;
  maxDischarge?: number;
  actualOpeningPct?: number;
  reason?: string;
}

export interface ParcelUpdateRequest {
  expectedMasterVersion: number;
  phase?: ParcelPhase;
  areaHa?: number;
  minDemand?: number;
  maxDemand?: number;
  demandUnit?: string;
  reason?: string;
}

export interface ClusterUpdateRequest {
  expectedMasterVersion: number;
  unitCount?: number;
  overlapStatus?: OverlapStatus;
  exposureThresholdPct?: number;
  reason?: string;
}

export interface ZoneMutationResponse {
  corridorId: string;
  masterVersion: number;
  updatedAt: string;
  auditEventId: string;
  impact: MasterImpactSummary;
  zone: ZoneOut;
}

export interface GateMutationResponse {
  corridorId: string;
  masterVersion: number;
  updatedAt: string;
  auditEventId: string;
  impact: MasterImpactSummary;
  gate: GateOut;
}

export interface ParcelMutationResponse {
  corridorId: string;
  masterVersion: number;
  updatedAt: string;
  auditEventId: string;
  impact: MasterImpactSummary;
  parcel: ParcelOut;
}

export interface ClusterMutationResponse {
  corridorId: string;
  masterVersion: number;
  updatedAt: string;
  auditEventId: string;
  impact: MasterImpactSummary;
  cluster: EconomicClusterOut;
}

export interface AuditEventOut {
  id: string;
  corridorId: string;
  mode: string;
  isolationSessionId: string | null;
  actorId: string | null;
  actorRole: string;
  action: string;
  targetType: string;
  targetId: string;
  beforeRef: Record<string, unknown> | null;
  afterRef: Record<string, unknown> | null;
  outcome: string;
  correlationId: string;
  occurredAt: string;
}

export interface AuditEventsResponse {
  corridorId: string;
  mode: string;
  isolationSessionId: string;
  items: AuditEventOut[];
}

function corridorBase(corridorId: string) {
  return `/api/v1/corridors/${encodeURIComponent(corridorId)}`;
}

export function fetchCorridorMaster(
  corridorId: string,
  signal?: AbortSignal,
): Promise<CorridorMasterResponse> {
  return apiRequestJson<CorridorMasterResponse>(`${corridorBase(corridorId)}/master`, { signal });
}

export function updateZone(
  corridorId: string,
  zoneId: string,
  body: ZoneUpdateRequest,
): Promise<ZoneMutationResponse> {
  return apiRequestJson<ZoneMutationResponse>(
    `${corridorBase(corridorId)}/zones/${encodeURIComponent(zoneId)}`,
    { method: "PATCH", body: JSON.stringify(body) },
  );
}

export function updateGate(
  corridorId: string,
  gateId: string,
  body: GateUpdateRequest,
): Promise<GateMutationResponse> {
  return apiRequestJson<GateMutationResponse>(
    `${corridorBase(corridorId)}/gates/${encodeURIComponent(gateId)}`,
    { method: "PATCH", body: JSON.stringify(body) },
  );
}

export function updateParcel(
  corridorId: string,
  parcelId: string,
  body: ParcelUpdateRequest,
): Promise<ParcelMutationResponse> {
  return apiRequestJson<ParcelMutationResponse>(
    `${corridorBase(corridorId)}/parcels/${encodeURIComponent(parcelId)}`,
    { method: "PATCH", body: JSON.stringify(body) },
  );
}

export function updateCluster(
  corridorId: string,
  clusterId: string,
  body: ClusterUpdateRequest,
): Promise<ClusterMutationResponse> {
  return apiRequestJson<ClusterMutationResponse>(
    `${corridorBase(corridorId)}/economic-clusters/${encodeURIComponent(clusterId)}`,
    { method: "PATCH", body: JSON.stringify(body) },
  );
}

export function fetchAuditEvents(
  corridorId: string,
  signal?: AbortSignal,
): Promise<AuditEventsResponse> {
  return apiRequestJson<AuditEventsResponse>(`${corridorBase(corridorId)}/audit-events?limit=50`, {
    signal,
  });
}
