import { useState } from "react";
import {
  ArrowRight,
  Bank,
  CaretRight,
  CheckCircle,
  CloudRain,
  MapPin,
  Plant,
  Question,
  SlidersHorizontal,
  SortDescending,
  Storefront,
  Warning,
  Waves,
} from "@phosphor-icons/react";
import { Badge, Button } from "@cloudflare/kumo";
import {
  band,
  formatTime,
  type Gate,
  type Network,
  type Plan,
  type Segment,
  type Slot,
} from "@/domain";
import { statusText } from "../corridor/network";
import s from "./command.module.css";

const nextStep = {
  running: "Tinjau jejak agen, lalu buka draf.",
  draft: "Periksa dampak saluran sebelum menyetujui.",
  invalid: "Perbaiki bukaan yang ditandai.",
  pending: "Menunggu konfirmasi kesiapan tiap pintu.",
  replanning: "Periksa jadwal pengganti.",
  final: "Jadwal simulasi siap dilihat di status publik.",
};

function bandBadgeVariant(level: ReturnType<typeof band>) {
  if (level === "limit") return "error" as const;
  if (level === "watch") return "warning" as const;
  if (level === "safe") return "success" as const;
  return "secondary" as const;
}

export function Risk({
  network,
  plan,
  onStart,
  onPeak,
  active = false,
}: {
  network: Network;
  plan: Plan | null;
  onStart: () => void;
  onPeak: () => void;
  active?: boolean;
}) {
  const risk = network.baseline.filter((slot) => (slot.loads.hilir ?? 0) > 100);
  const missing = network.baseline.some((slot) => slot.rain == null || slot.downstreamRain == null);
  const disabled = missing || network.stale;

  if (plan) {
    const step = {
      running: 0,
      replanning: 0,
      draft: 1,
      invalid: 1,
      pending: 2,
      final: 3,
    }[plan.status];
    return (
      <section className={s.focusCard}>
        <h2 className={s.focusLabel}>Alur keputusan</h2>
        <ol className={s.sequence}>
          {["Analisis AI", "Tinjau jadwal", "Cek kesiapan", "Jadwal final"].map((label, i) => (
            <li key={label} aria-current={i === step ? "step" : undefined} data-done={i < step}>
              <span>{i < step ? "✓" : i + 1}</span>
              {label}
            </li>
          ))}
        </ol>
        <p className={s.focusNote}>{nextStep[plan.status]}</p>
        {!active && (
          <Button variant="secondary" size="sm" onClick={onStart} className={s.fullBtn}>
            Buka rencana
          </Button>
        )}
      </section>
    );
  }

  return (
    <section className={s.focusCard} data-tone={disabled ? "warn" : "danger"}>
      <div className={s.focusTop}>
        <span className={disabled ? s.toneWarn : s.toneDanger}>
          <Warning size={14} weight="fill" aria-hidden="true" />
          {disabled ? "Periksa data" : "Beban berlebih"}
        </span>
        {!disabled && risk.length > 0 && (
          <button
            type="button"
            className={s.peakLink}
            onClick={onPeak}
            aria-label="Lihat jam puncak Gajah Mada"
          >
            {formatTime(risk[0].timestamp)}–{formatTime(risk[risk.length - 1].timestamp)} WITA
          </button>
        )}
      </div>
      <strong className={s.focusTitle}>
        {network.stale ? "Data kedaluwarsa" : missing ? "Prakiraan tidak lengkap" : "Gajah Mada"}
      </strong>
      {disabled && <p className={s.focusNote}>Menunggu data lengkap dan terbaru.</p>}
      <Button
        variant="primary"
        size="base"
        onClick={onStart}
        disabled={disabled}
        className={s.fullBtn}
      >
        Susun rencana AI
      </Button>
    </section>
  );
}

type PanelProps = {
  network: Network;
  selected: string;
  segment: Segment;
  slot: Slot;
  onSelect: (id: string) => void;
};

