"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  ArrowsClockwise,
  CheckCircle,
  Info,
  MagnifyingGlass,
  MapPin,
  SignOut,
  Warning,
} from "@phosphor-icons/react";
import { Badge, Banner, Button, Empty, LayerCard, Table, Tabs } from "@cloudflare/kumo";
import { Wordmark } from "@/components/Wordmark";
import {
  fetchSession,
  loginDemo,
  loginPassword,
  logoutSession,
  type DemoPersona,
  type SessionInfoResponse,
} from "@/services/auth";
import { isParcelMaxDemandMissing } from "@/services/corridors";
import { ApiError } from "@/services/http";
import {
  fetchAuditEvents,
  fetchCorridorMaster,
  type AuditEventOut,
  type CorridorMasterResponse,
  type GateCondition,
  type OverlapStatus,
  type ParcelPhase,
} from "@/services/master";
import { EditModal, type EditSuccess, type EditTarget } from "./EditModal";
import s from "./master.module.css";

type TabId = "zones" | "gates" | "parcels" | "clusters" | "audit";

const DEMO_PERSONAS: { id: DemoPersona; label: string; scope: string }[] = [
  { id: "coord_1", label: "Koordinator 1 · coord_1", scope: "Baca & ubah master koridor" },
  { id: "coord_2", label: "Koordinator 2 · coord_2", scope: "Uji konflik versi bersama" },
  { id: "gate_t01", label: "Penjaga T-01 · gate_t01", scope: "Baca khusus pintu T-01" },
  { id: "gate_t04", label: "Penjaga T-04 · gate_t04", scope: "Baca khusus pintu T-04" },
];

const ZONE_TYPE_LABELS: Record<string, string> = {
  UPSTREAM_INFLOW: "Hulu / sumber masuk",
  IRRIGATION_CHANNEL: "Saluran irigasi",
  MAIN_CHANNEL: "Saluran induk",
  RETENTION_BASIN: "Kolam retensi",
  DOWNSTREAM_DRAINAGE: "Drainase hilir",
};

const GATE_CONDITION_LABELS: Record<GateCondition, string> = {
  OPERATIONAL: "Operasional",
  BLOCKED: "Tersumbat",
  MAINTENANCE: "Perawatan",
};

const PARCEL_PHASE_LABELS: Record<ParcelPhase, string> = {
  PERSEMAIAN: "Persemaian",
  VEGETATIF: "Vegetatif",
  GENERATIF: "Generatif",
  PANEN: "Panen",
  BERA: "Bera",
};

const OVERLAP_LABELS: Record<OverlapStatus, string> = {
  DISJOINT_VERIFIED: "Tidak tumpang tindih",
  UNKNOWN: "Belum diketahui",
};

const UNIT_BASIS_LABELS: Record<string, string> = {
  SYNTHETIC_MODEL: "Model sintetis",
  PHYSICAL_CALIBRATED: "Terkalibrasi fisik",
};

const ROLE_LABELS: Record<string, string> = {
  COORDINATOR: "Koordinator",
  GATEKEEPER: "Penjaga pintu",
};

const OUTCOME_LABELS: Record<string, string> = {
  ALLOWED: "Diizinkan",
  DENIED: "Ditolak",
  CONFLICT: "Konflik",
  ERROR: "Galat",
};

