"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowCounterClockwise,
  ArrowRight,
  ArrowSquareOut,
  Check,
  CheckCircle,
  Lock,
  LockOpen,
  Notebook,
  WarningCircle,
  X,
} from "@phosphor-icons/react";
import { Badge, Button, LinkButton } from "@cloudflare/kumo";
import {
  formatDate,
  formatTime,
  lockKey,
  type Network,
  type Plan,
  type PlanAction,
} from "@/domain";
import { GateTask } from "./GateTask";
import styles from "./Workbench.module.css";

type Props = {
  network: Network;
  segment: Network["segments"][number];
  plan: Plan;
  timestamp: string;
  onAction: (action: PlanAction) => void;
  onPause: () => void;
  onInspect: (index: number) => void;
};

type Overlay =
  { type: "approve" | "reject" | "schedule" | "trace" } | { type: "task"; gateId: string };

function Trace({ plan }: { plan: Plan }) {
  return (
    <>
      <ol className={styles.trace}>
        {plan.trace.map((text, index) => (
          <li key={index}>{text}</li>
        ))}
      </ol>
      <p className={styles.note}>
        {plan.live
          ? "Jejak langsung dari orkestrator LangGraph melalui SSE."
          : "Simulasi lokal tanpa menjalankan AI."}
      </p>
    </>
  );
}

function formatMetric(
  value: string | number | null | undefined,
  reason: string | null | undefined,
) {
  if (value == null) return reason ? `Belum tersedia (${reason})` : "Belum tersedia";
  return String(value);
}

function LiveMetrics({ plan }: { plan: Plan }) {
  const m = plan.impactMetrics;
  if (!m && (!plan.rationales || plan.rationales.length === 0)) return null;
  return (
    <details open className={styles.effects}>
      <summary>Metrik server dan alasan AI</summary>
      {m && (
        <>
          {m.zonePeaks.map((z) => (
            <p key={z.zoneId}>
              Puncak {z.zoneId}: {z.baselinePct}% → {z.proposedPct}%
            </p>
          ))}
          <p>
            Jain Index: {formatMetric(m.jainBaseline.value, m.jainBaseline.unavailableReason)} →{" "}
            {formatMetric(m.jainProposed.value, m.jainProposed.unavailableReason)}
          </p>
          <p>
            Eksposur klaster:{" "}
            {formatMetric(m.exposedUnitsBaseline.value, m.exposedUnitsBaseline.unavailableReason)} →{" "}
            {formatMetric(m.exposedUnitsProposed.value, m.exposedUnitsProposed.unavailableReason)}
          </p>
        </>
      )}
      {plan.rationales?.map((r) => (
        <p key={r.gateId}>
          <strong>{r.gateId}:</strong> {r.text}
        </p>
      ))}
    </details>
  );
}

function formatLoad(value: number | null) {
  return value == null ? "—" : `${value}%`;
}

