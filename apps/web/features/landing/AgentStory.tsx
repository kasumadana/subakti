import { useState } from "react";
import { ArrowRight, Minus, Plus } from "@phosphor-icons/react";
import { LinkButton } from "@cloudflare/kumo";
import { formatTime, type Network } from "@/domain";
import s from "./landing.module.css";

export type ProposedLoad = { timestamp: string; load: number | null };

const phases = [
  ["Agen meninjau prakiraan", "Memeriksa hujan hulu dan mendeteksi jam kritis di saluran hilir."],
  [
    "Agen menyiapkan usulan",
    "Menyeimbangkan pasokan sawah Subak dengan daya tampung drainase Gajah Mada.",
  ],
  [
    "Koordinator memutuskan",
    "Koordinator meninjau draf, lalu jadwal berlaku setelah petugas mengonfirmasi kesiapan.",
  ],
];

export function AgentStory({
  network,
  demo,
  proposedLoads,
}: {
  network: Network;
  demo: string;
  proposedLoads: ProposedLoad[];
}) {
  const [active, setActive] = useState(1);
  const samples = network.baseline.slice(12, 21).map(({ timestamp, loads }) => ({
    time: formatTime(timestamp),
    before: loads.hilir,
    after: proposedLoads.find((item) => item.timestamp === timestamp)?.load ?? null,
  }));
  const peak = samples.reduce((best, sample) =>
    (sample.before ?? -1) > (best.before ?? -1) ? sample : best,
  );
  const comparing = active !== 0;

  return (
    <>
      <h2>
        AI mengusulkan jadwal.
        <br />
        <span>Manusia memutuskan.</span>
      </h2>

      <div className={s.example}>
        <div className={s.phases}>
          {phases.map(([title, body], i) => (
            <div key={title} className={s.phaseItem} data-open={active === i}>
              <h3>
                <button
                  type="button"
                  aria-expanded={active === i}
                  aria-controls={"tahap-" + i}
                  onClick={() => setActive(i)}
                >
                  <span className={s.phaseNum}>0{i + 1}</span>
                  <span>{title}</span>
                  {active === i ? (
                    <Minus size={16} aria-hidden="true" />
                  ) : (
                    <Plus size={16} aria-hidden="true" />
                  )}
                </button>
              </h3>
              <p id={"tahap-" + i} hidden={active !== i}>
                {body}
              </p>
            </div>
          ))}
        </div>

        <figure className={s.chart}>
          <div className={s.chartHead}>
            <figcaption>Beban Gajah Mada (WITA)</figcaption>
            <div className={s.key}>
              <span className={s.keyInitial}>Awal</span>
              {comparing && <span className={s.keyProposed}>Usulan</span>}
            </div>
          </div>

          <div className={s.plot} aria-hidden="true">
            <span className={s.limit}>Batas 100%</span>
            {samples.map(({ time, before, after }, i) => (
              <div key={time} className={s.barGroup}>
                {before != null && <i style={{ height: before / 1.5 + "%" }} />}
                {comparing && after != null && (
                  <i className={s.proposed} style={{ height: after / 1.5 + "%" }} />
                )}
                {i % 2 === 0 && <span>{time}</span>}
              </div>
            ))}
          </div>

          <p className={s.chartSummary} aria-live="polite">
            {peak.before == null ? (
              "Proyeksi belum tersedia."
            ) : (
              <>
                Pukul {peak.time} WITA, beban awal mencapai {peak.before}% dari kapasitas aman.
                {comparing &&
                  (peak.after == null
                    ? " Usulan belum tersedia."
                    : ` Pada contoh usulan, bebannya ${peak.after}%.`)}
              </>
            )}
          </p>

          <table className="sr-only">
            <caption>Persentase terhadap kapasitas aman</caption>
            <thead>
              <tr>
                <th>Jam WITA</th>
                <th>Awal</th>
                {comparing && <th>Usulan</th>}
              </tr>
            </thead>
            <tbody>
              {samples.map((row) => (
                <tr key={row.time}>
                  <th>{row.time}</th>
                  <td>{row.before ?? "—"}</td>
                  {comparing && <td>{row.after ?? "—"}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </figure>
      </div>

      <div className={s.tryDemo}>
        <LinkButton href={demo} variant="secondary" size="lg" className={s.lightCta}>
          Pilih jaringan air
          <ArrowRight size={15} aria-hidden="true" />
        </LinkButton>
        <p>Skenario simulasi tetap. Bukan peringatan resmi.</p>
      </div>
    </>
  );
}
