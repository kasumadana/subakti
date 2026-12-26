# Register keputusan bersama

[Indeks](00-README.md) · [Kontrak](06-API-CONTRACT.md) · [Contoh uji](contracts/EXAMPLES.md)

**21 Desember 2026.** Ruang lingkup produk, empat peran, teknologi inti, dan persetujuan manusia mengikuti MVP. Butir **D01** dan **C01–C13** berstatus **DISEPAKATI** berdasarkan `docs/backend/BE-01.md` dan `docs/backend/BE-02.md` (diterapkan melalui PR #21, #22, #24, #25, dan #26; migrasi `0001`–`0005`). Butir **D04** berstatus **DISEPAKATI** untuk ruang lingkup Preliminary, **D03** berstatus **DIUSULKAN** (sebagian diterapkan), sedangkan **D02** dan **D05** masih **TERBUKA**. A2 menyelaraskan keputusan integrasi, sementara tiap pemilik mencatat bukti dan peninjau.

## Keputusan yang dibutuhkan untuk integrasi

| ID  | Pemilik → peninjau | Rekomendasi awal dan pilihan yang perlu diputuskan                                                                                            | Bukti sebelum ditutup                                             |
| --- | ------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| C01 | A2 → A3            | Sesi koordinator dan identitas simulator berbeda. Pilih penyedia login, lingkup koridor dan pemisahan data tiap pengunjung demo               | Q01, dua sesi tidak saling mengubah                               |
| C02 | A2 → A1, A3, A4    | Satu daftar ID dan relasi berarah. Pisahkan topologi sintetis dari geometri berizin. Siapa mengonfirmasi lokasi dan sumber?                   | Gambar jaringan, asal geometri, Q09                               |
| C03 | A1 → A2            | Tetapkan kapasitas, debit, volume, skala integer, limpasan dan penampungan. Pilih satuan model bila data fisik tidak cukup                    | Perhitungan kasus B dan data lengkap untuk Q05                    |
| C04 | A1 → A3, A4        | Gunakan jadwal aktif yang diketahui atau asumsi mempertahankan bukaan awal yang diberi nama. Tentukan kondisi pembanding kosong               | Perbandingan berpasangan, Q14                                     |
| C05 | A1 → A2, A3        | Tentukan hari kalender atau 24 jam bergulir. Usulan slot berlabel awal, waktu offset eksplisit, seri hulu dan hilir selaras                   | Uji 23.00–00.00 dan akumulasi jam sebelumnya, Q03                 |
| C06 | A1 → A4, A2, A3    | Tetapkan populasi Jain, definisi pemenuhan dan perlakuan nol, cakupan paparan, ambang klaster serta metode deduplikasi                        | Definisi berversi dan contoh yang dapat dihitung manual, Q14      |
| C07 | A2 → A1, A3        | Pisahkan status proses, pemeriksaan dan jadwal. Pilih satu nama untuk menunggu kesiapan. Definisikan ditolak, tergantikan, gagal, tidak layak | Diagram transisi, enum API, Q07–Q08                               |
| C08 | A1 dan A2 → A3     | Usulan kunci per pintu dan waktu. Tentukan kapan optimasi ulang dibutuhkan, kapan cukup validasi, serta respons sinkron atau tertunda         | Uji revisi dan jawaban terlambat, Q06–Q07                         |
| C09 | A2 → A1, A3, A4    | Tetapkan daftar pintu wajib, lingkup konfirmasi, kondisi terhambat, validitas status lama dan tanggapan setelah final                         | Uji laporan ulang, daftar kosong dan dua aksi bersamaan, Q08, Q13 |
| C10 | A2 → A1, A3        | Sepakati autentikasi SSE, urutan, replay, masa simpan, snapshot dan penutupan. Pisahkan algoritma dari pesan aman                             | Pemulihan tanpa proses ganda, Q15                                 |
| C11 | A2 → A1, A3        | Sepakati batas usia menurut sumber, koordinat, kondisi pemicu otomatis, peralihan demo berlabel dan fallback SVG                              | Uji cuaca terlambat, ganda, hilang dan gagal peta, Q03, Q09       |
| C12 | A2 → A4, A3        | Putuskan slug QR stabil, tampilan demo lintas perangkat, klasifikasi status siaga, cache, publikasi ulang, audit dan masa simpan              | QR anonim, pemeriksaan atribut dan perubahan versi, Q12, Q16      |
| C13 | A2 → A3, A1        | Tetapkan rujukan versi/revisi, pengulangan identik, konflik, kode galat, korelasi, durasi penyimpanan hasil                                   | Ulang aksi setelah respons hilang, Q13                            |

## Pertanyaan pengelolaan yang terpisah dari API

| ID  | Pemilik                | Keputusan yang dibutuhkan                                                                                                                   |
| --- | ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| D01 | Semua, difasilitasi A2 | Cabang dasar integrasi, struktur Python, lokasi migrasi dan penulis berkas pengunci. Lakukan sebelum dua anggota membuat proyek terpisah    |
| D02 | A1 dan A2              | Penyedia model, kuota, batas waktu, penyimpanan titik jeda dan perhitungan biaya alat pada revisi manusia. Buktikan tidak melewati anggaran |
| D03 | A3 dan A4              | Asal dan izin ilustrasi lokal, data spasial, gaya peta, atribusi dan versi library yang benar-benar dibawa saat rilis                       |
| D04 | A4 dan ketua           | Validasi kewenangan lokal, narasumber, izin tertulis, sumber resmi dan siapa menyetujui klaim manfaat                                       |
| D05 | A2 dan ketua           | Penyedia layanan, biaya, akses publik, cadangan, pemantauan dan penanggung jawab sampai masa akses selesai                                  |

## Cara memperbarui

Tambahkan entri bertanggal di bawah ID yang berubah. Gunakan status **TERBUKA → DIUSULKAN → DISEPAKATI → DITERAPKAN → DIVERIFIKASI**. Bila diganti, simpan sejarah dan tautan pengganti. Status kontrak berbeda dari status implementasi.

```text
ID dan tanggal · status
Masalah dan contoh konkret
Pilihan yang dibandingkan · konsekuensi
Keputusan dan alasan · pemilik · peninjau yang menyetujui
Versi berlaku · perubahan skema, kompatibilitas dan migrasi
Fitur/tiket terdampak · kode dan tes pembuktian · risiko tersisa
```

Jika satu usulan berubah, perbarui contoh, tes dan catatan migrasi bersama. Beri tahu konsumen sebelum menghapus atribut. Tidak ada keputusan teknis dalam tabel yang boleh dipromosikan menjadi fakta hanya karena digunakan di mock.

## Catatan keputusan

- **D01 dan C01–C13 · 17 Desember 2026 · DISEPAKATI (diperbarui 21 Desember 2026)**
  - Kontrak integrasi `docs/backend/BE-01.md` (`v0.3.0-draft`) dan `docs/backend/BE-02.md` (`v0.2.0`), fondasi `apps/api/` (`uv`, Python `3.12`, Alembic migrasi `0001`–`0004`, batas modul `planning/`), serta endpoint demo `POST /api/v1/auth/demo` disepakati dan diterapkan di `develop` (PR #21, PR #22).
  - Modul perencanaan `planning/` (PR #24, PR #25) serta layanan snapshot baca-saja, adapter cuaca Open-Meteo terisolasi (`0005_weather_snapshot_isolation`), dan proyeksi publik anonim ber-`ETag` (PR #26, API `v0.3.0`) telah digabungkan ke `develop` (`151b9d8`).
  - Pemilik: A2 (`@Oktazz`) · Peninjau: A1 (`@Nanzzyy`), A4/Ketua (`@kasumadana`).

- **D03 · 21 Desember 2026 · DIUSULKAN (Sebagian DITERAPKAN)**
  - Ilustrasi `apps/web/features/landing/subak.webp` dibuat menggunakan AI generatif dan wajib dideklarasikan pada Surat Pernyataan Orisinalitas serta Pitch Deck.
  - Peta koridor saat ini menggunakan SVG skematik orisinal (`apps/web/features/corridor/`, tanpa koordinat GPS lapangan terverifikasi). Penyedia gaya/ubin MapLibre GL JS dan geometri GeoJSON berizin tetap terbuka hingga integrasi F09 selesai.
  - Versi dan lisensi pustaka aktual merujuk `apps/web/pnpm-lock.yaml` (Next.js `16.5.1` MIT, React `19.3.1` MIT, Lucide React `1.91.0` ISC/MIT, Fontsource Atkinson Hyperlegible Next dan Newsreader `5.3.1` SIL OFL) serta `apps/api/uv.lock` (FastAPI `0.168.1`, LangGraph `1.3.5`, OR-Tools `9.15.6755`, SQLAlchemy `2.1.10`, Alembic `1.20.1`, Pydantic `2.14.4`).
  - Pemilik: A3 (`@helooanraaw`) dan A4 (`@kasumadana`) · Peninjau: Ketua Tim (`@kasumadana`).

- **D04 · 21 Desember 2026 · DISEPAKATI (Ruang Lingkup Preliminary)**
  - Validasi masalah pada tahap Preliminary bertumpu pada bukti empiris resmi terverifikasi terkait banjir Denpasar 10 September 2025 (Pemerintah Provinsi Bali `[R01]`, Dinas PUPRKIM Provinsi Bali `[R07]`, dan ANTARA Bali `[R08]`) serta kajian ilmiah (`R03`, `R05`, `R09`, `R10`, `R11`) pada `docs/research/FIELDWORK.md` dan `docs/research/REFERENCES.md`, tanpa mengklaim hasil wawancara formal otoritas yang belum terlaksana.
  - Observasi ringan kawasan Pasar Badung – Jalan Gajah Mada dan wawancara berizin bersifat pelengkap eksploratif. Persetujuan klaim manfaat dan batas model dipegang A4 bersama Ketua Tim (`@kasumadana`); jumlah unit usaha sintetis dilarang disajikan sebagai nilai kerugian finansial riil.
  - Pemilik: A4 dan Ketua (`@kasumadana`) · Peninjau: A1 (`@Nanzzyy`), A2 (`@Oktazz`), A3 (`@helooanraaw`).