function Draft({ network, plan, timestamp, onAction, segment }: Props) {
  const slot = plan.proposed.find((item) => item.timestamp === timestamp);
  const base = network.baseline.find((item) => item.timestamp === timestamp);
  if (!slot || !base) return <p>Data jam ini belum tersedia.</p>;
  const downstream = network.segments.find((segment) => segment.id === "hilir");
  const changes = network.parcels.filter(
    ({ id }) => slot.parcelStatus[id] && slot.parcelStatus[id] !== base.parcelStatus[id],
  );
  return (
    <>
      <p className={styles.note}>Beban awal → usulan · Batas 100%</p>
      {segment.id !== "hilir" && (
        <div className={styles.row}>
          <span>{segment.name}</span>
          <strong className={styles.values}>
            {formatLoad(base.loads[segment.id])}
            <ArrowRight size={14} aria-label="menjadi" />
            {formatLoad(slot.loads[segment.id])}
          </strong>
        </div>
      )}
      <div className={styles.row}>
        <span>Hilir · {downstream?.name}</span>
        <strong className={styles.values}>
          {formatLoad(base.loads.hilir)} <ArrowRight size={14} aria-label="menjadi" />{" "}
          {formatLoad(slot.loads.hilir)}
        </strong>
      </div>
      {slot.loads.hilir != null && base.loads.hilir != null && (
        <p className={styles.impact}>
          {slot.loads.hilir > 100
            ? "Hilir masih melebihi kapasitas."
            : base.loads.hilir > 100
              ? "Hilir kembali dalam batas model."
              : "Beban hilir dalam batas kapasitas."}
        </p>
      )}
      {slot.loads.hilir == null && (
        <p className={styles.note}>
          {plan.live && plan.impactMetrics
            ? "Beban per jam belum tersedia dari server; lihat puncak zona dan Jain Index di bawah."
            : "Dampak pada saluran dan sawah belum dihitung ulang untuk perubahan ini."}
        </p>
      )}
      {changes.length > 0 && (
        <details open className={styles.effects}>
          <summary>Perubahan di {changes.length} petak sawah</summary>
          {changes.map(({ id, name, phase }) => (
            <p key={id}>
              {name} ({phase}) · {base.parcelStatus[id]} → {slot.parcelStatus[id]}
            </p>
          ))}
        </details>
      )}
      {slot.isPastObservation && (
        <p className={styles.request}>
          Jam ini sudah berlalu. Pilih jam mulai pukul{" "}
          {formatTime(
            network.baseline.find((item) => !item.isPastObservation)?.timestamp ?? timestamp,
          )}{" "}
          WITA pada grafik untuk mengubah bukaan.
        </p>
      )}
      <div className={styles.gates}>
        <div className={styles.labels} aria-hidden="true">
          <span>Temuku</span>
          <span>Dasar</span>
          <span>Usulan</span>
        </div>
        {network.gates.map(({ id, name }) => {
          const locked = plan.locked.includes(lockKey(id, timestamp));
          const opening = slot.openings[id];
          const blocked = plan.blocked === id;
          const edit = (next: number, lock: boolean) =>
            onAction({ type: "edit", timestamp, gateId: id, opening: next, locked: lock });
          const scope = `${id} pukul ${formatTime(timestamp)} WITA`;
          return (
            <div key={id} className={styles.gate}>
              <span className={styles.gateName}>
                <strong>{id}</strong>
                <small>{name}</small>
              </span>
              <span aria-label={`Dasar ${base.openings[id]}%`}>{base.openings[id]}%</span>
              {blocked ? (
                <Badge variant="error" className={styles.blocked}>
                  Terhambat · {opening}%
                </Badge>
              ) : (
                <>
                  <select
                    aria-label={`Usulan bukaan ${scope}`}
                    value={opening}
                    disabled={locked || slot.isPastObservation}
                    onChange={(event) => edit(Number(event.target.value), false)}
                  >
                    {Array.from({ length: 11 }, (_, i) => (
                      <option key={i} value={i * 10}>
                        {i * 10}%
                      </option>
                    ))}
                  </select>
                  <Button
                    variant={locked ? "secondary" : "ghost"}
                    shape="square"
                    size="sm"
                    disabled={slot.isPastObservation}
                    aria-pressed={locked}
                    aria-label={`${locked ? "Buka kunci" : "Kunci"} ${scope}`}
                    onClick={() => edit(opening, !locked)}
                    icon={
                      locked ? (
                        <Lock size={14} aria-hidden="true" />
                      ) : (
                        <LockOpen size={14} aria-hidden="true" />
                      )
                    }
                  />
                </>
              )}
            </div>
          );
        })}
      </div>
      <p role="status" className={plan.issue ? styles.issue : styles.success}>
        {plan.issue ? (
          <WarningCircle size={16} aria-hidden="true" />
        ) : (
          <CheckCircle size={16} aria-hidden="true" />
        )}
        {plan.issue ?? (plan.live ? "Lolos pemeriksaan server" : "Lolos pemeriksaan simulasi")}
      </p>
      {plan.live && <LiveMetrics plan={plan} />}
    </>
  );
}

