# Panduan bedah kode lintas anggota (code walkthrough — T-14)

[Indeks](../00-README.md) · [Arsitektur](../03-ARCHITECTURE.md) · [Pembagian peran](../MULTI-ROLE-PLAN.md) · [Laporan QA](REPORT.md)

Durasi sesi internal: **40 menit** (masing-masing PIC 8 menit + 8 menit latihan tanya jawab silang). Target: seluruh anggota mampu menjelaskan alur _end-to-end_ Subakti dan menjawab pertanyaan juri di luar modulnya.

## 1. Alur _end-to-end_ singkat (1 menit pembuka)

```text
Landing (/) → POST /api/v1/auth/demo (cookie HttpOnly)
  → /command-center?mode=live → POST /api/v1/runs (202 Accepted)
  → LangGraph 7 typed tools → CP-SAT → Validator independen → Draft (interrupt HITL)
  → SSE /api/v1/runs/{id}/stream → Approval Workbench (PATCH /approve)
  → Gate Readiness (READY/BLOCKED) → Publikasi atomik (atau replanning otomatis)
  → GET /api/v1/public/corridors/tukad-badung-gajah-mada (tanpa login / QR)
```

## 2. Pembagian materi per anggota (4 × 8 menit)

### `@Nanzzyy` (A1) · Agen AI, CP-SAT, Validator, dan Metrik

1. **Orkestrator LangGraph** — [graph.py](../../apps/api/src/subakti_api/planning/graph.py):
   - State murni JSON polos agar _checkpointer_ tidak bergantung tipe kustom.
   - Anggaran ketat: maks. `10` _tool calls_ (`MAX_TOOL_CALLS`) dan `3` percobaan solver (`MAX_SOLVER_ATTEMPTS`).
   - Berhenti wajib di `interrupt` (`AWAITING_HUMAN_APPROVAL`); agen **tidak punya** tool `approve` atau `publish`.
2. **Tujuh _typed tools_** — [tools.py](../../apps/api/src/subakti_api/planning/tools.py):
   `get_corridor_snapshot`, `fetch_micro_weather`, `assess_flood_and_crop_risk`, `optimize_gate_schedule`, `validate_hydraulic_plan`, `evaluate_economic_and_fairness_impact`, `request_human_approval`.
3. **Solver CP-SAT eksak** — [solver.py](../../apps/api/src/subakti_api/planning/solver.py):
   - Domain bukaan diskrit `GRID = 0, 10, ..., 100`.
   - Aritmetika bilangan bulat skala `SM_X10`: `100 * base_flow + sum(max_discharge * x) <= 100 * capacity`.
   - Status `FEASIBLE` tidak pernah dinaikkan menjadi `OPTIMAL`.
4. **Validator independen** — [validator.py](../../apps/api/src/subakti_api/planning/validator.py):
   - Nol impor `ortools` atau `solver.py`; memverifikasi ulang seluruh kendala memakai `Fraction`/`Decimal` eksak.
   - Nilai `None` tidak pernah dianggap `0` (`INSUFFICIENT_DATA`).
5. **Metrik & penjaga narasi LLM** — [metrics.py](../../apps/api/src/subakti_api/planning/metrics.py), [narration.py](../../apps/api/src/subakti_api/planning/narration.py), [llm.py](../../apps/api/src/subakti_api/services/llm.py):
   - Jain Index eksak (`EMPTY_POPULATION` / `ZERO_DENOMINATOR` dikembalikan sebagai `null`, bukan `0`).
   - Klaster ekonomi dengan `overlap_status = UNKNOWN` mengembalikan `CLUSTER_UNITS_UNKNOWN`.
   - Adapter Google AI Studio (`gemini-3.5-flash-lite` via `httpx`, fallback deterministik tanpa kunci) hanya menyusun kalimat rasional tanpa digit; teks LLM yang memuat angka atau klaim terlarang (`optimal`, `setuju`, `final`, `terbit`, `publik`, `otomatis`) ditolak dan diganti templat deterministik.

### `@Oktazz` (A2) · Skema Multi-Koridor, Transaksi, Isolasi, dan Audit

