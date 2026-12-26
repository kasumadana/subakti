"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { formatDate, formatTime } from "@/domain";
import { CorridorMap } from "@/features/corridor/CorridorMap";
import { ApiError } from "@/services/http";
import { fetchPublicCorridor, type PublicCorridorResponse } from "@/services/public";
import { publicNetwork } from "@/services/public-preview";
import styles from "./public.module.css";

const FRESHNESS_LABELS: Record<PublicCorridorResponse["freshness"], string> = {
  FRESH: "Segar",
  STALE: "Usang",
  UNAVAILABLE: "Tidak tersedia",
  UNKNOWN: "Belum diketahui",
};

const SOURCE_LABELS: Record<string, string> = {
  SYNTHETIC_DEMO_FIXTURE: "Contoh simulasi sintetis",
  DEMO_SOLVER: "Solver demo Subakti",
  OPEN_METEO: "Open-Meteo",
  OPERATIONAL: "Operasional",
};

const GEOMETRY_LABELS: Record<string, string> = {
  SCHEMATIC_ONLY: "Skematik saja",
  GEOJSON_LINE: "Garis GeoJSON",
};

const witaDateTime = new Intl.DateTimeFormat("id-ID", {
  timeZone: "Asia/Makassar",
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

function formatWitaDateTime(iso: string | null) {
  if (!iso) return null;
  const ms = Date.parse(iso);
  if (!Number.isFinite(ms)) return iso;
  return `${witaDateTime.format(ms).replace(".", ":")} WITA`;
}

function PublicMap({ data }: { data: PublicCorridorResponse }) {
  const [selected, setSelected] = useState("hilir");
  const [hour, setHour] = useState(0);
  const schedule = data.schedule ?? [];
  const boundedHour = schedule.length ? Math.min(hour, schedule.length - 1) : 0;
  const slot = schedule[boundedHour] ?? null;
  const gate = publicNetwork.gates.find((item) => item.segmentId === selected);
  const segment = publicNetwork.segments.find((item) => item.id === selected);
  const isSchematicCorridor = data.corridor.publicSlug === "tukad-badung-gajah-mada";

  if (!isSchematicCorridor) return null;

  return (
    <div className={styles.explorer}>
      <CorridorMap
        preview
        locationOnly
        slot={{ loads: {}, openings: {} }}
        network={publicNetwork}
        selected={selected}
        onSelect={setSelected}
      />
      <div className={styles.selection} aria-live="polite">
        <strong>{segment?.name ?? selected}</strong>
        {gate ? (
          <span>
            Pintu {gate.id}
            {slot && slot.openings[gate.id] != null
              ? ` · Bukaan ${slot.openings[gate.id]}%`
              : " · Bukaan belum tersedia"}
          </span>
        ) : (
          <span>Aliran masuk dari hulu</span>
        )}
      </div>
      {slot && schedule.length > 1 && (
        <label className={styles.hour}>
          Jam jadwal · {formatTime(slot.slotStart)} WITA
          <input
            type="range"
            min={0}
            max={schedule.length - 1}
            value={boundedHour}
            aria-valuetext={`${formatTime(slot.slotStart)} WITA`}
            onChange={(event) => setHour(event.target.valueAsNumber)}
          />
        </label>
      )}
      <p>
        Pilih titik untuk melihat saluran dan pintu terkait. Garis putus-putus menunjukkan jaringan
        skematik tanpa data risiko langsung.
      </p>
    </div>
  );
}

type ViewState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; data: PublicCorridorResponse };

export function Preview({ slug = "tukad-badung-gajah-mada" }: { slug?: string }) {
  const [state, setState] = useState<ViewState>({ kind: "loading" });

  const load = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const data = await fetchPublicCorridor(slug, signal);
        if (!signal?.aborted) setState({ kind: "ready", data });
      } catch (err) {
        if (signal?.aborted) return;
        const message =
          err instanceof ApiError
            ? err.message
            : err instanceof Error
              ? err.message
              : "Gagal memuat status publik koridor.";
        setState({ kind: "error", message });
      }
    },
    [slug],
  );

  useEffect(() => {
    const controller = new AbortController();
    void fetchPublicCorridor(slug, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setState({ kind: "ready", data });
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        const message =
          err instanceof ApiError
            ? err.message
            : err instanceof Error
              ? err.message
              : "Gagal memuat status publik koridor.";
        setState({ kind: "error", message });
      });
    return () => controller.abort();
  }, [slug]);

  if (state.kind === "loading") {
    return <p role="status">Memuat jadwal publik…</p>;
  }

  if (state.kind === "error") {
    return (
      <section className={styles.errorBox} role="alert">
        <h2>Status publik belum dapat dimuat</h2>
        <p>{state.message}</p>
        <p>
          Halaman ini hanya menampilkan data terverifikasi dari server dan tidak memakai jadwal
          simulasi lokal saat API tidak tersedia.
        </p>
        <button
          type="button"
          className={styles.reload}
          onClick={() => {
            setState({ kind: "loading" });
            void load();
          }}
        >
          <RefreshCw size={15} />
          Muat ulang
        </button>
      </section>
    );
  }

  const { data } = state;
  const published = data.publicationState === "PUBLISHED" && (data.schedule?.length ?? 0) > 0;

  if (!published) {
    return (
      <section>
        <h2>Belum ada jadwal final</h2>
        <p>{data.modelStatus.note}</p>
        <div className={styles.facts}>
          <span>Koridor: {data.corridor.name}</span>
          <span>Sumber: {SOURCE_LABELS[data.source] ?? data.source}</span>
          <span>Kesegaran: {FRESHNESS_LABELS[data.freshness]}</span>
        </div>
        <PublicMap data={data} />
        <p>{data.usageNotice}</p>
        <button
          type="button"
          className={styles.reload}
          onClick={() => {
            setState({ kind: "loading" });
            void load();
          }}
        >
          <RefreshCw size={15} />
          Muat ulang
        </button>
      </section>
    );
  }

  const schedule = data.schedule!;
  const gates = Array.from(new Set(schedule.flatMap((slot) => Object.keys(slot.openings))));
  const isDemoSeed =
    data.executionKind === "ILLUSTRATIVE_SEED" ||
    data.executionKind === "DEMO_FINAL_SCHEDULE" ||
    data.source === "SYNTHETIC_DEMO_FIXTURE" ||
    data.source === "DEMO_SOLVER";

  return (
    <section>
      <h2>{isDemoSeed ? "Jadwal final simulasi" : "Jadwal final koridor"}</h2>
      <p className={styles.meta}>
        {data.corridor.name}
        {data.effectiveFrom ? ` · Berlaku ${formatDate(data.effectiveFrom)}` : ""}
        {data.versionNumber != null ? ` · Versi ${data.versionNumber}` : ""}
        {data.publishedAt ? ` · Terbit ${formatWitaDateTime(data.publishedAt)}` : ""}
      </p>
      <div className={styles.facts}>
        <span>Sumber: {SOURCE_LABELS[data.source] ?? data.source}</span>
        <span>Kesegaran: {FRESHNESS_LABELS[data.freshness]}</span>
        <span>Geometri: {GEOMETRY_LABELS[data.geometryMode] ?? data.geometryMode}</span>
      </div>
      <p>{data.modelStatus.note}</p>
      {data.curatedSummary && <p className={styles.summary}>{data.curatedSummary}</p>}
      <PublicMap data={data} />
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
          {schedule.map(({ slotStart, openings }) => (
            <tr key={slotStart}>
              <th scope="row">{formatTime(slotStart)}</th>
              {gates.map((gate) => (
                <td key={gate}>{openings[gate] == null ? "—" : `${openings[gate]}%`}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className={styles.meta}>{data.usageNotice}</p>
    </section>
  );
}
