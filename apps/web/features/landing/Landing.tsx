"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowDown, ArrowRight, ArrowUp, ArrowUpRight, List, X } from "@phosphor-icons/react";
import { Badge, Banner, Button, LinkButton, Meter } from "@cloudflare/kumo";
import { useState } from "react";
import { Wordmark } from "@/components/Wordmark";
import { band, formatDate, formatTime, type Network } from "@/domain";
import { loginDemo } from "@/services/auth";
import { ApiError } from "@/services/http";
import { CorridorMap } from "../corridor/CorridorMap";
import { statusText } from "../corridor/network";
import { AgentStory, type ProposedLoad } from "./AgentStory";
import landscape from "./subak.webp";
import s from "./landing.module.css";

const status = "/status/tukad-badung-gajah-mada";
const report =
  "https://www.baliprov.go.id/web/gubernur-koster-pimpin-langsung-proses-penyedotan-air-di-basement-pasar-badung-pastikan-keselamatan-warga/";

function Navigation({ demo }: { demo: string }) {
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
      <Link href="/" className={s.brand} aria-label="Beranda Subakti">
        <Wordmark />
      </Link>

      <div className={s.headerRight}>
        <LinkButton href={demo} variant="secondary" size="sm" className={s.demoBtn}>
          Buka demo
        </LinkButton>
        <button
          type="button"
          className={s.menuBtn}
          aria-expanded={open}
          aria-controls="navigasi"
          aria-label={open ? "Tutup menu" : "Buka menu"}
          onClick={() => setOpen(!open)}
        >
          {open ? <X size={18} aria-hidden="true" /> : <List size={18} aria-hidden="true" />}
        </button>
      </div>

      <nav id="navigasi" aria-label="Menu utama" data-open={open} onClick={() => setOpen(false)}>
        <a href="#peta">Peta air</a>
        <a href="#agen">Cara kerja AI</a>
        <Link href={status}>
          Status publik <ArrowUpRight size={13} aria-hidden="true" />
        </Link>
      </nav>
    </header>
  );
}

function statusVariant(level: ReturnType<typeof band>) {
  if (level === "limit") return "error" as const;
  if (level === "watch") return "warning" as const;
  if (level === "safe") return "success" as const;
  return "secondary" as const;
}

