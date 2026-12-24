# Prosedur kandidat rilis dan pemulihan

[Indeks](00-README.md) · [Keamanan](08-SECURITY-OPS.md) · [Pengujian](09-TEST-PLAN.md) · [Paket kompetisi](COMPETITION.md)

**Status** Rencana A2 dan ketua. Belum ada lingkungan, penyedia, URL, hak akses atau migrasi produksi yang ditetapkan dokumen ini. Prosedur ini tidak menjalankan atau memberi izin deployment. Gunakan perintah resmi proyek setelah infrastruktur disepakati.

## 1. Identifikasi kandidat

Isi manifest untuk satu kandidat. Jangan menggunakan kata “terbaru” sebagai identitas versi. Simpan data sensitif pada pengelola rahasia yang disepakati.

```text
Kandidat · tanggal dan zona waktu · penanggung jawab · peninjau
Commit penuh · referensi build frontend dan backend
Versi migrasi, skema API/SSE, model, solver dan konfigurasi tanpa rahasia
Versi seed, metode reset demo, data geografis, sumber cuaca dan batas penggunaan
Lingkungan, URL aplikasi, URL QR, tautan repo, bukti uji dan video terkait
Cadangan yang dipakai, hasil latihan pemulihan, penanggung jawab kuota
Status F01–F12, S1/S2, keterbatasan dan keputusan ketua
```

Perubahan kode sebelum tenggat membuat kandidat baru. Ulangi tes terdampak dan periksa ulang video, gambar, dokumentasi, QR dan deploy agar tidak ada versi bercampur.

## 2. Sebelum mengubah lingkungan

- [ ] A2 memverifikasi tujuan, izin, kuota dan jadwal akses. Pastikan tidak ada data asli tersembunyi pada seed atau akun contoh.
- [ ] Uji migrasi pada salinan terisolasi, catat jumlah objek sebelum dan sesudah, pastikan rollback atau pemulihan benar-benar pernah dicoba. Verifikasi cadangan dapat dibaca dan penanggung jawabnya jelas.
- [ ] A1 memverifikasi konfigurasi model, durasi maksimum, versi alat, pembatasan, pemeriksa independen, biaya dan kondisi layanan tidak tersedia.
- [ ] A3 menjalankan pengujian frontend pada versi kandidat, memeriksa layar gagal, izin aset, atribusi peta, perangkat fisik dan QR lintas browser bersama A4.
- [ ] A4 memverifikasi seluruh [berkas dan tautan](COMPETITION.md), klaim, sumber serta versi. Ketua memastikan kewenangan pengiriman.
- [ ] Tinjau laporan Q01–Q18. Bila ada S1/S2, P0 belum terbukti, migrasi tidak dapat dipulihkan, atau publikasi anonim tidak aman, catat alasan menahan rilis.

## 3. Urutan penerapan setelah otorisasi

1. Verifikasi ulang manifest dan lingkungan sasaran. Catat waktu mulai. Buat titik pemulihan sebelum migrasi yang disetujui.
2. Terapkan perubahan data yang kompatibel, lalu server dan mesin perencanaan, kemudian frontend yang memakai kontrak itu. Jangan mengganti mode integrasi menjadi mock untuk menutup kegagalan.
3. Periksa pembacaan jaringan dan sumber, akses demo, satu proses nyata, koreksi dan persetujuan. Uji kesiapan, permintaan ganda serta hasil akhir. Gunakan sesi uji khusus.
4. Buka QR dari ponsel dengan jaringan berbeda tanpa login. Pastikan hanya data layak publik terlihat. Uji versi kosong dan setelah rencana diterbitkan pada konteks demo yang benar.
5. Jalankan satu skenario sandbox dan reset. Bandingkan versi operasi dan respons publik. Pastikan peserta berikutnya dapat memulai demonstrasi tanpa menimpa hasil orang lain.
6. Catat hasil, SHA dan identitas bukti. Hanya setelah kandidat stabil lakukan perekaman akhir dan pemeriksaan enam item.

## 4. Gangguan sebelum tenggat

| Gejala                                      | Keputusan dan tindakan                                                                                                                                                       |
| ------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Gagal masuk atau kuota berakhir             | Tahan perekaman. Periksa status penyedia, akses, kredensial uji dan kapasitas. Pulihkan lalu ulang Q01/Q18                                                                   |
| Proses berhenti atau jejak kosong           | Periksa ID proses dan titik jeda sebelum mengulang. Uji status, SSE, hasil alat dan batas panggilan. Jangan memutar rekaman sebagai proses nyata                             |
| Versi aplikasi dan skema tidak cocok        | Hentikan mutasi terdampak. Pilih kandidat kompatibel yang sudah diuji atau pulihkan cadangan sesuai izin. Verifikasi audit dan perubahan yang mungkin terjadi sejak cadangan |
| Publik membaca versi salah atau data privat | Hentikan penyajian bermasalah. Telusuri transaksi, cache, cakupan dan fallback. Pulihkan proyeksi yang sah. Lakukan Q12/Q13/Q16                                              |
| Kandidat diganti                            | Catat alasan, kandidat baru, pengujian ulang serta artefak terkait yang harus dibuat ulang sebelum diunggah                                                                  |