const witaFormatter = new Intl.DateTimeFormat("id-ID", {
  timeZone: "Asia/Makassar",
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

function formatWita(iso: string | null) {
  if (!iso) return null;
  const parsed = Date.parse(iso);
  if (!Number.isFinite(parsed)) return iso;
  return `${witaFormatter.format(parsed).replace(".", ":")} WITA`;
}

function renderVal(value: number | string | null | undefined, suffix = "") {
  if (value == null || value === "") {
    return <span className={s.missing}>Belum tersedia</span>;
  }
  return `${value}${suffix}`;
}

export function MasterDataWorkspace() {
  const [session, setSession] = useState<SessionInfoResponse | null>(null);
  const [booting, setBooting] = useState(true);
  const [authError, setAuthError] = useState<ApiError | string | null>(null);
  const [authBusy, setAuthBusy] = useState(false);

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const [corridorId, setCorridorId] = useState<string>("");
  const [master, setMaster] = useState<CorridorMasterResponse | null>(null);
  const [auditItems, setAuditItems] = useState<AuditEventOut[] | null>(null);
  const [dataLoading, setDataLoading] = useState(false);
  const [dataError, setDataError] = useState<ApiError | string | null>(null);
  const [successNote, setSuccessNote] = useState<EditSuccess | null>(null);

  const [tab, setTab] = useState<TabId>("zones");
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<EditTarget | null>(null);

  const handleUnauthorized = useCallback((message: string) => {
    setSession(null);
    setMaster(null);
    setAuditItems(null);
    setEditing(null);
    setAuthError(message);
  }, []);

  const checkSession = useCallback(async (signal?: AbortSignal) => {
    setBooting(true);
    setAuthError(null);
    try {
      const active = await fetchSession(signal);
      if (signal?.aborted) return;
      setSession(active);
      setCorridorId(active?.user.allowedCorridorIds[0] ?? "");
    } catch (err) {
      if (signal?.aborted) return;
      setSession(null);
      setAuthError(err instanceof ApiError ? err : "Gagal memeriksa sesi.");
    } finally {
      if (!signal?.aborted) setBooting(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchSession(controller.signal)
      .then((active) => {
        if (controller.signal.aborted) return;
        setSession(active);
        setCorridorId(active?.user.allowedCorridorIds[0] ?? "");
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setSession(null);
        setAuthError(err instanceof ApiError ? err : "Gagal memeriksa sesi.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setBooting(false);
      });
    return () => controller.abort();
  }, []);

  const loadMaster = useCallback(
    async (targetCorridor: string, signal?: AbortSignal) => {
      if (!targetCorridor) return;
      setDataLoading(true);
      setDataError(null);
      try {
        const result = await fetchCorridorMaster(targetCorridor, signal);
        if (signal?.aborted) return;
        setMaster(result);
      } catch (err) {
        if (signal?.aborted) return;
        if (err instanceof ApiError && err.status === 401) {
          handleUnauthorized(err.message);
          return;
        }
        setDataError(err instanceof ApiError ? err : "Gagal memuat data master.");
      } finally {
        if (!signal?.aborted) setDataLoading(false);
      }
    },
    [handleUnauthorized],
  );

  const loadAudit = useCallback(
    async (targetCorridor: string, signal?: AbortSignal) => {
      if (!targetCorridor || session?.user.role !== "COORDINATOR") return;
      try {
        const result = await fetchAuditEvents(targetCorridor, signal);
        if (signal?.aborted) return;
        setAuditItems(result.items);
      } catch (err) {
        if (signal?.aborted) return;
        if (err instanceof ApiError && err.status === 401) {
          handleUnauthorized(err.message);
          return;
        }
        setAuditItems([]);
      }
    },
    [handleUnauthorized, session?.user.role],
  );

  useEffect(() => {
    if (!session || !corridorId) return;
    const controller = new AbortController();
    fetchCorridorMaster(corridorId, controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return;
        setMaster(result);
        setDataError(null);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        if (err instanceof ApiError && err.status === 401) {
          handleUnauthorized(err.message);
          return;
        }
        setDataError(err instanceof ApiError ? err : "Gagal memuat data master.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setDataLoading(false);
      });
    if (tab === "audit" && session.user.role === "COORDINATOR") {
      fetchAuditEvents(corridorId, controller.signal)
        .then((result) => {
          if (controller.signal.aborted) return;
          setAuditItems(result.items);
        })
        .catch((err) => {
          if (controller.signal.aborted) return;
          if (err instanceof ApiError && err.status === 401) {
            handleUnauthorized(err.message);
            return;
          }
          setAuditItems([]);
        });
    }
    return () => controller.abort();
  }, [session, corridorId, tab, handleUnauthorized]);

  async function handleDemoLogin(persona: DemoPersona) {
    setAuthBusy(true);
    setAuthError(null);
    setSuccessNote(null);
    try {
      const active = await loginDemo(persona);
      setSession(active);
      setCorridorId(active.user.allowedCorridorIds[0] ?? "");
      setTab("zones");
      setAuditItems(null);
    } catch (err) {
      setAuthError(err instanceof ApiError ? err : "Gagal memulai sesi demo.");
    } finally {
      setAuthBusy(false);
    }
  }

  async function handlePasswordLogin(event: FormEvent) {
    event.preventDefault();
    if (!username.trim() || !password) return;
    setAuthBusy(true);
    setAuthError(null);
    setSuccessNote(null);
    try {
      const active = await loginPassword(username.trim(), password);
      setSession(active);
      setCorridorId(active.user.allowedCorridorIds[0] ?? "");
      setPassword("");
      setTab("zones");
      setAuditItems(null);
    } catch (err) {
      setAuthError(err instanceof ApiError ? err : "Gagal masuk.");
    } finally {
      setAuthBusy(false);
    }
  }

  async function handleLogout() {
    setAuthBusy(true);
    try {
      await logoutSession();
    } catch {
      // Clear local session view even if cookie is already expired/revoked.
    } finally {
      setSession(null);
      setMaster(null);
      setAuditItems(null);
      setEditing(null);
      setSuccessNote(null);
      setDataError(null);
      setAuthError(null);
      setAuthBusy(false);
    }
  }

  function handleSaved(result: EditSuccess) {
    setEditing(null);
    setSuccessNote(result);
    setMaster((prev) => {
      if (!prev) return prev;
      const next: CorridorMasterResponse = {
        ...prev,
        masterVersion: result.masterVersion,
        updatedAt: result.updatedAt,
        impactedDraftCount: result.impact.affectedDraftCount,
      };
      if (result.target.kind === "zone") {
        const updated = result.target.item;
        next.zones = prev.zones.map((z) => (z.id === updated.id ? updated : z));
      } else if (result.target.kind === "gate") {
        const updated = result.target.item;
        next.gates = prev.gates.map((g) => (g.id === updated.id ? updated : g));
      } else if (result.target.kind === "parcel") {
        const updated = result.target.item;
        next.parcels = prev.parcels.map((p) => (p.id === updated.id ? updated : p));
      } else {
        const updated = result.target.item;
        next.economicClusters = prev.economicClusters.map((c) =>
          c.id === updated.id ? updated : c,
        );
      }
      return next;
    });
    if (tab === "audit") void loadAudit(corridorId);
    else setAuditItems(null);
  }

  const isCoordinator = session?.user.role === "COORDINATOR";
  const needle = query.trim().toLowerCase();

  const filteredZones = useMemo(
    () =>
      (master?.zones ?? []).filter(
        (z) =>
          !needle ||
          z.id.toLowerCase().includes(needle) ||
          z.name.toLowerCase().includes(needle) ||
          (ZONE_TYPE_LABELS[z.zoneType] ?? z.zoneType).toLowerCase().includes(needle),
      ),
    [master?.zones, needle],
  );

  const filteredGates = useMemo(
    () =>
      (master?.gates ?? []).filter(
        (g) =>
          !needle ||
          g.id.toLowerCase().includes(needle) ||
          g.name.toLowerCase().includes(needle) ||
          g.fromZoneId.toLowerCase().includes(needle) ||
          g.toZoneId.toLowerCase().includes(needle),
      ),
    [master?.gates, needle],
  );

  const filteredParcels = useMemo(
    () =>
      (master?.parcels ?? []).filter(
        (p) =>
          !needle ||
          p.id.toLowerCase().includes(needle) ||
          p.name.toLowerCase().includes(needle) ||
          p.supplyGateId.toLowerCase().includes(needle) ||
          p.zoneId.toLowerCase().includes(needle),
      ),
    [master?.parcels, needle],
  );

  const filteredClusters = useMemo(
    () =>
      (master?.economicClusters ?? []).filter(
        (c) =>
          !needle ||
          c.id.toLowerCase().includes(needle) ||
          c.name.toLowerCase().includes(needle) ||
          c.zoneId.toLowerCase().includes(needle),
      ),
    [master?.economicClusters, needle],
  );

  const filteredAudit = useMemo(
    () =>
      (auditItems ?? []).filter(
        (a) =>
          !needle ||
          a.action.toLowerCase().includes(needle) ||
          a.targetId.toLowerCase().includes(needle) ||
          a.actorRole.toLowerCase().includes(needle),
      ),
    [auditItems, needle],
  );

  const apiUnavailable = authError instanceof ApiError && authError.code === "API_UNAVAILABLE";

  return (
    <div className={s.shell}>
      <header className={s.header}>
        <Link href="/" className={s.brand} aria-label="Beranda Subakti">
          <Wordmark />
        </Link>
        <nav className={s.nav} aria-label="Navigasi utama">
          <Link href="/bali">
            <MapPin size={15} aria-hidden="true" />
            Wilayah
          </Link>
          <Link href="/command-center">Pusat kendali</Link>
          <Link href="/master-data" aria-current="page">
            Master data
          </Link>
        </nav>
        {session && (
          <div className={s.session}>
            <span className={s.sessionName}>
              {session.user.displayName} · {ROLE_LABELS[session.user.role] ?? session.user.role}
            </span>
            <Button
              variant="ghost"
              size="sm"
              disabled={authBusy}
              onClick={handleLogout}
              icon={<SignOut size={14} aria-hidden="true" />}
            >
              Keluar
            </Button>
          </div>
        )}
      </header>

      <main className={s.main}>
        {booting ? (
          <p className={s.loading} role="status">
            Memeriksa sesi…
          </p>
        ) : !session ? (
          <>
            <h1 className={s.pageTitle}>Master data</h1>
            <p className={s.lead}>Kapasitas zona, kondisi temuku, dan petak sawah koridor.</p>

            {authError && (
              <div role="alert" className={s.bannerWrap}>
                <Banner
                  variant={apiUnavailable ? "alert" : "error"}
                  icon={<Warning size={16} weight="fill" aria-hidden="true" />}
                  title={typeof authError === "string" ? authError : authError.message}
                  description={
                    apiUnavailable ? (
                      <>
                        Simulasi tetap tersedia di <Link href="/command-center">Pusat kendali</Link>
                        . Halaman ini tidak memakai fallback mock.
                      </>
                    ) : undefined
                  }
                  action={
                    apiUnavailable ? (
                      <Button
                        variant="secondary"
                        size="sm"
                        icon={<ArrowsClockwise size={14} aria-hidden="true" />}
                        onClick={() => void checkSession()}
                      >
                        Coba lagi
                      </Button>
                    ) : undefined
                  }
                />
              </div>
            )}

            <div className={s.authLayout}>
              <section className={s.authCard} aria-labelledby="demo-heading">
                <h2 id="demo-heading">Akses demo 1-klik</h2>
                <p className={s.sectionNote}>Ruang database terisolasi per sesi pengunjung.</p>
                <div className={s.personaGrid}>
                  {DEMO_PERSONAS.map((persona) => (
                    <button
                      key={persona.id}
                      type="button"
                      className={s.personaButton}
                      disabled={authBusy}
                      onClick={() => void handleDemoLogin(persona.id)}
                    >
                      <strong>{persona.label}</strong>
                      <span>{persona.scope}</span>
                    </button>
                  ))}
                </div>
              </section>

              <section className={s.authCard} aria-labelledby="login-heading">
                <h2 id="login-heading">Masuk akun operasional</h2>
                <p className={s.sectionNote}>Gunakan akun koordinator atau penjaga pintu.</p>
                <form className={s.form} onSubmit={handlePasswordLogin}>
                  <div className={s.field}>
                    <label htmlFor="login-username">Nama pengguna</label>
                    <input
                      id="login-username"
                      className={s.input}
                      autoComplete="username"
                      required
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                    />
                  </div>
                  <div className={s.field}>
                    <label htmlFor="login-password">Kata sandi</label>
                    <input
                      id="login-password"
                      className={s.input}
                      type="password"
                      autoComplete="current-password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                    />
                  </div>
                  <Button
                    type="submit"
                    variant="primary"
                    loading={authBusy}
                    disabled={authBusy || !username.trim() || !password}
                    className={s.fullBtn}
                  >
                    {authBusy ? "Memproses…" : "Masuk"}
                  </Button>
                </form>
              </section>
            </div>
          </>
        ) : (
          <>
            <div className={s.corridorHeader}>
              <div>
                <h1 className={s.pageTitle}>{master ? master.name : "Memuat koridor…"}</h1>
                {master && (
                  <div className={s.metaRow}>
                    <span className={s.metaMono}>Versi master v{master.masterVersion}</span>
                    <span>
                      Diperbarui:{" "}
                      {formatWita(master.updatedAt) ?? <span className={s.missing}>Belum ada</span>}
                    </span>
                    {master.impactedDraftCount > 0 && (
                      <Badge variant="warning">{master.impactedDraftCount} draf terdampak</Badge>
                    )}
                  </div>
                )}
              </div>

              <div className={s.headerActions}>
                {session.user.allowedCorridorIds.length > 1 && (
                  <label className="sr-only" htmlFor="corridor-select">
                    Pilih koridor
                  </label>
                )}
                {session.user.allowedCorridorIds.length > 1 && (
                  <select
                    id="corridor-select"
                    className={s.select}
                    value={corridorId}
                    onChange={(e) => {
                      setMaster(null);
                      setAuditItems(null);
                      setEditing(null);
                      setSuccessNote(null);
                      setDataError(null);
                      setCorridorId(e.target.value);
                    }}
                  >
                    {session.user.allowedCorridorIds.map((id) => (
                      <option key={id} value={id}>
                        {id}
                      </option>
                    ))}
                  </select>
                )}
                <Button
                  variant="secondary"
                  size="sm"
                  loading={dataLoading}
                  icon={<ArrowsClockwise size={14} aria-hidden="true" />}
                  onClick={() => {
                    void loadMaster(corridorId);
                    if (tab === "audit") void loadAudit(corridorId);
                  }}
                >
                  Muat ulang
                </Button>
              </div>
            </div>

            {!isCoordinator && (
              <div role="status" className={s.bannerWrap}>
                <Banner
                  variant="default"
                  icon={<Info size={16} weight="fill" aria-hidden="true" />}
                  title="Akses baca terbatas untuk Penjaga pintu."
                  description={`Disaring untuk pintu tugas ${session.user.assignedGateId ?? "Belum ditentukan"}.`}
                />
              </div>
            )}

            {successNote && (
              <div role="status" className={s.bannerWrap}>
                <Banner
                  variant="secondary"
                  icon={<CheckCircle size={16} weight="fill" aria-hidden="true" />}
                  title={`${successNote.label} diperbarui ke versi v${successNote.masterVersion}.`}
                  description={
                    <>
                      ID audit: <span className={s.codeMono}>{successNote.auditEventId}</span>.{" "}
                      {successNote.impact.requiresRevalidation
                        ? `${successNote.impact.affectedDraftCount} draf memerlukan validasi ulang.`
                        : "Belum ada draf terdampak."}
                    </>
                  }
                  action={
                    <Button variant="ghost" size="sm" onClick={() => setSuccessNote(null)}>
                      Tutup
                    </Button>
                  }
                />
              </div>
            )}

            {dataError && (
              <div role="alert" className={s.bannerWrap}>
                <Banner
                  variant="error"
                  icon={<Warning size={16} weight="fill" aria-hidden="true" />}
                  title={typeof dataError === "string" ? dataError : dataError.message}
                  action={
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => void loadMaster(corridorId)}
                    >
                      Coba lagi
                    </Button>
                  }
                />
              </div>
            )}

            <div className={s.toolbar}>
              <Tabs
                variant="underline"
                aria-label="Kategori master data"
                value={tab}
                onValueChange={(next) => setTab(next as TabId)}
                tabs={[
                  { value: "zones", label: `Zona (${master?.zones.length ?? 0})` },
                  {
                    value: "gates",
                    label: `Temuku (pintu air) (${master?.gates.length ?? 0})`,
                  },
                  { value: "parcels", label: `Petak sawah (${master?.parcels.length ?? 0})` },
                  {
                    value: "clusters",
                    label: `Klaster ekonomi (${master?.economicClusters.length ?? 0})`,
                  },
                  ...(isCoordinator ? [{ value: "audit", label: "Riwayat audit" }] : []),
                ]}
              />

              <div className={s.searchWrap}>
                <MagnifyingGlass size={15} aria-hidden="true" />
                <label htmlFor="master-search" className="sr-only">
                  Cari nama atau ID
                </label>
                <input
                  id="master-search"
                  className={s.searchInput}
                  type="search"
                  placeholder="Cari nama atau ID…"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </div>
            </div>

            {dataLoading && !master ? (
              <p className={s.loading} role="status">
                Memuat master data…
              </p>
            ) : !master ? null : tab === "zones" ? (
              <LayerCard className={s.tableCard}>
                <div className={s.tableWrap}>
                  <Table>
                    <Table.Header>
                      <Table.Row>
                        <Table.Head>Zona</Table.Head>
                        <Table.Head>Jenis</Table.Head>
                        <Table.Head className={s.num}>Kapasitas aman</Table.Head>
                        <Table.Head className={s.num}>Debit dasar</Table.Head>
                        <Table.Head>Parameter retensi</Table.Head>
                        <Table.Head>Asal data</Table.Head>
                        {isCoordinator && <Table.Head className={s.num}>Aksi</Table.Head>}
                      </Table.Row>
                    </Table.Header>
                    <Table.Body>
                      {filteredZones.length === 0 ? (
                        <Table.Row>
                          <Table.Cell colSpan={isCoordinator ? 7 : 6} className={s.missing}>
                            Tidak ada zona yang cocok dengan pencarian.
                          </Table.Cell>
                        </Table.Row>
                      ) : (
                        filteredZones.map((zone) => {
                          const unit = zone.capacityUnit ? ` ${zone.capacityUnit}` : "";
                          return (
                            <Table.Row key={zone.id}>
                              <Table.Cell>
                                <strong>{zone.name}</strong>
                                <span className={`${s.idSub} ${s.codeMono}`}>{zone.id}</span>
                              </Table.Cell>
                              <Table.Cell>
                                {ZONE_TYPE_LABELS[zone.zoneType] ?? zone.zoneType}
                              </Table.Cell>
                              <Table.Cell className={s.num}>
                                {renderVal(zone.safeCapacity, unit)}
                              </Table.Cell>
                              <Table.Cell className={s.num}>
                                {renderVal(zone.baseFlow, unit)}
                              </Table.Cell>
                              <Table.Cell>
                                {zone.zoneType === "RETENTION_BASIN" ? (
                                  <>
                                    <div>Tampungan: {renderVal(zone.retentionVolume)}</div>
                                    <div>Awal: {renderVal(zone.initialVolume)}</div>
                                    <div>Batas lepas: {renderVal(zone.releaseLimit)}</div>
                                  </>
                                ) : (
                                  <span className={s.missing}>Tidak berlaku</span>
                                )}
                              </Table.Cell>
                              <Table.Cell>
                                {UNIT_BASIS_LABELS[zone.unitBasis] ?? zone.unitBasis}
                              </Table.Cell>
                              {isCoordinator && (
                                <Table.Cell className={s.num}>
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => setEditing({ kind: "zone", item: zone })}
                                  >
                                    Ubah
                                  </Button>
                                </Table.Cell>
                              )}
                            </Table.Row>
                          );
                        })
                      )}
                    </Table.Body>
                  </Table>
                </div>
              </LayerCard>
            ) : tab === "gates" ? (
              <LayerCard className={s.tableCard}>
                <div className={s.tableWrap}>
                  <Table>
                    <Table.Header>
                      <Table.Row>
                        <Table.Head>Temuku (pintu air)</Table.Head>
                        <Table.Head>Arah aliran</Table.Head>
                        <Table.Head>Kondisi</Table.Head>
                        <Table.Head className={s.num}>Debit maks</Table.Head>
                        <Table.Head className={s.num}>Bukaan aktual</Table.Head>
                        <Table.Head>Waktu observasi</Table.Head>
                        {isCoordinator && <Table.Head className={s.num}>Aksi</Table.Head>}
                      </Table.Row>
                    </Table.Header>
                    <Table.Body>
                      {filteredGates.length === 0 ? (
                        <Table.Row>
                          <Table.Cell colSpan={isCoordinator ? 7 : 6} className={s.missing}>
                            Tidak ada temuku yang cocok dengan pencarian.
                          </Table.Cell>
                        </Table.Row>
                      ) : (
                        filteredGates.map((gate) => (
                          <Table.Row key={gate.id}>
                            <Table.Cell>
                              <strong>{gate.name}</strong>
                              <span className={`${s.idSub} ${s.codeMono}`}>{gate.id}</span>
                            </Table.Cell>
                            <Table.Cell>
                              <span className={s.codeMono}>
                                {gate.fromZoneId} → {gate.toZoneId}
                              </span>
                            </Table.Cell>
                            <Table.Cell>
                              <Badge
                                variant={
                                  gate.condition === "BLOCKED"
                                    ? "error"
                                    : gate.condition === "MAINTENANCE"
                                      ? "warning"
                                      : "success"
                                }
                              >
                                {GATE_CONDITION_LABELS[gate.condition]}
                              </Badge>
                            </Table.Cell>
                            <Table.Cell className={s.num}>
                              {renderVal(gate.maxDischarge)}
                            </Table.Cell>
                            <Table.Cell className={s.num}>
                              {renderVal(gate.actualOpeningPct, "%")}
                            </Table.Cell>
                            <Table.Cell>{renderVal(formatWita(gate.observedAt))}</Table.Cell>
                            {isCoordinator && (
                              <Table.Cell className={s.num}>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => setEditing({ kind: "gate", item: gate })}
                                >
                                  Ubah
                                </Button>
                              </Table.Cell>
                            )}
                          </Table.Row>
                        ))
                      )}
                    </Table.Body>
                  </Table>
                </div>
              </LayerCard>
            ) : tab === "parcels" ? (
              master.parcels.length === 0 ? (
                <LayerCard className={s.emptyCard}>
                  <Empty
                    size="sm"
                    title="Koridor ini tidak memiliki petak sawah (drainase perkotaan murni)."
                    description="Indeks pemerataan pertanian tidak dihitung pada koridor drainase perkotaan."
                  />
                </LayerCard>
              ) : (
                <LayerCard className={s.tableCard}>
                  <div className={s.tableWrap}>
                    <Table>
                      <Table.Header>
                        <Table.Row>
                          <Table.Head>Petak</Table.Head>
                          <Table.Head>Fase tanam</Table.Head>
                          <Table.Head>Pintu pemasok</Table.Head>
                          <Table.Head>Zona</Table.Head>
                          <Table.Head className={s.num}>Luas (ha)</Table.Head>
                          <Table.Head className={s.num}>Kebutuhan min–maks</Table.Head>
                          {isCoordinator && <Table.Head className={s.num}>Aksi</Table.Head>}
                        </Table.Row>
                      </Table.Header>
                      <Table.Body>
                        {filteredParcels.length === 0 ? (
                          <Table.Row>
                            <Table.Cell colSpan={isCoordinator ? 7 : 6} className={s.missing}>
                              Tidak ada petak yang cocok dengan pencarian.
                            </Table.Cell>
                          </Table.Row>
                        ) : (
                          filteredParcels.map((parcel) => {
                            const unit = parcel.demandUnit ? ` ${parcel.demandUnit}` : "";
                            return (
                              <Table.Row key={parcel.id}>
                                <Table.Cell>
                                  <strong>{parcel.name}</strong>
                                  <span className={`${s.idSub} ${s.codeMono}`}>{parcel.id}</span>
                                </Table.Cell>
                                <Table.Cell>{PARCEL_PHASE_LABELS[parcel.phase]}</Table.Cell>
                                <Table.Cell className={s.codeMono}>
                                  {parcel.supplyGateId}
                                </Table.Cell>
                                <Table.Cell className={s.codeMono}>{parcel.zoneId}</Table.Cell>
                                <Table.Cell className={s.num}>
                                  {renderVal(parcel.areaHa)}
                                </Table.Cell>
                                <Table.Cell className={s.num}>
                                  {parcel.minDemand == null ? (
                                    <span className={s.missing}>Belum tersedia</span>
                                  ) : (
                                    `${parcel.minDemand}${unit}`
                                  )}
                                  {" – "}
                                  {parcel.maxDemand != null ? (
                                    `${parcel.maxDemand}${unit}`
                                  ) : isParcelMaxDemandMissing(parcel.phase, parcel.maxDemand) ? (
                                    <span className={s.missing}>Belum tersedia</span>
                                  ) : (
                                    "Tanpa batas atas"
                                  )}
                                </Table.Cell>
                                {isCoordinator && (
                                  <Table.Cell className={s.num}>
                                    <Button
                                      variant="ghost"
                                      size="sm"
                                      onClick={() => setEditing({ kind: "parcel", item: parcel })}
                                    >
                                      Ubah
                                    </Button>
                                  </Table.Cell>
                                )}
                              </Table.Row>
                            );
                          })
                        )}
                      </Table.Body>
                    </Table>
                  </div>
                </LayerCard>
              )
            ) : tab === "clusters" ? (
              <LayerCard className={s.tableCard}>
                <div className={s.tableWrap}>
                  <Table>
                    <Table.Header>
                      <Table.Row>
                        <Table.Head>Klaster ekonomi</Table.Head>
                        <Table.Head>Zona</Table.Head>
                        <Table.Head className={s.num}>Jumlah unit</Table.Head>
                        <Table.Head className={s.num}>Ambang paparan</Table.Head>
                        <Table.Head>Tumpang tindih</Table.Head>
                        <Table.Head>Sumber</Table.Head>
                        {isCoordinator && <Table.Head className={s.num}>Aksi</Table.Head>}
                      </Table.Row>
                    </Table.Header>
                    <Table.Body>
                      {filteredClusters.length === 0 ? (
                        <Table.Row>
                          <Table.Cell colSpan={isCoordinator ? 7 : 6} className={s.missing}>
                            Tidak ada klaster yang cocok dengan pencarian.
                          </Table.Cell>
                        </Table.Row>
                      ) : (
                        filteredClusters.map((cluster) => (
                          <Table.Row key={cluster.id}>
                            <Table.Cell>
                              <strong>{cluster.name}</strong>
                              <span className={`${s.idSub} ${s.codeMono}`}>{cluster.id}</span>
                            </Table.Cell>
                            <Table.Cell className={s.codeMono}>{cluster.zoneId}</Table.Cell>
                            <Table.Cell className={s.num}>{cluster.unitCount}</Table.Cell>
                            <Table.Cell className={s.num}>
                              {cluster.exposureThresholdPct}%
                            </Table.Cell>
                            <Table.Cell>
                              <Badge
                                variant={
                                  cluster.overlapStatus === "UNKNOWN" ? "warning" : "success"
                                }
                              >
                                {OVERLAP_LABELS[cluster.overlapStatus]}
                              </Badge>
                            </Table.Cell>
                            <Table.Cell>{cluster.source}</Table.Cell>
                            {isCoordinator && (
                              <Table.Cell className={s.num}>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => setEditing({ kind: "cluster", item: cluster })}
                                >
                                  Ubah
                                </Button>
                              </Table.Cell>
                            )}
                          </Table.Row>
                        ))
                      )}
                    </Table.Body>
                  </Table>
                </div>
              </LayerCard>
            ) : (
              <LayerCard className={s.tableCard}>
                <div className={s.tableWrap}>
                  <Table>
                    <Table.Header>
                      <Table.Row>
                        <Table.Head>Waktu (WITA)</Table.Head>
                        <Table.Head>Aksi</Table.Head>
                        <Table.Head>Target</Table.Head>
                        <Table.Head>Peran</Table.Head>
                        <Table.Head>Hasil</Table.Head>
                        <Table.Head>ID audit</Table.Head>
                      </Table.Row>
                    </Table.Header>
                    <Table.Body>
                      {auditItems === null ? (
                        <Table.Row>
                          <Table.Cell colSpan={6} className={s.missing}>
                            Memuat riwayat audit…
                          </Table.Cell>
                        </Table.Row>
                      ) : filteredAudit.length === 0 ? (
                        <Table.Row>
                          <Table.Cell colSpan={6} className={s.missing}>
                            Belum ada catatan audit pada sesi ini.
                          </Table.Cell>
                        </Table.Row>
                      ) : (
                        filteredAudit.map((item) => (
                          <Table.Row key={item.id}>
                            <Table.Cell>{renderVal(formatWita(item.occurredAt))}</Table.Cell>
                            <Table.Cell>{item.action}</Table.Cell>
                            <Table.Cell>
                              {item.targetType} ·{" "}
                              <span className={s.codeMono}>{item.targetId}</span>
                            </Table.Cell>
                            <Table.Cell>{ROLE_LABELS[item.actorRole] ?? item.actorRole}</Table.Cell>
                            <Table.Cell>
                              <Badge
                                variant={
                                  item.outcome === "DENIED" || item.outcome === "ERROR"
                                    ? "error"
                                    : item.outcome === "CONFLICT"
                                      ? "warning"
                                      : "success"
                                }
                              >
                                {OUTCOME_LABELS[item.outcome] ?? item.outcome}
                              </Badge>
                            </Table.Cell>
                            <Table.Cell className={s.codeMono}>{item.id}</Table.Cell>
                          </Table.Row>
                        ))
                      )}
                    </Table.Body>
                  </Table>
                </div>
              </LayerCard>
            )}
          </>
        )}
      </main>

      {editing && master && (
        <EditModal
          target={editing}
          corridorId={master.corridorId}
          masterVersion={master.masterVersion}
          onClose={() => setEditing(null)}
          onSaved={handleSaved}
          onReloadRequested={async () => {
            await loadMaster(corridorId);
            if (tab === "audit") await loadAudit(corridorId);
          }}
          onUnauthorized={handleUnauthorized}
        />
      )}
    </div>
  );
}
