"use client";

import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarBlank,
  CaretDown,
  ClipboardText,
  CloudRain,
  Crosshair,
  Database,
  GitBranch,
  MapTrifold,
  Question,
  SidebarSimple,
  Warning,
  X,
} from "@phosphor-icons/react";
import { Button, LinkButton } from "@cloudflare/kumo";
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
        {data.state !== "loading" && (
          <LinkButton href="/command-center" variant="primary">
            Buka simulasi hujan hulu
          </LinkButton>
        )}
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
        <Link href="/" className={s.brandLink} aria-label="Beranda Subakti">
          <Wordmark />
        </Link>
        <button
          type="button"
          className={s.area}
          onClick={() => open("coverage")}
          aria-haspopup="dialog"
        >
          Bali <span>/</span> Tukad Badung <CaretDown size={13} aria-hidden="true" />
        </button>
        <div className={s.headerActions}>
          <LinkButton variant="ghost" size="sm" href="/command-center?mode=live" className={s.pub}>
            Mode API nyata
          </LinkButton>
          <LinkButton variant="ghost" size="sm" href="/master-data" className={s.pub}>
            Master data
          </LinkButton>
          <a
            className={s.ghostAnchor}
            href="/status/tukad-badung-gajah-mada"
            target="_blank"
            rel="noopener"
          >
            Status publik <ArrowUpRight size={13} aria-hidden="true" />
          </a>
          <Button
            variant="ghost"
            size="sm"
            className={s.help}
            aria-label="Panduan"
            onClick={() => open("guide")}
            icon={<Question size={16} aria-hidden="true" />}
          >
            <span>Panduan</span>
          </Button>
        </div>
      </header>

      <div className={s.context}>
        <button
          type="button"
          className={s.foldBtn}
          aria-label="Panel jaringan"
          aria-expanded={left}
          onClick={() => setLeft(!left)}
        >
          <SidebarSimple size={16} aria-hidden="true" />
        </button>
        <h1>
          <button
            type="button"
            className={s.choose}
            aria-haspopup="dialog"
            onClick={() => open("list")}
          >
            {gate ? gate.id + " · " + gate.name : segment.name}
            <CaretDown size={14} aria-hidden="true" />
          </button>
        </h1>
        <div
          className={s.segmented}
          role="group"
          aria-label="Jenis peta"
          data-active={city ? "1" : "0"}
        >
          <button type="button" aria-pressed={!city} onClick={() => setCity(false)}>
            <GitBranch size={13} aria-hidden="true" />
            Skema
          </button>
          <button type="button" aria-pressed={city} onClick={() => setCity(true)}>
            <MapTrifold size={13} aria-hidden="true" />
            Wilayah
          </button>
        </div>
        <div className={s.summary}>
          <span>
            <CloudRain size={14} aria-hidden="true" />
            Hujan hulu <strong>{slot.rain == null ? "—" : slot.rain + " mm/jam"}</strong>
          </span>
          <span>
            <CalendarBlank size={14} aria-hidden="true" />
            {formatDate(timestamp)} <strong>{time} WITA</strong>
          </span>
        </div>
        <button
          type="button"
          className={s.foldRight}
          aria-label="Panel rincian"
          aria-expanded={right}
          onClick={() => setRight(!right)}
        >
          <SidebarSimple size={16} weight="duotone" aria-hidden="true" />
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
            <p role="status">{network.stale ? "Data kedaluwarsa" : "Prakiraan tidak lengkap"}.</p>
          ) : (
            <button type="button" className={s.alert} onClick={peakView}>
              <Warning size={14} aria-hidden="true" />
              Gajah Mada <span>15.00–17.00</span>
            </button>
          )}
          <Button variant="primary" size="sm" onClick={start} disabled={unavailable}>
            {plan ? "Buka rencana" : "Susun rencana AI"}
          </Button>
        </div>

        <div className={s.atlas}>
          {comparing && (
            <div className={s.comparison} data-active={proposed ? "1" : "0"}>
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
            <div className={s.panelTabs} data-active={panel === "plan" ? "1" : "0"}>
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
          <div
            className={s.panelMotion}
            key={plan && panel === "plan" ? "plan" : "detail-" + selected}
          >
            {panel === "plan" && !plan ? (
              <div className={s.intro}>
                <h2>Rencana air Tukad Badung</h2>
                <p>Pilih waktu puncak lalu jalankan simulasi untuk melihat usulan jadwal pintu.</p>
                <Risk
                  network={network}
                  plan={null}
                  onStart={start}
                  onPeak={() => {
                    peakView();
                    if (window.innerWidth < 1024) navigate("peta");
                  }}
                />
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
          </div>
        </aside>
      </main>

      <footer className={s.footer}>
        <span>
          <Database size={12} aria-hidden="true" />
          {network.source} · {network.stale ? formatDate(network.updatedAt) + " · " : ""}
          {formatTime(network.updatedAt)} WITA
        </span>
        <span>Simulasi ilustratif · Bukan peringatan resmi</span>
      </footer>

      <nav aria-label="Menu ponsel" className={s.dock}>
        <button
          type="button"
          aria-current={view === "peta" ? "page" : undefined}
          onClick={() => navigate("peta")}
        >
          <MapTrifold size={19} aria-hidden="true" />
          Peta
        </button>
        <button
          type="button"
          aria-current={view === "lokasi" ? "page" : undefined}
          onClick={() => showAside("detail")}
        >
          <Crosshair size={19} aria-hidden="true" />
          Rincian
        </button>
        <button
          type="button"
          aria-current={view === "rencana" ? "page" : undefined}
          onClick={() => showAside("plan")}
        >
          <ClipboardText size={19} aria-hidden="true" />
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
          <Button
            variant="ghost"
            shape="square"
            size="sm"
            aria-label="Tutup"
            onClick={() => dialog.current?.close()}
            icon={<X size={16} aria-hidden="true" />}
          />
        </div>
        {dialogView === "coverage" ? (
          <div className={s.dialogBody}>
            <BaliOverview />
            <LinkButton
              href={"/bali?lokasi=" + encodeURIComponent(segment.id) + "&jam=" + index}
              variant="secondary"
              size="sm"
            >
              Buka peta Bali dan akses wilayah
            </LinkButton>
            <button type="button" className={s.corridorRow} onClick={() => open("list")}>
              <span>Tukad Badung · Denpasar</span>
              <ArrowRight size={15} aria-hidden="true" />
            </button>
            <a
              className={s.dialogLink}
              href="/status/tukad-badung-gajah-mada"
              target="_blank"
              rel="noopener"
            >
              Status publik Tukad Badung <ArrowUpRight size={13} aria-hidden="true" />
            </a>
          </div>
        ) : dialogView === "guide" ? (
          <Guide />
        ) : dialogView === "list" ? (
          <NetworkList {...shared} />
        ) : (
          <div className={s.schedule}>
            <p>
              {formatDate(timestamp)} · {comparing && proposed ? planName : "Jadwal awal"}
            </p>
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
