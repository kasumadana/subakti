"use client";
import { useCallback, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  CaretRight,
  Check,
  MapPin,
  Plus,
  UsersThree,
  X,
} from "@phosphor-icons/react";
import { Button, LinkButton } from "@cloudflare/kumo";
import { ChannelEditor } from "./ChannelEditor";
import { rainNetwork } from "@/fixtures/hujan-hulu";
import { GateTask } from "../approval/GateTask";
import { useDemo } from "../approval/DemoSession";
import { Wordmark } from "@/components/Wordmark";
import { coordinators, districts, guards, validateDraft, type Draft, type Point } from "./regions";
import s from "./regions.module.css";
const IslandMap = dynamic(() => import("./IslandMap"), {
  ssr: false,
  loading: () => (
    <div className={s.map} role="status">
      Memuat peta Bali…
    </div>
  ),
});
const publicUrl = "/status/tukad-badung-gajah-mada";
type Props = { context: { id: string; hour: number } | null };
const roles = {
  coordinator: [
    "Koordinator",
    "Meninjau usulan AI dan menyetujui jadwal untuk jaringan yang ditugaskan.",
  ],
  guard: [
    "Penjaga pintu",
    "Melihat tugas pintu sendiri dan melaporkan kesiapan setelah jadwal disetujui.",
  ],
  manager: [
    "Pengelola wilayah",
    "Menyiapkan jaringan dan mengusulkan penugasan. Peran ini masih rancangan.",
  ],
  visitor: ["Pengunjung", "Melihat jadwal yang sudah final tanpa masuk akun."],
};
type Role = keyof typeof roles;

