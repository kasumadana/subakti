# 03 · Arsitektur dan integrasi

[Indeks](00-README.md) · [Model data](04-ERD.md) · [Agen](05-AI-SPEC.md) · [Antarmuka](06-API-CONTRACT.md)

**Diperbarui 21 Desember 2026 (`develop` @ `151b9d8`).**

## Yang dapat dijalankan sekarang

- **`apps/web/`**: Next.js `16.5.1` (App Router, React `19.3.1`, TypeScript `5.9.3`) dengan **CSS Modules dan CSS Variables (`styles/tokens.css`)**, bukan Tailwind CSS. Rute saat ini menampilkan pengantar interaktif, Command Center, peta skematik SVG, dan pratinjau publik pada mode simulasi lokal. Penyelarasan kontrak HTTP `BE-03`, rute publik `/status/tukad-badung-gajah-mada`, dan proksi `/api/*` dikerjakan pada `#5` (`T-05`). Periksa [perbedaan versi](qa/BASELINE.md).
- **`apps/api/`**: Layanan FastAPI `0.168.1` (Python `3.12`, `uv`, SQLAlchemy `2.1.10`, Alembic `1.20.1`, Psycopg `3.3.10`, Pydantic `2.14.4`) berjalan terhadap PostgreSQL `16` dengan migrasi `0001_initial_schema` hingga `0005_weather_snapshot_isolation` serta *seed* idempoten `demo_hujan_hulu.py`. Endpoint yang aktif meliputi:
  - **F01** autentikasi, RBAC, dan sesi demo satu klik (`POST /api/v1/auth/login`, `/auth/demo`, `/auth/me`, `/auth/logout`);
  - **F02** master data berversi dan audit internal (`GET /master`, `PATCH /zones|gates|parcels|economic-clusters`, `GET /audit-events`);
  - **F03** daftar koridor, *frozen snapshot* baca-saja, dan adapter cuaca Open-Meteo (`GET /corridors`, `GET /corridors/{id}/snapshot`, `POST /corridors/{id}/weather/refresh`);
  - **F12** proyeksi publik anonim ber-`ETag` dan `Cache-Control: no-cache` (`GET /api/v1/public/corridors/{slug}`).
- **`apps/api/src/subakti_api/planning/`**: Modul perencanaan murni (milik A1) telah selesai dan lulus uji unit: kontrak murni (`contracts.py`), port `Protocol` (`ports.py`), solver deterministik OR-Tools CP-SAT `9.15.6755` (`solver.py`), validator hidraulik independen (`validator.py`), metrik dampak serta *Jain Fairness Index* (`metrics.py`), dan orkestrator agen LangGraph `1.3.5` dengan tujuh *typed tools*, sanitasi narasi (`narration.py`), serta jeda HITL (`graph.py`).
- **Pekerjaan yang belum selesai (`#9`, `#10`, `#12`)**: penyambungan `POST /api/v1/runs`, aliran SSE, API *Approval Workbench* (`PATCH /drafts/{id}`, `POST /drafts/{id}/approve`), konfirmasi kesiapan pintu, publikasi atomik, adaptor konkret `PlannerModelPort` dan `CheckpointerPort` (`D02`), integrasi penuh frontend (`T-10`), migrasi `0006_hardening`, serta penerapan produksi (`D05`).

## Topologi target

```mermaid
flowchart TB
  UI[Next.js dan MapLibre] -->|Sesi, kueri dan perintah| API[FastAPI]
  API -->|Snapshot dan SSE tersaring| UI
  VIS[Pengunjung QR] -->|Baca tanpa login| PUB[Proyeksi publik]
  PUB --> DB[(PostgreSQL di Supabase)]
  API --> AUTH[Otorisasi dan transaksi]
  AUTH --> DB
  API --> W[Adapter prakiraan]
  W --> OM[Open-Meteo]
  API --> G[LangGraph dan alat bertipe]
  G -->|Baca konteks melalui layanan| AUTH
  G --> S[CP-SAT]
  G --> V[Validator independen]
  G --> M[Perbandingan dampak]
  G -->|Ajukan draf, lalu jeda| AUTH
  AUTH -->|Keputusan sah dan konteks baru| G
```

