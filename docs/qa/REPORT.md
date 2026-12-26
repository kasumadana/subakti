# Laporan QA dan keputusan kandidat rilis Subakti

[Indeks](../00-README.md) · [Matriks uji](../09-TEST-PLAN.md) · [Prosedur rilis](../RELEASE-RUNBOOK.md) · [Baseline awal](BASELINE.md)

Laporan ini mencatat bukti pengujian nyata pada kandidat lokal (**bukan** klaim produksi). Pengujian ulang pada URL _production_ cloud wajib ditambahkan setelah PR #31 dan PR #32 di-merge serta deployment `#12` aktif.

## Identitas putaran

| Kolom                                                           | Isi penguji                                                                                                                                                                                                                                                                                                     |
| --------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Tanggal, jam dan zona waktu                                     | 25 Desember 2026 · WITA (`Asia/Makassar`)                                                                                                                                                                                                                                                                       |
| Penguji, peninjau dan lingkup                                   | Tim Subakti (verifikasi otomatis lokal + review PR terbuka); peninjau target `@kasumadana`, `@Oktazz`, `@Nanzzyy`, `@helooanraaw`                                                                                                                                                                               |
| SHA lengkap, perubahan lokal, lingkungan dan URL layak dibagi   | `develop@8e78803` (PR #31 merged) · PR #32 (`34e1db3` + perbaikan lokal `1c65547`) · `local-docker-staging + unit-planning` · URL produksi: **belum ada**                                                                                                                                                       |
| Versi API, skema basis data, model, alat, seed, sumber dan mode | Subakti API `0.4.0` (FastAPI `0.168.1`) · Skema Alembic `0007_hardening` · OR-Tools `9.15.6755` · LangGraph `>=1.3,<2.0` · LLM default `gemini-3.5-flash-lite` (fallback deterministik saat tanpa kunci) · Next.js `16.5.1` · React `19.2.0` · MapLibre `5.24.2` · Seed `demo_hujan_hulu.py` (`SYNTHETIC_DEMO`) |
| Perangkat, peramban, viewport dan jaringan                      | Windows · Python 3.12 · PostgreSQL 16 (Docker `subakti-postgres-dev`) · Chromium Playwright (`1440×900`, `1366×768`, `1280×720`, `1024×768`, `390×844`, `320×640`, `640×360`)                                                                                                                                   |
| Prasyarat, cara inisialisasi dan pemulihan data uji             | `alembic upgrade head` → `python -m migrations.seeds.demo_hujan_hulu` (2× idempotent) · Reset sandbox lewat `POST /api/v1/sandbox/sessions/current/reset`                                                                                                                                                       |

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
| Q07 · F07     | `workflow.spec.ts` (42/42 Playwright mock-route), `test_runs_approval_publish_t09.py` | Edit/kunci, `409 REVISION_CONFLICT`, tolak/setujui berhenti di `APPROVED_PENDING_READINESS`                         | PARSIAL (API integrasi + Playwright mock-route lulus; uji browser penuh menunggu production) | `@helooanraaw`                           |
| Q08 · F08     | `test_runs_approval_publish_t09.py`, `test_hardening_sandbox_t12.py`                  | Konfirmasi parsial, `BLOCKED` memicu replanning, finalisasi atomik setelah semua pintu siap                         | LULUS                                                                                        | `@Oktazz`, `@helooanraaw`                |
| Q09 · F09     | `atlas.spec.ts`, `navigation.spec.ts`                                                 | Fallback skematik SVG, marker & warna kapasitas, navigasi keyboard                                                  | LULUS                                                                                        | `@helooanraaw`                           |
| Q10 · F10     | `atlas.spec.ts`, `LiveCommandCenter.tsx`                                              | Slider 24 jam, playback timer, toggle `Jadwal awal` vs `Usulan AI` (bukaan pintu; beban per slot live masih `null`) | PARSIAL (UI + mock-route lulus; uji browser penuh menunggu production)                       | `@helooanraaw`                           |
| Q11 · F11     | `test_hardening_sandbox_t12.py`                                                       | Reset `SANDBOX` hanya menghapus baris sesi sendiri; `OPERATIONAL` & `audit_events` utuh                             | LULUS                                                                                        | `@Oktazz`                                |
| Q12 · F12     | `navigation.spec.ts`, smoke test `/api/v1/public/corridors/tukad-badung-gajah-mada`   | Proyeksi allowlist anonim `0.3.0 PUBLISHED`, tanpa fallback mock saat API mati                                      | LULUS                                                                                        | `@helooanraaw`, `@Oktazz`                |
| Q13 · F07–F08 | `test_runs_approval_publish_t09.py`, `test_hardening_sandbox_t12.py`                  | Konflik revisi `409`, `idempotency_keys`, `409 IDEMPOTENCY_PAYLOAD_MISMATCH`                                        | LULUS                                                                                        | `@Oktazz`                                |
| Q14 · F05–F07 | `test_planning_metrics.py`, `test_crisis_scenarios_t13.py`                            | Jain Index & `CLUSTER_UNITS_UNKNOWN` jujur tanpa nol palsu                                                          | LULUS                                                                                        | `@Nanzzyy`                               |
| Q15 · F04     | `test_runs_approval_publish_t09.py`, `test_hardening_sandbox_t12.py`                  | `Last-Event-ID`, `agent_run_events`, deduplikasi `(run_id, draft_key)` & header SSE                                 | LULUS                                                                                        | `@Oktazz`                                |
| Q16 · F01–F12 | `test_schema_and_seed.py`, `test_planning_boundary.py`                                | `audit_events` _append-only_, `planning/` bebas impor DB/HTTP/kredensial                                            | LULUS                                                                                        | `@Oktazz`, `@Nanzzyy`                    |
| Q17 · F01–F12 | Uji pengguna awam bersama A4 & A3                                                     | Belum dilakukan dengan peserta eksternal                                                                            | BELUM DIUJI                                                                                  | `@kasumadana`, `@helooanraaw`            |
| Q18 · F01–F12 | Uji perangkat bersih pada URL _production_ + QR ponsel                                | Menunggu merge PR #31/#32 & deployment cloud `#12`                                                                  | BELUM DIUJI                                                                                  | `@kasumadana`, `@Oktazz`, `@helooanraaw` |

## Cacat terbuka

Tidak ada cacat **S1/S2** yang terbuka pada kandidat lokal saat pengujian ini. Daftar tindak lanjut operasional:

- `T12-DEPLOY` · `S2` (penahan rilis publik) · Provisioning PostgreSQL 16 managed, Railway/Render (`apps/api/Dockerfile`), Vercel (`SUBAKTI_API_ORIGIN`), dan uji _incognito_ URL production. Pemilik: `@Oktazz`, `@helooanraaw`.
- `T13-PROD` · `S2` (penahan penutupan `#13`) · Re-run 3 skenario krisis langsung di URL production dan lampirkan latensi jaringan nyata. Pemilik: `@Nanzzyy`, `@Oktazz`, `@helooanraaw`.

## Ringkasan untuk ketua

- **Status pengujian lokal:** `249` tes API (`pytest` dengan Postgres pada PR #32) + `221` unit test API (termasuk `4` tes krisis T-13 baru pada branch ini), `28` Vitest, dan `42` Playwright **lulus**.
- **Klaim yang aman digunakan:** Orkestrator LangGraph 7-tool + solver CP-SAT eksak + validator independen + gerbang HITL + proyeksi publik anonim + isolasi sandbox sudah berjalan nyata secara lokal dan terdokumentasi metriknya (`hilir` `132% → 100%` pada S1/S2, penolakan aman pada S3a/S3b).
- **Keputusan yang diusulkan:** **Kandidat lokal lulus; tahan rilis produksi sampai PR #32 diverifikasi ulang dengan Docker & di-merge, deploy cloud `#12` selesai, serta Q17/Q18 & uji _production_ `#13` dijalankan.**
