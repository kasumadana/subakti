"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Check,
  CircleAlert,
  CircleCheck,
  ExternalLink,
  Lock,
  LockOpen,
  NotebookText,
  RotateCcw,
  X,
} from "lucide-react";
import {
  formatDate,
  formatTime,
  lockKey,
  type Network,
  type Plan,
  type PlanAction,
} from "@/domain";
import styles from "./Workbench.module.css";

type Props = {
  network: Network;
  plan: Plan;
  timestamp: string;
  onAction: (action: PlanAction) => void;
  onPause: () => void;
};

type Overlay =
  { type: "approve" | "reject" | "schedule" | "trace" } | { type: "block"; gateId: string };

function Trace({ plan }: { plan: Plan }) {
  return (
    <>
      <ol className={styles.trace}>
        {plan.trace.map((text, index) => (
          <li key={index}>{text}</li>
        ))}
      </ol>
      <p className={styles.note}>
        Contoh alur kerja agen AI. Demo ini memakai data tetap tanpa menjalankan AI atau optimasi.
      </p>
    </>
  );
}

function formatLoad(value: number | null) {
  return value == null ? "—" : `${value}%`;
}

function Draft({ network, plan, timestamp, onAction }: Props) {
  const slot = plan.proposed.find((item) => item.timestamp === timestamp);
  const base = network.baseline.find((item) => item.timestamp === timestamp);
  if (!slot || !base) return <p>Data jam ini belum tersedia.</p>;
  const downstream = network.segments.find((segment) => segment.id === "hilir");
  const changes = network.parcels.filter(
    ({ id }) => slot.parcelStatus[id] && slot.parcelStatus[id] !== base.parcelStatus[id],
  );
  return (
    <>
      <div className={styles.row}>
        <span>Beban {downstream?.name}</span>
        <strong className={styles.values}>
          {formatLoad(base.loads.hilir)} <ArrowRight size={15} aria-label="menjadi" />{" "}
          {formatLoad(slot.loads.hilir)}
        </strong>
      </div>
      {slot.loads.hilir == null && (
        <p className={styles.note}>Simulasi tidak menghitung ulang beban setelah perubahan.</p>
      )}
      {changes.length > 0 && (
        <details className={styles.effects}>
          <summary>Perubahan di {changes.length} petak sawah</summary>
          {changes.map(({ id, name, phase }) => (
            <p key={id}>
              {name} ({phase}) · {base.parcelStatus[id]} → {slot.parcelStatus[id]}
            </p>
          ))}
        </details>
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
                <span className={styles.blocked}>Terhambat · {opening}%</span>
              ) : (
                <>
                  <select
                    aria-label={`Usulan bukaan ${scope}`}
                    value={opening}
                    disabled={locked}
                    onChange={(event) => edit(Number(event.target.value), false)}
                  >
                    {Array.from({ length: 11 }, (_, i) => (
                      <option key={i} value={i * 10}>
                        {i * 10}%
                      </option>
                    ))}
                  </select>
                  <button
                    className={styles.icon}
                    aria-pressed={locked}
                    aria-label={`${locked ? "Buka kunci" : "Kunci"} ${scope}`}
                    title={`${locked ? "Buka kunci" : "Kunci"} bukaan ${opening}% untuk ${scope}`}
                    onClick={() => edit(opening, !locked)}
                  >
                    {locked ? <Lock size={17} /> : <LockOpen size={17} />}
                  </button>
                </>
              )}
            </div>
          );
        })}
      </div>
      <p role="status" className={plan.issue ? styles.issue : styles.success}>
        {plan.issue ? <CircleAlert size={18} /> : <CircleCheck size={18} />}
        {plan.issue ?? "Lolos pemeriksaan simulasi"}
      </p>
    </>
  );
}

