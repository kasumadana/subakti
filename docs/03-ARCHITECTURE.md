# 03 · Arsitektur dan integrasi

[Indeks](00-README.md) · [Model data](04-ERD.md) · [Agen](05-AI-SPEC.md) · [Antarmuka](06-API-CONTRACT.md)

## Yang dapat dijalankan sekarang

`apps/web` menjalankan Next.js App Router dan TypeScript dengan **CSS Modules dan CSS Variables (`styles/tokens.css`), bukan Tailwind CSS**. Rute mengambil model tampilan dari `domain` dan `services`. Skenario `fixtures/hujan-hulu.ts` menentukan angka awal dan usulan. `services/mock.ts` menggerakkan simulasi. `services/http.ts` baru menyediakan pembacaan lewat fungsi permintaan dan penerjemah respons. `services/public-preview.ts` memakai penyimpanan lokal. Periksa [perbedaan versi](qa/BASELINE.md).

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

Diagram menunjukkan tanggung jawab. Untuk empat pengembang, usulan awal satu aplikasi Python dengan modul terpisah untuk layanan dan mesin perencanaan. Tidak perlu membuat sistem antrean terdistribusi sebelum ada kebutuhan terukur. Pekerjaan solver yang berat tidak boleh memblokir pembacaan status, SSE dan pemeriksaan sesi. A1 dan A2 memilih tempat eksekusi, durasi maksimum, cara pembatalan dan pemulihan sebelum G2.

## Usulan lokasi kerja

| Lokasi                 | Status          | Pemilik dan aturan dependensi                                                                                                     |
| ---------------------- | --------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `apps/web/`            | Ada             | A3. Komponen → layanan → adapter. Jangan impor tabel basis data atau API mentah ke UI                                             |
| `apps/api/`            | Usulan          | A2. Tempat masuk FastAPI, identitas, perintah, snapshot, SSE dan akses penyimpanan                                                |
| `apps/api/planning/`   | Usulan          | A1. Mesin perencanaan, alat, metrik dan tes. Terima masukan bertipe melalui batas layanan. Tidak mengimpor router atau kredensial |
| `apps/api/migrations/` | Usulan          | A2. Satu riwayat migrasi dan sumber seed. Selaraskan dengan perangkat migrasi yang dipilih                                        |
| `docs/`                | Panduan bersama | Semua sesuai kepemilikan. Contoh teks tidak menjadi dependensi saat aplikasi berjalan                                             |

Sebelum membuat paket, A1 dan A2 memeriksa struktur terbaru dan menentukan pengelola dependensi Python, lokasi tes dan satu penulis berkas pengunci. Kontrak pertukaran antarmodul mengikuti skema bertipe yang disepakati. A2 menyediakan OpenAPI untuk HTTP, contoh peristiwa untuk SSE dan panduan menjalankan layanan saat benar-benar tersedia. Jangan menambahkan proyek Node kedua di root untuk menjalankan frontend yang sudah mandiri.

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

Persetujuan manusia tidak ditunggu di koneksi permintaan yang terbuka. Simpan titik jeda persisten. Bila pengguna pergi, proses dapat dilanjutkan hanya atas keputusan terautentikasi yang cocok. Klien kembali membaca status server jika koneksi putus.

## Tiga sumbu yang tidak boleh tercampur

| Sumbu               | Contoh                                                             | Pengaruh                                                                                       |
| ------------------- | ------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------- |
| Lingkungan akses    | Lokal, uji bersama, rilis dengan sesi demo terbatas                | Menentukan sumber daya, akses dan pemisahan sesi                                               |
| Mode proses         | Operasional atau sandbox                                           | Menentukan data yang boleh dibaca dan diubah. Sandbox tidak dapat menerbitkan ke koridor aktif |
| Sumber dan eksekusi | Prakiraan penyedia atau data sintetis, alat nyata atau simulasi UI | Dua atribut berbeda. Agen nyata boleh memproses data sintetis berlabel                         |

Buat ruang data demo terpisah untuk pengujian juri agar perubahan pengguna tidak mengubah kondisi nyata atau merusak demo lain. Tentukan cara juri mengakses hasil final demonstrasinya di perangkat berbeda melalui [C12](DECISIONS.md). QR tetap dapat dibuka tanpa login.

## Kegagalan yang perlu diuji

- Tanpa geometri valid, gunakan SVG berlabel dan daftar. Tanpa dasar peta, jangan menetapkan koordinat buatan.
- Tanpa prakiraan lengkap atau data model, tampilkan penyebab dan hentikan aksi tergantung data. Izinkan contoh eksplisit dalam konteks demo yang sah.
- Tanpa penyimpanan persisten, jangan memberitahukan bahwa persetujuan, pelaporan atau publikasi berhasil.
- Tanpa koneksi jejak, ambil ulang status dan deduplikasi. Tanpa server, tetap bedakan galat integrasi dan mode simulasi yang dipilih pengguna.
- Tanpa hasil solver yang dapat diperiksa, pertahankan riwayat, arahkan ke tinjauan koordinator dan jangan menerbitkan jadwal baru.
