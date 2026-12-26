import { useState } from "react";
import { formatTime, formatDate, type Plan, type PlanAction } from "@/domain";
import s from "./GateTask.module.css";

export function GateTask({
  plan,
  id,
  timestamp,
  act,
}: {
  plan: Plan;
  id: string;
  timestamp: string;
  act: (action: PlanAction) => void;
}) {
  const [report, setReport] = useState(false);
  const slot = plan.proposed.find((item) => item.timestamp === timestamp);
  if (plan.blocked === id)
    return (
      <p role="status">Hambatan tercatat. Pintu ini tidak perlu dikonfirmasi pada versi ini.</p>
    );
  if (!slot || !["pending", "final"].includes(plan.status))
    return <p role="status">Tunggu persetujuan koordinator atas jadwal baru.</p>;
  const ready = plan.ready.includes(id);
  return (
    <div className={s.task}>
      <p>
        {plan.live ? "Mode API" : "Simulasi"} · {formatDate(slot.timestamp)} · Versi {plan.version},
        revisi {plan.revision}
      </p>
      <div className={s.hour}>
        <span>{formatTime(slot.timestamp)} WITA</span>
        <strong>Bukaan {slot.openings[id]}%</strong>
      </div>
      <details>
        <summary>Jadwal pintu selama 24 jam</summary>
        <dl>
          {plan.proposed.map((item) => (
            <div
              key={item.timestamp}
              aria-current={timestamp === item.timestamp ? "time" : undefined}
            >
              <dt>{formatTime(item.timestamp)}</dt>
              <dd>{item.openings[id]}%</dd>
            </div>
          ))}
        </dl>
      </details>
      {ready ? (
        <strong role="status">
          {plan.status === "final" ? "Jadwal final." : "Kesiapan tercatat. Menunggu pintu lain."}
        </strong>
      ) : (
        <p>
          Periksa apakah pintu bebas hambatan untuk seluruh jadwal. Konfirmasi hanya mencatat
          kesiapan.
        </p>
      )}
      {plan.status === "pending" &&
        (report ? (
          <>
            <p>
              Laporkan sumbatan sampah di {id}? Koordinator perlu meninjau ulang jadwal dan semua
              konfirmasi akan dihapus.
            </p>
            <button className={s.danger} onClick={() => act({ type: "block", gateId: id })}>
              Laporkan hambatan
            </button>
            <button onClick={() => setReport(false)}>Batal</button>
          </>
        ) : (
          <>
            {!ready && (
              <button className={s.confirm} onClick={() => act({ type: "ready", gateId: id })}>
                Konfirmasi siap {id}
              </button>
            )}
            {!plan.blocked && (
              <button className={s.warn} onClick={() => setReport(true)}>
                Ada hambatan
              </button>
            )}
          </>
        ))}
    </div>
  );
}