export function NetworkList({ network, selected, segment, slot, onSelect }: PanelProps) {
  const [tab, setTab] = useState<"segment" | "gate">(selected === segment.id ? "segment" : "gate");
  const [sorted, setSorted] = useState(true);
  const segments = [...network.segments];
  if (sorted) segments.sort((a, b) => (slot.loads[b.id] ?? -1) - (slot.loads[a.id] ?? -1));

  return (
    <section className={s.directory} aria-label="Daftar jaringan air">
      <div className={s.directoryHead}>
        <h2>Jaringan</h2>
        {tab === "segment" && (
          <button
            type="button"
            className={s.iconBtn}
            aria-pressed={sorted}
            aria-label="Urutkan menurut beban"
            onClick={() => setSorted(!sorted)}
          >
            <SortDescending size={15} aria-hidden="true" />
          </button>
        )}
      </div>

      <div className={s.dirSwitch} data-active={tab === "gate" ? "1" : "0"}>
        <button type="button" onClick={() => setTab("segment")} aria-pressed={tab === "segment"}>
          Saluran
        </button>
        <button type="button" onClick={() => setTab("gate")} aria-pressed={tab === "gate"}>
          Temuku
        </button>
      </div>

      <div className={s.rows}>
        {tab === "segment"
          ? segments.map(({ id, name }) => {
              const load = slot.loads[id];
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => onSelect(id)}
                  aria-pressed={segment.id === id}
                  data-band={band(load)}
                >
                  <i aria-hidden="true" />
                  <span>{name}</span>
                  <span className="sr-only">{statusText[band(load)]}</span>
                  <strong>{load == null ? "—" : load + "%"}</strong>
                </button>
              );
            })
          : network.gates.map(({ id, name }) => (
              <button
                key={id}
                type="button"
                onClick={() => onSelect(id)}
                aria-pressed={selected === id}
              >
                <SlidersHorizontal size={13} aria-hidden="true" />
                <span>
                  <code className={s.gateCode}>{id}</code> · {name}
                </span>
                <strong>{slot.openings[id]}%</strong>
              </button>
            ))}
      </div>
    </section>
  );
}

const flow = (n: number | null) =>
  n == null ? "Belum tersedia" : n.toLocaleString("id-ID", { maximumFractionDigits: 2 }) + " sm";