function Readiness({
  plan,
  timestamp,
  network,
  onAction,
  report,
}: Props & { report: (id: string) => void }) {
  const slot = plan.proposed.find((item) => item.timestamp === timestamp);
  return (
    <>
      <p>Simulasi penjaga pintu air</p>
      <p className={styles.note}>
        Konfirmasikan kesiapan tiap temuku untuk seluruh jadwal. Bukaan di bawah mengikuti jam
        terpilih.
      </p>
      <ul className={styles.readiness}>
        {network.gates.map(({ id, name }) => (
          <li key={id} className={styles.row}>
            <span className={styles.gateName}>
              <strong>
                {id} · {slot?.openings[id]}%
              </strong>
              <small>{name}</small>
            </span>
            {plan.blocked === id ? (
              <span className={styles.blocked}>Terhambat</span>
            ) : (
              <div className={styles.tools}>
                {plan.ready.includes(id) ? (
                  <span className={styles.success}>
                    <Check size={16} /> Siap
                  </span>
                ) : (
                  <button
                    className={styles.ready}
                    aria-label={`Konfirmasi siap ${id}`}
                    onClick={() => onAction({ type: "ready", gateId: id })}
                  >
                    Siap
                  </button>
                )}
                {!plan.blocked && (
                  <button
                    className={styles.report}
                    aria-label={`Laporkan hambatan ${id}`}
                    onClick={() => report(id)}
                  >
                    Hambatan
                  </button>
                )}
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
  const count = network.gates.filter((gate) => gate.id !== plan.blocked).length;
  const headings = {
    running: "Jejak simulasi agen AI",
    replanning: "Rencana perlu diubah",
    draft: "Tinjau draf",
    pending: "Kesiapan lapangan",
    final: "Jadwal final simulasi",
  };

  useEffect(() => {
    title.current?.focus({ preventScroll: true });
  }, [phase]);
  useEffect(() => {
    if (overlay && !dialog.current?.open) dialog.current?.showModal();
  }, [overlay]);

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
                <CircleAlert size={18} /> {plan.blocked} terhambat. Tinjau ulang perubahan sebelum
                menyetujui jadwal pengganti.
              </p>
            )}
            {phase === "running" && (
              <p className={styles.request}>
                “Susun jadwal untuk mengurangi beban di Gajah Mada sambil memenuhi kebutuhan air
                sawah.”
              </p>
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
                    : "Bukaan temuku"}
                </h3>
                <p className={styles.meta}>
                  {formatDate(timestamp)} · {formatTime(timestamp)} WITA
                </p>
              </div>
            )}
            {phase === "draft" && <Draft {...props} />}
            {phase === "pending" && (
              <Readiness {...props} report={(gateId) => open({ type: "block", gateId })} />
            )}
            {phase === "final" && (
              <>
                <p className={styles.success}>
                  <CircleCheck size={18} /> {count} temuku siap
                </p>
                <p>
                  Koordinator menyetujui jadwal dan seluruh temuku yang diwajibkan telah
                  dikonfirmasi dalam simulasi.
                </p>
                <p className={styles.note}>
                  Status final tidak menunjukkan pergerakan pintu air di lapangan.
                </p>
                {plan.issue && (
                  <p className={styles.issue} role="alert">
                    <CircleAlert size={18} /> {plan.issue}
                  </p>
                )}
              </>
            )}
            <div className={styles.links}>
              <button onClick={() => open({ type: "schedule" })}>
                <NotebookText size={16} /> Jadwal 24 jam
              </button>
              <button onClick={() => open({ type: "trace" })}>Jejak simulasi</button>
            </div>
          </>
        )}
      </div>
      {phase !== "pending" && (
        <div className={styles.actions}>
          {reviewing && (
            <button className={styles.primary} onClick={() => onAction({ type: "review" })}>
              Tinjau draf <ArrowRight size={17} />
            </button>
          )}
          {phase === "draft" && (
            <>
              <button className={styles.reject} onClick={() => open({ type: "reject" })}>
                Tolak
              </button>
              <button
                className={styles.primary}
                disabled={plan.status !== "draft" || Boolean(plan.issue)}
                onClick={() => open({ type: "approve" })}
              >
                Setujui rencana
              </button>
            </>
          )}
          {phase === "final" && (
            <div className={styles.finalActions}>
              {!plan.issue && (
                <Link
                  className={styles.primary}
                  href="/status/tukad-badung"
                  target="_blank"
                  rel="noopener"
                >
                  Lihat status publik <ExternalLink size={16} />
                  <span className="sr-only"> di tab baru</span>
                </Link>
              )}
              <button
                className={styles.restart}
                title="Hapus pratinjau publik simulasi ini dan kembali ke jadwal dasar"
                onClick={() => onAction({ type: "reset" })}
              >
                <RotateCcw size={16} /> Mulai ulang
              </button>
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
                    block: "Laporkan hambatan?",
                    schedule: "Jadwal 24 jam",
                    trace: "Jejak simulasi",
                  }[overlay.type]
                }
              </h2>
              <button
                className={styles.icon}
                aria-label="Tutup"
                onClick={() => dialog.current?.close()}
              >
                <X size={20} />
              </button>
            </div>
            <p className={styles.meta}>
              {version} · {formatDate(timestamp)} · WITA
            </p>
            {overlay.type === "schedule" ? (
              <div
                className={styles.table}
                tabIndex={0}
                role="region"
                aria-label="Rincian bukaan per jam"
              >
                <table>
                  <caption>
                    Bukaan{" "}
                    {phase === "final" ? "final" : phase === "pending" ? "disetujui" : "usulan"} ·
                    simulasi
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
                    <p>Jadwal 24 jam untuk {count} temuku telah lolos pemeriksaan simulasi.</p>
                    <p>
                      Persetujuan tidak menggerakkan pintu air. Jadwal menunggu konfirmasi kesiapan.
                    </p>
                  </>
                )}
                {overlay.type === "reject" && (
                  <p>Draf dan perubahan bukaan akan dibatalkan. Jadwal dasar tetap tersedia.</p>
                )}
                {overlay.type === "block" && (
                  <p>
                    Simulasikan sumbatan sampah di {overlay.gateId}. Jadwal pengganti memerlukan
                    persetujuan dan konfirmasi ulang.
                  </p>
                )}
                <div className={styles.actions}>
                  <button className={styles.back} onClick={() => dialog.current?.close()}>
                    Kembali
                  </button>
                  {overlay.type === "approve" && (
                    <button className={styles.primary} onClick={() => confirm({ type: "approve" })}>
                      Setujui rencana
                    </button>
                  )}
                  {overlay.type === "reject" && (
                    <button className={styles.reject} onClick={() => confirm({ type: "reject" })}>
                      Tolak rencana
                    </button>
                  )}
                  {overlay.type === "block" && (
                    <button className={styles.reject} onClick={() => confirm(overlay)}>
                      Laporkan hambatan
                    </button>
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
