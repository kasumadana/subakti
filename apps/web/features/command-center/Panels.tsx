import { useState } from "react";
import {
  ArrowDownWideNarrow,
  ArrowRight,
  ChevronRight,
  CircleCheck,
  CircleHelp,
  CloudRainWind,
  Dam,
  Landmark,
  MapPin,
  Sprout,
  Store,
  TriangleAlert,
  Waves,
} from "lucide-react";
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
  running: "Baca contoh analisis agen AI, lalu tinjau jadwal yang diusulkan.",
  draft: "Bandingkan aliran dan kondisi sawah sebelum menyetujui jadwal.",
  invalid: "Perbaiki bukaan yang ditandai sebelum melanjutkan.",
  pending: "Periksa kesiapan setiap pintu. Laporkan jika ada yang tersumbat.",
  replanning: "Periksa jadwal pengganti. Persetujuan sebelumnya tidak berlaku lagi.",
  final: "Jadwal simulasi sudah final. Buka status publik untuk melihat jadwal.",
};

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
  if (plan)
    return (
      <section className={s.risk}>
        <h2 className={s.progress}>Alur keputusan</h2>
        <ol className={s.sequence}>
          {["Analisis AI", "Tinjau jadwal", "Cek kesiapan", "Jadwal final"].map((label, i) => {
            const step = { running: 0, replanning: 0, draft: 1, invalid: 1, pending: 2, final: 3 }[
              plan.status
            ];
            return (
              <li key={label} aria-current={i === step ? "step" : undefined} data-done={i < step}>
                <span>{i < step ? "✓" : i + 1}</span>
                {label}
              </li>
            );
          })}
        </ol>
        <p className={s.steps}>{nextStep[plan.status]}</p>
        {!active && (
          <button type="button" className={s.textButton} onClick={onStart}>
            Buka rencana <ArrowRight size={16} />
          </button>
        )}
      </section>
    );
  return (
    <section className={s.risk}>
      <h2>
        <TriangleAlert size={19} />
        {disabled ? "Periksa data" : "Beban berlebih"}
      </h2>
      <div className={s.event}>
        <strong>
          {network.stale ? "Data kedaluwarsa" : missing ? "Prakiraan tidak lengkap" : "Gajah Mada"}
        </strong>
        {!disabled && risk.length > 0 && (
          <button type="button" onClick={onPeak} aria-label="Lihat jam puncak Gajah Mada">
            {formatTime(risk[0].timestamp)}–{formatTime(risk[risk.length - 1].timestamp)} WITA
          </button>
        )}
        <p>
          {disabled
            ? "Penyusunan rencana menunggu data lengkap dan terbaru."
            : "AI mengusulkan jadwal pintu. Anda meninjau dampaknya pada hilir dan sawah."}
        </p>
      </div>
      <button type="button" className={s.primary} onClick={onStart} disabled={disabled}>
        Susun rencana AI <ArrowRight size={18} />
      </button>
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
    <section className={s.list}>
      <div className={s.listTitle}>
        <h2>Jaringan air</h2>
        {tab === "segment" && (
          <button
            type="button"
            aria-pressed={sorted}
            aria-label="Urutkan menurut beban"
            title={sorted ? "Urutkan dari hulu" : "Urutkan menurut beban"}
            onClick={() => setSorted(!sorted)}
          >
            <ArrowDownWideNarrow size={18} />
          </button>
        )}
      </div>
      <div className={s.tabs}>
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
                  <i />
                  {name}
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
                <Dam size={15} />
                {id} · {name}
                <strong>{slot.openings[id]}%</strong>
              </button>
            ))}
      </div>
      <p className={s.rowNote}>
        {tab === "segment" ? "Beban" : "Bukaan"} · {formatTime(slot.timestamp)} WITA
      </p>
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
      <section data-band={level}>
        <div className={s.inspectTitle}>
          <h2>{isGate ? "Temuku " + gate.id : segment.name}</h2>
          <button type="button" onClick={onInfo} aria-label="Informasi beban saluran">
            <CircleHelp size={18} />
          </button>
        </div>
        <p className={s.description}>
          {isGate ? "Pintu pembagi air di " + segment.name : segment.description}
        </p>
        <div className={s.readout}>
          <strong>
            {isGate ? slot.openings[gate.id] + "%" : value == null ? "—" : value + "%"}
          </strong>
          {isGate ? (
            <span>Bukaan terjadwal</span>
          ) : (
            <span>
              {level === "limit" && <TriangleAlert size={16} />}
              {statusText[level]}
            </span>
          )}
        </div>
        {!isGate && value != null && (
          <div className={s.gauge} aria-hidden="true">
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
        <p className={s.modelNote}>
          {segment.capacity == null
            ? "Kapasitas kolam belum tersedia. Persentase di peta hanya ilustrasi."
            : "sm = satuan model simulasi."}
        </p>
      </section>
      {gate && (
        <section>
          <h3>
            <Dam size={18} />
            {isGate ? "Saluran terkait" : "Pintu air (temuku)"}
          </h3>
          <button
            type="button"
            className={s.related}
            onClick={() => onSelect(isGate ? segment.id : gate.id)}
          >
            <span>{isGate ? segment.name : gate.id + " · " + gate.name}</span>
            {isGate ? null : <b>{slot.openings[gate.id]}%</b>}
            <ChevronRight size={16} />
          </button>
          <button type="button" className={s.textButton} onClick={() => onSchedule(gate)}>
            Lihat jadwal bukaan <ArrowRight size={16} />
          </button>
        </section>
      )}
      {clusters.length > 0 && (
        <section>
          <h3>
            <Store size={18} />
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
          <p className={s.note}>
            Data contoh. Usaha bisa tercatat di kedua kawasan. Dampak belum dihitung.
          </p>
        </section>
      )}
      {parcels.length > 0 && (
        <section>
          <h3>
            <Sprout size={18} />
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
        <section>
          <h3>
            <CloudRainWind size={18} />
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
        Anda berperan sebagai koordinator. Hujan di hulu bisa membuat saluran Gajah Mada meluap.
        Tugas Anda adalah meninjau pembagian air untuk sawah dan kawasan hilir.
      </p>
      <h3>
        <MapPin size={18} />
        Pilih lokasi dan jam
      </h3>
      <p>
        Ketuk nama lokasi untuk membuka daftar saluran dan pintu air (temuku), atau pilih titik di
        peta. Geser grafik ke pukul 16.00 WITA untuk melihat puncak hujan dalam simulasi.
      </p>
      <h3>
        <Waves size={18} />
        Baca beban saluran
      </h3>
      <p>
        Persentase membandingkan debit proyeksi dengan kapasitas aman model. Angka di atas 100%
        berarti kapasitas terlampaui. Angka ini tidak menunjukkan peluang banjir.
      </p>
      <h3>
        <CircleCheck size={18} />
        Tinjau keputusan
      </h3>
      <p>
        Di ponsel, buka menu Rencana AI. Tekan <strong>Susun rencana AI</strong> untuk melihat
        contoh kerja agen, lalu <strong>Tinjau draf</strong>. Bandingkan jadwal awal dengan usulan
        di peta. Anda bisa mengubah atau menolak draf. Setelah disetujui, jadwal masih menunggu
        konfirmasi petugas.
      </p>
      <h3>
        <Landmark size={18} />
        Batas penggunaan
      </h3>
      <p>Simulasi ini tidak memberikan peringatan resmi atau petunjuk pengoperasian pintu air.</p>
    </div>
  );
}
