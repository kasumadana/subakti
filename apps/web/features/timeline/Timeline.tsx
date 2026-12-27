import { CaretLeft, CaretRight, Pause, Play } from "@phosphor-icons/react";
import { useState } from "react";
import { formatTime, band, type Segment, type Slot } from "@/domain";
import s from "./timeline.module.css";

type Props = {
  slots: Slot[];
  baseline?: Slot[];
  selected: number;
  segment: Segment;
  playing: boolean;
  onPlay: () => void;
  onSeek: (index: number) => void;
};

export function Timeline({ slots, baseline, selected, segment, playing, onPlay, onSeek }: Props) {
  const end = slots.length - 1;
  const [hover, setHover] = useState<number | null>(null);
  const preview = hover === null ? null : slots[hover];
  const previewLoad = preview?.loads[segment.id];
  const now = slots[selected];
  const load = now.loads[segment.id];
  const x = (i: number) => (i * 100) / end;
  const y = (value: number) => 100 - value / 1.5;
  const line = (series: Slot[]) =>
    series
      .map(({ loads }, i) => {
        const value = loads[segment.id];
        if (value == null) return "";
        const command = series[i - 1]?.loads[segment.id] == null ? "M" : "L";
        return `${command}${x(i) * 10} ${y(value)}`;
      })
      .join(" ");
  const time = formatTime(now.timestamp);
  return (
    <section className={s.timeline} aria-label="Proyeksi 24 jam">
      <div className={s.header}>
        <h2>Proyeksi 24 jam</h2>
        <div className={s.keys}>
          {baseline ? (
            <span className={s.reference}>
              Awal{" "}
              <strong>
                {baseline[selected].loads[segment.id] == null
                  ? "—"
                  : baseline[selected].loads[segment.id] + "%"}
              </strong>
            </span>
          ) : (
            <span className={s.rain}>
              Hujan hulu <strong>{now.rain == null ? "—" : now.rain + " mm/jam"}</strong>
            </span>
          )}
          <span className={s.load}>
            Beban {segment.name} <strong>{load == null ? "—" : load + "%"}</strong>
          </span>
        </div>
      </div>
      <div className={s.track}>
        <div className={s.controls}>
          <div>
            <strong>{time}</strong> WITA
          </div>
          <div className={s.playback}>
            <button
              type="button"
              aria-label="Jam sebelumnya"
              disabled={selected === 0}
              onClick={() => onSeek(selected - 1)}
            >
              <CaretLeft size={16} aria-hidden="true" />
            </button>
            <button
              type="button"
              className={s.play}
              aria-label={playing ? "Jeda" : "Putar proyeksi"}
              onClick={onPlay}
            >
              {playing ? (
                <Pause size={14} weight="fill" aria-hidden="true" />
              ) : (
                <Play size={14} weight="fill" aria-hidden="true" />
              )}
            </button>
            <button
              type="button"
              aria-label="Jam berikutnya"
              disabled={selected === end}
              onClick={() => onSeek(selected + 1)}
            >
              <CaretRight size={16} aria-hidden="true" />
            </button>
          </div>
        </div>
        <div className={s.chart} data-band={band(load)}>
          <div className={s.plot} aria-hidden="true">
            <svg width="100%" height="100%" viewBox="0 0 1000 100" preserveAspectRatio="none">
              {slots.map(
                ({ rain, timestamp }, i) =>
                  rain != null && (
                    <rect
                      key={timestamp}
                      x={x(i) * 10 - 10}
                      y={100 - rain * 2.3}
                      width="20"
                      height={rain * 2.3}
                      rx="3"
                      fill={i === selected ? "#65a0b7" : "#b1d3df"}
                    />
                  ),
              )}
              <path
                d={`M0 ${y(50)} H1000 M0 ${y(150)} H1000`}
                stroke="var(--border-hairline)"
                strokeDasharray="3 4"
                vectorEffect="non-scaling-stroke"
              />
              <path
                d={`M-15 ${y(100)} H1015`}
                stroke="var(--danger)"
                opacity=".6"
                strokeDasharray="6 5"
                vectorEffect="non-scaling-stroke"
              />
              {baseline && (
                <path
                  d={line(baseline)}
                  stroke="var(--text-muted)"
                  strokeWidth="2"
                  strokeDasharray="4 4"
                  vectorEffect="non-scaling-stroke"
                  fill="none"
                />
              )}
              <path
                d={line(slots)}
                stroke="var(--brand)"
                strokeWidth="2.5"
                vectorEffect="non-scaling-stroke"
                strokeLinejoin="round"
                fill="none"
              />
            </svg>
            <span className={s.limit}>100%</span>
            <span className={s.cursor} style={{ left: x(selected) + "%" }}>
              {load != null && <span style={{ top: y(load) + "%" }} />}
            </span>
          </div>
          <div className={s.ticks} aria-hidden="true">
            {slots.map(
              ({ timestamp }, i) =>
                (i % 3 === 0 || i === end) && (
                  <span key={timestamp} style={{ left: x(i) + "%" }}>
                    {formatTime(timestamp).slice(0, 2)}
                  </span>
                ),
            )}
          </div>
          {preview && hover !== null && (
            <div className={s.preview} aria-hidden="true" style={{ left: x(hover) + "%" }}>
              <span style={{ left: `clamp(-80px, ${50 - x(hover)}px, 60px)` }}>
                <strong>{formatTime(preview.timestamp)} WITA</strong>
                Hujan hulu · {preview.rain == null ? "Tidak ada data" : preview.rain + " mm/jam"}
                <br />
                {segment.name} · {previewLoad == null ? "Tidak ada data" : previewLoad + "%"}
              </span>
            </div>
          )}
          <input
            type="range"
            min={0}
            max={end}
            step={1}
            value={selected}
            aria-label="Jam proyeksi"
            aria-valuetext={time + " WITA"}
            onPointerMove={(e) => {
              if (e.pointerType !== "mouse") return;
              const rect = e.currentTarget.getBoundingClientRect();
              setHover(
                Math.min(
                  end,
                  Math.max(0, Math.round(((e.clientX - rect.left - 10) / (rect.width - 20)) * end)),
                ),
              );
            }}
            onPointerLeave={() => setHover(null)}
            onKeyDown={() => setHover(null)}
            onChange={(event) => onSeek(event.target.valueAsNumber)}
          />
        </div>
      </div>
    </section>
  );
}
