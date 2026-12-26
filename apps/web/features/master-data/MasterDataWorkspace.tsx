"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, Info, LogOut, MapPin, RefreshCw, Search } from "lucide-react";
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
            <MapPin size={16} />
            Wilayah
          </Link>
          <Link href="/command-center">Pusat kendali</Link>
          <Link href="/master-data" aria-current="page">
            Master data
          </Link>
        </nav>
        {session && (
          <div className={s.session}>
            <span className={s.sessionName}>{session.user.displayName}</span>
            <span className={`${s.tag} ${s.tagBrand}`}>
              {session.user.role === "COORDINATOR" ? "Koordinator" : "Penjaga pintu"}
            </span>
            <span className={s.tag}>{session.mode}</span>
            <button
              type="button"
              className={s.btnSecondary}
              disabled={authBusy}
              onClick={handleLogout}
            >
              <LogOut size={15} />
              Keluar
            </button>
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
            <h1 className={s.pageTitle}>Master data & sesi kerja</h1>
            <p className={s.lead}>
              Halaman ini terhubung langsung ke API backend BE-02 untuk autentikasi sesi terisolasi
              dan pengelolaan kapasitas saluran, temuku (pintu air), petak sawah, serta klaster
              ekonomi.
            </p>

            {authError && (
              <div
                className={`${s.banner} ${apiUnavailable ? s.bannerWarn : s.bannerDanger}`}
                role="alert"
              >
                <div className={s.bannerBody}>
                  <AlertTriangle size={18} />
                  <div>
                    <strong>{typeof authError === "string" ? authError : authError.message}</strong>
                    {apiUnavailable && (
                      <p>
                        Data simulasi tetap tersedia di{" "}
                        <Link href="/command-center">Pusat kendali</Link>. Halaman ini tidak beralih
                        ke data contoh secara otomatis saat server API belum aktif.
                      </p>
                    )}
                  </div>
                </div>
                {apiUnavailable && (
                  <button
                    type="button"
                    className={s.btnSecondary}
                    onClick={() => void checkSession()}
                  >
                    <RefreshCw size={15} />
                    Coba lagi
                  </button>
                )}
              </div>
            )}

            <div className={s.authLayout}>
              <section className={s.section} aria-labelledby="demo-heading">
                <h2 id="demo-heading">Akses demo terisolasi (1 klik)</h2>
                <p className={s.sectionNote}>
                  Setiap sesi demo memakai ruang isolasi terpisah di database sehingga perubahan
                  Anda tidak menimpa sesi pengunjung lain.
                </p>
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

              <section className={s.section} aria-labelledby="login-heading">
                <h2 id="login-heading">Masuk akun operasional</h2>
                <p className={s.sectionNote}>
                  Gunakan kredensial backend yang diterbitkan untuk akun koordinator atau penjaga
                  pintu.
                </p>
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
                  <button
                    type="submit"
                    className={s.btnPrimary}
                    disabled={authBusy || !username.trim() || !password}
                  >
                    {authBusy ? "Memproses…" : "Masuk"}
                  </button>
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
                    <span className={`${s.tag} ${s.tagBrand}`}>
                      Versi master v{master.masterVersion}
                    </span>
                    <span className={s.tag}>{master.origin}</span>
                    <span>Zona waktu: {master.timezone}</span>
                    <span>
                      Diperbarui:{" "}
                      {formatWita(master.updatedAt) ?? <span className={s.missing}>Belum ada</span>}
                    </span>
                    {master.impactedDraftCount > 0 && (
                      <span className={`${s.tag} ${s.tagWarn}`}>
                        {master.impactedDraftCount} draf terdampak
                      </span>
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
                <button
                  type="button"
                  className={s.btnSecondary}
                  disabled={dataLoading}
                  onClick={() => {
                    void loadMaster(corridorId);
                    if (tab === "audit") void loadAudit(corridorId);
                  }}
                >
                  <RefreshCw size={15} />
                  Muat ulang
                </button>
              </div>
            </div>

            {!isCoordinator && (
              <div className={`${s.banner} ${s.bannerInfo}`} role="status">
                <div className={s.bannerBody}>
                  <Info size={18} />
                  <div>
                    <strong>Akses baca terbatas untuk Penjaga pintu.</strong> Data pintu dan petak
                    disaring khusus untuk pintu tugas{" "}
                    <strong>{session.user.assignedGateId ?? "Belum ditentukan"}</strong>. Perubahan
                    master hanya dapat dilakukan oleh Koordinator.
                  </div>
                </div>
              </div>
            )}

            {successNote && (
              <div className={`${s.banner} ${s.bannerSuccess}`} role="status">
                <div className={s.bannerBody}>
                  <CheckCircle2 size={18} />
                  <div>
                    <strong>
                      {successNote.label} diperbarui ke versi v{successNote.masterVersion}.
                    </strong>{" "}
                    ID audit: <span className={s.codeMono}>{successNote.auditEventId}</span>.{" "}
                    {successNote.impact.requiresRevalidation
                      ? `${successNote.impact.affectedDraftCount} draf memerlukan validasi ulang.`
                      : "Belum ada draf aktif yang terdampak."}
                  </div>
                </div>
                <button type="button" className={s.btnText} onClick={() => setSuccessNote(null)}>
                  Tutup
                </button>
              </div>
            )}

            {dataError && (
              <div className={`${s.banner} ${s.bannerDanger}`} role="alert">
                <div className={s.bannerBody}>
                  <AlertTriangle size={18} />
                  <span>{typeof dataError === "string" ? dataError : dataError.message}</span>
                </div>
                <button
                  type="button"
                  className={s.btnSecondary}
                  onClick={() => void loadMaster(corridorId)}
                >
                  Coba lagi
                </button>
              </div>
            )}

            <div className={s.toolbar}>
              <div className={s.tabs} role="tablist" aria-label="Kategori master data">
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "zones"}
                  className={`${s.tab} ${tab === "zones" ? s.tabActive : ""}`}
                  onClick={() => setTab("zones")}
                >
                  Zona ({master?.zones.length ?? 0})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "gates"}
                  className={`${s.tab} ${tab === "gates" ? s.tabActive : ""}`}
                  onClick={() => setTab("gates")}
                >
                  Temuku (pintu air) ({master?.gates.length ?? 0})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "parcels"}
                  className={`${s.tab} ${tab === "parcels" ? s.tabActive : ""}`}
                  onClick={() => setTab("parcels")}
                >
                  Petak sawah ({master?.parcels.length ?? 0})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "clusters"}
                  className={`${s.tab} ${tab === "clusters" ? s.tabActive : ""}`}
                  onClick={() => setTab("clusters")}
                >
                  Klaster ekonomi ({master?.economicClusters.length ?? 0})
                </button>
                {isCoordinator && (
                  <button
                    type="button"
                    role="tab"
                    aria-selected={tab === "audit"}
                    className={`${s.tab} ${tab === "audit" ? s.tabActive : ""}`}
                    onClick={() => setTab("audit")}
                  >
                    Riwayat audit
                  </button>
                )}
              </div>

              <div className={s.searchWrap}>
                <Search size={16} aria-hidden="true" />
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
              <div className={s.tableWrap}>
                <table className={s.table}>
                  <thead>
                    <tr>
                      <th>Zona</th>
                      <th>Jenis</th>
                      <th className={s.num}>Kapasitas aman</th>
                      <th className={s.num}>Debit dasar</th>
                      <th>Parameter retensi</th>
                      <th>Asal data</th>
                      {isCoordinator && <th className={s.num}>Aksi</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {filteredZones.length === 0 ? (
                      <tr>
                        <td colSpan={isCoordinator ? 7 : 6} className={s.missing}>
                          Tidak ada zona yang cocok dengan pencarian.
                        </td>
                      </tr>
                    ) : (
                      filteredZones.map((zone) => {
                        const unit = zone.capacityUnit ? ` ${zone.capacityUnit}` : "";
                        return (
                          <tr key={zone.id}>
                            <td>
                              <strong>{zone.name}</strong>
                              <span className={`${s.idSub} ${s.codeMono}`}>{zone.id}</span>
                            </td>
                            <td>{ZONE_TYPE_LABELS[zone.zoneType] ?? zone.zoneType}</td>
                            <td className={s.num}>{renderVal(zone.safeCapacity, unit)}</td>
                            <td className={s.num}>{renderVal(zone.baseFlow, unit)}</td>
                            <td>
                              {zone.zoneType === "RETENTION_BASIN" ? (
                                <>
                                  <div>Tampungan: {renderVal(zone.retentionVolume)}</div>
                                  <div>Awal: {renderVal(zone.initialVolume)}</div>
                                  <div>Batas lepas: {renderVal(zone.releaseLimit)}</div>
                                </>
                              ) : (
                                <span className={s.missing}>Tidak berlaku</span>
                              )}
                            </td>
                            <td>
                              <span className={s.tag}>
                                {UNIT_BASIS_LABELS[zone.unitBasis] ?? zone.unitBasis}
                              </span>
                            </td>
                            {isCoordinator && (
                              <td className={s.num}>
                                <button
                                  type="button"
                                  className={s.btnText}
                                  onClick={() => setEditing({ kind: "zone", item: zone })}
                                >
                                  Ubah
                                </button>
                              </td>
                            )}
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
            ) : tab === "gates" ? (
              <div className={s.tableWrap}>
                <table className={s.table}>
                  <thead>
                    <tr>
                      <th>Temuku (pintu air)</th>
                      <th>Arah aliran</th>
                      <th>Kondisi</th>
                      <th className={s.num}>Debit maks</th>
                      <th className={s.num}>Bukaan aktual</th>
                      <th>Waktu observasi</th>
                      {isCoordinator && <th className={s.num}>Aksi</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {filteredGates.length === 0 ? (
                      <tr>
                        <td colSpan={isCoordinator ? 7 : 6} className={s.missing}>
                          Tidak ada temuku yang cocok dengan pencarian.
                        </td>
                      </tr>
                    ) : (
                      filteredGates.map((gate) => (
                        <tr key={gate.id}>
                          <td>
                            <strong>{gate.name}</strong>
                            <span className={`${s.idSub} ${s.codeMono}`}>{gate.id}</span>
                          </td>
                          <td>
                            <span className={s.codeMono}>
                              {gate.fromZoneId} → {gate.toZoneId}
                            </span>
                          </td>
                          <td>
                            <span
                              className={`${s.tag} ${
                                gate.condition === "BLOCKED"
                                  ? s.tagDanger
                                  : gate.condition === "MAINTENANCE"
                                    ? s.tagWarn
                                    : s.tagSafe
                              }`}
                            >
                              {GATE_CONDITION_LABELS[gate.condition]}
                            </span>
                          </td>
                          <td className={s.num}>{renderVal(gate.maxDischarge)}</td>
                          <td className={s.num}>{renderVal(gate.actualOpeningPct, "%")}</td>
                          <td>{renderVal(formatWita(gate.observedAt))}</td>
                          {isCoordinator && (
                            <td className={s.num}>
                              <button
                                type="button"
                                className={s.btnText}
                                onClick={() => setEditing({ kind: "gate", item: gate })}
                              >
                                Ubah
                              </button>
                            </td>
                          )}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            ) : tab === "parcels" ? (
              master.parcels.length === 0 ? (
                <div className={s.emptyState}>
                  <strong>
                    Koridor ini tidak memiliki petak sawah (drainase perkotaan murni).
                  </strong>
                  <p>
                    Entitas petak bersifat opsional (0..N) per koridor sehingga indeks pemerataan
                    pertanian tidak dihitung untuk koridor ini.
                  </p>
                </div>
              ) : (
                <div className={s.tableWrap}>
                  <table className={s.table}>
                    <thead>
                      <tr>
                        <th>Petak</th>
                        <th>Fase tanam</th>
                        <th>Pintu pemasok</th>
                        <th>Zona</th>
                        <th className={s.num}>Luas (ha)</th>
                        <th className={s.num}>Kebutuhan min–maks</th>
                        {isCoordinator && <th className={s.num}>Aksi</th>}
                      </tr>
                    </thead>
                    <tbody>
                      {filteredParcels.length === 0 ? (
                        <tr>
                          <td colSpan={isCoordinator ? 7 : 6} className={s.missing}>
                            Tidak ada petak yang cocok dengan pencarian.
                          </td>
                        </tr>
                      ) : (
                        filteredParcels.map((parcel) => {
                          const unit = parcel.demandUnit ? ` ${parcel.demandUnit}` : "";
                          return (
                            <tr key={parcel.id}>
                              <td>
                                <strong>{parcel.name}</strong>
                                <span className={`${s.idSub} ${s.codeMono}`}>{parcel.id}</span>
                              </td>
                              <td>{PARCEL_PHASE_LABELS[parcel.phase]}</td>
                              <td className={s.codeMono}>{parcel.supplyGateId}</td>
                              <td className={s.codeMono}>{parcel.zoneId}</td>
                              <td className={s.num}>{renderVal(parcel.areaHa)}</td>
                              <td className={s.num}>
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
                              </td>
                              {isCoordinator && (
                                <td className={s.num}>
                                  <button
                                    type="button"
                                    className={s.btnText}
                                    onClick={() => setEditing({ kind: "parcel", item: parcel })}
                                  >
                                    Ubah
                                  </button>
                                </td>
                              )}
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              )
            ) : tab === "clusters" ? (
              <div className={s.tableWrap}>
                <table className={s.table}>
                  <thead>
                    <tr>
                      <th>Klaster ekonomi</th>
                      <th>Zona</th>
                      <th className={s.num}>Jumlah unit</th>
                      <th className={s.num}>Ambang paparan</th>
                      <th>Tumpang tindih</th>
                      <th>Sumber</th>
                      {isCoordinator && <th className={s.num}>Aksi</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {filteredClusters.length === 0 ? (
                      <tr>
                        <td colSpan={isCoordinator ? 7 : 6} className={s.missing}>
                          Tidak ada klaster yang cocok dengan pencarian.
                        </td>
                      </tr>
                    ) : (
                      filteredClusters.map((cluster) => (
                        <tr key={cluster.id}>
                          <td>
                            <strong>{cluster.name}</strong>
                            <span className={`${s.idSub} ${s.codeMono}`}>{cluster.id}</span>
                          </td>
                          <td className={s.codeMono}>{cluster.zoneId}</td>
                          <td className={s.num}>{cluster.unitCount}</td>
                          <td className={s.num}>{cluster.exposureThresholdPct}%</td>
                          <td>
                            <span
                              className={`${s.tag} ${
                                cluster.overlapStatus === "UNKNOWN" ? s.tagWarn : s.tagSafe
                              }`}
                            >
                              {OVERLAP_LABELS[cluster.overlapStatus]}
                            </span>
                          </td>
                          <td>{cluster.source}</td>
                          {isCoordinator && (
                            <td className={s.num}>
                              <button
                                type="button"
                                className={s.btnText}
                                onClick={() => setEditing({ kind: "cluster", item: cluster })}
                              >
                                Ubah
                              </button>
                            </td>
                          )}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className={s.tableWrap}>
                <table className={s.table}>
                  <thead>
                    <tr>
                      <th>Waktu (WITA)</th>
                      <th>Aksi</th>
                      <th>Target</th>
                      <th>Peran</th>
                      <th>Hasil</th>
                      <th>ID audit</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditItems === null ? (
                      <tr>
                        <td colSpan={6} className={s.missing}>
                          Memuat riwayat audit…
                        </td>
                      </tr>
                    ) : filteredAudit.length === 0 ? (
                      <tr>
                        <td colSpan={6} className={s.missing}>
                          Belum ada catatan audit pada sesi ini.
                        </td>
                      </tr>
                    ) : (
                      filteredAudit.map((item) => (
                        <tr key={item.id}>
                          <td>{renderVal(formatWita(item.occurredAt))}</td>
                          <td>{item.action}</td>
                          <td>
                            {item.targetType} · <span className={s.codeMono}>{item.targetId}</span>
                          </td>
                          <td>{ROLE_LABELS[item.actorRole] ?? item.actorRole}</td>
                          <td>
                            <span className={s.tag}>
                              {OUTCOME_LABELS[item.outcome] ?? item.outcome}
                            </span>
                          </td>
                          <td className={s.codeMono}>{item.id}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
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