Diagram tersebut memetakan pembagian tanggung jawab sistem. Untuk tim beranggotakan empat orang, arsitektur menggunakan satu aplikasi Python dengan modul terpisah antara layanan HTTP/basis data dan mesin perencanaan. Sistem antrean terdistribusi belum diperlukan selama belum ada kebutuhan beban terukur. Pekerjaan solver yang berat tidak boleh memblokir pembacaan status, SSE, maupun pemeriksaan sesi.

## Lokasi kerja dan status aktual

| Lokasi                                | Status                                                                                              | Pemilik dan aturan dependensi                                                                                              |
| ------------------------------------- | --------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| `apps/web/`                           | Aktif (prototipe simulasi; penyelarasan `BE-03` pada `T-05`)                                        | A3. Komponen → layanan → adapter. Dilarang mengimpor tabel basis data atau API mentah ke UI                                |
| `apps/api/src/subakti_api/`           | Aktif (F01, F02, F03, F12; 235 tes lulus pada PostgreSQL `16`)                                      | A2. Entrypoint FastAPI, identitas, perintah, snapshot, SSE, akses penyimpanan, dan injeksi port A1                         |
| `apps/api/src/subakti_api/planning/`  | Aktif (solver CP-SAT, validator, metrik, graf LangGraph; belum tersambung ke router HTTP atau SSE) | A1. Mesin perencanaan, alat, metrik, dan tes. Menerima masukan bertipe melalui port tanpa mengimpor router atau kredensial |
| `apps/api/migrations/`                | Aktif (`0001`–`0005` dan *seed* `demo_hujan_hulu.py`)                                               | A2. Satu riwayat migrasi Alembic dan sumber *seed* idempoten                                                               |
| `docs/`                               | Panduan bersama                                                                                     | Seluruh anggota sesuai kepemilikan. Contoh teks tidak menjadi dependensi saat aplikasi berjalan                            |

Kontrak pertukaran antarmodul mengikuti skema bertipe yang disepakati. A2 menyediakan OpenAPI untuk HTTP (`/openapi.json`, versi `0.3.0`), contoh peristiwa SSE, dan panduan menjalankan layanan lokal.

## Versi tumpukan teknologi aktual (dari *lockfile*)

Seluruh nomor versi di bawah diambil langsung dari `apps/web/pnpm-lock.yaml` dan `apps/api/uv.lock` per 21 Desember 2026:

| Lapisan        | Pustaka / *Runtime*                                       | Versi terkunci | Catatan status                                             |
| -------------- | --------------------------------------------------------- | -------------- | ---------------------------------------------------------- |
| Frontend       | Node.js / pnpm / CSS Modules + CSS Variables              | 24 LTS         | `styles/tokens.css`; tidak menggunakan Tailwind CSS        |
| Frontend       | Next.js (`App Router`)                                    | `16.5.1`       | Aktif                                                      |
| Frontend       | React / React DOM                                         | `19.3.1`       | Aktif                                                      |
| Frontend       | TypeScript                                                | `5.9.3`        | Aktif                                                      |
| Frontend       | Lucide React                                              | `1.91.0`       | Lisensi ISC/MIT                                            |
| Frontend       | Fontsource Atkinson Hyperlegible Next dan Newsreader      | `5.3.1`        | Lisensi SIL OFL                                            |
| Frontend Uji   | Vitest / Playwright / ESLint / Prettier                   | `4.1.12` / `1.66.0` / `9.39.5` / `3.10.3` | Aktif                                  |
| Backend        | Python (`requires-python >=3.12,<3.14`)                   | `3.12`         | Dikelola dengan `uv`                                       |
| Backend        | FastAPI / Uvicorn                                         | `0.168.1` / `0.57.0` | Aktif (`v0.3.0` di `/openapi.json`)                  |
| Backend        | Pydantic / Pydantic Settings                              | `2.14.4` / `2.16.4` | Aktif                                                 |
| Backend        | SQLAlchemy / Alembic / Psycopg                            | `2.1.10` / `1.20.1` / `3.3.10` | Aktif terhadap PostgreSQL `16`             |
| Backend        | HTTPX                                                     | `0.29.0`       | Adapter Open-Meteo                                         |
| AI dan Optimasi | LangGraph                                                | `1.3.5`        | Orkestrator 12 node dan jeda HITL                          |
| AI dan Optimasi | Google OR-Tools CP-SAT                                   | `9.15.6755`    | Solver deterministik bilangan bulat                        |
| Backend Uji    | Pytest / Ruff                                             | `8.4.2` / `0.17.7` | 235 tes lulus (214 unit, 21 integrasi)                 |
| Peta (target)  | MapLibre GL JS + GeoJSON                                  | Belum terpasang | Menunggu integrasi F09; saat ini memakai SVG skematik lokal |

