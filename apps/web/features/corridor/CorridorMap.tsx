import { useImperativeHandle, useRef, useState, type PointerEvent, type Ref } from "react";
import {
  Check,
  CornersIn,
  CornersOut,
  Crosshair,
  Minus,
  Plus,
  Stack,
  Storefront,
  Waves,
} from "@phosphor-icons/react";
import { band, type Network, type Slot } from "@/domain";
import { Terrain } from "./Terrain";
import { channels, water, statusText } from "./network";
import s from "./map.module.css";

export type AtlasHandle = { locate: (id: string) => void };
type MapProps = {
  ref?: Ref<AtlasHandle>;
  network: {
    segments: Network["segments"];
    gates: Pick<Network["gates"][number], "id" | "name" | "segmentId">[];
  };
  slot: Pick<Slot, "loads" | "openings">;
  locationOnly?: boolean;
  selected: string;
  onSelect: (id: string) => void;
} & (
  | { preview: true; expanded?: never; onExpand?: never }
  | { preview?: false; expanded: boolean; onExpand: () => void }
);

const origin = { zoom: 1, x: 0, y: 0 };
function clamp(view: typeof origin) {
  const min = 100 * (1 - view.zoom);
  return {
    zoom: view.zoom,
    x: Math.max(min, Math.min(0, view.x)),
    y: Math.max(min, Math.min(0, view.y)),
  };
}

