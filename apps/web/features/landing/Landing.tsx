"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowDown, ArrowRight, ArrowUp, ArrowUpRight, Menu, X } from "lucide-react";
import { useState } from "react";
import { Wordmark } from "@/components/Wordmark";
import { band, formatDate, formatTime, type Network } from "@/domain";
import { CorridorMap } from "../corridor/CorridorMap";
import { statusText } from "../corridor/network";
import { AgentStory, type ProposedLoad } from "./AgentStory";
import landscape from "./subak.webp";
import s from "./landing.module.css";

const status = "/status/tukad-badung";
const report =
  "https://www.baliprov.go.id/web/gubernur-koster-pimpin-langsung-proses-penyedotan-air-di-basement-pasar-badung-pastikan-keselamatan-warga/";

function Navigation() {
  const [open, setOpen] = useState(false);
  return (
    <header
      className={s.header}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          setOpen(false);
          e.currentTarget.querySelector("button")?.focus();
        }
      }}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false);
      }}
    >
      <Wordmark />

      <Link href="/command-center" className={s.demo}>
        Buka demo <ArrowRight size={18} />
      </Link>
      <button
        aria-expanded={open}
        aria-controls="navigasi"
        aria-label={open ? "Tutup menu" : "Buka menu"}
        onClick={() => setOpen(!open)}
      >
        {open ? <X /> : <Menu />}
      </button>
      <nav id="navigasi" aria-label="Menu utama" data-open={open} onClick={() => setOpen(false)}>
        <a href="#peta">Peta air</a>
        <a href="#agen">Cara kerja AI</a>
        <Link href={status}>
          Status publik <ArrowUpRight size={16} />
        </Link>
      </nav>
    </header>
  );
}

export function Landing({
  network,
  proposedLoads,
}: {
  network: Network;
  proposedLoads: ProposedLoad[];
}) {
  const [selected, select] = useState("hilir");
  const [index, seek] = useState(() =>
    network.baseline.reduce(
      (best, slot, i) =>
        (slot.loads.hilir ?? -1) > (network.baseline[best].loads.hilir ?? -1) ? i : best,
      0,
    ),
  );
  const slot = network.baseline[index];
  const location = network.segments.find((item) => item.id === selected)!;
  const load = slot.loads[selected];
  return (
    <main className={s.page}>
      <section className={s.hero} id="awal">
        <div className={s.frame}>
          <Navigation />
          <div className={s.intro}>
            <div className={s.copy}>
              <h1>
                Mengelola air <br />
                dari sawah <br />
                <em>hingga kota.</em>
              </h1>
              <p>
                Platform orkestrasi tata air lintas koridor agro-urban dan perkotaan yang membantu
                koordinator menyusun jadwal pintu air bersama agen AI, sambil memantau risiko luapan
                di kawasan hilir.
              </p>
              <div className={s.actions}>
                <a className={s.primary} href="#peta">
                  Jelajahi peta <ArrowDown size={19} />
                </a>
                <a className={s.secondary} href="#agen">
                  Cara kerja AI <ArrowRight size={18} />
                </a>
              </div>
            </div>
            <figure className={s.landscape}>
              <Image
                src={landscape}
                alt="Ilustrasi aliran sungai di Bali dari pegunungan melewati terasering, pintu air dan permukiman."
                unoptimized
                preload
              />
              {(
                [
                  ["hulu", "Hulu"],
                  ["subak", "Sawah Subak"],
                  ["hilir", "Hilir"],
                ] as const
              ).map(([id, text]) => (
                <a
                  key={id}
                  data-site={id}
                  onClick={() => select(id)}
                  href="#peta"
                  aria-label={"Lihat di peta · " + text}
                >
                  <i />
                  <span>{text}</span>
                </a>
              ))}
            </figure>
          </div>
          <div className={s.caption}>
            Ilustrasi AI generatif jaringan air di Bali · Data simulasi
          </div>
        </div>
      </section>

      <section id="peta" className={s.atlas}>
        <div className={s.frame}>
          <div className={s.mapHeading}>
            <h2>Aliran Tukad Badung · Skenario Contoh</h2>
            <p>
              Pilih titik di peta, lalu geser penanda waktu. Sawah berada di zona hulu/penyangga,
              sedangkan kawasan niaga Gajah Mada di hilir tidak memiliki persawahan.
            </p>
          </div>
          <div className={s.explorer}>
            <CorridorMap
              preview
              network={network}
              selected={selected}
              slot={slot}
              onSelect={select}
            />
            <div className={s.detail}>
              <div aria-live="polite" data-band={band(load)}>
                <h3>{location.name}</h3>
                <p>{location.description}</p>
                <div className={s.reading}>
                  <strong>{load == null ? "—" : load + "%"}</strong>
                  {statusText[band(load)]}
                </div>
                <p>
                  {load == null
                    ? "Proyeksi belum tersedia."
                    : load > 100
                      ? "Aliran " + (load - 100) + "% di atas kapasitas aman."
                      : "Aliran memakai " + load + "% kapasitas aman."}{" "}
                  Persentase ini tidak menyatakan peluang banjir.
                </p>
              </div>
              <div className={s.time}>
                <label htmlFor="waktu">
                  Simulasi · {formatDate(slot.timestamp)}{" "}
                  <strong>{formatTime(slot.timestamp)} WITA</strong>
                </label>
                <input
                  type="range"
                  min={0}
                  max={network.baseline.length - 1}
                  value={index}
                  id="waktu"
                  aria-valuetext={formatTime(slot.timestamp) + " WITA"}
                  onChange={(e) => seek(e.target.valueAsNumber)}
                />
                <div>
                  <span>00.00</span>
                  <span>12.00</span>
                  <span>23.00</span>
                </div>
              </div>
              <a href="#agen" className={s.secondary}>
                Bagaimana AI membantu? <ArrowDown size={18} />
              </a>
            </div>
          </div>
          <p className={s.context}>
            <a href={report}>
              Banjir Pasar Badung dan Gajah Mada, 10 September 2025 <ArrowUpRight size={15} />
            </a>{" "}
            · Skenario contoh validasi awal lintas koridor (data simulasi terpisah).
          </p>
        </div>
      </section>
      <section id="agen" className={s.story}>
        <div className={s.frame}>
          <AgentStory network={network} proposedLoads={proposedLoads} />
          <footer>
            <span>Subakti · Simulasi ini bukan peringatan resmi.</span>
            <Link href={status}>
              Status publik <ArrowUpRight size={16} />
            </Link>
            <a href="#awal">
              Ke atas <ArrowUp size={16} />
            </a>
          </footer>
        </div>
      </section>
    </main>
  );
}
