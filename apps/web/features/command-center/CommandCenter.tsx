"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  CircleHelp,
  CloudRain,
  Database,
  Info,
  List,
  MapPinned,
  PanelsTopLeft,
  TriangleAlert,
  UserRound,
  X,
} from "lucide-react";
import { Wordmark } from "@/components/Wordmark";
import {
  formatDate,
  formatTime,
  type Gate,
  type Network,
  type Plan,
  type PlanAction,
} from "@/domain";
import { createMockGateway, type MockGateway } from "@/services";
import { Workbench } from "../approval/Workbench";
import { CorridorMap, type AtlasHandle } from "../corridor/CorridorMap";
import { Timeline } from "../timeline/Timeline";
import { Info as Guide, Inspector, NetworkList, planLabel, Risk } from "./Panels";
import s from "./command.module.css";

type DataState = { state: "loading" | "error" | "empty" } | { state: "ready"; network: Network };
type DialogView = "guide" | "list" | Gate;

export function CommandCenter({ scenario }: { scenario?: string }) {
  const [gateway] = useState(() => createMockGateway(scenario));
  const [data, setData] = useState<DataState>({ state: "loading" });
  useEffect(() => {
    const controller = new AbortController();
    if (scenario !== "loading") {
      gateway
        .load(controller.signal)
        .then((network) => {
          if (!controller.signal.aborted)
            setData(network?.baseline.length ? { state: "ready", network } : { state: "empty" });
        })
        .catch(() => {
          if (!controller.signal.aborted) setData({ state: "error" });
        });
    }
    return () => controller.abort();
  }, [gateway, scenario]);

  if (data.state !== "ready")
    return (
      <main className={s.fallback}>
        <Wordmark />
        <h1 role="status">
          {
            {
              loading: "Memuat jaringan…",
              empty: "Data jaringan belum tersedia",
              error: "Jaringan gagal dimuat",
            }[data.state]
          }
        </h1>
        {data.state !== "loading" && <a href="/command-center">Buka simulasi hujan hulu</a>}
      </main>
    );
  return <Workspace network={data.network} gateway={gateway} />;
}