export function CorridorMap({
  ref,
  network,
  slot,
  selected,
  onSelect,
  expanded,
  onExpand,
  preview,
  locationOnly,
}: MapProps) {
  const [view, setView] = useState(origin);
  const [layers, setLayers] = useState({ parcels: true, urban: true, gates: true });
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLButtonElement>(null);
  const drag = useRef<{ x: number; y: number; start: typeof origin } | null>(null);
  const selectedGate = network.gates.find((gate) => gate.id === selected);
  const segmentId = selectedGate?.segmentId ?? selected;

  useImperativeHandle(
    ref,
    () => ({
      locate(id) {
        const gate = network.gates.find((item) => item.id === id);
        const [x, y] = gate ? channels[gate.segmentId].gate! : channels[id].point;
        setView(({ zoom }) => clamp({ zoom, x: 50 - (x / 9) * zoom, y: 50 - (y / 5.4) * zoom }));
        if (gate) setLayers((current) => ({ ...current, gates: true }));
      },
    }),
    [network],
  );

  function zoomBy(delta: number) {
    setView((previous) => {
      const zoom = Math.min(3, Math.max(1, previous.zoom + delta));
      const factor = zoom / previous.zoom;
      return clamp({
        zoom,
        x: 50 + (previous.x - 50) * factor,
        y: 50 + (previous.y - 50) * factor,
      });
    });
  }

  function position([x, y]: [number, number]) {
    return { left: (x / 9) * view.zoom + view.x + "%", top: (y / 5.4) * view.zoom + view.y + "%" };
  }

  function startPan(e: PointerEvent<HTMLDivElement>) {
    if (view.zoom === 1 || (e.target as Element).closest("button, [data-channel]")) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { x: e.clientX, y: e.clientY, start: view };
  }

  function pan(e: PointerEvent<HTMLDivElement>) {
    if (!drag.current) return;
    const { x, y, start } = drag.current;
    setView(
      clamp({
        zoom: start.zoom,
        x: start.x + ((e.clientX - x) * 100) / e.currentTarget.clientWidth,
        y: start.y + ((e.clientY - y) * 100) / e.currentTarget.clientHeight,
      }),
    );
  }

  return (
    <section
      className={s.map}
      aria-label="Peta skematik jaringan"
      onKeyDown={(e) => {
        if (e.key === "Escape" && open) {
          e.stopPropagation();
          setOpen(false);
          menu.current?.focus();
        }
      }}
    >
      <div
        className={s.canvas}
        data-zoomed={view.zoom > 1}
        tabIndex={view.zoom > 1 ? 0 : -1}
        role="group"
        aria-label="Geser peta dengan tombol panah saat diperbesar"
        onKeyDown={(e) => {
          if (view.zoom === 1) return;
          const shifts: Record<string, number[]> = {
            ArrowLeft: [10, 0],
            ArrowRight: [-10, 0],
            ArrowUp: [0, 10],
            ArrowDown: [0, -10],
          };
          const shift = shifts[e.key];
          if (!shift) return;
          e.preventDefault();
          setView((v) => clamp({ ...v, x: v.x + shift[0], y: v.y + shift[1] }));
        }}
        onPointerDown={startPan}
        onPointerMove={pan}
        onLostPointerCapture={() => {
          drag.current = null;
        }}
        onClick={() => setOpen(false)}
      >
        <svg
          width="100%"
          height="100%"
          viewBox="0 0 900 540"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <g transform={`translate(${view.x * 9} ${view.y * 5.4}) scale(${view.zoom})`}>
            <Terrain parcels={layers.parcels} urban={layers.urban} />
            <path d={water} fill="var(--map-retention)" stroke="#669da8" strokeWidth="1.5" />
            <g fill="none" stroke="var(--map-water)" strokeWidth="3">
              <path d="M350 -10 C329 60 248 38 248 95 S149 148 107 189 S57 213 -20 220 M115 315 Q95 380 16 391 L-20 401 M63 335Q26 330 -10 345 M714 245Q697 325 745 329 T812 380 Q833 416 935 394" />
              <path
                strokeWidth="1.5"
                d="M175 223 Q143 253 121 225 T53 252 T-5 275 M254 162Q228 150 213 184T161 197T89 237 M115 314Q105 359 174 326T240 335 M421 160Q476 143 490 104T575 51L600 -5"
              />
            </g>
            <g fill="none" strokeLinecap="round" strokeLinejoin="round">
              {network.segments.map(({ id }) => {
                const {
                  path,
                  arrow: [x, y, angle],
                } = channels[id];
                const level = band(slot.loads[id]);
                const active = id === segmentId;
                return (
                  <g
                    key={id}
                    data-band={level}
                    data-channel={id}
                    onClick={() => onSelect(id)}
                    className={s.channel}
                  >
                    <path
                      d={path}
                      stroke="var(--line)"
                      opacity={active ? 0.18 : 0.08}
                      strokeWidth={active ? 20 : 13}
                    />
                    <path d={path} stroke="#fffef8" strokeWidth={active ? 11 : 9} />
                    <path
                      d={path}
                      stroke="var(--line)"
                      strokeWidth={active ? 7 : 5.6}
                      strokeDasharray={level === "unknown" ? "7 7" : undefined}
                    />
                    <path
                      transform={`translate(${x} ${y}) rotate(${angle})`}
                      d="M-4 -4 L0 0 -4 4"
                      stroke="#fff"
                      strokeWidth="2.3"
                    />
                    <path d={path} stroke="transparent" strokeWidth="28" />
                  </g>
                );
              })}
            </g>
          </g>
        </svg>
        {network.segments.map(({ id, name }) => {
          const active = segmentId === id && !selectedGate;
          const load = slot.loads[id];
          return (
            <button
              type="button"
              key={id}
              data-band={band(load)}
              data-id={id}
              className={s.place}
              style={position(channels[id].point)}
              onClick={() => onSelect(id)}
              aria-pressed={active}
              aria-label={
                locationOnly
                  ? name
                  : name +
                    ", " +
                    (load == null ? statusText.unknown : load + "%, " + statusText[band(load)])
              }
            >
              <i />
              <span>
                {name}
                {active && !locationOnly && <strong>{load == null ? "—" : load + "%"}</strong>}
              </span>
            </button>
          );
        })}
        {!preview &&
          layers.gates &&
          network.gates.map((gate) => (
            <button
              type="button"
              key={gate.id}
              className={s.gate}
              style={position(channels[gate.segmentId].gate!)}
              data-id={gate.id}
              aria-pressed={selected === gate.id}
              aria-label={`Temuku ${gate.id} ${gate.name}, bukaan ${slot.openings[gate.id]}%`}
              onClick={() => onSelect(gate.id)}
            >
              <i>
                <svg
                  viewBox="0 0 20 20"
                  width="19"
                  height="19"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                >
                  <path d="M3 17V3M17 17V3M3 6H17M6 9H14M6 12H14M7 3H13M10 3V6M6 15H14" />
                </svg>
              </i>
              <span>
                {gate.id}
                {selected === gate.id ? " · " + slot.openings[gate.id] + "%" : ""}
              </span>
            </button>
          ))}
        {layers.urban && (
          <span className={s.city} style={position([748, 435])}>
            <Storefront size={14} aria-hidden="true" />
            Pasar Badung
          </span>
        )}
        <span className={s.river} style={position([296, 383])}>
          Tukad Badung
        </span>
      </div>
      {!preview && (
        <>
          <div
            className={s.layers}
            onBlur={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false);
            }}
          >
            <button
              type="button"
              ref={menu}
              aria-expanded={open}
              onClick={() => setOpen((v) => !v)}
            >
              <Stack size={16} aria-hidden="true" /> Lapisan
            </button>
            {open && (
              <div className={s.layerList}>
                {(
                  [
                    ["parcels", "Petak sawah"],
                    ["urban", "Kawasan ekonomi"],
                    ["gates", "Temuku"],
                  ] as const
                ).map(([id, name]) => (
                  <button
                    type="button"
                    key={id}
                    aria-pressed={layers[id]}
                    onClick={() => setLayers((prev) => ({ ...prev, [id]: !prev[id] }))}
                  >
                    {name}
                    <Check
                      size={15}
                      aria-hidden="true"
                      style={{ visibility: layers[id] ? "visible" : "hidden" }}
                    />
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className={s.tools}>
            <button
              type="button"
              onClick={onExpand}
              title={expanded ? "Kecilkan peta" : "Perluas peta"}
            >
              {expanded ? (
                <CornersIn size={16} aria-hidden="true" />
              ) : (
                <CornersOut size={16} aria-hidden="true" />
              )}
            </button>
            <div>
              <button
                type="button"
                onClick={() => zoomBy(0.5)}
                disabled={view.zoom >= 3}
                title="Perbesar"
              >
                <Plus size={16} aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => zoomBy(-0.5)}
                disabled={view.zoom === 1}
                title="Perkecil"
              >
                <Minus size={16} aria-hidden="true" />
              </button>
            </div>
            <button
              type="button"
              onClick={() => setView(origin)}
              title="Kembali ke seluruh jaringan"
            >
              <Crosshair size={16} aria-hidden="true" />
            </button>
          </div>
        </>
      )}
      {!locationOnly && (
        <div className={s.legend} aria-label="Legenda beban terhadap kapasitas">
          <strong>
            <Waves size={15} aria-hidden="true" /> Beban
          </strong>
          <span data-band="safe">&lt;80%</span>
          <span data-band="watch">80–100%</span>
          <span data-band="limit">&gt;100%</span>
          {Object.values(slot.loads).includes(null) && <span data-band="unknown">Kosong</span>}
        </div>
      )}
      <span className={s.caption}>Skematik · tidak berskala</span>
    </section>
  );
}
