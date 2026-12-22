# Subakti

**Platform Orkestrasi Tata Air Lintas Koridor Agro-Urban dan Perkotaan Berbasis Agen AI**

Subakti membantu koordinator tata air menyelaraskan kapasitas saluran hilir, tampungan retensi, dan kebutuhan irigasi hulu atau penyangga dalam satu alur keputusan yang dapat diaudit. Arsitekturnya bersifat _topology-agnostic_ dengan entitas petak (`parcels`) opsional (`0..N`) per koridor sehingga dapat dikonfigurasi baik untuk koridor agro-urban maupun drainase perkotaan murni. **Koridor Tukad Badung – Gajah Mada, Denpasar** dipakai sebagai skenario contoh validasi awal berdasarkan konteks kejadian banjir 10 September 2025.

> **Batas sistem:** Subakti merupakan perangkat bantu keputusan operasional dengan data demo sintetis berlabel eksplisit. Aplikasi ini bukan sistem peringatan dini bencana resmi pemerintah, bukan simulasi hidrodinamika tiga dimensi, dan tidak menggerakkan pintu air secara otomatis tanpa persetujuan manusia.

Tautan panduan internal: [Indeks Tim](docs/00-README.md) · [Frontend (`apps/web`)](apps/web/README.md) · [Backend (`apps/api`)](apps/api/README.md) · [Kontrak API](docs/06-API-CONTRACT.md) · [Lisensi MIT](LICENSE)

---

## Fitur Utama

