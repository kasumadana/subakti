"use client";

import { useCallback, useEffect, useState } from "react";
import { ArrowsClockwise, WarningCircle } from "@phosphor-icons/react";
import { Badge, Banner, Button } from "@cloudflare/kumo";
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
  SYNTHETIC_DEMO_FIXTURE: "Contoh simulasi",
  DEMO_SOLVER: "Solver demo",
  OPEN_METEO: "Open-Meteo",
  OPERATIONAL: "Operasional",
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
          <span>Jam jadwal · {formatTime(slot.slotStart)} WITA</span>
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
    return (
      <p className={styles.loading} role="status">
        Memuat jadwal publik…
      </p>
    );
  }

  if (state.kind === "error") {
    return (
      <section role="alert" className={styles.errorWrap}>
        <Banner
          variant="error"
          icon={<WarningCircle size={18} weight="fill" aria-hidden="true" />}
          description={state.message}
          title="Status publik belum dapat dimuat"
          action={
            <Button
              variant="secondary"
              size="sm"
              icon={<ArrowsClockwise size={14} aria-hidden="true" />}
              onClick={() => {
                setState({ kind: "loading" });
                void load();
              }}
            >
              Muat ulang
            </Button>
          }
        />
        <h2 className="sr-only">Status publik belum dapat dimuat</h2>
      </section>
    );
  }

  const { data } = state;
  const published = data.publicationState === "PUBLISHED" && (data.schedule?.length ?? 0) > 0;

  if (!published) {
    return (
      <section className={styles.statusStack}>
        <div className={styles.headBlock}>
          <h2>Belum ada jadwal final</h2>
          <p className={styles.meta}>{data.modelStatus.note}</p>
          <div className={styles.badges}>
            <Badge variant="secondary">{data.corridor.name}</Badge>
            <Badge variant="secondary">{SOURCE_LABELS[data.source] ?? data.source}</Badge>
            <Badge variant="neutral">{FRESHNESS_LABELS[data.freshness]}</Badge>
          </div>
        </div>
        <PublicMap data={data} />
        <div>
          <Button
            variant="secondary"
            size="sm"
            icon={<ArrowsClockwise size={14} aria-hidden="true" />}
            onClick={() => {
              setState({ kind: "loading" });
              void load();
            }}
          >
            Muat ulang
          </Button>
        </div>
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
    <div className={styles.statusStack}>
      <section className={styles.headBlock}>
        <div className={styles.titleRow}>
          <h2>{isDemoSeed ? "Jadwal final simulasi" : "Jadwal final koridor"}</h2>
          <Badge variant={isDemoSeed ? "warning" : "success"}>
            {FRESHNESS_LABELS[data.freshness]}
          </Badge>
        </div>
        <p className={styles.meta}>
          {data.corridor.name}
          {data.effectiveFrom ? ` · Berlaku ${formatDate(data.effectiveFrom)}` : ""}
          {data.versionNumber != null ? ` · Versi ${data.versionNumber}` : ""}
          {data.publishedAt ? ` · Terbit ${formatWitaDateTime(data.publishedAt)}` : ""}
        </p>
        {data.curatedSummary && <p className={styles.summary}>{data.curatedSummary}</p>}
      </section>

      <PublicMap data={data} />

      <div className={styles.tableWrap}>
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
      </div>
      <p className={styles.meta}>{data.usageNotice}</p>
    </div>
  );
}