export function Inspector({
  network,
  selected,
  segment,
  slot,
  onSelect,
  onSchedule,
  onInfo,
}: PanelProps & {
  onSchedule: (gate: Gate) => void;
  onInfo: () => void;
}) {
  const value = slot.loads[segment.id];
  const level = band(value);
  const gate = network.gates.find((g) => g.segmentId === segment.id);
  const isGate = selected === gate?.id;
  const clusters = network.clusters.filter((c) => c.segmentId === segment.id);
  const parcels = network.parcels.filter((p) => p.segmentId === segment.id);

  return (
    <div className={s.inspector}>
      <section className={s.inspectorSec} data-band={level}>
        <div className={s.inspectorTitleRow}>
          <div>
            <h2>{isGate ? "Temuku " + gate.id : segment.name}</h2>
            <p className={s.description}>
              {isGate ? "Pintu pembagi di " + segment.name : segment.description}
            </p>
          </div>
          <Button
            variant="ghost"
            shape="square"
            size="sm"
            onClick={onInfo}
            aria-label="Informasi beban saluran"
            icon={<Question size={16} aria-hidden="true" />}
          />
        </div>

        <div className={s.readout} data-band={level}>
          <strong>
            {isGate ? slot.openings[gate.id] + "%" : value == null ? "—" : value + "%"}
          </strong>
          {isGate ? (
            <Badge variant="secondary">Bukaan terjadwal</Badge>
          ) : (
            <Badge variant={bandBadgeVariant(level)}>{statusText[level]}</Badge>
          )}
        </div>

        {!isGate && value != null && (
          <div className={s.gauge} data-band={level} aria-hidden="true">
            <i style={{ width: Math.min(100, value / 1.5) + "%" }} />
            <span />
          </div>
        )}

        <dl className={s.facts}>
          {isGate && (
            <div>
              <dt>Bukaan awal</dt>
              <dd>{gate.actual}%</dd>
            </div>
          )}
          <div>
            <dt>{isGate ? "Beban saluran" : "Perkiraan aliran"}</dt>
            <dd>
              {value == null
                ? "Belum tersedia"
                : isGate
                  ? value + "%"
                  : segment.capacity == null
                    ? "Belum tersedia"
                    : flow((value * segment.capacity) / 100)}
            </dd>
          </div>
          <div>
            <dt>Kapasitas model</dt>
            <dd>{flow(segment.capacity)}</dd>
          </div>
        </dl>
      </section>

      {gate && (
        <section className={s.inspectorSec}>
          <h3 className={s.secHead}>
            <SlidersHorizontal size={14} aria-hidden="true" />
            {isGate ? "Saluran terkait" : "Temuku"}
          </h3>
          <button
            type="button"
            className={s.related}
            onClick={() => onSelect(isGate ? segment.id : gate.id)}
          >
            <span>{isGate ? segment.name : gate.id + " · " + gate.name}</span>
            {isGate ? null : <b>{slot.openings[gate.id]}%</b>}
            <CaretRight size={14} aria-hidden="true" />
          </button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onSchedule(gate)}
            className={s.ghostAction}
          >
            Lihat jadwal bukaan <ArrowRight size={13} aria-hidden="true" />
          </Button>
        </section>
      )}

      {clusters.length > 0 && (
        <section className={s.inspectorSec}>
          <h3 className={s.secHead}>
            <Storefront size={14} aria-hidden="true" />
            Kawasan ekonomi
          </h3>
          <dl className={s.facts}>
            {clusters.map((cluster) => (
              <div key={cluster.name}>
                <dt>{cluster.name}</dt>
                <dd>{cluster.units} usaha</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {parcels.length > 0 && (
        <section className={s.inspectorSec}>
          <h3 className={s.secHead}>
            <Plant size={14} aria-hidden="true" />
            Petak Subak
          </h3>
          <dl className={s.facts}>
            {parcels.map((p) => (
              <div key={p.id}>
                <dt>
                  {p.name}
                  <small>{p.phase}</small>
                </dt>
                <dd>{slot.parcelStatus[p.id] ?? "Belum tersedia"}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {!gate && (
        <section className={s.inspectorSec}>
          <h3 className={s.secHead}>
            <CloudRain size={14} aria-hidden="true" />
            {slot.isPastObservation ? "Hujan tercatat" : "Prakiraan hujan"}
          </h3>
          <dl className={s.facts}>
            <div>
              <dt>Hulu</dt>
              <dd>{slot.rain == null ? "—" : slot.rain + " mm/jam"}</dd>
            </div>
            <div>
              <dt>Hilir</dt>
              <dd>{slot.downstreamRain == null ? "—" : slot.downstreamRain + " mm/jam"}</dd>
            </div>
          </dl>
        </section>
      )}
    </div>
  );
}

export function Info() {
  return (
    <div className={s.guide}>
      <p>
        Tinjau hujan di hulu, periksa beban saluran di hilir, lalu sesuaikan jadwal pintu air
        sebelum disetujui bersama petugas lapangan.
      </p>
      <h3>
        <MapPin size={15} aria-hidden="true" />
        Pilih lokasi & jam
      </h3>
      <p>Klik titik di peta atau daftar kiri, lalu geser grafik waktu ke pukul 16.00 WITA.</p>
      <h3>
        <Waves size={15} aria-hidden="true" />
        Beban saluran
      </h3>
      <p>Angka di atas 100% berarti batas aman terlampaui (bukan peluang banjir).</p>
      <h3>
        <CheckCircle size={15} aria-hidden="true" />
        Alur keputusan
      </h3>
      <p>
        Tekan <strong>Susun rencana AI</strong>, lalu <strong>Tinjau draf</strong> untuk
        membandingkan jadwal sebelum menyetujui.
      </p>
      <h3>
        <Bank size={15} aria-hidden="true" />
        Batas penggunaan
      </h3>
      <p>Simulasi ini bukan peringatan resmi atau panduan operasi lapangan.</p>
    </div>
  );
}