| Modul                            | Cakupan                                                                                                                                                                                                              | Status per 22 Desember 2026                                                                   |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| **F01–F02 Auth dan Master**      | Sesi cookie `HttpOnly` / Bearer, RBAC (`COORDINATOR` dan `GATEKEEPER`), sesi demo satu klik, serta master data koridor berversi (`/master-data`).                                                                    | Aktif di `develop` (terhubung API nyata `BE-02`).                                             |
| **F03 Snapshot dan Cuaca**       | Daftar koridor, _frozen snapshot_ `v0.3.0` baca-saja, adapter Open-Meteo (nilai hilang tetap `null` beralasan), dan cadangan _fixture_ sintetis.                                                                     | Aktif di `develop` (`BE-03`).                                                                 |
| **F04–F06 Inti AI dan Optimasi** | Orkestrator LangGraph 12 node (`interrupt`/`Command(resume)`), tujuh _typed tools_, solver OR-Tools CP-SAT, validator independen, dan penjaga `narration.py`.                                                        | Inti `planning/` aktif di `develop` (PR #24 dan #25).                                         |
| **F04–F08 API dan Publish**      | `POST /api/v1/runs`, aliran SSE `/stream` (`Last-Event-ID`), `PATCH /drafts/{id}`, `approve`/`reject`, kesiapan pintu (`READY`/`BLOCKED`), publikasi atomik, dan adapter Google AI Studio (`gemini-3.5-flash-lite`). | Menunggu tinjauan di [PR #29](https://github.com/kasumadana/subakti/pull/29) (`#9`).          |
| **F09–F11 Antarmuka**            | Halaman pengantar `/`, pemilih jaringan `/bali`, serta pusat kendali `/command-center` (MapLibre GL JS + SVG skematik, linimasa 24 jam WITA, simulator penjaga pintu).                                               | Berjalan dengan data simulasi (`services/mock.ts`); integrasi API penuh dijadwalkan di `#10`. |
| **F12 Status Publik QR**         | Rute anonim `/status/tukad-badung-gajah-mada` dan alias `/status/tukad-badung` (`/status/[slug]`) tanpa masuk akun dan tanpa `localStorage`.                                                                         | Aktif di `develop` (terhubung langsung ke `GET /api/v1/public/corridors/{slug}`).             |

---

## Teknologi dan Versi Terkunci

Versi berikut diambil langsung dari `apps/web/pnpm-lock.yaml` dan `apps/api/uv.lock`.

| Lapisan                | Teknologi dan Versi                                                                                                                  |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| **Frontend**           | Next.js `16.5.1`, React `19.3.1`, TypeScript `5.9.3`, CSS Modules dan CSS Variables (`styles/tokens.css`, tanpa Tailwind CSS)        |
| **Antarmuka dan Peta** | MapLibre GL JS `5.24.2`, Lucide `1.91.0`, Fontsource `5.3.1` (Atkinson Hyperlegible Next dan Newsreader)                             |
| **Backend dan API**    | Python `3.12` (`>=3.12,<3.14`), FastAPI `0.168.1`, Uvicorn `0.57.0`, Pydantic `2.14.4`, Pydantic Settings `2.16.4`, HTTPX `0.29.0`   |
| **Basis Data**         | PostgreSQL `16`, SQLAlchemy `2.1.10`, Alembic `1.20.1`, Psycopg `3.3.10`                                                             |
| **AI dan Optimasi**    | LangGraph `1.3.5`, Google OR-Tools CP-SAT `9.15.6755`, Google AI Studio REST (`gemini-3.5-flash-lite` pada PR #29, opsional via env) |
| **Pengujian dan Lint** | Vitest `4.1.12`, Playwright `1.66.0`, ESLint `9.39.5`, Prettier `3.10.3`, Pytest `8.4.2`, Ruff `0.17.7`                              |

---

## Prasyarat Sistem

- **Node.js** 24 LTS (minimum `20.9+`) dan **pnpm**
- **Python** `3.12` atau `3.13` dan **[`uv`](https://docs.astral.sh/uv/)**
- **Docker** dan **Docker Compose** (untuk PostgreSQL 16 lokal pada port `54329`)
- **Google Chrome** lokal (untuk menjalankan pengujian E2E Playwright)

---

## Variabel Lingkungan

Salin `apps/api/.env.example` menjadi `apps/api/.env`. **Jangan menyimpan berkas `.env` atau nilai rahasia ke repositori Git.**

| Berkas / Layanan | Variabel                                                                                     | Keterangan dan Nilai Bawaan                                                                                 |
| ---------------- | -------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `apps/api/.env`  | `APP_ENV`                                                                                    | Lingkungan aplikasi (`development`).                                                                        |
| `apps/api/.env`  | `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`                                          | Konfigurasi container PostgreSQL 16 lokal (`subakti`, isi secara lokal, `subakti_dev`).                     |
| `apps/api/.env`  | `DATABASE_URL`                                                                               | DSN PostgreSQL (`postgresql+psycopg://subakti:<POSTGRES_PASSWORD>@127.0.0.1:54329/subakti_dev`).            |
| `apps/api/.env`  | `CORS_ALLOWED_ORIGINS`                                                                       | Origin frontend yang diizinkan (`http://localhost:3000`).                                                   |
| `apps/api/.env`  | `AUTH_COOKIE_NAME`, `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_SESSION_TTL_MINUTES` | Pengaturan cookie sesi `HttpOnly` (`subakti_session`, `false` di lokal, `lax`, `480`).                      |
| `apps/api/.env`  | `DEMO_LOGIN_ENABLED`                                                                         | Mengaktifkan sesi demo satu klik (`true` untuk demo atau lokal).                                            |
| `apps/api/.env`  | `SUBAKTI_DEMO_PASSWORD`                                                                      | Opsional: kata sandi lokal akun demo (tanpa kata sandi tertanam di repositori).                             |
| `apps/api/.env`  | `OPEN_METEO_BASE_URL`, `OPEN_METEO_TIMEOUT_SECONDS`, `WEATHER_STALE_THRESHOLD_MINUTES`       | Konfigurasi adapter cuaca Open-Meteo (`https://api.open-meteo.com/v1/forecast`, `8.0`, `90`).               |
| `apps/api/.env`  | `GEMINI_API_KEY`, `GEMINI_MODEL`                                                             | Opsional (PR #29): kunci Google AI Studio untuk model `gemini-3.5-flash-lite`; kosong = mode deterministik. |
| `apps/web`       | `SUBAKTI_API_ORIGIN`                                                                         | Target proxy `/api/*` di `next.config.ts` (bawaan `http://127.0.0.1:8000`).                                 |
| `apps/web`       | `PW_CHANNEL`, `BASE_URL`                                                                     | Opsional untuk Playwright bila memakai channel peramban atau server eksternal tertentu.                     |

---

## Memulai dan Instalasi Lokal

### Sisi Backend (`apps/api`)

```sh
cd apps/api
cp .env.example .env
# Isi POSTGRES_PASSWORD dan DATABASE_URL pada .env lokal
uv sync --frozen
docker compose -f docker-compose.dev.yml up -d --wait
uv run alembic upgrade head
uv run python -m migrations.seeds.demo_hujan_hulu
uv run uvicorn subakti_api.main:app --reload --host 127.0.0.1 --port 8000
```

### Sisi Frontend (`apps/web`)

Buka terminal baru dari direktori utama repositori:

```sh
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

Aplikasi dapat diakses pada alamat yang dicetak Next.js (umumnya `http://localhost:3000`). Instalasi di `apps/web` mengaktifkan _hook_ prakommit Husky (Prettier, pemeriksaan tipe, dan tes unit; jalankan `ruff` lewat `uv` bila mengubah berkas Python).

### Menjalankan Pengujian

```sh
# Backend (pastikan PostgreSQL dev sedang berjalan)
cd apps/api
uv run ruff check .
uv run pytest -v

# Frontend
cd apps/web
pnpm format:check
pnpm lint
pnpm typecheck
pnpm test
pnpm build
pnpm test:e2e
```

---

## Contoh Pemakaian

### Melalui Antarmuka Web

1. Buka `/master-data` dan pilih persona demo **Koordinator 1 (`coord_1`)** untuk masuk satu klik ke mode `DEMO` terisolasi, meninjau versi master, serta melihat riwayat audit.
2. Buka `/status/tukad-badung-gajah-mada` (atau `/status/tukad-badung`) dari tab anonim untuk memeriksa proyeksi publik tanpa masuk akun langsung dari API server.
3. Buka `/` → **Buka demo** (`/bali`) → **Buka pusat kendali** (`/command-center`) untuk mencoba simulasi peta koridor, linimasa 24 jam WITA, perubahan bukaan pintu, dan alur konfirmasi penjaga pintu.

### Melalui `curl` (Endpoint Aktif di `develop`)

```sh
# 1. Periksa kesehatan API
curl http://127.0.0.1:8000/healthz

# 2. Masuk demo satu klik dan simpan cookie sesi
curl -i -c cookies.txt -X POST http://127.0.0.1:8000/api/v1/auth/demo \
  -H "Content-Type: application/json" \
  -d '{"persona":"coord_1"}'

# 3. Baca frozen snapshot koridor (baca-saja)
curl -b cookies.txt \
  http://127.0.0.1:8000/api/v1/corridors/cor-tukad-badung/snapshot

# 4. Baca status publik anonim (tanpa cookie)
curl http://127.0.0.1:8000/api/v1/public/corridors/tukad-badung-gajah-mada
```

---

## Akses dan Kredensial Demo

Demo menggunakan sesi terisolasi per pengguna melalui `POST /api/v1/auth/demo` **tanpa kata sandi tertanam di repositori**. Untuk pengembangan dengan masuk akun berbasis kata sandi, isi `SUBAKTI_DEMO_PASSWORD` secara lokal sebelum menjalankan _seed_.

| Persona    | Peran (`role`) | Cakupan Akses                                    |
| ---------- | -------------- | ------------------------------------------------ |
| `coord_1`  | `COORDINATOR`  | Baca dan ubah master koridor `cor-tukad-badung`. |
| `coord_2`  | `COORDINATOR`  | Uji konflik versi bersama (`409`).               |
| `gate_t01` | `GATEKEEPER`   | Baca khusus pintu tugas `T-01` (Sembung).        |
| `gate_t04` | `GATEKEEPER`   | Baca khusus pintu tugas `T-04` (Gajah Mada).     |

---

## Lisensi dan Atribusi

- **Lisensi proyek:** Repositori ini dirilis di bawah **[Lisensi MIT](LICENSE)** (`Copyright (c) 2026 Tim Subakti`).
- **Pustaka sumber terbuka utama:** Next.js, React, FastAPI, dan LangGraph (MIT); Lucide (ISC dan MIT); MapLibre GL JS (BSD-3-Clause); Google OR-Tools (Apache-2.0); Psycopg 3 (LGPL-3.0); Fontsource Atkinson Hyperlegible Next dan Newsreader (SIL OFL); ubin peta [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL); prakiraan cuaca [Open-Meteo](https://open-meteo.com/en/docs).
- **Rujukan data publik:** Laporan kejadian banjir Denpasar 10 September 2025 dari Pemerintah Provinsi Bali, Dinas PUPRKIM Provinsi Bali, serta pemberitaan ANTARA Bali; konteks budaya Subak UNESCO dan kajian ilmiah terkait tercantum pada [REFERENCES.md](docs/research/REFERENCES.md).
- **Deklarasi aset AI generatif:** Ilustrasi `apps/web/features/landing/subak.webp` pada halaman pengantar dibuat menggunakan AI generatif dan dideklarasikan pada Surat Pernyataan Orisinalitas serta Pitch Deck.
- **Deklarasi bantuan AI pengembangan:** Anggota tim menggunakan asisten pemrograman berbasis AI untuk membantu penyusunan kode, pengujian otomatis, dan penyuntingan dokumentasi; seluruh keputusan arsitektur, kontrak, verifikasi, dan tanggung jawab hasil berada pada tim.