Jangan menghapus riwayat audit atau mengembalikan basis data secara membabi buta. Bila pemulihan dapat menghilangkan perubahan pengguna, minta keputusan pemilik lingkungan dan siapkan rekonsiliasi.

## 5. Setelah tenggat resmi

Aturan halaman 8 dan 21 guidebook membekukan kode, arsitektur dan fitur inti setelah 6 Januari 2027 pukul 23.59 WIB. Selama masa pembekuan, jangan mengganti SHA dengan versi lama atau versi perbaikan. Simpan manifest dan tangkapan bukti akses privat.

Panitia menyebut pemeliharaan seperti memulai ulang layanan, menerapkan ulang commit yang sama, memperpanjang hosting, mengisi kuota atau kunci layanan, mereset atau menambah akun demo berdata dummy, serta merekam video cadangan dari versi beku. Bila tindakan di luar ketentuan itu diperlukan, koordinasikan dengan ketua dan minta klarifikasi resmi. Jangan melakukan perubahan kode diam-diam.

Tunjuk pemeriksa harian dan pengganti untuk akses demo, kuota, sertifikat, URL video dan QR sampai setidaknya 19 Januari 2027 pukul 23.59 WIB. Catat waktu, hasil dan tindak lanjut pada catatan operasional privat, tanpa mengubah karya yang dibekukan. Saat final, gunakan prosedur pemulihan dua menit dan video cadangan sesuai [ketentuan lomba](COMPETITION.md).

## 6. Checklist deployment produksi (T-12)

Konfigurasi target untuk **Railway / Render** (`apps/api` + PostgreSQL 16 terkelola) dan **Vercel** (`apps/web` dengan same-origin rewrite `/api/:path*`).

### Variabel lingkungan (tanpa nilai rahasia)

- **Backend (`apps/api`):** `APP_ENV=production`, `DATABASE_URL`, `CORS_ALLOWED_ORIGINS` (origin HTTPS frontend), `AUTH_COOKIE_NAME=subakti_session`, `AUTH_COOKIE_SECURE=true`, `AUTH_COOKIE_SAMESITE=lax`, `AUTH_SESSION_TTL_MINUTES=480`, `DEMO_LOGIN_ENABLED=true`, `OPEN_METEO_BASE_URL`, `OPEN_METEO_TIMEOUT_SECONDS=8.0`, `WEATHER_STALE_THRESHOLD_MINUTES=90`, `GEMINI_API_KEY` (opsional; tanpa kunci memakai fallback deterministik), `GEMINI_MODEL=gemini-3.5-flash-lite`, `GEMINI_BASE_URL`, `GEMINI_TIMEOUT_SECONDS=10.0`.
- **Frontend (`apps/web`):** `SUBAKTI_API_ORIGIN` (origin HTTPS backend tanpa path, dipakai `next.config.ts` untuk `rewrites`).

### Urutan rilis

1. Buat PostgreSQL 16 terkelola dan aktifkan `DATABASE_URL` di layanan backend.
2. Jalankan migrasi dan seed demo idempotent:
   ```sh
   cd apps/api
   alembic upgrade head
   python -m migrations.seeds.demo_hujan_hulu
   ```
3. Build dan jalankan `apps/api/Dockerfile` (verifikasi `/healthz` mengembalikan `{"status":"ok"}`).
4. Deploy `apps/web` di Vercel dengan `SUBAKTI_API_ORIGIN` mengarah ke URL HTTPS backend.
5. Verifikasi dari jendela *incognito* tanpa login:
   - `/` memuat normal dan tombol **Masuk Mode Demo** membuka `/command-center?mode=live`.
   - Tidak ada galat CORS, `401` tak terduga, atau buffering/timeout SSE (`X-Accel-Buffering: no`, `Cache-Control: private, no-cache, no-transform`).
   - Rute QR publik `/status/tukad-badung-gajah-mada` langsung menampilkan proyeksi `PUBLISHED` (atau `UNPUBLISHED` jujur bila belum ada final operasional).
   - Uji `POST /api/v1/sandbox/sessions` → jalankan skenario → `POST /api/v1/sandbox/sessions/current/reset` tanpa memengaruhi publikasi operasional maupun `audit_events`.
