import { useState } from "react";
import { Button } from "@cloudflare/kumo";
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
    return <p role="status">Hambatan tercatat. Pintu ini tidak perlu dikonfirmasi.</p>;
  if (!slot || !["pending", "final"].includes(plan.status))
    return <p role="status">Tunggu persetujuan koordinator atas jadwal baru.</p>;
  const ready = plan.ready.includes(id);

  return (
    <div className={s.task}>
      <p className={s.meta}>
        {plan.live ? "API" : "Simulasi"} · {formatDate(slot.timestamp)} · Versi {plan.version},
        revisi {plan.revision}
      </p>
      <div className={s.hour}>
        <span>{formatTime(slot.timestamp)} WITA</span>
        <strong>Bukaan {slot.openings[id]}%</strong>
      </div>
      <details>
        <summary>Jadwal pintu 24 jam</summary>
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
      {ready && (
        <strong role="status" className={s.done}>
          {plan.status === "final" ? "Jadwal final." : "Kesiapan tercatat. Menunggu pintu lain."}
        </strong>
      )}
      {plan.status === "pending" &&
        (report ? (
          <>
            <p>
              Laporkan hambatan di {id}? Semua konfirmasi sebelumnya perlu diulang setelah jadwal
              direvisi.
            </p>
            <div className={s.actions}>
              <Button variant="secondary" onClick={() => setReport(false)}>
                Batal
              </Button>
              <Button variant="destructive" onClick={() => act({ type: "block", gateId: id })}>
                Laporkan hambatan
              </Button>
            </div>
          </>
        ) : (
          <div className={s.actions}>
            {!ready && (
              <Button
                variant="primary"
                className={s.grow}
                onClick={() => act({ type: "ready", gateId: id })}
              >
                Konfirmasi siap {id}
              </Button>
            )}
            {!plan.blocked && (
              <Button variant="secondary-destructive" onClick={() => setReport(true)}>
                Ada hambatan
              </Button>
            )}
          </div>
        ))}
    </div>
  );
}
