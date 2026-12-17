import { useState } from "react";
import Link from "next/link";
import { ArrowRight, Minus, Plus } from "lucide-react";
import { formatTime, type Network } from "@/domain";
import s from "./landing.module.css";

export type ProposedLoad = { timestamp: string; load: number | null };

const phases = [
  [
    "Agen meninjau prakiraan",
    "Agen AI dirancang untuk memeriksa hujan di hulu dan mencari jam saat aliran di hilir bisa melampaui kapasitas saluran.",
  ],
  [
    "Agen menyiapkan usulan",
    "Agen meminta alat optimasi menyusun jadwal pintu air sesuai kebutuhan sawah di zona hulu/penyangga (bila ada pada koridor) dan kapasitas saluran hilir perkotaan. Alat lain memeriksa hasilnya.",
  ],
  [
    "Koordinator memutuskan",
    "Koordinator bisa mengubah, menolak, atau menyetujui draf. Jadwal baru berlaku setelah petugas mengonfirmasi kesiapan. Jika ada sumbatan, rencana perlu ditinjau ulang.",
  ],
];

export function AgentStory({
  network,
  proposedLoads,
}: {
  network: Network;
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
        <em>Manusia memutuskan.</em>
      </h2>
      <div className={s.example}>
        <div className={s.phases}>
          {phases.map(([title, body], i) => (
            <div key={title}>
              <h3>
                <button
                  aria-expanded={active === i}
                  aria-disabled={active === i}
                  aria-controls={"tahap-" + i}
                  onClick={() => setActive(i)}
                >
                  <span>{i + 1}</span>
                  {title}
                  {active === i ? <Minus size={20} /> : <Plus size={20} />}
                </button>
              </h3>
              <p id={"tahap-" + i} hidden={active !== i}>
                {body}
              </p>
            </div>
          ))}
        </div>
        <figure className={s.chart}>
          <figcaption>Beban saluran Gajah Mada · Simulasi</figcaption>
          <div className={s.plot} aria-hidden="true">
            <span className={s.limit}>Batas aman 100%</span>
            {samples.map(({ time, before, after }, i) => (
              <div key={time}>
                {before != null && <i style={{ height: before / 1.5 + "%" }} />}
                {comparing && after != null && (
                  <i className={s.proposed} style={{ height: after / 1.5 + "%" }} />
                )}
                {i % 2 === 0 && <span>{time}</span>}
              </div>
            ))}
          </div>
          <div className={s.key}>
            Jadwal awal {comparing && <span>Usulan</span>}
            <span>WITA</span>
          </div>
          <p aria-live="polite">
            {peak.before == null ? (
              "Proyeksi belum tersedia."
            ) : (
              <>
                Pukul {peak.time} WITA, beban awal mencapai {peak.before}% dari kapasitas aman.
                {comparing &&
                  (peak.after == null
                    ? " Usulan belum tersedia."
                    : " Pada contoh usulan, bebannya " + peak.after + "%.")}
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
        <Link className={s.primary} href="/command-center">
          Coba pusat kendali <ArrowRight size={19} />
        </Link>
        <p>Demo memakai skenario tetap. Agen AI dan alat optimasi belum terhubung.</p>
      </div>
    </>
  );
}
