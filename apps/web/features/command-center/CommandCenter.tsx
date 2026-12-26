"use client";

import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  CircleHelp,
  CloudRain,
  Info,
  Database,
  ChevronDown,
  PanelLeft,
  PanelRight,
  Map as MapIcon,
  Workflow,
  ClipboardList,
  ScanSearch,
  TriangleAlert,
  X,
} from "lucide-react";
import { Wordmark } from "@/components/Wordmark";
import { formatDate, formatTime, type Gate, type Network, type PlanAction } from "@/domain";
import { useDemo } from "../approval/DemoSession";
import { Workbench } from "../approval/Workbench";
import { CorridorMap, type AtlasHandle } from "../corridor/CorridorMap";
import { Timeline } from "../timeline/Timeline";
import { Info as Guide, Inspector, NetworkList, Risk } from "./Panels";
import { LiveCommandCenter } from "./LiveCommandCenter";
import s from "./command.module.css";

const BaliOverview = dynamic(() => import("../corridor/BaliOverview"), { ssr: false });
const CityMap = dynamic(() => import("../corridor/CityMap"), {
  ssr: false,
  loading: () => <p role="status">Menyiapkan peta…</p>,
});

type DataState = { state: "loading" | "error" | "empty" } | { state: "ready"; network: Network };
type MobileView = "peta" | "lokasi" | "rencana";
type DialogView = "coverage" | "guide" | "list" | Gate;

export function CommandCenter({
  mode,
  scenario,
  location,
  hour,
}: {
  mode?: string;
  scenario?: string;
  location?: string;
  hour?: string;
}) {
  if (mode === "live") return <LiveCommandCenter location={location} hour={hour} />;
  return <SimulatedCommandCenter scenario={scenario} location={location} hour={hour} />;
}

function SimulatedCommandCenter({
  scenario,
  location,
  hour,
}: {
  scenario?: string;
  location?: string;
  hour?: string;
}) {
  const session = useDemo(scenario);
  const { gateway } = session;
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
  return <Workspace network={data.network} session={session} location={location} hour={hour} />;
}

