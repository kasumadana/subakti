"use client";

import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { ArrowRight, ArrowsClockwise, Warning, X } from "@phosphor-icons/react";
import { Banner, Button } from "@cloudflare/kumo";
import { ApiError } from "@/services/http";
import {
  updateCluster,
  updateGate,
  updateParcel,
  updateZone,
  type ClusterUpdateRequest,
  type EconomicClusterOut,
  type GateCondition,
  type GateOut,
  type GateUpdateRequest,
  type MasterImpactSummary,
  type OverlapStatus,
  type ParcelOut,
  type ParcelPhase,
  type ParcelUpdateRequest,
  type ZoneOut,
  type ZoneUpdateRequest,
} from "@/services/master";
import s from "./master.module.css";

export type EditTarget =
  | { kind: "zone"; item: ZoneOut }
  | { kind: "gate"; item: GateOut }
  | { kind: "parcel"; item: ParcelOut }
  | { kind: "cluster"; item: EconomicClusterOut };

export interface EditSuccess {
  masterVersion: number;
  updatedAt: string;
  auditEventId: string;
  impact: MasterImpactSummary;
  label: string;
  target: EditTarget;
}

const GATE_CONDITION_LABELS: Record<GateCondition, string> = {
  OPERATIONAL: "Operasional",
  BLOCKED: "Tersumbat",
  MAINTENANCE: "Perawatan",
};

const PARCEL_PHASE_LABELS: Record<ParcelPhase, string> = {
  PERSEMAIAN: "Persemaian",
  VEGETATIF: "Vegetatif",
  GENERATIF: "Generatif",
  PANEN: "Panen",
  BERA: "Bera",
};

const OVERLAP_LABELS: Record<OverlapStatus, string> = {
  DISJOINT_VERIFIED: "Terverifikasi tidak tumpang tindih",
  UNKNOWN: "Belum diketahui",
};

function toText(value: number | null | undefined) {
  return value == null ? "" : String(value);
}

function parseOptionalNumber(raw: string): number | undefined | null {
  const trimmed = raw.trim();
  if (!trimmed) return undefined;
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
}

function formatDiffVal(val: unknown): string {
  if (val == null || val === "") return "Belum tersedia";
  if (typeof val === "string" && val in GATE_CONDITION_LABELS) {
    return GATE_CONDITION_LABELS[val as GateCondition];
  }
  if (typeof val === "string" && val in PARCEL_PHASE_LABELS) {
    return PARCEL_PHASE_LABELS[val as ParcelPhase];
  }
  if (typeof val === "string" && val in OVERLAP_LABELS) {
    return OVERLAP_LABELS[val as OverlapStatus];
  }
  return String(val);
}