export function Landing({
  network,
  proposedLoads,
}: {
  network: Network;
  proposedLoads: ProposedLoad[];
}) {
  const router = useRouter();
  const [demoBusy, setDemoBusy] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [selected, select] = useState("hilir");
  const [index, seek] = useState(() =>
    network.baseline.reduce(
      (best, slot, i) =>
        (slot.loads.hilir ?? -1) > (network.baseline[best].loads.hilir ?? -1) ? i : best,
      0,
    ),
  );

  async function handleDemoLogin() {
    setDemoBusy(true);
    setDemoError(null);
    try {
      await loginDemo("coord_1");
      router.push("/command-center?mode=live");
    } catch (err) {
      setDemoError(
        err instanceof ApiError ? err.message : "Server API belum aktif. Gunakan Jelajahi Bali.",
      );
      setDemoBusy(false);
    }
  }

  const demo = "/bali?lokasi=" + encodeURIComponent(selected) + "&jam=" + index;
  const slot = network.baseline[index];
  const location = network.segments.find((item) => item.id === selected)!;
  const load = slot.loads[selected];
  const level = band(load);

  return (
    <main className={s.page}>
      <section className={s.hero} id="awal">
        <div className={s.frame}>
          <Navigation demo={demo} />
          <div className={s.intro}>
            <div className={s.copy}>
              <h1>
                Mengelola air dari sawah <span>hingga kota.</span>
              </h1>
              <p className={s.lead}>
                Tinjau proyeksi aliran dari sawah Subak hingga drainase kota, lalu putuskan jadwal
                pintu air bersama petugas lapangan.
              </p>
              <div className={s.actions}>
                <LinkButton href="/bali" variant="primary" size="lg">
                  Jelajahi Bali
                </LinkButton>
                <Button
                  variant="secondary"
                  size="lg"
                  loading={demoBusy}
                  onClick={() => void handleDemoLogin()}
                >
                  {demoBusy ? "Membuka…" : "Masuk Mode Demo"}
                </Button>
                <a className={s.quietLink} href="#agen">
                  Cara kerja AI
                </a>
              </div>
              {demoError && (
                <div role="alert" className={s.errorBanner}>
                  <Banner variant="error" size="sm" description={demoError} />
                </div>
              )}
            </div>

            <figure className={s.stage}>
              <div className={s.imageFrame}>
                <Image
                  src={landscape}
                  alt="Ilustrasi aliran sungai di Bali dari pegunungan melewati terasering, pintu air, dan permukiman."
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
                    <i aria-hidden="true" />
                    <span>{text}</span>
                  </a>
                ))}
              </div>
            </figure>
          </div>
        </div>
      </section>

      <section id="peta" className={s.atlas}>
        <div className={s.frame}>
          <div className={s.mapHeading}>
            <h2>Tukad Badung, Denpasar</h2>
            <p>Pilih saluran dan geser jam untuk memantau beban aliran.</p>
          </div>

          <div className={s.explorer}>
            <CorridorMap
              preview
              network={network}
              selected={selected}
              slot={slot}
              onSelect={select}
            />
            <div className={s.detail} key={selected} data-band={level}>
              <div className={s.detailHead}>
                <h3>{location.name}</h3>
                <p>{location.description}</p>
              </div>

              <div className={s.readingRow} aria-live="polite" data-band={level}>
                <strong className={s.readingValue}>{load == null ? "—" : load + "%"}</strong>
                <Badge variant={statusVariant(level)}>{statusText[level]}</Badge>
              </div>

              <div className={s.meterWrap} data-band={level}>
                <Meter
                  label="Kapasitas model"
                  value={Math.min(150, load ?? 0)}
                  max={150}
                  showValue={false}
                  indicatorClassName={s.meterFill}
                />
                <p className={s.readingNote}>
                  {load == null
                    ? "Proyeksi belum tersedia."
                    : load > 100
                      ? `Aliran ${load - 100}% di atas kapasitas aman.`
                      : `Memakai ${load}% kapasitas aman.`}
                </p>
              </div>

              <div className={s.timeBox}>
                <label htmlFor="waktu">
                  <span>{formatDate(slot.timestamp)}</span>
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
                <div className={s.timeTicks}>
                  <span>00.00</span>
                  <span>12.00</span>
                  <span>23.00</span>
                </div>
              </div>

              <div className={s.detailLinks}>
                <LinkButton href={demo} variant="secondary" size="base">
                  Buka {location.name} di peta
                  <ArrowRight size={14} aria-hidden="true" />
                </LinkButton>
                <a href="#agen" className={s.inlineLink}>
                  Bagaimana AI membantu? <ArrowDown size={14} aria-hidden="true" />
                </a>
              </div>
            </div>
          </div>

          <p className={s.context}>
            <a href={report} target="_blank" rel="noopener">
              Konteks banjir Pasar Badung, 10 September 2025{" "}
              <ArrowUpRight size={13} aria-hidden="true" />
            </a>
            {" · "}Data simulasi terpisah.
          </p>
        </div>
      </section>

      <section id="agen" className={s.story}>
        <div className={s.frame}>
          <AgentStory demo={demo} network={network} proposedLoads={proposedLoads} />
          <footer>
            <span>Subakti · Prototipe simulasi</span>
            <Link href={status}>
              Status publik <ArrowUpRight size={13} aria-hidden="true" />
            </Link>
            <a href="#awal">
              Ke atas <ArrowUp size={13} aria-hidden="true" />
            </a>
          </footer>
        </div>
      </section>
    </main>
  );
}
