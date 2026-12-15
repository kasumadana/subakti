"use client";

import { useEffect, useState } from "react";
import { formatDate, formatTime, type PublicPlan } from "@/domain";
import { readPublicPlan } from "@/services";
import styles from "./public.module.css";

export function Preview() {
  const [published, setPublished] = useState<PublicPlan | null>();
  useEffect(() => {
    const refresh = () => setPublished(readPublicPlan());
    const frame = requestAnimationFrame(refresh);
    window.addEventListener("storage", refresh);
    window.addEventListener("pageshow", refresh);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("storage", refresh);
      window.removeEventListener("pageshow", refresh);
    };
  }, []);

  if (published === undefined) return <p role="status">Memuat jadwal…</p>;
  if (!published) {
    return (
      <section>
        <h2>Belum ada jadwal final</h2>
        <p>
          Jadwal akan muncul setelah persetujuan dan konfirmasi kesiapan dalam simulasi di peramban
          ini.
        </p>
        <p>Status risiko kawasan belum tersedia.</p>
      </section>
    );
  }

  const { slots, version } = published;
  const gates = Object.keys(slots[0].openings);
  return (
    <section>
      <h2>Jadwal final simulasi</h2>
      <p className={styles.meta}>
        {formatDate(slots[0].timestamp)} · Versi {version} · Simulasi lokal Subakti
      </p>
      <p>
        Koordinator menyetujui jadwal dan semua penjaga yang diwajibkan mengonfirmasi kesiapan dalam
        simulasi. Status risiko kawasan belum tersedia.
      </p>
      <table>
        <caption>Bukaan temuku per jam</caption>
        <thead>
          <tr>
            <th scope="col">Jam WITA</th>
            {gates.map((gate) => (
              <th scope="col" key={gate}>
                {gate}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {slots.map(({ timestamp, openings }) => (
            <tr key={timestamp}>
              <th scope="row">{formatTime(timestamp)}</th>
              {gates.map((gate) => (
                <td key={gate}>{openings[gate]}%</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