function Workspace({ network, gateway }: { network: Network; gateway: MockGateway }) {
  const peak = network.baseline.reduce((a, b) => ((b.rain ?? -1) > (a.rain ?? -1) ? b : a));
  const [timestamp, setTimestamp] = useState(peak.timestamp);
  const [selected, setSelected] = useState("hilir");
  const [playing, setPlaying] = useState(false);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [proposed, setProposed] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [panel, setPanel] = useState<"detail" | "plan">("detail");
  const [dialogView, setDialogView] = useState<DialogView>("guide");
  const dialog = useRef<HTMLDialogElement>(null);
  const aside = useRef<HTMLElement>(null);
  const map = useRef<AtlasHandle>(null);
  const comparing = !!plan && plan.proposed.length > 0 && plan.status !== "replanning";
  const slots = comparing && proposed ? plan.proposed : network.baseline;
  const index = slots.findIndex((t) => t.timestamp === timestamp);
  const slot = slots[index];
  const gate = network.gates.find((g) => g.id === selected);
  const segment = network.segments.find((z) => z.id === (gate?.segmentId ?? selected))!;
  const unavailable = network.stale || network.baseline.some((t) => t.rain == null);

  useEffect(() => {
    if (!playing) return;
    const pause = () => setPlaying(false);
    const timer = window.setTimeout(() => {
      const next = slots[index + 1];
      if (next) setTimestamp(next.timestamp);
      if (index >= slots.length - 2) pause();
    }, 1000);
    document.addEventListener("visibilitychange", pause);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", pause);
    };
  }, [index, playing, slots]);

  function seek(i: number) {
    setPlaying(false);
    setTimestamp(slots[i].timestamp);
  }
  function open(view: DialogView) {
    setPlaying(false);
    setDialogView(view);
    dialog.current?.showModal();
  }
  function showAside(target: "plan" | "detail", navigate = true) {
    setPanel(target);
    requestAnimationFrame(() => {
      if (!aside.current) return;
      aside.current.scrollTop = 0;
      if (navigate && window.innerWidth < 1024) aside.current.scrollIntoView({ block: "start" });
    });
  }
  function select(id: string, locate = true) {
    if (locate) map.current?.locate(id);
    setSelected(id);
    if (dialog.current?.open) dialog.current.close();
    showAside("detail", false);
  }
  function dispatch(action: PlanAction) {
    setPlaying(false);
    const next = gateway.transition(plan, action);
    setPlan(next);
    if (action.type === "review" || action.type === "edit" || action.type === "approve")
      setProposed(true);
    if (!next || next.status === "replanning") setProposed(false);
    if (action.type !== "edit" && action.type !== "ready") showAside(next ? "plan" : "detail");
    if (action.type === "ready" && next?.status === "final") showAside("plan");
  }
  function start() {
    if (plan) showAside("plan");
    else dispatch({ type: "start" });
  }
  function peakView() {
    setTimestamp(peak.timestamp);
    setPlaying(false);
    select("hilir");
  }

  const shared = { network, selected, segment, slot, onSelect: select };
  const time = formatTime(timestamp);
  const planName =
    plan?.status === "final"
      ? "Final simulasi"
      : plan?.status === "pending"
        ? "Disetujui"
        : "Usulan";
  const title =
    dialogView === "list"
      ? "Pilih objek"
      : dialogView === "guide"
        ? "Panduan pusat kendali"
        : "Jadwal " + dialogView.id + " · " + dialogView.name;

  return (
    <div
      className={s.shell}
      data-expanded={expanded}
      onKeyDown={(event) => {
        if (event.key === "Escape" && !event.defaultPrevented && !dialog.current?.open)
          setExpanded(false);
      }}
    >
      <header className={s.header}>
        <Link href="/" aria-label="Beranda Subakti">
          <Wordmark />
        </Link>
        <nav aria-label="Navigasi utama">
          <a aria-current="page" href="#pusat">
            <PanelsTopLeft size={17} />
            Pusat kendali
          </a>
          <a href="/status/tukad-badung" target="_blank" rel="noopener">
            Status publik <ArrowUpRight size={15} />
          </a>
        </nav>
        <span className={s.mode}>
          <Database size={15} />
          Prototipe · Data simulasi
        </span>
        <button type="button" className={s.help} aria-label="Panduan" onClick={() => open("guide")}>
          <CircleHelp size={19} />
          <span>Panduan</span>
        </button>
        <span className={s.person}>
          <UserRound size={17} /> Koordinator
        </span>
      </header>
      <div className={s.context}>
        <h1>
          <MapPinned size={23} />
          {network.name}
        </h1>
        <div className={s.summary}>
          <span>
            <CloudRain size={19} />
            Hulu <strong>{slot.rain == null ? "—" : slot.rain + " mm/jam"}</strong>
          </span>
          <span>
            <CalendarDays size={17} />
            {formatDate(timestamp)} <strong>{time} WITA</strong>
          </span>
        </div>
      </div>
      <main id="pusat" className={s.workspace}>
        <aside className={s.operations} aria-label="Operasi">
          <Risk network={network} plan={plan} onStart={start} onPeak={peakView} />
          <NetworkList {...shared} />
        </aside>
        <div className={s.compact}>
          <button type="button" className={s.alert} onClick={peakView}>
            <TriangleAlert size={18} />
            {unavailable ? "Periksa data" : "Hujan lebat di hulu"}
            <span>{unavailable ? "Data belum siap" : "15.00–17.00 WITA"}</span>
          </button>
          <div>
            <button type="button" className={s.showList} onClick={() => open("list")}>
              <List size={17} /> Jaringan
            </button>
            <button type="button" className={s.primary} onClick={start} disabled={unavailable}>
              {plan ? planLabel[plan.status] : "Susun rencana AI"}
              <ArrowRight size={17} />
            </button>
          </div>
        </div>
        <div className={s.atlas}>
          {comparing && (
            <div className={s.comparison}>
              <button type="button" aria-pressed={!proposed} onClick={() => setProposed(false)}>
                Jadwal awal
              </button>
              <button type="button" aria-pressed={proposed} onClick={() => setProposed(true)}>
                {planName}
              </button>
            </div>
          )}
          <CorridorMap
            ref={map}
            network={network}
            slot={slot}
            selected={selected}
            onSelect={(id) => select(id, false)}
            expanded={expanded}
            onExpand={() => setExpanded(!expanded)}
          />
          <Timeline
            slots={slots}
            selected={index}
            segment={segment}
            playing={playing}
            onSeek={seek}
            onPlay={() => {
              if (index === slots.length - 1) setTimestamp(slots[0].timestamp);
              setPlaying(!playing);
            }}
          />
        </div>
        <aside className={s.decision} aria-label="Rincian dan keputusan" ref={aside}>
          {plan && (
            <div className={s.panelTabs}>
              <button
                type="button"
                aria-pressed={panel === "detail"}
                onClick={() => showAside("detail")}
              >
                Detail lokasi
              </button>
              <button
                type="button"
                aria-pressed={panel === "plan"}
                onClick={() => showAside("plan")}
              >
                Rencana
              </button>
            </div>
          )}
          {plan && panel === "plan" ? (
            <Workbench
              network={network}
              plan={plan}
              timestamp={timestamp}
              onAction={dispatch}
              onPause={() => setPlaying(false)}
            />
          ) : (
            <Inspector {...shared} onSchedule={open} onInfo={() => open("guide")} />
          )}
        </aside>
      </main>
      <footer className={s.footer}>
        <span>
          <Database size={13} />
          {network.source} · {network.stale ? formatDate(network.updatedAt) + " · " : ""}Diperbarui{" "}
          {formatTime(network.updatedAt)} WITA
        </span>
        <span>
          <Info size={14} />
          Model ilustratif, bukan peringatan resmi
        </span>
        <a href="/status/tukad-badung" target="_blank" rel="noopener">
          Status publik <ArrowUpRight size={14} />
        </a>
      </footer>
      <dialog ref={dialog} className={s.dialog} aria-labelledby="overlay-title">
        <div className={s.dialogTitle}>
          <h2 id="overlay-title">{title}</h2>
          <button type="button" aria-label="Tutup" onClick={() => dialog.current?.close()}>
            <X size={20} />
          </button>
        </div>
        {dialogView === "guide" ? (
          <Guide />
        ) : dialogView === "list" ? (
          <NetworkList {...shared} />
        ) : (
          <div className={s.schedule}>
            <p>
              {formatDate(timestamp)} · {comparing && proposed ? planName : "Baseline"} · Simulasi
            </p>
            <p>Pilih jam untuk memeriksa jaringan.</p>
            <div>
              {slots.map((item, i) => (
                <button
                  type="button"
                  key={item.timestamp}
                  aria-current={item.timestamp === timestamp ? "time" : undefined}
                  onClick={() => {
                    seek(i);
                    dialog.current?.close();
                  }}
                >
                  {formatTime(item.timestamp)}
                  <strong>{item.openings[dialogView.id]}%</strong>
                </button>
              ))}
            </div>
          </div>
        )}
      </dialog>
    </div>
  );
}