export function EditModal({
  target,
  corridorId,
  masterVersion,
  onClose,
  onSaved,
  onReloadRequested,
  onUnauthorized,
}: {
  target: EditTarget;
  corridorId: string;
  masterVersion: number;
  onClose: () => void;
  onSaved: (result: EditSuccess) => void;
  onReloadRequested: () => Promise<void>;
  onUnauthorized: (message: string) => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<ApiError | string | null>(null);
  const [reason, setReason] = useState("");

  // Zone fields
  const [safeCapacity, setSafeCapacity] = useState(
    target.kind === "zone" ? toText(target.item.safeCapacity) : "",
  );
  const [baseFlow, setBaseFlow] = useState(
    target.kind === "zone" ? toText(target.item.baseFlow) : "",
  );
  const [retentionVolume, setRetentionVolume] = useState(
    target.kind === "zone" ? toText(target.item.retentionVolume) : "",
  );
  const [initialVolume, setInitialVolume] = useState(
    target.kind === "zone" ? toText(target.item.initialVolume) : "",
  );
  const [releaseLimit, setReleaseLimit] = useState(
    target.kind === "zone" ? toText(target.item.releaseLimit) : "",
  );

  // Gate fields
  const [condition, setCondition] = useState<GateCondition>(
    target.kind === "gate" ? target.item.condition : "OPERATIONAL",
  );
  const [maxDischarge, setMaxDischarge] = useState(
    target.kind === "gate" ? toText(target.item.maxDischarge) : "",
  );
  const [actualOpeningPct, setActualOpeningPct] = useState(
    target.kind === "gate" ? toText(target.item.actualOpeningPct) : "",
  );

  // Parcel fields
  const [phase, setPhase] = useState<ParcelPhase>(
    target.kind === "parcel" ? target.item.phase : "VEGETATIF",
  );
  const [areaHa, setAreaHa] = useState(target.kind === "parcel" ? toText(target.item.areaHa) : "");
  const [minDemand, setMinDemand] = useState(
    target.kind === "parcel" ? toText(target.item.minDemand) : "",
  );
  const [maxDemand, setMaxDemand] = useState(
    target.kind === "parcel" ? toText(target.item.maxDemand) : "",
  );

  // Cluster fields
  const [unitCount, setUnitCount] = useState(
    target.kind === "cluster" ? toText(target.item.unitCount) : "",
  );
  const [overlapStatus, setOverlapStatus] = useState<OverlapStatus>(
    target.kind === "cluster" ? target.item.overlapStatus : "UNKNOWN",
  );
  const [exposureThresholdPct, setExposureThresholdPct] = useState(
    target.kind === "cluster" ? toText(target.item.exposureThresholdPct) : "",
  );

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || dialog.open) return;
    dialog.showModal();
    return () => {
      if (dialog.open) dialog.close();
    };
  }, []);

  const diffState = useMemo(() => {
    const changes: { label: string; before: unknown; after: unknown }[] = [];
    let validationError: string | null = null;
    const trimmedReason = reason.trim();

    if (target.kind === "zone") {
      const payload: ZoneUpdateRequest = { expectedMasterVersion: masterVersion };
      const checkNum = (
        field: keyof Omit<ZoneUpdateRequest, "expectedMasterVersion" | "capacityUnit" | "reason">,
        label: string,
        raw: string,
        original: number | null,
        minExclusive = false,
      ) => {
        const parsed = parseOptionalNumber(raw);
        if (parsed === null) {
          validationError = `${label} harus berupa angka yang valid.`;
          return;
        }
        if (parsed !== undefined && parsed !== original) {
          if (minExclusive ? parsed <= 0 : parsed < 0) {
            validationError = `${label} harus ${minExclusive ? "lebih dari 0" : "0 atau lebih"}.`;
            return;
          }
          payload[field] = parsed;
          changes.push({ label, before: original, after: parsed });
        }
      };

      const unit = target.item.capacityUnit ? ` (${target.item.capacityUnit})` : "";
      checkNum(
        "safeCapacity",
        `Kapasitas aman${unit}`,
        safeCapacity,
        target.item.safeCapacity,
        true,
      );
      checkNum("baseFlow", `Debit dasar${unit}`, baseFlow, target.item.baseFlow, false);

      if (target.item.zoneType === "RETENTION_BASIN") {
        checkNum(
          "retentionVolume",
          "Volume tampungan",
          retentionVolume,
          target.item.retentionVolume,
          true,
        );
        checkNum("initialVolume", "Volume awal", initialVolume, target.item.initialVolume, false);
        checkNum("releaseLimit", "Batas pelepasan", releaseLimit, target.item.releaseLimit, true);
      }

      if (trimmedReason) payload.reason = trimmedReason;
      return { kind: "zone" as const, payload, changes, validationError };
    }

    if (target.kind === "gate") {
      const payload: GateUpdateRequest = { expectedMasterVersion: masterVersion };
      if (condition !== target.item.condition) {
        payload.condition = condition;
        changes.push({ label: "Kondisi", before: target.item.condition, after: condition });
      }
      const md = parseOptionalNumber(maxDischarge);
      if (md === null) {
        validationError = "Debit maksimum harus berupa angka yang valid.";
      } else if (md !== undefined && md !== target.item.maxDischarge) {
        if (md <= 0) validationError = "Debit maksimum harus lebih dari 0.";
        else {
          payload.maxDischarge = md;
          changes.push({ label: "Debit maksimum", before: target.item.maxDischarge, after: md });
        }
      }
      const ao = parseOptionalNumber(actualOpeningPct);
      if (ao === null) {
        validationError = "Bukaan aktual harus berupa angka 0–100.";
      } else if (ao !== undefined && ao !== target.item.actualOpeningPct) {
        if (!Number.isInteger(ao) || ao < 0 || ao > 100) {
          validationError = "Bukaan aktual harus bilangan bulat 0 sampai 100.";
        } else {
          payload.actualOpeningPct = ao;
          changes.push({
            label: "Bukaan aktual (%)",
            before: target.item.actualOpeningPct,
            after: ao,
          });
        }
      }
      if (trimmedReason) payload.reason = trimmedReason;
      return { kind: "gate" as const, payload, changes, validationError };
    }

    if (target.kind === "parcel") {
      const payload: ParcelUpdateRequest = { expectedMasterVersion: masterVersion };
      if (phase !== target.item.phase) {
        payload.phase = phase;
        changes.push({ label: "Fase tanam", before: target.item.phase, after: phase });
      }
      const ah = parseOptionalNumber(areaHa);
      if (ah === null) {
        validationError = "Luas area (ha) harus berupa angka yang valid.";
      } else if (ah !== undefined && ah !== target.item.areaHa) {
        if (ah <= 0) validationError = "Luas area (ha) harus lebih dari 0.";
        else {
          payload.areaHa = ah;
          changes.push({ label: "Luas area (ha)", before: target.item.areaHa, after: ah });
        }
      }
      const minD = parseOptionalNumber(minDemand);
      if (minD === null) {
        validationError = "Kebutuhan minimum harus berupa angka yang valid.";
      } else if (minD !== undefined && minD !== target.item.minDemand) {
        if (minD < 0) validationError = "Kebutuhan minimum harus 0 atau lebih.";
        else {
          payload.minDemand = minD;
          changes.push({ label: "Kebutuhan min", before: target.item.minDemand, after: minD });
        }
      }
      const maxD = parseOptionalNumber(maxDemand);
      if (maxD === null) {
        validationError = "Kebutuhan maksimum harus berupa angka yang valid.";
      } else if (maxD !== undefined && maxD !== target.item.maxDemand) {
        if (maxD < 0) validationError = "Kebutuhan maksimum harus 0 atau lebih.";
        else {
          payload.maxDemand = maxD;
          changes.push({ label: "Kebutuhan maks", before: target.item.maxDemand, after: maxD });
        }
      }
      const effMin = payload.minDemand ?? target.item.minDemand;
      const effMax = payload.maxDemand ?? target.item.maxDemand;
      if (!validationError && effMin != null && effMax != null && effMax < effMin) {
        validationError =
          "Kebutuhan maksimum harus lebih besar atau sama dengan kebutuhan minimum.";
      }
      if (trimmedReason) payload.reason = trimmedReason;
      return { kind: "parcel" as const, payload, changes, validationError };
    }

    const payload: ClusterUpdateRequest = { expectedMasterVersion: masterVersion };
    const uc = parseOptionalNumber(unitCount);
    if (uc === null) {
      validationError = "Jumlah unit harus berupa bilangan bulat.";
    } else if (uc !== undefined && uc !== target.item.unitCount) {
      if (!Number.isInteger(uc) || uc < 0) {
        validationError = "Jumlah unit harus bilangan bulat 0 atau lebih.";
      } else {
        payload.unitCount = uc;
        changes.push({ label: "Jumlah unit", before: target.item.unitCount, after: uc });
      }
    }
    if (overlapStatus !== target.item.overlapStatus) {
      payload.overlapStatus = overlapStatus;
      changes.push({
        label: "Status tumpang tindih",
        before: target.item.overlapStatus,
        after: overlapStatus,
      });
    }
    const th = parseOptionalNumber(exposureThresholdPct);
    if (th === null) {
      validationError = "Ambang paparan (%) harus bilangan bulat 1–200.";
    } else if (th !== undefined && th !== target.item.exposureThresholdPct) {
      if (!Number.isInteger(th) || th < 1 || th > 200) {
        validationError = "Ambang paparan (%) harus bilangan bulat 1 sampai 200.";
      } else {
        payload.exposureThresholdPct = th;
        changes.push({
          label: "Ambang paparan (%)",
          before: target.item.exposureThresholdPct,
          after: th,
        });
      }
    }
    if (trimmedReason) payload.reason = trimmedReason;
    return { kind: "cluster" as const, payload, changes, validationError };
  }, [
    target,
    masterVersion,
    reason,
    safeCapacity,
    baseFlow,
    retentionVolume,
    initialVolume,
    releaseLimit,
    condition,
    maxDischarge,
    actualOpeningPct,
    phase,
    areaHa,
    minDemand,
    maxDemand,
    unitCount,
    overlapStatus,
    exposureThresholdPct,
  ]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (diffState.validationError) {
      setError(diffState.validationError);
      return;
    }
    if (diffState.changes.length === 0) return;

    setSubmitting(true);
    setError(null);
    try {
      if (diffState.kind === "zone") {
        const res = await updateZone(corridorId, target.item.id, diffState.payload);
        onSaved({
          masterVersion: res.masterVersion,
          updatedAt: res.updatedAt,
          auditEventId: res.auditEventId,
          impact: res.impact,
          label: `Zona ${res.zone.name}`,
          target: { kind: "zone", item: res.zone },
        });
      } else if (diffState.kind === "gate") {
        const res = await updateGate(corridorId, target.item.id, diffState.payload);
        onSaved({
          masterVersion: res.masterVersion,
          updatedAt: res.updatedAt,
          auditEventId: res.auditEventId,
          impact: res.impact,
          label: `Temuku ${res.gate.id} · ${res.gate.name}`,
          target: { kind: "gate", item: res.gate },
        });
      } else if (diffState.kind === "parcel") {
        const res = await updateParcel(corridorId, target.item.id, diffState.payload);
        onSaved({
          masterVersion: res.masterVersion,
          updatedAt: res.updatedAt,
          auditEventId: res.auditEventId,
          impact: res.impact,
          label: `Petak ${res.parcel.id} · ${res.parcel.name}`,
          target: { kind: "parcel", item: res.parcel },
        });
      } else {
        const res = await updateCluster(corridorId, target.item.id, diffState.payload);
        onSaved({
          masterVersion: res.masterVersion,
          updatedAt: res.updatedAt,
          auditEventId: res.auditEventId,
          impact: res.impact,
          label: `Klaster ${res.cluster.name}`,
          target: { kind: "cluster", item: res.cluster },
        });
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onUnauthorized(err.message);
        return;
      }
      setError(err instanceof ApiError ? err : "Perubahan gagal disimpan.");
    } finally {
      setSubmitting(false);
    }
  }

  const title =
    target.kind === "zone"
      ? `Ubah zona · ${target.item.name}`
      : target.kind === "gate"
        ? `Ubah temuku · ${target.item.id}`
        : target.kind === "parcel"
          ? `Ubah petak · ${target.item.id}`
          : `Ubah klaster · ${target.item.name}`;

  const conflict = error instanceof ApiError && error.code === "MASTER_VERSION_CONFLICT";

  return (
    <dialog
      ref={dialogRef}
      className={s.dialog}
      aria-labelledby="master-edit-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!submitting) onClose();
      }}
    >
      <div className={s.dialogHead}>
        <h2 id="master-edit-title">{title}</h2>
        <Button
          variant="ghost"
          shape="square"
          size="sm"
          aria-label="Tutup dialog"
          disabled={submitting}
          onClick={onClose}
          icon={<X size={16} aria-hidden="true" />}
        />
      </div>

      <form onSubmit={handleSubmit}>
        <div className={s.dialogBody}>
          <p className={s.fieldHint}>
            Versi acuan: <strong>v{masterVersion}</strong> · ID:{" "}
            <span className={s.codeMono}>{target.item.id}</span>
          </p>

          {error && (
            <div role="alert">
              <Banner
                variant={conflict ? "alert" : "error"}
                icon={<Warning size={16} weight="fill" aria-hidden="true" />}
                title={typeof error === "string" ? error : error.message}
                description={
                  conflict && error.currentRevision != null
                    ? `Versi terbaru di server: v${error.currentRevision}.`
                    : undefined
                }
                action={
                  conflict ? (
                    <Button
                      variant="secondary"
                      size="sm"
                      icon={<ArrowsClockwise size={14} aria-hidden="true" />}
                      onClick={async () => {
                        await onReloadRequested();
                        onClose();
                      }}
                    >
                      Muat versi terbaru
                    </Button>
                  ) : undefined
                }
              />
            </div>
          )}

          {target.kind === "zone" && (
            <>
              <div className={s.fieldGrid}>
                <div className={s.field}>
                  <label htmlFor="edit-safe-capacity">
                    Kapasitas aman{target.item.capacityUnit ? ` (${target.item.capacityUnit})` : ""}
                  </label>
                  <input
                    id="edit-safe-capacity"
                    className={s.input}
                    type="number"
                    step="any"
                    min="0.01"
                    value={safeCapacity}
                    onChange={(e) => setSafeCapacity(e.target.value)}
                    placeholder="Belum tersedia"
                  />
                </div>
                <div className={s.field}>
                  <label htmlFor="edit-base-flow">
                    Debit dasar{target.item.capacityUnit ? ` (${target.item.capacityUnit})` : ""}
                  </label>
                  <input
                    id="edit-base-flow"
                    className={s.input}
                    type="number"
                    step="any"
                    min="0"
                    value={baseFlow}
                    onChange={(e) => setBaseFlow(e.target.value)}
                    placeholder="Belum tersedia"
                  />
                </div>
              </div>

              {target.item.zoneType === "RETENTION_BASIN" && (
                <div className={s.fieldGrid}>
                  <div className={s.field}>
                    <label htmlFor="edit-ret-volume">Volume tampungan</label>
                    <input
                      id="edit-ret-volume"
                      className={s.input}
                      type="number"
                      step="any"
                      min="0.01"
                      value={retentionVolume}
                      onChange={(e) => setRetentionVolume(e.target.value)}
                      placeholder="Belum tersedia"
                    />
                  </div>
                  <div className={s.field}>
                    <label htmlFor="edit-init-volume">Volume awal</label>
                    <input
                      id="edit-init-volume"
                      className={s.input}
                      type="number"
                      step="any"
                      min="0"
                      value={initialVolume}
                      onChange={(e) => setInitialVolume(e.target.value)}
                      placeholder="Belum tersedia"
                    />
                  </div>
                  <div className={s.field}>
                    <label htmlFor="edit-release-limit">Batas pelepasan</label>
                    <input
                      id="edit-release-limit"
                      className={s.input}
                      type="number"
                      step="any"
                      min="0.01"
                      value={releaseLimit}
                      onChange={(e) => setReleaseLimit(e.target.value)}
                      placeholder="Belum tersedia"
                    />
                  </div>
                </div>
              )}
            </>
          )}

          {target.kind === "gate" && (
            <div className={s.fieldGrid}>
              <div className={s.field}>
                <label htmlFor="edit-gate-condition">Kondisi temuku (pintu air)</label>
                <select
                  id="edit-gate-condition"
                  className={s.select}
                  value={condition}
                  onChange={(e) => setCondition(e.target.value as GateCondition)}
                >
                  <option value="OPERATIONAL">Operasional</option>
                  <option value="BLOCKED">Tersumbat</option>
                  <option value="MAINTENANCE">Perawatan</option>
                </select>
              </div>
              <div className={s.field}>
                <label htmlFor="edit-max-discharge">Debit maksimum</label>
                <input
                  id="edit-max-discharge"
                  className={s.input}
                  type="number"
                  step="any"
                  min="0.01"
                  value={maxDischarge}
                  onChange={(e) => setMaxDischarge(e.target.value)}
                  placeholder="Belum tersedia"
                />
              </div>
              <div className={s.field}>
                <label htmlFor="edit-actual-opening">Bukaan aktual (%)</label>
                <input
                  id="edit-actual-opening"
                  className={s.input}
                  type="number"
                  step="1"
                  min="0"
                  max="100"
                  value={actualOpeningPct}
                  onChange={(e) => setActualOpeningPct(e.target.value)}
                  placeholder="Belum tersedia"
                />
                <span className={s.fieldHint}>
                  Observasi lapangan 0–100% (boleh di luar kelipatan 10).
                </span>
              </div>
            </div>
          )}

          {target.kind === "parcel" && (
            <div className={s.fieldGrid}>
              <div className={s.field}>
                <label htmlFor="edit-parcel-phase">Fase tanam</label>
                <select
                  id="edit-parcel-phase"
                  className={s.select}
                  value={phase}
                  onChange={(e) => setPhase(e.target.value as ParcelPhase)}
                >
                  <option value="PERSEMAIAN">Persemaian</option>
                  <option value="VEGETATIF">Vegetatif</option>
                  <option value="GENERATIF">Generatif</option>
                  <option value="PANEN">Panen</option>
                  <option value="BERA">Bera</option>
                </select>
              </div>
              <div className={s.field}>
                <label htmlFor="edit-area-ha">Luas area (ha)</label>
                <input
                  id="edit-area-ha"
                  className={s.input}
                  type="number"
                  step="any"
                  min="0.01"
                  value={areaHa}
                  onChange={(e) => setAreaHa(e.target.value)}
                  placeholder="Belum tersedia"
                />
              </div>
              <div className={s.field}>
                <label htmlFor="edit-min-demand">
                  Kebutuhan min{target.item.demandUnit ? ` (${target.item.demandUnit})` : ""}
                </label>
                <input
                  id="edit-min-demand"
                  className={s.input}
                  type="number"
                  step="any"
                  min="0"
                  value={minDemand}
                  onChange={(e) => setMinDemand(e.target.value)}
                  placeholder="Belum tersedia"
                />
              </div>
              <div className={s.field}>
                <label htmlFor="edit-max-demand">
                  Kebutuhan maks{target.item.demandUnit ? ` (${target.item.demandUnit})` : ""}
                </label>
                <input
                  id="edit-max-demand"
                  className={s.input}
                  type="number"
                  step="any"
                  min="0"
                  value={maxDemand}
                  onChange={(e) => setMaxDemand(e.target.value)}
                  placeholder="Belum tersedia"
                />
              </div>
            </div>
          )}

          {target.kind === "cluster" && (
            <div className={s.fieldGrid}>
              <div className={s.field}>
                <label htmlFor="edit-unit-count">Jumlah unit</label>
                <input
                  id="edit-unit-count"
                  className={s.input}
                  type="number"
                  step="1"
                  min="0"
                  value={unitCount}
                  onChange={(e) => setUnitCount(e.target.value)}
                />
              </div>
              <div className={s.field}>
                <label htmlFor="edit-threshold-pct">Ambang paparan (%)</label>
                <input
                  id="edit-threshold-pct"
                  className={s.input}
                  type="number"
                  step="1"
                  min="1"
                  max="200"
                  value={exposureThresholdPct}
                  onChange={(e) => setExposureThresholdPct(e.target.value)}
                />
              </div>
              <div className={s.field}>
                <label htmlFor="edit-overlap-status">Status tumpang tindih</label>
                <select
                  id="edit-overlap-status"
                  className={s.select}
                  value={overlapStatus}
                  onChange={(e) => setOverlapStatus(e.target.value as OverlapStatus)}
                >
                  <option value="UNKNOWN">Belum diketahui</option>
                  <option value="DISJOINT_VERIFIED">Terverifikasi tidak tumpang tindih</option>
                </select>
              </div>
            </div>
          )}

          <div className={s.field}>
            <label htmlFor="edit-reason">Alasan perubahan (opsional)</label>
            <textarea
              id="edit-reason"
              className={s.textarea}
              maxLength={300}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Contoh: penyesuaian kapasitas pascapembersihan saluran"
            />
          </div>

          <section className={s.diffBox} aria-label="Ringkasan perubahan">
            <h3>Ringkasan perubahan (Lama → Baru)</h3>
            {diffState.validationError ? (
              <p className={s.fieldHint}>{diffState.validationError}</p>
            ) : diffState.changes.length === 0 ? (
              <p className={s.fieldHint}>Belum ada atribut yang diubah.</p>
            ) : (
              <div className={s.diffList}>
                {diffState.changes.map((c) => (
                  <div key={c.label} className={s.diffRow}>
                    <span>{c.label}</span>
                    <span>{formatDiffVal(c.before)}</span>
                    <ArrowRight size={13} aria-hidden="true" />
                    <strong>{formatDiffVal(c.after)}</strong>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>

        <div className={s.dialogFoot}>
          <Button variant="secondary" disabled={submitting} onClick={onClose}>
            Batal
          </Button>
          <Button
            type="submit"
            variant="primary"
            loading={submitting}
            disabled={submitting || !!diffState.validationError || diffState.changes.length === 0}
          >
            {submitting ? "Menyimpan…" : "Simpan perubahan"}
          </Button>
        </div>
      </form>
    </dialog>
  );
}
