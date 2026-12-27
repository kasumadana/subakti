import { useRef, useState } from "react";
import { ArrowRight, Plus, X } from "@phosphor-icons/react";
import { guards, type Draft, type Branch } from "./regions";
import s from "./regions.module.css";

export function ChannelEditor({ draft, save }: { draft: Draft; save: (draft: Draft) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [index, setIndex] = useState(0);
  const [error, setError] = useState("");
  const [removing, setRemoving] = useState(false);
  const { branches } = draft;
  const current = branches[index];
  const others = branches.filter((_, i) => i !== index);
  function open(i: number) {
    dialog.current?.querySelector("form")?.reset();
    setIndex(i);
    setError("");
    setRemoving(false);
    dialog.current?.showModal();
  }
  function persist(next: Branch[]) {
    dialog.current?.close();
    setRemoving(false);
    save({ ...draft, branches: next });
  }
  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const read = (key: string) => String(form.get(key) ?? "").trim();
    const channel = read("channel"),
      gate = index === 0 ? draft.gate : read("gate"),
      guard = index === 0 ? draft.guard : read("guard");
    const parcels = read("parcels")
      .split(",")
      .map((name) => name.trim())
      .filter(Boolean);
    if (!channel || !gate || !guards.includes(guard))
      return setError("Lengkapi saluran, pintu dan penjaga.");
    const same = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();
    if (
      others.some(
        (item) => same(item.channel, channel) || same(item.gate, gate) || item.guard === guard,
      )
    )
      return setError("Saluran, pintu atau penjaga sudah digunakan.");
    const names = [...others.flatMap((item) => item.parcels), ...parcels].map((name) =>
      name.toLowerCase(),
    );
    if (new Set(names).size !== names.length)
      return setError("Setiap petak hanya dapat dicantumkan sekali dalam contoh ini.");
    const next = [...branches];
    next[index] = { channel, gate, guard, parcels };
    persist(next);
  }
  return (
    <section className={s.channels}>
      <h3>Saluran dan petak sawah</h3>
      {!branches.length ? (
        <p>Hubungkan pintu dengan saluran. Tambahkan petak jika saluran mengairi sawah.</p>
      ) : (
        <p>
          {branches.length} saluran · {branches.reduce((n, b) => n + b.parcels.length, 0)} petak
          sawah
        </p>
      )}
      {branches.map((item, i) => (
        <button key={i} className={s.branch} onClick={() => open(i)}>
          <strong>{item.channel}</strong>
          <span>
            {item.gate} · {item.guard}
          </span>
          <span>
            <ArrowRight size={14} aria-hidden="true" />
            {item.parcels.join(", ") || "Tanpa petak sawah"}
          </span>
          <b>Ubah saluran</b>
        </button>
      ))}
      {branches.length < guards.length ? (
        <button className={s.text} onClick={() => open(branches.length)}>
          <Plus size={15} aria-hidden="true" />
          Tambah saluran
        </button>
      ) : (
        <p>Semua penjaga contoh sudah ditugaskan.</p>
      )}
      <dialog ref={dialog} className={s.dialog} aria-labelledby="channel-title">
        <div>
          <h2 id="channel-title">
            {removing ? "Hapus saluran?" : current ? "Ubah saluran" : "Tambah saluran"}
          </h2>
          <button aria-label="Tutup" onClick={() => dialog.current?.close()}>
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        {removing && current ? (
          <>
            <p>Hapus {current.channel}, pintu dan daftar petaknya dari draf ini?</p>
            <button onClick={() => persist(others)}>Ya, hapus saluran</button>
            <button onClick={() => setRemoving(false)}>Batal</button>
          </>
        ) : (
          <form key={index} className={s.form} onSubmit={submit}>
            <label>
              Nama saluran
              <input name="channel" required maxLength={60} defaultValue={current?.channel} />
            </label>
            {index === 0 ? (
              <p>
                Pintu pertama · {draft.gate} · {draft.guard}. Ubah penugasan ini melalui Ubah draf.
              </p>
            ) : (
              <>
                <label>
                  Nama pintu
                  <input required maxLength={60} name="gate" defaultValue={current?.gate} />
                </label>
                <label>
                  Penjaga pintu
                  <select name="guard" defaultValue={current?.guard ?? ""} required>
                    <option disabled value="">
                      Pilih penjaga
                    </option>
                    {guards
                      .filter((g) => !others.some((b) => b.guard === g))
                      .map((g) => (
                        <option key={g}>{g}</option>
                      ))}
                  </select>
                </label>
              </>
            )}
            <label>
              Petak sawah
              <input
                name="parcels"
                maxLength={220}
                placeholder="Petak A, Petak B"
                defaultValue={current?.parcels.join(", ")}
              />
            </label>
            <p>Opsional untuk drainase kota. Pisahkan nama petak dengan koma.</p>
            {error && (
              <strong className={s.error} role="alert">
                {error}
              </strong>
            )}
            <button className={s.primary}>Simpan saluran</button>
            {current && (index !== 0 || branches.length === 1) && (
              <button type="button" className={s.text} onClick={() => setRemoving(true)}>
                Hapus saluran
              </button>
            )}
          </form>
        )}
      </dialog>
    </section>
  );
}
