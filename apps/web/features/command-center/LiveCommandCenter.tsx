"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  ArrowUpRight,
  ArrowsClockwise,
  CalendarBlank,
  CloudRain,
  Database,
  GitBranch,
  MapTrifold,
} from "@phosphor-icons/react";
import { Badge, Button, LinkButton } from "@cloudflare/kumo";
import { Wordmark } from "@/components/Wordmark";
import { formatDate, formatTime, type Network, type Plan, type PlanAction } from "@/domain";
import { fetchSession, loginDemo, logoutSession, type SessionInfoResponse } from "@/services/auth";
import {
  fetchCorridors,
  fetchCorridorSnapshot,
  refreshCorridorWeather,
  type CorridorSummaryOut,
} from "@/services/corridors";
import { ApiError } from "@/services/http";
import { draftToPlan, snapshotToNetwork } from "@/services/live-adapter";
import {
  approveDraft,
  fetchDraftDetail,
  fetchDrafts,
  fetchRunDetail,
  openRunStream,
  patchDraft,
  rejectDraft,
  startAgentRun,
  submitGateReadiness,
} from "@/services/runs";
import { createSandboxSession, resetCurrentSandboxSession } from "@/services/sandbox";
import { Workbench } from "../approval/Workbench";
import { CorridorMap } from "../corridor/CorridorMap";
import { Timeline } from "../timeline/Timeline";
import { Inspector, NetworkList } from "./Panels";
import s from "./command.module.css";

const CityMap = dynamic(() => import("../corridor/CityMap"), {
  ssr: false,
  loading: () => <p role="status">Menyiapkan peta…</p>,
});

type BootState = "loading" | "unauth" | "error" | "ready";

