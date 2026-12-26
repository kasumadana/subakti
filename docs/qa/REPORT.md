# Laporan QA dan keputusan kandidat rilis Subakti

[Indeks](../00-README.md) · [Matriks uji](../09-TEST-PLAN.md) · [Prosedur rilis](../RELEASE-RUNBOOK.md) · [Baseline awal](BASELINE.md)

Laporan ini mencatat bukti pengujian nyata baik pada kandidat lokal maupun pada URL **production** aktif (`https://subakti.vercel.app`) setelah deployment `#12` dan verifikasi E2E `#13`.

## Identitas putaran

| Kolom                                                           | Isi penguji                                                                                                                                                                                                                                                                                                                    |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Tanggal, jam dan zona waktu                                     | 27 Desember 2026 · WITA (`Asia/Makassar`)                                                                                                                                                                                                                                                                                      |
| Penguji, peninjau dan lingkup                                   | Tim Subakti (E2E produksi otomatis + smoke check browser bersih); peninjau target `@kasumadana`, `@Oktazz`, `@Nanzzyy`, `@helooanraaw`                                                                                                                                                                                        |
| SHA lengkap, perubahan lokal, lingkungan dan URL layak dibagi   | `main@b6ebcb5` (PR #35 & #36 merged) · **Vercel Hobby Services (`sin1`) + Neon PostgreSQL 16 (`aws-ap-southeast-1`)** · URL: `https://subakti.vercel.app` · QR: `https://subakti.vercel.app/status/tukad-badung-gajah-mada`                                                                                                     |
| Versi API, skema basis data, model, alat, seed, sumber dan mode | Subakti API `0.4.0` (FastAPI `0.168.1`) · Skema Alembic `0007_hardening` · OR-Tools `9.15.6755` · LangGraph `>=1.3,<2.0` · LLM default `gemini-3.5-flash-lite` (fallback deterministik saat tanpa kunci) · Next.js `16.5.1` · React `19.2.0` · MapLibre `5.24.2` · `RUN_EXECUTION_MODE=inline` · Seed `demo_hujan_hulu.py` (`SYNTHETIC_DEMO`) |
| Perangkat, peramban, viewport dan jaringan                      | Cloud `sin1` (HTTPS) + verifikasi klien Python `httpx` (*incognito*) & Chromium browser verifier (uji kamera ponsel fisik lintas jaringan masih menunggu cek perangkat tim)                                                                                                                                                    |
| Prasyarat, cara inisialisasi dan pemulihan data uji             | `alembic upgrade head` (`0001` → `0007_hardening`) → `python -m migrations.seeds.demo_hujan_hulu` (2× idempotent) · Reset sandbox lewat `POST /api/v1/sandbox/sessions/current/reset` (`{}`)                                                                                                                                     |

## Hasil uji E2E 3 skenario krisis di production (`https://subakti.vercel.app`)

Dijalankan langsung terhadap URL *production* (`main@b6ebcb5`) tanpa cookie awal untuk memvalidasi `#12` dan `#13`:

- **Smoke check publik & autentikasi (tanpa login Vercel / *incognito*):**
  - `GET /healthz` → `200`, `{"status": "ok", "env": "production"}` (`193.7 ms`).
  - Halaman `/`, `/command-center?mode=live`, `/status/tukad-badung-gajah-mada`, `/master-data`, `/bali` → semua `200` (`46.6–103.5 ms`).
  - `GET /api/v1/public/corridors/tukad-badung-gajah-mada` → `200`, `schemaVersion: 0.3.0`, `publicationState: PUBLISHED`, `privateKeyLeaks: []`.
  - `POST /api/v1/auth/demo` (`coord_1`) → `200`, `Set-Cookie` memuat `HttpOnly; SameSite=Lax; Secure`.

| Skenario produksi                                           | Bukti ID proses / draf                                | Status / Outcome                             | Metrik utama                                                                                 | Durasi terukur                         |
| ----------------------------------------------------------- | ----------------------------------------------------- | -------------------------------------------- | -------------------------------------------------------------------------------------------- | -------------------------------------- |
| **S1 · Hujan ekstrem hulu → setuju → semua pintu READY**    | `run_d8d18ad641a94a33` → `ver_8ddf509629bf4834`       | `VALID` · `APPROVED_PENDING_READINESS` → `FINAL` (`finalized: true`, `publishedInDemo: true`) | `hilir 132.0000% → 100.0000%` (`-32.0000`), `induk 48% → 44%`, Jain `1.0000 → 1.0000`, `exposedUnits null → 0.0000`, `12` event SSE (`x-accel-buffering: no`, `cache-control: no-cache, private, no-cache, no-transform`), replay idempotensi `approve` `200`, pintu wajib `T-01..T-04` | `POST /runs`: `457.9 ms` · SSE: `88.6 ms` |
| **S2 · `T-03` `BLOCKED` → replan otomatis → setujui revisi** | `run_74e979cc49b84c42` → replan `run_f3c4dd0c09fc411e` → `ver_58f4f6492c464e28` | `VALID` · `APPROVED_PENDING_READINESS` (`approved: true`) | `maxBlockedGateOpeningPct: 30`, `hilir 132.0000% → 100.0000%`, Jain `1.0000 → 1.0000`        | Total alur S2: `1552.5 ms`             |
| **S3 · Sandbox `3.0×` tidak layak → reset terisolasi**      | `sbx_f02a45e67e60` · `run_d36d95d0edc04b11`           | `FAILED` · `NO_VALID_PLAN` (`INFEASIBLE_CAPACITY`), `draftVersionId: null` | Reset `POST /api/v1/sandbox/sessions/current/reset` (`{}`) → `200`; proyeksi QR publik anonim (`ILLUSTRATIVE_SEED`, `SYNTHETIC_DEMO_FIXTURE`) **100% tidak berubah** | Total alur S3: `383.9 ms`              |

- **Vercel Runtime Logs (`error`/`fatal`, jendela 30 menit):** `0` galat ditemukan.
- **Verifikasi visual browser bersih (`https://subakti.vercel.app`):**
  - `/` (`200`, `0` console error, `0` request gagal dari `24` request).
  - Klik **Masuk Mode Demo** → `/command-center?mode=live` (`200`, `0` console error, `0` request gagal dari `48` request; `/auth/demo`, `/auth/me`, `/corridors`, `/snapshot`, `/drafts` seluruhnya `200`).
  - Setelah **Keluar** (anonim) → `/status/tukad-badung-gajah-mada` (`200`, `0` console error, `0` request gagal; menampilkan `PUBLISHED`, `Jadwal final simulasi`, `SYNTHETIC_DEMO_FIXTURE`, `FRESH`, `SCHEMATIC_ONLY`, tanpa data privat).

## Hasil 3 skenario krisis inti (T-13, terukur lokal)

Sumber pengukuran: [test_crisis_scenarios_t13.py](../../apps/api/tests/unit/test_crisis_scenarios_t13.py) menjalankan graf LangGraph nyata, 7 _typed tools_, solver CP-SAT OR-Tools, validator independen, dan kalkulasi metrik pada topologi `demo_hujan_hulu` (`HUJAN_HULU_FIXTURE_MM`, `1` _cold run_ + `5` _warm run_ per skenario, _in-memory_ `DraftWriterPort`, model perencana deterministik).

| Skenario                                                      | Outcome & Reason                           | Status solver / validator | Tool calls / Solver attempts | Drafts | Cold (ms) | Warm median (ms) | Warm maks (ms) |
| ------------------------------------------------------------- | ------------------------------------------ | ------------------------- | ---------------------------- | ------ | --------- | ---------------- | -------------- |
| **S1 · Hujan ekstrem hulu** (`multiplier=1.0`)                | `AWAITING_HUMAN_APPROVAL` (`None`)         | `OPTIMAL` / `VALID`       | `7` / `1`                    | `1`    | `44.8`    | `34.4`           | `35.0`         |
| **S2 · Hambatan pintu `T-03`** (`blocked=T-03`, aktual `30%`) | `AWAITING_HUMAN_APPROVAL` (`None`)         | `OPTIMAL` / `VALID`       | `7` / `1`                    | `1`    | `70.8`    | `32.4`           | `32.9`         |
| **S3a · Hujan ekstrem `3×` (tidak layak)**                    | `NO_VALID_PLAN` (`INFEASIBLE_CAPACITY`)    | —                         | `4` / `1`                    | `0`    | `20.8`    | `20.4`           | `21.3`         |
| **S3b · Cuaca tidak tersedia**                                | `DATA_UNAVAILABLE` (`WEATHER_UNAVAILABLE`) | —                         | `2` / `0`                    | `0`    | `10.1`    | `9.6`            | `9.9`          |

### Rincian metrik S1 dan S2 (horizon 24 jam, `SM_X10`)

| Zona                      | Baseline puncak (%) | Usulan puncak (%) | Delta (poin %) |
| ------------------------- | ------------------- | ----------------- | -------------- |
| `hulu` (Hulu Penatih)     | `16.0000`           | `16.0000`         | `0.0000`       |
| `subak` (Subak Sembung)   | `42.5000`           | `42.5000`         | `0.0000`       |
| `induk` (Induk Renon)     | `48.0000`           | `44.0000`         | `-4.0000`      |
| `retensi` (Kolam Retensi) | `25.0000`           | `25.0000`         | `0.0000`       |
| `hilir` (Gajah Mada)      | `132.0000`          | `100.0000`        | `-32.0000`     |

- **Jain Index (`baseline → proposed`):** `1.0000 → 1.0000` pada S1 dan S2 (seluruh petak sawah tetap terpenuhi).
- **Eksposur unit klaster (`baseline → proposed`):** `null (CLUSTER_UNITS_UNKNOWN) → 0.0000` karena kedua klaster ekonomi memiliki `overlap_status = UNKNOWN` saat zona `hilir` melewati 100%, sedangkan pada jadwal usulan puncak `hilir` tepat `100.0000%` sehingga tidak ada klaster yang terpapar di atas ambang.
- **Batasan:** Angka berasal dari model sintetis (`SYNTHETIC_MODEL`) dan _fixture_ hujan `HUJAN_HULU_FIXTURE_MM`; bukan klaim kalibrasi hidrologi fisik maupun nilai kerugian rupiah.

## Bukti smoke test full-stack (PR #32, 24 Desember 2026)

Dijalankan lokal dengan PostgreSQL 16 Docker (`0007_hardening`), `uvicorn :8000`, dan `next start :3000` (`SUBAKTI_API_ORIGIN=http://127.0.0.1:8000`):

- `/healthz` → `{'status': 'ok', 'env': 'development'}`
- Halaman `/`, `/command-center`, `/master-data`, `/status/tukad-badung-gajah-mada` → HTTP `200`
- `GET /api/v1/public/corridors/tukad-badung-gajah-mada` → `200`, `schemaVersion: 0.3.0`, `publicationState: PUBLISHED` (`SYNTHETIC_DEMO_FIXTURE`)
- `POST /api/v1/auth/demo` (`coord_1`) → `200` (`cookie: True`)
- `GET /api/v1/corridors/cor-tukad-badung/snapshot` → `200`
- `POST /api/v1/runs` → `202` → `GET /api/v1/runs/{id}/stream` → `200`, `x-accel-buffering: no`, `run_finished` diterima utuh
- `POST /api/v1/drafts/{id}/approve` → `APPROVED_PENDING_READINESS`
- `POST /api/v1/drafts/{id}/readiness` dengan `idempotencyKey` replay → `200` identik
- `POST /api/v1/sandbox/sessions` → `201` → `POST /api/v1/sandbox/sessions/current/reset` → `200` (`resetCount: 1`)

## Matriks Q01–Q18 & cakupan F01–F12

| ID Q dan F    | Bukti / perintah                                                                      | Hasil teramati                                                                                                      | Status                                                                                       | Pemilik tindak lanjut                    |
| ------------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- | ---------------------------------------- |
| Q01 · F01     | `test_auth_and_master_q01_q02.py`, `master.test.ts`                                   | Login/demo, RBAC, sesi kedaluwarsa/cabut, isolasi sesi terverifikasi lokal                                          | LULUS                                                                                        | `@Oktazz` (uji ulang prod)               |
| Q02 · F02     | `test_auth_and_master_q01_q02.py`, `master-data.spec.ts`                              | Perubahan master berversi, `409 MASTER_VERSION_CONFLICT`, audit ID tercatat                                         | LULUS                                                                                        | `@Oktazz`, `@helooanraaw`                |
| Q03 · F03     | `test_weather_adapter.py`, `test_snapshot_weather_public_t07.py`                      | 24 interval Open-Meteo selaras, slot hilang tetap `null`, fallback berlabel `UNAVAILABLE`                           | LULUS                                                                                        | `@Oktazz`                                |
| Q04 · F04     | `test_planning_graph.py`, `test_crisis_scenarios_t13.py`                              | 7 alat bertipe, batas `10/3`, jeda `AWAITING_HUMAN_APPROVAL`, tanpa auto-approve                                    | LULUS                                                                                        | `@Nanzzyy`                               |
| Q05 · F05     | `test_planning_solver.py`, `test_crisis_scenarios_t13.py`                             | S1/S2 `OPTIMAL`, S3a `NO_VALID_PLAN / INFEASIBLE_CAPACITY`                                                          | LULUS                                                                                        | `@Nanzzyy`                               |
| Q06 · F06     | `test_planning_sabotage_q06.py`, `test_planning_validator.py`                         | Validator independen (tanpa OR-Tools) menolak jadwal rusak & guard DB aktif                                         | LULUS                                                                                        | `@Nanzzyy`, `@Oktazz`                    |
| Q07 · F07     | `workflow.spec.ts`, `test_runs_approval_publish_t09.py`, E2E produksi S1/S2           | Edit/kunci, `409 REVISION_CONFLICT`, setujui berhenti di `APPROVED_PENDING_READINESS`; terverifikasi di URL produksi | LULUS                                                                                        | `@helooanraaw`                           |
| Q08 · F08     | `test_runs_approval_publish_t09.py`, `test_hardening_sandbox_t12.py`, E2E produksi S1/S2 | Konfirmasi parsial, `T-03 BLOCKED` memicu replanning otomatis (`ver_58f4f6492c464e28`), finalisasi atomik setelah `T-01..T-04 READY` | LULUS                                                                                        | `@Oktazz`, `@helooanraaw`                |
| Q09 · F09     | `atlas.spec.ts`, `navigation.spec.ts`, browser smoke check produksi                   | Fallback skematik SVG, marker & warna kapasitas, navigasi keyboard, `0` error di produksi                           | LULUS                                                                                        | `@helooanraaw`                           |
| Q10 · F10     | `atlas.spec.ts`, `LiveCommandCenter.tsx`, browser smoke check produksi              | Slider 24 jam, playback timer, toggle `Jadwal awal` vs `Usulan AI` tampil bersih di produksi (beban per slot live tetap jujur `—` saat belum tersedia) | LULUS                                                                                        | `@helooanraaw`                           |
| Q11 · F11     | `test_hardening_sandbox_t12.py`, E2E produksi S3 (`sbx_f02a45e67e60`)                 | Reset `SANDBOX` di produksi (`200`) hanya menghapus baris sesi sendiri; QR publik & `audit_events` utuh             | LULUS                                                                                        | `@Oktazz`                                |
| Q12 · F12     | `navigation.spec.ts`, smoke test & browser check `/status/tukad-badung-gajah-mada`    | Proyeksi allowlist anonim `0.3.0 PUBLISHED`, `0` kebocoran kunci privat, tanpa login di produksi                    | LULUS                                                                                        | `@helooanraaw`, `@Oktazz`                |
| Q13 · F07–F08 | `test_runs_approval_publish_t09.py`, `test_hardening_sandbox_t12.py`, replay S1 prod  | Konflik revisi `409`, `idempotency_keys`, replay `approve` `200` di produksi                                        | LULUS                                                                                        | `@Oktazz`                                |
| Q14 · F05–F07 | `test_planning_metrics.py`, `test_crisis_scenarios_t13.py`, E2E produksi S1/S2        | Jain Index `1.0000 → 1.0000` & `CLUSTER_UNITS_UNKNOWN` jujur tanpa nol palsu                                        | LULUS                                                                                        | `@Nanzzyy`                               |
| Q15 · F04     | `test_runs_approval_publish_t09.py`, `test_hardening_sandbox_t12.py`, SSE prod S1     | `Last-Event-ID`, `agent_run_events`, deduplikasi `(run_id, draft_key)`, `x-accel-buffering: no`, `88.6 ms` di prod  | LULUS                                                                                        | `@Oktazz`                                |
| Q16 · F01–F12 | `test_schema_and_seed.py`, `test_planning_boundary.py`                                | `audit_events` _append-only_, `planning/` bebas impor DB/HTTP/kredensial                                            | LULUS                                                                                        | `@Oktazz`, `@Nanzzyy`                    |
| Q17 · F01–F12 | Uji pengguna awam bersama A4 & A3                                                     | Belum dilakukan dengan peserta eksternal                                                                            | BELUM DIUJI                                                                                  | `@kasumadana`, `@helooanraaw`            |
| Q18 · F01–F12 | Uji browser bersih & E2E pada `https://subakti.vercel.app` + cek QR ponsel            | Browser bersih, login demo 1-klik, SSE, & QR anonim `PUBLISHED` lulus di cloud; pindai kamera ponsel fisik lintas jaringan menunggu cek tim | PARSIAL (cloud & browser bersih lulus; pindai kamera ponsel fisik menunggu cek perangkat tim) | `@kasumadana`, `@Oktazz`, `@helooanraaw` |

## Cacat terbuka

Tidak ada cacat **S1/S2** yang terbuka pada deployment produksi `https://subakti.vercel.app` (`main@b6ebcb5`). `T12-DEPLOY` dan `T13-PROD` telah **ditutup** melalui verifikasi produksi di atas.

Tindak lanjut non-kode sebelum pengumpulan:

- Uji pindai QR fisik melalui kamera ponsel lintas jaringan (`Q18`). Pemilik: `@kasumadana`, `@helooanraaw`.
- Uji kegunaan singkat bersama pengguna awam (`Q17`) bila waktu tim mencukupi sebelum 6 Januari 2027. Pemilik: `@kasumadana`, `@helooanraaw`.

## Ringkasan untuk ketua

- **Status deployment & pengujian:** **PRODUKSI AKTIF & LULUS** di `https://subakti.vercel.app` (Neon PostgreSQL 16 `aws-ap-southeast-1` + Vercel Hobby Services `sin1`, 100% gratis). `257` tes API (`pytest` dengan Postgres), `30` Vitest, `43` Playwright, serta E2E 3 skenario krisis di produksi (`S1`, `S2`, `S3`), *runtime logs* (`0` error/fatal), dan verifikasi visual browser bersih seluruhnya **lulus**.
- **Klaim yang aman digunakan:** Orkestrator LangGraph 7-tool + solver CP-SAT eksak + validator independen + gerbang HITL + replanning otomatis + proyeksi publik anonim + isolasi sandbox sudah berjalan nyata di cloud publik (`hilir 132% → 100%`, Jain `1.0000`, `maxBlockedGateOpeningPct: 30` saat `T-03 BLOCKED`, penolakan aman `NO_VALID_PLAN / INFEASIBLE_CAPACITY` pada hujan `3.0×`).
- **Keputusan yang diusulkan:** **Siap dipakai untuk perekaman video *one-take* (`#17`), tangkapan layar proposal/poster (`#11`/`#15`), dan verifikasi QR kamera ponsel fisik sebelum 6 Januari 2027.**