export function BaliExplorer({ context }: Props) {
  const { gateway, plan, setPlan } = useDemo();
  const [zone, setZone] = useState(context?.id ?? "hilir");
  const [guardId, setGuardId] = useState("T-04");
  const hour = context?.hour ?? 16;
  const location = rainNetwork.segments.find((item) => item.id === zone)!;
  const guardGate = rainNetwork.gates.find((item) => item.id === guardId)!;
  const [role, setRole] = useState<Role>("coordinator");
  const [editing, setEditing] = useState(false);
  const [point, setPoint] = useState<Point | null>(null);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [selected, setSelected] = useState<Draft | null>(null);
  const [error, setError] = useState("");
  const access = useRef<HTMLDialogElement>(null);
  const pilot = useRef<HTMLHeadingElement>(null);
  const showPilot = useCallback(() => {
    setSelected(null);
    requestAnimationFrame(() => {
      pilot.current?.focus({ preventScroll: true });
      pilot.current?.scrollIntoView({ block: "nearest" });
    });
  }, []);
  const pick = useCallback((value: Point) => {
    setPoint(value);
    setError("");
  }, []);
  function change(role: Role) {
    setRole(role);
    setSelected(null);
    setPoint(null);
    setError("");
    setEditing(false);
    access.current?.close();
  }
  function add(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const read = (key: string) => String(data.get(key) ?? "").trim();
    const draft = {
      branches:
        selected?.branches.map((branch, i) =>
          i ? branch : { ...branch, gate: read("gate"), guard: read("guard") },
        ) ?? [],
      name: read("name"),
      district: read("district"),
      gate: read("gate"),
      guard: read("guard"),
      coordinator: read("coordinator"),
      point: point ?? [NaN, NaN],
    } satisfies Draft;
    const issue = validateDraft(
      draft,
      drafts.filter((item) => item !== selected),
    );
    if (issue) {
      setError(issue);
      return;
    }
    storeDraft(draft);
    setEditing(false);
    setPoint(null);
    requestAnimationFrame(() => window.scrollTo(0, 0));
  }
  function storeDraft(draft: Draft) {
    setDrafts(
      selected ? drafts.map((item) => (item === selected ? draft : item)) : [...drafts, draft],
    );
    setSelected(draft);
  }
  const managing = role === "manager";
  return (
    <main className={s.page}>
      <header className={s.bar}>
        <Link href="/" aria-label="Beranda Subakti">
          <Wordmark />
        </Link>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => access.current?.showModal()}
          aria-haspopup="dialog"
          disabled={editing}
          icon={<UsersThree size={15} aria-hidden="true" />}
        >
          {roles[role][0]} <CaretRight size={13} aria-hidden="true" />
        </Button>
      </header>
      <div className={s.layout}>
        <IslandMap
          editing={editing}
          point={editing ? point : (selected?.point ?? null)}
          pick={pick}
          locationId={
            role === "guard" ? guardGate.segmentId : role === "coordinator" ? zone : "hilir"
          }
          locationName={
            role === "guard"
              ? guardGate.name
              : role === "coordinator"
                ? location.name
                : "Tukad Badung"
          }
          onPilot={showPilot}
        />
        <section className={s.panel} key={editing ? "form" : role + (selected?.name ?? "")}>
          {editing ? (
            <form className={s.form} onSubmit={add}>
              <button
                type="button"
                className={s.text}
                onClick={() => {
                  setEditing(false);
                  setPoint(null);
                  setError("");
                }}
              >
                <ArrowLeft size={15} aria-hidden="true" /> Batal
              </button>
              <h1>{selected ? "Ubah jaringan" : "Tambah jaringan"}</h1>
              <p>Gunakan data contoh. Draf hanya tersimpan selama halaman ini terbuka.</p>
              <label>
                Nama jaringan
                <input
                  defaultValue={selected?.name}
                  name="name"
                  required
                  maxLength={65}
                  placeholder="Nama sungai atau jaringan irigasi"
                />
              </label>
              <Choice
                title="Kabupaten atau kota"
                value={selected?.district}
                name="district"
                options={districts}
              />
              <fieldset>
                <legend>Titik acuan</legend>
                <p>
                  Pilih titik di peta atau isi koordinat desimal. Batas daerah dan jalur air perlu
                  diverifikasi.
                </p>
                <div className={s.pair}>
                  {(["Bujur", "Lintang"] as const).map((label, i) => (
                    <label key={label}>
                      {label}
                      <input
                        type="number"
                        step="any"
                        required
                        value={Number.isFinite(point?.[i]) ? point?.[i] : ""}
                        onChange={(e) => {
                          const next: Point = point ? [...point] : [NaN, NaN];
                          next[i] = e.target.valueAsNumber;
                          pick(next);
                        }}
                      />
                    </label>
                  ))}
                </div>
              </fieldset>
              <Choice
                title="Koordinator jaringan"
                value={selected?.coordinator}
                name="coordinator"
                options={coordinators}
              />
              <label>
                Nama pintu pertama
                <input
                  defaultValue={selected?.gate}
                  name="gate"
                  required
                  maxLength={60}
                  placeholder="Nama pintu atau temuku"
                />
              </label>
              <Choice
                title="Penjaga pintu ini"
                value={selected?.guard}
                name="guard"
                options={guards}
              />
              <p>Penugasan memakai akun contoh. Tidak ada undangan yang dikirim.</p>
              {error && (
                <strong className={s.error} role="alert">
                  {error}
                </strong>
              )}
              <button className={s.primary}>
                Simpan draf <Check size={16} aria-hidden="true" />
              </button>
            </form>
          ) : (
            <>
              <h1>Jaringan air Bali</h1>
              <p>
                {managing
                  ? "Siapkan draf jaringan dan penugasan."
                  : role === "guard"
                    ? "Tugas kesiapan satu pintu air."
                    : role === "visitor"
                      ? "Jadwal terbit untuk masyarakat."
                      : "Pilih lokasi untuk membuka pusat kendali."}
              </p>
              {managing && !selected && (
                <>
                  <Button
                    variant="primary"
                    size="base"
                    className={s.fullBtn}
                    icon={<Plus size={15} aria-hidden="true" />}
                    onClick={() => {
                      setSelected(null);
                      setEditing(true);
                      setError("");
                      window.scrollTo(0, 0);
                    }}
                  >
                    Tambah jaringan
                  </Button>
                  <p className={s.note}>Draf sementara di halaman ini.</p>
                </>
              )}
              {selected ? (
                <section className={s.network}>
                  <button type="button" className={s.text} onClick={showPilot}>
                    <ArrowLeft size={14} aria-hidden="true" /> Semua jaringan
                  </button>
                  <h2>{selected.name}</h2>
                  <p role="status" className={s.draftStatus}>
                    Draf lokal · Belum aktif
                  </p>
                  <dl>
                    {[
                      ["Wilayah", selected.district],
                      ["Bujur, lintang", selected.point.join(", ")],
                      ["Koordinator", selected.coordinator],
                      ["Pintu", selected.gate],
                      ["Penjaga", selected.guard],
                    ].map(([label, value]) => (
                      <div key={label}>
                        <dt>{label}</dt>
                        <dd>{value}</dd>
                      </div>
                    ))}
                  </dl>
                  <ChannelEditor key={selected.name} draft={selected} save={storeDraft} />
                  <Button
                    variant="primary"
                    className={s.fullBtn}
                    onClick={() => {
                      setPoint(selected.point);
                      setEditing(true);
                      window.scrollTo(0, 0);
                    }}
                  >
                    Ubah draf
                  </Button>
                </section>
              ) : (
                <>
                  <section className={s.network}>
                    <div className={s.networkHead}>
                      <h2 tabIndex={-1} ref={pilot}>
                        Tukad Badung
                      </h2>
                      <div className={s.place}>
                        <MapPin size={13} aria-hidden="true" />
                        Denpasar · Simulasi
                      </div>
                    </div>
                    {role === "guard" ? (
                      <>
                        <label className={s.destination}>
                          Penugasan simulasi
                          <select value={guardId} onChange={(e) => setGuardId(e.target.value)}>
                            {rainNetwork.gates
                              .filter((g) => ["T-01", "T-04"].includes(g.id))
                              .map((g) => (
                                <option key={g.id} value={g.id}>
                                  {g.id} · {g.name}
                                </option>
                              ))}
                          </select>
                        </label>
                        <h3>
                          Pintu {guardId} · {guardGate.name}
                        </h3>
                        {plan && ["pending", "final", "replanning"].includes(plan.status) ? (
                          <GateTask
                            key={guardId + plan.version}
                            id={guardId}
                            plan={plan}
                            timestamp={plan.proposed[context?.hour ?? 16]?.timestamp ?? ""}
                            act={(action) => setPlan(gateway.transition(plan, action))}
                          />
                        ) : (
                          <>
                            <p className={s.hint}>
                              Belum ada jadwal disetujui. Susun rencana sebagai koordinator dulu.
                            </p>
                            <button
                              type="button"
                              className={s.text}
                              onClick={() => change("coordinator")}
                            >
                              Coba sebagai koordinator <ArrowRight size={14} aria-hidden="true" />
                            </button>
                          </>
                        )}
                      </>
                    ) : (
                      <>
                        {role === "coordinator" ? (
                          <>
                            <p className={s.scope}>
                              {rainNetwork.segments.length} zona · {rainNetwork.gates.length} pintu
                              air · {rainNetwork.parcels.length} petak sawah
                            </p>
                            <label className={s.destination}>
                              Lokasi awal
                              <select value={zone} onChange={(e) => setZone(e.target.value)}>
                                {rainNetwork.segments.map((item) => (
                                  <option key={item.id} value={item.id}>
                                    {item.name}
                                  </option>
                                ))}
                              </select>
                            </label>
                            <p className={s.hint}>{location.description}</p>
                            <div className={s.forecast}>
                              <span>Beban awal · {String(hour).padStart(2, "0")}.00 WITA</span>
                              <strong>
                                {rainNetwork.baseline[hour].loads[zone] == null
                                  ? "Belum tersedia"
                                  : rainNetwork.baseline[hour].loads[zone] + "%"}
                              </strong>
                            </div>
                            <LinkButton
                              variant="primary"
                              size="lg"
                              className={s.fullBtn}
                              href={
                                "/command-center?lokasi=" +
                                zone +
                                "&jam=" +
                                hour +
                                (plan ? "#rencana" : "")
                              }
                            >
                              {plan ? "Lanjutkan rencana" : "Buka pusat kendali"}
                              <ArrowRight size={15} aria-hidden="true" />
                            </LinkButton>
                          </>
                        ) : (
                          <p className={s.hint}>
                            Menghubungkan irigasi hulu dan drainase kota di hilir.
                          </p>
                        )}
                      </>
                    )}
                    <Link className={s.text} href={publicUrl}>
                      Lihat status publik <ArrowRight size={14} aria-hidden="true" />
                    </Link>
                  </section>
                  {managing &&
                    drafts.map((item) => (
                      <button
                        type="button"
                        key={item.name}
                        className={s.draft}
                        onClick={() => setSelected(item)}
                      >
                        {item.name} · Draf <CaretRight size={14} aria-hidden="true" />
                      </button>
                    ))}
                </>
              )}
              {!managing && (
                <aside className={s.about}>
                  <button
                    type="button"
                    className={s.text}
                    onClick={() => access.current?.showModal()}
                  >
                    Bagaimana akses wilayah diatur?
                  </button>
                </aside>
              )}
            </>
          )}
        </section>
      </div>
      <dialog className={s.dialog} ref={access} aria-labelledby="role-title">
        <div>
          <h2 id="role-title">Coba peran lain</h2>
          <button aria-label="Tutup" onClick={() => access.current?.close()}>
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        <p>
          Di sini Anda bisa berpindah peran untuk mencoba demo. Dalam penggunaan nyata, setiap
          petugas masuk dengan akun sendiri sesuai penugasan.
        </p>
        {(Object.keys(roles) as Role[]).map((key) => (
          <button key={key} aria-pressed={role === key} onClick={() => change(key)}>
            <span>
              <strong>{roles[key][0]}</strong>
              {roles[key][1]}
            </span>
            {role === key ? (
              <Check size={16} aria-hidden="true" />
            ) : (
              <CaretRight size={15} aria-hidden="true" />
            )}
          </button>
        ))}
      </dialog>
    </main>
  );
}
function Choice({
  title,
  name,
  options,
  value,
}: {
  title: string;
  name: string;
  options: string[];
  value?: string;
}) {
  return (
    <label>
      {title}
      <select name={name} required defaultValue={value ?? ""}>
        <option value="" disabled>
          Pilih {title.toLowerCase()}
        </option>
        {options.map((value) => (
          <option key={value}>{value}</option>
        ))}
      </select>
    </label>
  );
}