function Workspace({
  network,
  session,
  location,
  hour,
}: {
  network: Network;
  session: ReturnType<typeof useDemo>;
  location?: string;
  hour?: string;
}) {
  const peak = network.baseline.reduce((a, b) => ((b.rain ?? -1) > (a.rain ?? -1) ? b : a));
  const [timestamp, setTimestamp] = useState(
    network.baseline[Number(hour)]?.timestamp ?? peak.timestamp,
  );
  const [selected, setSelected] = useState(
    location && [...network.segments, ...network.gates].some((item) => item.id === location)
      ? location
      : "hilir",
  );
  const [playing, setPlaying] = useState(false);
  const { gateway, plan, setPlan } = session;
  const [proposed, setProposed] = useState(!!plan?.proposed.length && plan.status !== "replanning");
  const [city, setCity] = useState(false);
  const [left, setLeft] = useState(true);
  const [right, setRight] = useState(true);
  const [view, setView] = useState<MobileView>("peta");
  const MapView = city ? CityMap : CorridorMap;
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
  const unavailable =
    network.stale || network.baseline.some((t) => t.rain == null || t.downstreamRain == null);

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
    if (!dialog.current?.open) dialog.current?.showModal();
  }
  useEffect(() => {
    function restore() {
      const hash = window.location.hash;
      const page = hash === "#rencana" ? "rencana" : hash === "#lokasi" ? "lokasi" : "peta";
      setView(page);
      setPanel(page === "rencana" ? "plan" : "detail");
      setExpanded(false);
    }
    restore();
    window.addEventListener("hashchange", restore);
    return () => window.removeEventListener("hashchange", restore);
  }, []);
  function navigate(view: MobileView) {
    setView(view);
    setExpanded(false);
    setPlaying(false);
    if (window.location.hash !== "#" + view) window.history.pushState(null, "", "#" + view);
    window.scrollTo(0, 0);
  }
  function showAside(target: "plan" | "detail", jump = true) {
    setRight(true);
    setPanel(target);
    if (jump && window.innerWidth < 1024) navigate(target === "plan" ? "rencana" : "lokasi");
    requestAnimationFrame(() => {
      if (!aside.current) return;
      aside.current.scrollTop = 0;
      if (jump && window.innerWidth < 1024) aside.current.focus({ preventScroll: true });
    });
  }
  function select(id: string, locate = true) {
    if (locate) map.current?.locate(id);
    setSelected(id);
    if (dialog.current?.open) {
      dialog.current.close();
      if (window.innerWidth < 1024) navigate("peta");
    }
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
    setProposed(false);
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
      ? "Pilih lokasi di Tukad Badung"
      : dialogView === "coverage"
        ? "Cakupan di Bali"
        : dialogView === "guide"
          ? "Panduan pusat kendali"
          : "Jadwal " + dialogView.id + " · " + dialogView.name;

  return (
    <div
      className={s.shell}
      data-view={view}
      data-reviewing={!!plan && panel === "plan" && right}
      data-expanded={expanded}
      data-left={left}
      data-right={right}
      onKeyDown={(event) => {
        if (event.key === "Escape" && !event.defaultPrevented && !dialog.current?.open)
          setExpanded(false);
      }}
    >
      <header className={s.header}>
        <Link href="/" aria-label="Beranda Subakti">
          <Wordmark />
        </Link>
        <button className={s.area} onClick={() => open("coverage")} aria-haspopup="dialog">
          Bali <span>/</span> Tukad Badung <ChevronDown size={16} />
        </button>
        <span className={s.mode}>Simulasi</span>
        <Link className={s.public} href="/command-center?mode=live">
          Mode API nyata
        </Link>
        <Link className={s.public} href="/master-data">
          Master data
        </Link>
        <a
          className={s.public}
          href="/status/tukad-badung-gajah-mada"
          target="_blank"
          rel="noopener"
        >
          Status publik <ArrowUpRight size={16} />
        </a>
        <button type="button" className={s.help} aria-label="Panduan" onClick={() => open("guide")}>
          <CircleHelp size={19} />
          <span>Panduan</span>
        </button>
      </header>
      <div className={s.context}>
        <button
          className={s.foldLeft}
          aria-label="Panel jaringan"
          aria-expanded={left}
          title="Panel jaringan"
          onClick={() => setLeft(!left)}
        >
          <PanelLeft size={20} />
        </button>
        <h1>
          <button
            className={s.choose}
            title="Pilih lokasi"
            aria-haspopup="dialog"
            onClick={() => open("list")}
          >
            {gate ? gate.id + " · " + gate.name : segment.name}
            <ChevronDown size={18} />
          </button>
        </h1>
        <div className={s.switcher} role="group" aria-label="Jenis peta">
          <button aria-pressed={!city} onClick={() => setCity(false)}>
            <Workflow size={16} />
            Skema
          </button>
          <button aria-pressed={city} onClick={() => setCity(true)}>
            <MapIcon size={16} />
            Wilayah
          </button>
        </div>
        <div className={s.summary}>
          <span>
            <CloudRain size={19} />
            Hujan hulu <strong>{slot.rain == null ? "—" : slot.rain + " mm/jam"}</strong>
          </span>
          <span>
            <CalendarDays size={17} />
            {formatDate(timestamp)} <strong>{time} WITA</strong>
          </span>
        </div>
        <button
          className={s.foldRight}
          title="Panel rincian"
          aria-label="Panel rincian"
          aria-expanded={right}
          onClick={() => setRight(!right)}
        >
          <PanelRight size={20} />
        </button>
      </div>
      <main id="pusat" className={s.workspace}>
        <aside className={s.operations} aria-label="Operasi">
          <Risk
            network={network}
            plan={plan}
            active={right && panel === "plan"}
            onStart={start}
            onPeak={peakView}
          />
          <NetworkList {...shared} />
        </aside>
        <div className={s.compact} data-incomplete={unavailable}>
          {unavailable ? (
            <p role="status">
              {network.stale ? "Data kedaluwarsa" : "Prakiraan tidak lengkap"}. Rencana belum bisa
              disusun.
            </p>
          ) : (
            <button className={s.alert} onClick={peakView}>
              <TriangleAlert size={16} />
              Risiko hilir · Gajah Mada <span>15.00–17.00</span>
            </button>
          )}
          <button type="button" className={s.primary} onClick={start} disabled={unavailable}>
            {plan ? "Buka rencana" : "Susun rencana AI"} <ArrowRight size={17} />
          </button>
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
          <MapView
            onFallback={() => setCity(false)}
            ref={map}
            network={network}
            slot={slot}
            selected={selected}
            onSelect={(id) => select(id, false)}
            expanded={expanded}
            onExpand={() => setExpanded(!expanded)}
          />
          <Timeline
            baseline={comparing && proposed ? network.baseline : undefined}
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
        <aside className={s.decision} aria-label="Rincian dan keputusan" ref={aside} tabIndex={-1}>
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
          {panel === "plan" && !plan ? (
            <div className={s.intro}>
              <h2>Rencana air Tukad Badung</h2>
              <p>
                Anda sedang melihat {segment.name}. AI meninjau seluruh jaringan, dari sawah di hulu
                hingga kawasan perdagangan Gajah Mada di hilir.
              </p>
              <Risk
                network={network}
                plan={null}
                onStart={start}
                onPeak={() => {
                  peakView();
                  if (window.innerWidth < 1024) navigate("peta");
                }}
              />
              <p>
                Simulasi ini memakai contoh jadwal. Koordinator meninjau usulan, lalu petugas
                memeriksa kesiapan pintu air.
              </p>
            </div>
          ) : plan && panel === "plan" ? (
            <Workbench
              segment={segment}
              network={network}
              plan={plan}
              timestamp={timestamp}
              onInspect={(index) => {
                seek(index);
                setSelected("hilir");
                map.current?.locate("hilir");
                if (window.innerWidth < 1024) navigate("peta");
              }}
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
      </footer>
      <nav aria-label="Menu ponsel" className={s.dock}>
        <button
          aria-current={view === "peta" ? "page" : undefined}
          onClick={() => navigate("peta")}
        >
          <MapIcon />
          Peta
        </button>
        <button
          aria-current={view === "lokasi" ? "page" : undefined}
          onClick={() => showAside("detail")}
        >
          <ScanSearch />
          Rincian
        </button>
        <button
          aria-current={view === "rencana" ? "page" : undefined}
          onClick={() => showAside("plan")}
        >
          <ClipboardList />
          Rencana AI
        </button>
      </nav>
      <dialog
        onClose={() => {
          if (dialogView === "coverage") setDialogView("guide");
        }}
        ref={dialog}
        className={s.dialog}
        aria-labelledby="overlay-title"
      >
        <div className={s.dialogTitle}>
          <h2 id="overlay-title">{title}</h2>
          <button type="button" aria-label="Tutup" onClick={() => dialog.current?.close()}>
            <X size={20} />
          </button>
        </div>
        {dialogView === "coverage" ? (
          <div className={s.intro}>
            <BaliOverview />
            <Link href={"/bali?lokasi=" + encodeURIComponent(segment.id) + "&jam=" + index}>
              Buka peta Bali dan akses wilayah
            </Link>{" "}
            <p>Saat ini simulasi tersedia untuk satu jaringan air di Denpasar.</p>
            <button type="button" className={s.corridor} onClick={() => open("list")}>
              Tukad Badung · Denpasar <ArrowRight size={18} />
            </button>
            <p>
              Pilih salah satu dari lima saluran atau empat pintu air. Sawah berada di hulu dan zona
              penyangga. Gajah Mada adalah kawasan perdagangan di hilir.
            </p>
            <a href="/status/tukad-badung-gajah-mada" target="_blank" rel="noopener">
              Status publik Tukad Badung ↗
            </a>
          </div>
        ) : dialogView === "guide" ? (
          <Guide />
        ) : dialogView === "list" ? (
          <NetworkList {...shared} />
        ) : (
          <div className={s.schedule}>
            <p>
              {formatDate(timestamp)} · {comparing && proposed ? planName : "Jadwal awal"} ·
              Simulasi
            </p>
            <p>Pilih jam untuk melihat kondisi pada peta.</p>
            <div>
              {slots.map((item, i) => (
                <button
                  type="button"
                  key={item.timestamp}
                  aria-current={item.timestamp === timestamp ? "time" : undefined}
                  onClick={() => {
                    seek(i);
                    dialog.current?.close();
                    if (window.innerWidth < 1024) navigate("peta");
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