function Readiness({ plan, timestamp, network, report }: Props & { report: (id: string) => void }) {
  const slot = plan.proposed.find((item) => item.timestamp === timestamp);
  const visibleGates =
    plan.live && plan.requiredGates?.length
      ? network.gates.filter((g) => plan.requiredGates!.includes(g.id) || plan.blocked === g.id)
      : network.gates;
  return (
    <>
      <p>Jadwal disetujui. Tunggu laporan penjaga.</p>
      <p className={styles.note}>
        Buka tugas untuk mencoba peran penjaga. Setiap penjaga hanya melihat jadwal pintunya.
      </p>
      <ul className={styles.readiness}>
        {visibleGates.map(({ id, name }) => (
          <li key={id} className={styles.row}>
            <span className={styles.gateName}>
              <strong>
                {id} · {slot?.openings[id]}%
              </strong>
              <small>{name}</small>
            </span>
            {plan.blocked === id ? (
              <Badge variant="error">Terhambat</Badge>
            ) : (
              <div className={styles.tools}>
                {plan.ready.includes(id) && (
                  <Badge variant="success">
                    <Check size={12} aria-hidden="true" /> Siap
                  </Badge>
                )}
                <Button
                  variant="secondary"
                  size="sm"
                  aria-label={"Buka tugas " + id}
                  onClick={() => report(id)}
                >
                  {plan.ready.includes(id) ? "Lihat" : "Buka tugas"}
                </Button>
              </div>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

export function Workbench(props: Props) {
  const { network, plan, timestamp, onAction, onPause } = props;
  const [overlay, setOverlay] = useState<Overlay | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const phase = plan.status === "invalid" ? "draft" : plan.status;
  const reviewing = phase === "running" || phase === "replanning";
  const count =
    plan.live && plan.requiredGates?.length
      ? plan.requiredGates.length
      : network.gates.filter((gate) => gate.id !== plan.blocked).length;
  const publicHref = `/status/${encodeURIComponent(plan.publicSlug ?? "tukad-badung-gajah-mada")}`;
  const headings = {
    running: plan.live ? "Jejak agen AI (SSE nyata)" : "Jejak simulasi agen AI",
    replanning: "Rencana perlu diubah",
    draft: "Tinjau draf",
    pending: "Kesiapan lapangan",
    final: plan.live ? "Jadwal final" : "Jadwal final simulasi",
  };

  useEffect(() => {
    title.current?.focus({ preventScroll: true });
  }, [phase]);
  useEffect(() => {
    if (overlay && !dialog.current?.open) dialog.current?.showModal();
  }, [overlay]);

  useEffect(() => {
    const mobile = window.matchMedia("(max-width: 1023px)");
    function dismiss() {
      dialog.current?.close();
    }
    mobile.addEventListener("change", dismiss);
    return () => mobile.removeEventListener("change", dismiss);
  }, []);
  function open(next: Overlay) {
    onPause();
    setOverlay(next);
  }

  function confirm(action: PlanAction) {
    dialog.current?.close();
    onAction(action);
  }

  const version = `Versi ${plan.version} · revisi ${plan.revision}`;
  return (
    <section
      className={styles.panel}
      data-phase={phase}
      onFocusCapture={(event) => {
        if (event.target !== title.current) onPause();
      }}
    >
      <div className={styles.body}>
        <h2 tabIndex={-1} ref={title}>
          {headings[phase]}
        </h2>
        <p className={styles.meta}>{version}</p>
        {reviewing ? (
          <>
            {plan.blocked && (
              <p className={styles.issue}>
                <WarningCircle size={16} aria-hidden="true" /> {plan.blocked} terhambat. Tinjau
                ulang perubahan sebelum menyetujui jadwal pengganti.
              </p>
            )}
            {phase === "running" && !plan.live && (
              <p className={styles.request}>“Kurangi beban di hilir dan jaga pasokan air sawah.”</p>
            )}
            {phase === "running" && (
              <div className={styles.evidence}>
                <h3>Risiko di hilir · Gajah Mada</h3>
                <div>
                  {network.baseline.map(
                    ({ timestamp: hour, loads }, index) =>
                      loads.hilir != null &&
                      loads.hilir > 100 && (
                        <button
                          key={hour}
                          aria-pressed={timestamp === hour}
                          onClick={() => props.onInspect(index)}
                        >
                          {formatTime(hour)} <strong>{loads.hilir}%</strong>
                        </button>
                      ),
                  )}
                </div>
              </div>
            )}
            <Trace plan={plan} />
          </>
        ) : (
          <>
            {phase !== "final" && (
              <div className={styles.section}>
                <h3>
                  {phase === "pending"
                    ? `${plan.ready.length} dari ${count} temuku siap`
                    : "Dampak usulan AI"}
                </h3>
                <p className={styles.meta}>
                  {formatDate(timestamp)} · {formatTime(timestamp)} WITA
                </p>
              </div>
            )}
            {phase === "draft" && <Draft {...props} />}
            {phase === "pending" && (
              <Readiness {...props} report={(gateId) => open({ type: "task", gateId })} />
            )}
            {phase === "final" && (
              <>
                <p className={styles.success}>
                  <CheckCircle size={16} aria-hidden="true" /> {count} temuku siap
                </p>
                <p>
                  {plan.live
                    ? "Koordinator menyetujui jadwal dan seluruh temuku yang diwajibkan telah mengonfirmasi kesiapan."
                    : "Koordinator menyetujui jadwal dan seluruh temuku yang diwajibkan telah dikonfirmasi dalam simulasi."}
                </p>
                <p className={styles.note}>
                  Status final tidak menunjukkan pergerakan pintu air di lapangan.
                </p>
                {plan.issue && (
                  <p className={styles.issue} role="alert">
                    <WarningCircle size={16} aria-hidden="true" /> {plan.issue}
                  </p>
                )}
              </>
            )}
            <div className={styles.links}>
              <button onClick={() => open({ type: "schedule" })}>
                <Notebook size={15} aria-hidden="true" /> Jadwal 24 jam
              </button>
              <button onClick={() => open({ type: "trace" })}>
                {plan.live ? "Jejak agen AI" : "Jejak simulasi"}
              </button>
            </div>
          </>
        )}
      </div>
      {phase !== "pending" && (
        <div className={styles.actions}>
          {reviewing && (
            <Button
              variant="primary"
              className={styles.flexBtn}
              disabled={Boolean(plan.live && phase === "running")}
              onClick={() => onAction({ type: "review" })}
            >
              {plan.live && phase === "running" ? (
                "Menunggu agen selesai…"
              ) : (
                <>
                  Tinjau draf <ArrowRight size={14} aria-hidden="true" />
                </>
              )}
            </Button>
          )}
          {phase === "draft" && (
            <>
              <Button variant="secondary-destructive" onClick={() => open({ type: "reject" })}>
                Tolak
              </Button>
              <Button
                variant="primary"
                className={styles.flexBtn}
                disabled={plan.status !== "draft" || Boolean(plan.issue)}
                onClick={() => open({ type: "approve" })}
              >
                Setujui rencana
              </Button>
            </>
          )}
          {phase === "final" && (
            <div className={styles.finalActions}>
              {!plan.issue && (
                <LinkButton
                  variant="primary"
                  href={publicHref}
                  target="_blank"
                  rel="noopener"
                  className={styles.fullLink}
                >
                  Lihat status publik <ArrowSquareOut size={14} aria-hidden="true" />
                  <span className="sr-only"> di tab baru</span>
                </LinkButton>
              )}
              <Button
                variant="secondary"
                icon={<ArrowCounterClockwise size={14} aria-hidden="true" />}
                onClick={() => onAction({ type: "reset" })}
                className={styles.fullLink}
              >
                Mulai ulang
              </Button>
            </div>
          )}
        </div>
      )}
      <dialog
        ref={dialog}
        className={styles.dialog}
        aria-labelledby="action-title"
        onClose={() => setOverlay(null)}
      >
        {overlay && (
          <>
            <div className={styles.row}>
              <h2 id="action-title">
                {
                  {
                    approve: "Setujui rencana?",
                    reject: "Tolak rencana?",
                    task:
                      overlay.type === "task"
                        ? "Pintu " +
                          overlay.gateId +
                          " · " +
                          network.gates.find((g) => g.id === overlay.gateId)?.name
                        : "",
                    schedule: "Jadwal 24 jam",
                    trace: plan.live ? "Jejak agen AI" : "Jejak simulasi",
                  }[overlay.type]
                }
              </h2>
              <Button
                variant="ghost"
                shape="square"
                size="sm"
                aria-label="Tutup"
                onClick={() => dialog.current?.close()}
                icon={<X size={16} aria-hidden="true" />}
              />
            </div>
            {overlay.type === "task" ? (
              <GateTask plan={plan} timestamp={timestamp} id={overlay.gateId} act={confirm} />
            ) : (
              <p className={styles.meta}>
                {version} · {formatDate(timestamp)} · WITA
              </p>
            )}
            {overlay.type === "task" ? null : overlay.type === "schedule" ? (
              <div
                className={styles.table}
                tabIndex={0}
                role="region"
                aria-label="Rincian bukaan per jam"
              >
                <table>
                  <caption>
                    Bukaan{" "}
                    {phase === "final" ? "final" : phase === "pending" ? "disetujui" : "usulan"} ·{" "}
                    {plan.live ? "data server" : "simulasi"}
                  </caption>
                  <thead>
                    <tr>
                      <th>Jam</th>
                      {network.gates.map((gate) => (
                        <th key={gate.id}>{gate.id}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {plan.proposed.map((slot) => (
                      <tr
                        key={slot.timestamp}
                        aria-current={timestamp === slot.timestamp ? "time" : undefined}
                      >
                        <th scope="row">{formatTime(slot.timestamp)}</th>
                        {network.gates.map(({ id }) => (
                          <td key={id}>
                            {plan.locked.includes(lockKey(id, slot.timestamp)) && (
                              <Lock size={12} aria-label="Terkunci" />
                            )}{" "}
                            {slot.openings[id]}%
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : overlay.type === "trace" ? (
              <Trace plan={plan} />
            ) : (
              <>
                {overlay.type === "approve" && (
                  <>
                    <p>
                      Setelah disetujui, setiap penjaga perlu mengonfirmasi kesiapan sebelum jadwal
                      menjadi final.
                    </p>
                    <p>
                      Jadwal 24 jam untuk {count} temuku telah lolos{" "}
                      {plan.live ? "pemeriksaan validator server" : "pemeriksaan simulasi"}.
                    </p>
                    <p>Persetujuan tidak menggerakkan pintu air.</p>
                  </>
                )}
                {overlay.type === "reject" && (
                  <p>Draf dan perubahan bukaan akan dibatalkan. Jadwal dasar tetap tersedia.</p>
                )}
                <div className={styles.actions}>
                  <Button variant="secondary" onClick={() => dialog.current?.close()}>
                    Kembali
                  </Button>
                  {overlay.type === "approve" && (
                    <Button variant="primary" onClick={() => confirm({ type: "approve" })}>
                      Setujui rencana
                    </Button>
                  )}
                  {overlay.type === "reject" && (
                    <Button variant="destructive" onClick={() => confirm({ type: "reject" })}>
                      Tolak rencana
                    </Button>
                  )}
                </div>
              </>
            )}
          </>
        )}
      </dialog>
    </section>
  );
}