## Satu putaran yang dapat ditelusuri

```mermaid
sequenceDiagram
  participant K as Koordinator
  participant B as API
  participant A as Agen
  participant P as Petugas
  participant Q as Publik
  K->>B: Tujuan dan referensi konteks
  B->>B: Verifikasi sesi dan bekukan masukan
  B->>A: Mulai run pada konteks ini
  A-->>B: Ringkasan alat, kandidat, pemeriksaan dan dampak
  B-->>K: SSE dan snapshot draf valid
  K->>B: Ubah atau kunci pada revisi yang dilihat
  B->>A: Periksa kembali dan hitung dampak
  B-->>K: Hasil validasi untuk revisi baru
  K->>B: Setujui revisi yang telah lolos
  B-->>P: Jadwal menunggu kesiapan
  alt Ada hambatan
    P->>B: Lapor kendala pada pintu tugas
    B->>A: Mulai perencanaan baru dengan kendala terkini
    B-->>K: Minta tinjauan baru
  else Seluruh kewajiban dipenuhi
    P->>B: Konfirmasi siap
    B->>B: Periksa ulang, simpan final dan audit secara atomik
    Q->>B: Baca status tanpa sesi
    B-->>Q: Data publik dari versi yang sah
  end
```

Persetujuan manusia tidak ditunggu pada koneksi HTTP yang terbuka. Sistem menyimpan titik jeda persisten; apabila pengguna menutup peramban, proses hanya dilanjutkan setelah ada keputusan terautentikasi yang cocok. Klien membaca ulang status server jika koneksi terputus.

## Tiga sumbu yang tidak boleh tercampur

| Sumbu               | Contoh                                                            | Pengaruh                                                                                              |
| ------------------- | ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Lingkungan akses    | Lokal, uji bersama, rilis dengan sesi demo terbatas               | Menentukan sumber daya, akses, dan pemisahan sesi                                                     |
| Mode proses         | Operasional (`OPERATIONAL`), demo (`DEMO`), atau *sandbox* (`SANDBOX`) | Menentukan data yang boleh dibaca dan diubah. *Sandbox* tidak dapat menerbitkan ke koridor aktif |
| Sumber dan eksekusi | Prakiraan penyedia atau data sintetis, alat nyata atau simulasi UI | Dua atribut berbeda. Agen nyata boleh memproses data sintetis yang diberi label eksplisit             |

Ruang data demo dipisahkan menggunakan pasangan `(mode, isolation_session_id)` agar perubahan pengunjung tidak memengaruhi data operasional maupun sesi demo lain. Akses hasil final lintas perangkat melalui tautan atau kode QR tetap terbuka tanpa login (`C12`).

## Kegagalan yang perlu diuji

- Tanpa geometri valid, antarmuka menampilkan SVG skematik berlabel dan daftar. Tanpa dasar peta resmi, koordinat buatan tidak ditetapkan sebagai data lapangan.
- Tanpa prakiraan lengkap atau parameter model yang memadai, sistem menampilkan penyebab dan menahan aksi yang bergantung pada data tersebut. Contoh sintetis hanya diizinkan dalam konteks demo yang sah dan berlabel jelas.
- Tanpa penyimpanan persisten, sistem tidak menyatakan bahwa persetujuan, pelaporan, atau publikasi telah berhasil.
- Tanpa koneksi jejak, klien mengambil ulang status terbaru dan menduplikasi peristiwa tidak dihitung ulang. Tanpa server, galat integrasi tetap dibedakan dari mode simulasi yang dipilih pengguna.
- Tanpa hasil solver yang lolos pemeriksaan, riwayat tetap dipertahankan, proses diarahkan ke tinjauan koordinator, dan jadwal baru tidak diterbitkan.