1. **Migrasi `0001`–`0007_hardening`** — [migrations/versions/](../../apps/api/migrations/versions/):
   - `0001`: 15 tabel inti dengan _composite foreign key_ `(corridor_id, id)` untuk mencegah pintu/petak lintas koridor.
   - `0002`: `auth_sessions` berbasis hash token SHA-256 (bukan token mentah di DB).
   - `0003`–`0004`: trigger `enforce_schedule_approval_valid`, `schedule_revisions` _immutable_, larangan hapus langsung revisi, guard status `DRAFT`/`REJECTED`.
   - `0005`: isolasi `weather_snapshots` per `(mode, isolation_session_id)`.
   - `0006`: `agent_run_events`, `frozen_snapshot_json`, idempotensi run & persetujuan.
   - `0007` (PR #32): tabel generik `idempotency_keys` dan `sandbox_sessions`.
2. **Transaksi & konkurensi** — [draft_service.py](../../apps/api/src/subakti_api/services/draft_service.py), [run_service.py](../../apps/api/src/subakti_api/services/run_service.py):
   - `PATCH /api/v1/drafts/{id}` memeriksa `expectedRevision` dengan `SELECT ... FOR UPDATE` dan melempar `409 REVISION_CONFLICT` bila stale.
   - Finalisasi & publikasi ke `corridor_publications` berjalan atomik dalam satu transaksi hanya setelah **seluruh** pintu wajib berstatus `READY`.
   - `BLOCKED` pada kesiapan menandai versi `SUPERSEDED` dan memicu run replanning otomatis sambil mempertahankan kunci slot koordinator.
3. **Isolasi sandbox & proyeksi publik** — [sandbox_service.py](../../apps/api/src/subakti_api/services/sandbox_service.py) (PR #32), [public_service.py](../../apps/api/src/subakti_api/services/public_service.py):
   - Reset sandbox menghapus baris `SANDBOX` sesuai urutan FK tanpa menyentuh `OPERATIONAL`, `DEMO`, maupun `audit_events` (_append-only_).
   - `public_service.py` menggunakan _allowlist_ atribut eksplisit; tidak pernah membocorkan draf, kontak, token, atau catatan internal.

### `@helooanraaw` (A3) · Frontend Next.js, SSE, Peta, dan Halaman Publik

1. **Same-origin proxy** — [next.config.ts](../../apps/web/next.config.ts): rewrite `/api/:path*` → `SUBAKTI_API_ORIGIN` sehingga cookie `HttpOnly` bekerja tanpa CORS lintas origin di browser.
2. **Client SSE & adapter jujur** — [runs.ts](../../apps/web/services/runs.ts), [live-adapter.ts](../../apps/web/services/live-adapter.ts), [snapshot.ts](../../apps/web/services/snapshot.ts):
   - Memakai native browser `EventSource` tanpa dependensi tambahan.
   - Mempertahankan `null` apa adanya (beban per slot tidak pernah difabrikasi).
3. **Command Center & Readiness 1 layar** — [LiveCommandCenter.tsx](../../apps/web/features/command-center/LiveCommandCenter.tsx), [Workbench.tsx](../../apps/web/features/approval/Workbench.tsx), [GateTask.tsx](../../apps/web/features/approval/GateTask.tsx):
   - Pindah koridor langsung menutup SSE dan membersihkan state privat.
   - Hasil non-draf (`INFEASIBLE`, dll.) melepas status `running`, mempertahankan jejak SSE, dan menampilkan alert jelas.
   - Playback timeline 24 jam, toggle `Jadwal awal` vs `Usulan AI`, serta simulator konfirmasi pintu `T-01`..`T-04` dalam satu layar.
4. **Peta & rute QR publik** — [CorridorMap.tsx](../../apps/web/features/corridor/CorridorMap.tsx), [CityMap.tsx](../../apps/web/features/corridor/CityMap.tsx), [Preview.tsx](../../apps/web/app/status/tukad-badung/Preview.tsx):
   - MapLibre dengan fallback skematik SVG bila tile eksternal gagal.
   - Rute `/status/tukad-badung-gajah-mada` membaca API publik tanpa login dan menampilkan galat jujur tanpa fallback mock saat API mati.

### `@kasumadana` (A4) · Narasi Masalah, Batas Model, dan Roadmap

1. **Konteks lapangan & positioning multi-koridor:** Banjir Pasar Badung dan Gajah Mada (10 Sep 2025) sebagai _illustrative reference scenario_. Kawasan niaga hilir tidak memiliki persawahan; Subak/P3A berada di hulu/penyangga, dan entitas `parcels` bersifat opsional (`0..N`) agar platform bersifat _topology-agnostic_.
2. **Batas klaim yang wajib dijaga:** Subakti **tidak** menggerakkan pintu air secara fisik; angka saat ini memakai `SYNTHETIC_MODEL` (`SM_X10`) dan _fixture_ hujan; persentase beban saluran **bukan** peluang banjir.
3. **Roadmap pasca-MVP:** kalibrasi debit fisik (`PHYSICAL_CALIBRATED`), konektor telemetri TMA/BMKG berizin, serta validasi bersama pengelola DAS/P3A.

## 3. Dua belas pertanyaan juri potensial & jawaban ringkas

| #   | Pertanyaan juri                                                        | Jawaban teknis ringkas + rujukan file                                                                                                                                                                                                                                                                                                                                                                        |
| --- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1   | Mengapa tidak memakai LLM saja untuk menghitung bukaan pintu?          | LLM rentan halusinasi numerik. Di Subakti, optimasi dilakukan oleh CP-SAT eksak ([solver.py](../../apps/api/src/subakti_api/planning/solver.py)), diperiksa ulang validator bebas OR-Tools ([validator.py](../../apps/api/src/subakti_api/planning/validator.py)), dan LLM hanya menerjemahkan tujuan & menulis rasional tanpa digit ([narration.py](../../apps/api/src/subakti_api/planning/narration.py)). |
| 2   | Bagaimana membuktikan agen tidak bisa menerbitkan jadwal sendiri?      | `DraftWriterPort` hanya memiliki metode `create_draft`, dijaga tes batas [test_planning_boundary.py](../../apps/api/tests/unit/test_planning_boundary.py). Graf wajib berhenti di `interrupt` (`AWAITING_HUMAN_APPROVAL`).                                                                                                                                                                                   |
| 3   | Apa bedanya status `OPTIMAL` dan `FEASIBLE`?                           | Dipetakan 1-ke-1 dari status CP-SAT di `_map_status` ([solver.py](../../apps/api/src/subakti_api/planning/solver.py)); `FEASIBLE` tidak pernah dinaikkan menjadi `OPTIMAL`.                                                                                                                                                                                                                                  |
| 4   | Mengapa memakai dua lapisan validasi (solver + validator)?             | Validator independen memakai `Fraction`/`Decimal` tanpa mengimpor `ortools` sehingga mampu menangkap sabotase grid, kunci, pintu terhambat, maupun kapasitas ([test_planning_sabotage_q06.py](../../apps/api/tests/unit/test_planning_sabotage_q06.py)).                                                                                                                                                     |
| 5   | Bagaimana mencegah dua koordinator saling menimpa revisi?              | `PATCH /api/v1/drafts/{id}` mengunci baris dengan `SELECT ... FOR UPDATE` dan memeriksa `expectedRevision`; ketidakcocokan mengembalikan `409 REVISION_CONFLICT` ([draft_service.py](../../apps/api/src/subakti_api/services/draft_service.py)).                                                                                                                                                             |
| 6   | Apa yang terjadi bila satu pintu rusak setelah koordinator menyetujui? | Laporan `BLOCKED` menandai versi `SUPERSEDED`, tidak mewarisi kesiapan pintu lain, dan memicu run replanning otomatis dengan kunci slot yang tetap dipertahankan ([draft_service.py](../../apps/api/src/subakti_api/services/draft_service.py)).                                                                                                                                                             |
| 7   | Bagaimana mencegah kebocoran data draf ke halaman QR publik?           | Proyeksi publik disimpan terpisah di `corridor_publications` dengan _allowlist_ atribut ketat ([public_service.py](../../apps/api/src/subakti_api/services/public_service.py)); draf dan mode `SANDBOX` tidak pernah ditulis ke publikasi operasional.                                                                                                                                                       |
| 8   | Bagaimana isolasi demo dan sandbox dari data operasional?              | Constraint CHECK `(mode = 'OPERATIONAL') = (isolation_session_id = '')` diterapkan di semua tabel transaksi (`0003`–`0007_hardening`). Reset sandbox memfilter ketat `mode = 'SANDBOX' AND isolation_session_id = :iso` ([sandbox_service.py](../../apps/api/src/subakti_api/services/sandbox_service.py)).                                                                                                  |
| 9   | Apa yang terjadi bila API Open-Meteo atau Gemini down?                 | Jika Gemini gagal/tanpa kunci, `build_planner_model()` beralih ke `DeterministicPlannerModel` dan templat rasional deterministik ([llm.py](../../apps/api/src/subakti_api/services/llm.py)). Jika cuaca gagal pada mode operasional, sistem menahan perencanaan (`WEATHER_UNAVAILABLE`) dan tidak menerbitkan jadwal berbahaya.                                                                              |
| 10  | Mengapa ada persentase beban `132%`, apakah itu peluang banjir?        | Bukan. Itu rasio debit terhadap kapasitas aman model (`100 × debit / kapasitas`). Di UI dijelaskan eksplisit bahwa nilai di atas `100%` berarti melebihi kapasitas aman model, bukan probabilitas banjir.                                                                                                                                                                                                    |
| 11  | Mengapa memakai `EventSource` native dan Next.js rewrite?              | Minim dependensi (YAGNI), mendukung pemulihan `Last-Event-ID`, dan rewrite `/api/:path*` menjaga cookie `HttpOnly` tetap same-origin ([next.config.ts](../../apps/web/next.config.ts), [runs.ts](../../apps/web/services/runs.ts)).                                                                                                                                                                          |
| 12  | Apakah sistem ini hanya untuk Tukad Badung?                            | Tidak. Skema database mendukung multi-koridor (`corridors`, `zones`, `gates`, _composite FK_), dan `parcels` opsional (`0..N`) untuk koridor drainase perkotaan murni. Tukad Badung adalah skenario validasi awal.                                                                                                                                                                                           |