export function LiveCommandCenter({ location, hour }: { location?: string; hour?: string }) {
  const [boot, setBoot] = useState<BootState>("loading");
  const [session, setSession] = useState<SessionInfoResponse | null>(null);
  const [bootError, setBootError] = useState<string | null>(null);
  const [demoBusy, setDemoBusy] = useState(false);

  const [corridors, setCorridors] = useState<CorridorSummaryOut[]>([]);
  const [corridorId, setCorridorId] = useState<string>("");
  const [network, setNetwork] = useState<Network | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [trace, setTrace] = useState<string[]>([]);
  const [instruction, setInstruction] = useState(
    "Optimalkan bukaan pintu untuk menjaga kapasitas hilir.",
  );
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [rainfallMultiplier, setRainfallMultiplier] = useState(1.0);
  const [blockedGateIds, setBlockedGateIds] = useState<string[]>([]);

  const [timestamp, setTimestamp] = useState<string>("");
  const [selected, setSelected] = useState(location ?? "hilir");
  const [city, setCity] = useState(false);
  const [panel, setPanel] = useState<"detail" | "plan">("detail");
  const [playing, setPlaying] = useState(false);
  const [proposed, setProposed] = useState(true);

  const streamCloseRef = useRef<(() => void) | null>(null);

  const stopStream = useCallback(() => {
    streamCloseRef.current?.();
    streamCloseRef.current = null;
  }, []);

  useEffect(() => stopStream, [stopStream]);

  const loadCorridorBundle = useCallback(
    async (cid: string, signal?: AbortSignal) => {
      setError(null);
      setNotice(null);
      const snap = await fetchCorridorSnapshot(cid, {}, signal);
      if (signal?.aborted) return;
      const mapped = snapshotToNetwork(snap);
      setNetwork(mapped);
      const peakSlot = mapped.baseline.reduce(
        (a, b) => ((b.rain ?? -1) > (a.rain ?? -1) ? b : a),
        mapped.baseline[0],
      );
      const initialSlot =
        hour != null && mapped.baseline[Number(hour)]
          ? mapped.baseline[Number(hour)]
          : (peakSlot ?? mapped.baseline[0]);
      if (initialSlot) setTimestamp(initialSlot.timestamp);
      if (
        !location ||
        ![...mapped.segments, ...mapped.gates].some((item) => item.id === location)
      ) {
        setSelected(
          mapped.segments.find((z) => z.id === "hilir")?.id ?? mapped.segments[0]?.id ?? "",
        );
      }

      const activeSlug =
        corridors.find((c) => c.corridorId === cid)?.publicSlug ?? snap.corridor.publicSlug;
      const drafts = await fetchDrafts(cid, signal).catch(() => []);
      if (signal?.aborted) return;
      const latest = drafts.find((d) => d.planStatus !== "REJECTED");
      if (latest) {
        setPlan(draftToPlan(latest, mapped.baseline, [], activeSlug));
      } else {
        setPlan(null);
      }
    },
    [corridors, hour, location],
  );

  const init = useCallback(async (signal?: AbortSignal) => {
    setBoot("loading");
    setBootError(null);
    try {
      const active = await fetchSession(signal);
      if (signal?.aborted) return;
      if (!active) {
        setSession(null);
        setBoot("unauth");
        return;
      }
      setSession(active);
      const list = await fetchCorridors(signal);
      if (signal?.aborted) return;
      setCorridors(list.items);
      const firstId = list.items[0]?.corridorId ?? active.user.allowedCorridorIds[0] ?? "";
      setCorridorId(firstId);
      setBoot("ready");
    } catch (err) {
      if (signal?.aborted) return;
      setBootError(
        err instanceof ApiError
          ? err.message
          : "Layanan API tidak dapat dijangkau. Jalankan FastAPI terlebih dahulu.",
      );
      setBoot("error");
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchSession(controller.signal)
      .then(async (active) => {
        if (controller.signal.aborted) return;
        if (!active) {
          setSession(null);
          setBoot("unauth");
          return;
        }
        setSession(active);
        const list = await fetchCorridors(controller.signal);
        if (controller.signal.aborted) return;
        setCorridors(list.items);
        setCorridorId(list.items[0]?.corridorId ?? active.user.allowedCorridorIds[0] ?? "");
        setBoot("ready");
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setBootError(
          err instanceof ApiError
            ? err.message
            : "Layanan API tidak dapat dijangkau. Jalankan FastAPI terlebih dahulu.",
        );
        setBoot("error");
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (boot !== "ready" || !corridorId) return;
    const controller = new AbortController();
    fetchCorridorSnapshot(corridorId, {}, controller.signal)
      .then(async (snap) => {
        if (controller.signal.aborted) return;
        const mapped = snapshotToNetwork(snap);
        setNetwork(mapped);
        const peakSlot = mapped.baseline.reduce(
          (a, b) => ((b.rain ?? -1) > (a.rain ?? -1) ? b : a),
          mapped.baseline[0],
        );
        const initialSlot =
          hour != null && mapped.baseline[Number(hour)]
            ? mapped.baseline[Number(hour)]
            : (peakSlot ?? mapped.baseline[0]);
        if (initialSlot) setTimestamp(initialSlot.timestamp);
        if (
          !location ||
          ![...mapped.segments, ...mapped.gates].some((item) => item.id === location)
        ) {
          setSelected(
            mapped.segments.find((z) => z.id === "hilir")?.id ?? mapped.segments[0]?.id ?? "",
          );
        }
        const activeSlug = snap.corridor.publicSlug;
        const drafts = await fetchDrafts(corridorId, controller.signal).catch(() => []);
        if (controller.signal.aborted) return;
        const latest = drafts.find((d) => d.planStatus !== "REJECTED");
        setPlan(latest ? draftToPlan(latest, mapped.baseline, [], activeSlug) : null);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof ApiError ? err.message : "Gagal memuat snapshot koridor.");
      });
    return () => controller.abort();
  }, [boot, corridorId, hour, location]);

  function handleCorridorChange(nextId: string) {
    // Clear private state immediately when switching corridors (docs/08-SECURITY-OPS.md).
    stopStream();
    setNetwork(null);
    setPlan(null);
    setTrace([]);
    setNotice(null);
    setError(null);
    setPanel("detail");
    setCorridorId(nextId);
  }

  async function handleDemoLogin() {
    setDemoBusy(true);
    setBootError(null);
    try {
      await loginDemo("coord_1");
      await init();
    } catch (err) {
      setBootError(err instanceof ApiError ? err.message : "Gagal memulai sesi demo API.");
      setBoot("error");
    } finally {
      setDemoBusy(false);
    }
  }

  async function handleLogout() {
    stopStream();
    try {
      await logoutSession();
    } catch {
      // Clear local session state even if cookie is already expired or revoked.
    } finally {
      setSession(null);
      setCorridors([]);
      setCorridorId("");
      setNetwork(null);
      setPlan(null);
      setTrace([]);
      setNotice(null);
      setError(null);
      setPanel("detail");
      setBoot("unauth");
    }
  }

  function followRunStream(runId: string, baseNetwork: Network, activeSlug: string) {
    stopStream();
    let createdVersionId: string | null = null;
    const lines: string[] = [];
    const NON_DRAFT_OUTCOMES = new Set([
      "NO_VALID_PLAN",
      "DATA_UNAVAILABLE",
      "BUDGET_EXHAUSTED",
      "PROVIDER_UNAVAILABLE",
      "NEEDS_CLARIFICATION",
      "REFUSED",
      "MODEL_EXECUTION_FAILED",
    ]);
    setTrace([]);
    setPlan({
      version: 1,
      revision: 1,
      status: "running",
      proposed: [],
      ready: [],
      blocked: null,
      locked: [],
      trace: [],
      issue: null,
      live: true,
      runId,
      publicSlug: activeSlug,
    });
    setPanel("plan");

    streamCloseRef.current = openRunStream(runId, {
      onEvent(event) {
        const line = event.summary ?? `${event.eventType} (${event.status ?? "OK"})`;
        lines.push(line);
        setTrace([...lines]);
        setPlan((prev) =>
          prev && prev.status === "running" ? { ...prev, trace: [...lines] } : prev,
        );
      },
      onGap() {
        fetchRunDetail(runId)
          .then((detail) => {
            if (!detail.trace.length) return;
            const synced = detail.trace.map(
              (ev) => ev.summary ?? `${ev.eventType} (${ev.status ?? "OK"})`,
            );
            lines.length = 0;
            lines.push(...synced);
            setTrace([...lines]);
          })
          .catch(() => {});
      },
      onDraftCreated(versionId) {
        createdVersionId = versionId;
      },
      onTerminal(event) {
        setBusy(false);
        streamCloseRef.current = null;
        if (createdVersionId) {
          fetchDraftDetail(createdVersionId)
            .then((draft) => {
              setPlan(draftToPlan(draft, baseNetwork.baseline, [...lines], activeSlug));
              setProposed(true);
              setPanel("plan");
            })
            .catch((err) => {
              setPlan(null);
              setError(err instanceof ApiError ? err.message : "Gagal memuat draf hasil agen.");
            });
          return;
        }
        const outcome = typeof event.data?.outcome === "string" ? event.data.outcome : null;
        const reason = typeof event.data?.reason === "string" ? event.data.reason : null;
        if (event.eventType === "run_failed" || (outcome && NON_DRAFT_OUTCOMES.has(outcome))) {
          setPlan(null);
          setPanel("detail");
          const detail = reason ? ` (${reason})` : "";
          setError(
            outcome === "NO_VALID_PLAN"
              ? `Agen tidak dapat menyusun jadwal yang layak${detail}. Tidak ada draf tidak aman yang diterbitkan.`
              : outcome === "DATA_UNAVAILABLE"
                ? `Data prakiraan atau jaringan belum mencukupi${detail}. Optimasi ditahan.`
                : `Proses agen berhenti dengan status ${outcome ?? "FAILED"}${detail}. ${event.summary ?? "Tidak ada draf baru yang dibuat."}`,
          );
          return;
        }
        fetchRunDetail(runId)
          .then(async (detail) => {
            if (detail.draftVersionId) {
              const draft = await fetchDraftDetail(detail.draftVersionId);
              setPlan(draftToPlan(draft, baseNetwork.baseline, [...lines], activeSlug));
              setProposed(true);
              setPanel("plan");
            } else {
              setPlan(null);
              setPanel("detail");
              setError(
                detail.reason ?? event.summary ?? "Proses selesai tanpa menghasilkan draf baru.",
              );
            }
          })
          .catch(() => {
            setPlan(null);
            setPanel("detail");
            setError(event.summary ?? "Proses selesai tanpa draf yang dapat dimuat.");
          });
      },
      onError() {
        setBusy(false);
        setError("Koneksi SSE terputus. Muat ulang untuk menyinkronkan status proses.");
      },
    });
  }

  async function handleStartRun() {
    if (!corridorId || !network) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    const activeSlug =
      corridors.find((c) => c.corridorId === corridorId)?.publicSlug ?? "tukad-badung-gajah-mada";
    try {
      const accepted = await startAgentRun({
        corridorId,
        instruction: instruction.trim() || "Optimalkan bukaan pintu untuk menjaga kapasitas hilir.",
        idempotencyKey: crypto.randomUUID(),
        ...(session?.mode === "SANDBOX"
          ? { sandboxScenario: { rainfallMultiplier, blockedGateIds } }
          : {}),
      });
      followRunStream(accepted.runId, network, activeSlug);
    } catch (err) {
      setBusy(false);
      setError(err instanceof ApiError ? err.message : "Gagal memicu orkestrator agen.");
    }
  }

  async function handleEnterSandbox() {
    if (!corridorId) return;
    stopStream();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await createSandboxSession({ corridorId, scenarioKey: "crisis-sim" });
      setPlan(null);
      setTrace([]);
      setRainfallMultiplier(1.0);
      setBlockedGateIds([]);
      setPanel("detail");
      await init();
      setNotice("Mode SANDBOX aktif. Perubahan dan reset terisolasi dari data operasional.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal membuat sesi Sandbox.");
    } finally {
      setBusy(false);
    }
  }

  async function handleResetSandbox() {
    if (!corridorId) return;
    stopStream();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await resetCurrentSandboxSession({ idempotencyKey: crypto.randomUUID() });
      setPlan(null);
      setTrace([]);
      setRainfallMultiplier(1.0);
      setBlockedGateIds([]);
      setPanel("detail");
      await loadCorridorBundle(corridorId);
      setNotice(`Sandbox direset (reset ke-${res.resetCount}). Data operasional tetap utuh.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal mereset sesi Sandbox.");
    } finally {
      setBusy(false);
    }
  }

  function toggleBlockedGate(gateId: string) {
    setBlockedGateIds((prev) =>
      prev.includes(gateId) ? prev.filter((id) => id !== gateId) : [...prev, gateId],
    );
  }

  async function handleRefreshWeather() {
    if (!corridorId) return;
    setBusy(true);
    setError(null);
    try {
      await refreshCorridorWeather(corridorId);
      await loadCorridorBundle(corridorId);
      setNotice("Prakiraan cuaca diperbarui dari server.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal memperbarui prakiraan cuaca.");
    } finally {
      setBusy(false);
    }
  }

  async function handleAction(action: PlanAction) {
    if (!network || !plan?.versionId) return;
    setError(null);
    setNotice(null);

    if (action.type === "reset") {
      setPlan(null);
      setTrace([]);
      setPanel("detail");
      return;
    }

    const activeSlug =
      corridors.find((c) => c.corridorId === corridorId)?.publicSlug ?? "tukad-badung-gajah-mada";

    try {
      if (action.type === "edit") {
        setBusy(true);
        const updated = await patchDraft(plan.versionId, {
          expectedRevision: plan.revision,
          changes: [
            {
              gateId: action.gateId,
              slotStart: action.timestamp,
              openingPct: action.opening,
              isLocked: action.locked,
            },
          ],
        });
        setPlan(draftToPlan(updated, network.baseline, trace, activeSlug));
        return;
      }

      if (action.type === "approve") {
        if (!plan.candidateHash) return;
        setBusy(true);
        const approved = await approveDraft(plan.versionId, {
          expectedRevision: plan.revision,
          candidateHash: plan.candidateHash,
          idempotencyKey: crypto.randomUUID(),
        });
        setPlan(draftToPlan(approved, network.baseline, trace, activeSlug));
        setNotice("Draf disetujui. Menunggu konfirmasi kesiapan pintu.");
        return;
      }

      if (action.type === "reject") {
        setBusy(true);
        await rejectDraft(plan.versionId, { expectedRevision: plan.revision });
        setPlan(null);
        setPanel("detail");
        setNotice("Draf ditolak tanpa mengubah publikasi aktif.");
        return;
      }

      if (action.type === "ready" || action.type === "block") {
        setBusy(true);
        const res = await submitGateReadiness(plan.versionId, {
          gateId: action.gateId,
          state: action.type === "ready" ? "READY" : "BLOCKED",
          issueType: action.type === "block" ? "PHYSICAL_BLOCKAGE" : null,
          idempotencyKey: crypto.randomUUID(),
        });
        if (action.type === "block" && res.replanRunId) {
          setNotice(
            `Hambatan ${action.gateId} tercatat. Menyusun rencana pengganti (${res.replanRunId})…`,
          );
          followRunStream(res.replanRunId, network, activeSlug);
          return;
        }
        setPlan(draftToPlan(res.draft, network.baseline, trace, activeSlug));
        if (res.finalized) {
          if (session?.mode === "DEMO") {
            setNotice(
              "Seluruh pintu siap. Jadwal FINAL tersimpan terisolasi pada sesi demo ini (rute QR publik menjaga jadwal operasional atau baseline demo).",
            );
          } else if (res.published) {
            setNotice("Seluruh pintu siap. Jadwal FINAL telah dipublikasikan secara atomik.");
          } else {
            setNotice(
              "Seluruh pintu siap. Jadwal FINAL tersimpan (mode SANDBOX tidak memublikasikan).",
            );
          }
        }
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === "REVISION_CONFLICT") {
        setError(`${err.message} Memuat ulang revisi terbaru…`);
        const latest = await fetchDraftDetail(plan.versionId).catch(() => null);
        if (latest) setPlan(draftToPlan(latest, network.baseline, trace, activeSlug));
      } else {
        setError(err instanceof ApiError ? err.message : "Aksi server gagal dijalankan.");
      }
    } finally {
      setBusy(false);
    }
  }

  const comparing = Boolean(
    plan && plan.proposed.length > 0 && plan.status !== "replanning" && plan.status !== "running",
  );
  const slots = useMemo(
    () => (comparing && proposed && plan ? plan.proposed : (network?.baseline ?? [])),
    [comparing, proposed, plan, network],
  );
  const idx = Math.max(
    0,
    slots.findIndex((item) => item.timestamp === timestamp),
  );

  useEffect(() => {
    if (!playing || slots.length === 0) return;
    const pause = () => setPlaying(false);
    const timer = window.setTimeout(() => {
      const next = slots[idx + 1];
      if (next) setTimestamp(next.timestamp);
      if (idx >= slots.length - 2) pause();
    }, 1000);
    document.addEventListener("visibilitychange", pause);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", pause);
    };
  }, [idx, playing, slots]);

  if (boot === "loading") {
    return (
      <main className={s.fallback}>
        <Wordmark />
        <h1 role="status">Memeriksa sesi API…</h1>
      </main>
    );
  }

  if (boot === "unauth" || boot === "error") {
    return (
      <main className={s.fallback}>
        <Wordmark />
        <h1>{boot === "unauth" ? "Masuk untuk mode API nyata" : "Layanan API belum siap"}</h1>
        {bootError && <p role="alert">{bootError}</p>}
        <div className={s.liveActions}>
          <Button variant="primary" loading={demoBusy} onClick={() => void handleDemoLogin()}>
            {demoBusy ? "Memproses…" : "Masuk Mode Demo (Koordinator 1)"}
          </Button>
          <LinkButton href="/command-center" variant="secondary">
            Kembali ke simulasi lokal
          </LinkButton>
        </div>
      </main>
    );
  }

  if (!network) {
    return (
      <main className={s.fallback}>
        <Wordmark />
        <h1 role="status">{error ?? "Memuat snapshot koridor…"}</h1>
        {error && <button onClick={() => void init()}>Coba lagi</button>}
      </main>
    );
  }

  const slot = slots[idx] ?? network.baseline[0];
  const planName =
    plan?.status === "final"
      ? "Jadwal final"
      : plan?.status === "pending"
        ? "Disetujui"
        : "Usulan AI";
  const gate = network.gates.find((g) => g.id === selected);
  const segment = network.segments.find((z) => z.id === (gate?.segmentId ?? selected)) ??
    network.segments[0] ?? {
      id: "unknown",
      name: "Koridor",
      capacity: null,
      description: "",
    };
  const activeSlug =
    corridors.find((c) => c.corridorId === corridorId)?.publicSlug ?? "tukad-badung-gajah-mada";
  const MapView = city ? CityMap : CorridorMap;

  return (
    <div className={s.shell} data-view="peta" data-left="true" data-right="true">
      <header className={s.header}>
        <Link href="/" className={s.brandLink} aria-label="Beranda Subakti">
          <Wordmark />
        </Link>
        <span className={s.crumbSep} aria-hidden="true">
          /
        </span>
        <label className="sr-only" htmlFor="live-corridor-select">
          Pilih koridor aktif
        </label>
        <select
          id="live-corridor-select"
          className={s.areaSelect}
          value={corridorId}
          onChange={(e) => handleCorridorChange(e.target.value)}
        >
          {corridors.length > 0 ? (
            corridors.map((c) => (
              <option key={c.corridorId} value={c.corridorId}>
                {c.name}
              </option>
            ))
          ) : (
            <option value={corridorId}>{network.name}</option>
          )}
        </select>
        <div className={s.headerActions}>
          {session?.mode !== "SANDBOX" && session?.user.role === "COORDINATOR" && (
            <Button
              variant="ghost"
              size="sm"
              className={s.pub}
              disabled={busy}
              onClick={() => void handleEnterSandbox()}
            >
              Mode Sandbox
            </Button>
          )}
          <LinkButton variant="ghost" size="sm" href="/command-center" className={s.pub}>
            Simulasi
          </LinkButton>
          <LinkButton variant="ghost" size="sm" href="/master-data" className={s.pub}>
            Master data
          </LinkButton>
          <a
            className={s.ghostAnchor}
            href={`/status/${encodeURIComponent(activeSlug)}`}
            target="_blank"
            rel="noopener"
          >
            Status publik <ArrowUpRight size={13} aria-hidden="true" />
          </a>
          <Button variant="ghost" size="sm" onClick={() => void handleLogout()}>
            Keluar
          </Button>
        </div>
      </header>
      <div className={s.context}>
        <h1>{gate ? `${gate.id} · ${gate.name}` : segment.name}</h1>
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
            Hujan hulu <strong>{slot?.rain == null ? "—" : `${slot.rain} mm/jam`}</strong>
          </span>
          <span>
            <CalendarBlank size={14} aria-hidden="true" />
            {slot ? `${formatDate(slot.timestamp)} ${formatTime(slot.timestamp)} WITA` : "—"}
          </span>
        </div>
      </div>
      <main id="pusat" className={s.workspace}>
        <aside className={s.operations} aria-label="Operasi">
          <section className={s.focusCard}>
            <div className={s.focusTop}>
              <h2 className={s.focusLabel}>Orkestrator Agen AI</h2>
              {session?.mode && (
                <Badge variant={session.mode === "SANDBOX" ? "warning" : "teal-subtle"}>
                  {session.mode}
                </Badge>
              )}
            </div>
            <label htmlFor="live-instruction" className="sr-only">
              Instruksi koordinator
            </label>
            <textarea
              id="live-instruction"
              className={s.liveInstruction}
              rows={2}
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
            />
            {session?.mode === "SANDBOX" && (
              <div className={s.sandboxBox} aria-label="Simulasi Krisis Sandbox">
                <span className={s.sandboxTitle}>Simulasi Krisis Sandbox</span>
                <label className="sr-only" htmlFor="sandbox-rainfall">
                  Pengali curah hujan
                </label>
                <select
                  id="sandbox-rainfall"
                  className={s.sandboxSelect}
                  value={rainfallMultiplier}
                  onChange={(e) => setRainfallMultiplier(Number(e.target.value))}
                >
                  <option value={1}>1.0× (Normal)</option>
                  <option value={1.5}>1.5× (Hujan Ekstrem)</option>
                  <option value={2}>2.0× (Siaga Tinggi)</option>
                  <option value={3}>3.0× (Uji Infeasible)</option>
                </select>
                <div className={s.sandboxChecks}>
                  {network.gates.map((g) => (
                    <label key={g.id} className={s.sandboxCheck}>
                      <input
                        type="checkbox"
                        checked={blockedGateIds.includes(g.id)}
                        onChange={() => toggleBlockedGate(g.id)}
                      />
                      {g.id} terhambat
                    </label>
                  ))}
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={busy}
                  onClick={() => void handleResetSandbox()}
                  className={s.fullBtn}
                >
                  Reset Sandbox
                </Button>
              </div>
            )}
            <Button
              variant="primary"
              loading={busy}
              onClick={() => void handleStartRun()}
              className={s.fullBtn}
            >
              {busy ? "Memproses…" : "Susun rencana AI"}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              disabled={busy}
              icon={<ArrowsClockwise size={14} aria-hidden="true" />}
              onClick={() => void handleRefreshWeather()}
              className={s.ghostAction}
            >
              Perbarui cuaca
            </Button>
            {notice && (
              <p role="status" className={s.liveNotice}>
                {notice}
              </p>
            )}
            {error && (
              <p role="alert" className={s.liveError}>
                {error}
              </p>
            )}
            {trace.length > 0 && (
              <ol aria-label="Jejak SSE langsung" className={s.liveTrace}>
                {trace.map((line, i) => (
                  <li key={i}>{line}</li>
                ))}
              </ol>
            )}
          </section>
          <NetworkList
            network={network}
            selected={selected}
            segment={segment}
            slot={slot}
            onSelect={(id) => {
              setSelected(id);
              setPanel("detail");
            }}
          />
        </aside>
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
            network={network}
            slot={slot}
            selected={selected}
            onSelect={(id) => {
              setSelected(id);
              setPanel("detail");
            }}
            expanded={false}
            onExpand={() => {}}
          />
          {slots.length > 0 && (
            <Timeline
              baseline={comparing && proposed ? network.baseline : undefined}
              slots={slots}
              selected={idx}
              segment={segment}
              playing={playing}
              onSeek={(i) => {
                setPlaying(false);
                setTimestamp(slots[i].timestamp);
              }}
              onPlay={() => {
                if (idx >= slots.length - 1) setTimestamp(slots[0].timestamp);
                setPlaying(!playing);
              }}
            />
          )}
        </div>
        <aside className={s.decision} aria-label="Rincian dan keputusan">
          {plan && (
            <div className={s.panelTabs} data-active={panel === "plan" ? "1" : "0"}>
              <button
                type="button"
                aria-pressed={panel === "detail"}
                onClick={() => setPanel("detail")}
              >
                Detail lokasi
              </button>
              <button
                type="button"
                aria-pressed={panel === "plan"}
                onClick={() => setPanel("plan")}
              >
                Rencana
              </button>
            </div>
          )}
          <div
            className={s.panelMotion}
            key={plan && panel === "plan" ? "plan" : "detail-" + selected}
          >
            {plan && panel === "plan" ? (
              <Workbench
                segment={segment}
                network={network}
                plan={plan}
                timestamp={slot.timestamp}
                onInspect={(i) => {
                  setTimestamp(slots[i].timestamp);
                  setSelected("hilir");
                }}
                onAction={(a) => void handleAction(a)}
                onPause={() => setPlaying(false)}
              />
            ) : (
              <Inspector
                network={network}
                selected={selected}
                segment={segment}
                slot={slot}
                onSelect={setSelected}
                onSchedule={() => setPanel("plan")}
                onInfo={() => {}}
              />
            )}
          </div>
        </aside>
      </main>
      <footer className={s.footer}>
        <span>
          <Database size={12} aria-hidden="true" />
          {network.source} · {network.version}
        </span>
        <span>Sumber server terverifikasi · Bukan peringatan resmi</span>
      </footer>
    </div>
  );
}
