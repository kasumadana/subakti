# Anggota 3 · Frontend dan antarmuka geospasial

[Indeks](../00-README.md) · [Tiket FE-01–FE-06](../10-DELIVERY-PLAN.md) · [Alur](../07-UX-FLOW.md) · [Desain](../DESIGN.md) · [Aturan modul](../../apps/web/AGENTS.md)

**Tujuanmu** membuat orang awam memahami situasi dan membantu koordinator mengambil keputusan yang benar. Kamu memegang `apps/web`, aksesibilitas, tampilan peta dan bukti browser. Prioritas F01, F02, F04, F07–F12 serta penyajian data F03, F05 dan F06.

## Mulai hari ini · FE-01

1. Bandingkan cabang dengan [baseline](../qa/BASELINE.md). Catat apakah halaman pengantar sudah tersedia, gambar apa yang dibutuhkan dan izin sumber yang belum lengkap. Pertahankan perubahan lokal.
2. Jalankan pusat kendali dengan contoh hujan. Amati satu lokasi di jam yang sama ketika berpindah dari jadwal awal ke usulan. Tunjukkan ke A4 mana yang dapat diuji sekarang dan mana yang masih simulasi.
3. Cocokkan model tampilan dengan [kebutuhan kontrak](../06-API-CONTRACT.md). Kirim ke A2 contoh data tidak lengkap dan daftar ID yang diperlukan pada peta, timeline, keputusan dan publik.
4. Bersama A1, tinjau arti beban, bukaan dan pemenuhan. Jangan menghitung ulang kelayakan hidrologi dari angka visual. Tampilkan dampak ekonomi atau pemerataan hanya setelah C06.
5. Uji lima tugas pengguna dengan A4. Perbaiki hambatan yang membuat pengguna salah membaca risiko atau menyetujui versi yang tidak dimaksudkan.

## Lokasi perubahan dan migrasi dari prototipe

| Batas frontend                                                                                                      | Saat ini                                          | Arah integrasi                                                                                                                     |
| ------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| [Model](../../apps/web/domain/index.ts) dan [skenario](../../apps/web/fixtures/hujan-hulu.ts)                       | Model tampilan ringkas, jam WITA, status simulasi | Petakan DTO ke model tampilan. Jaga ID dan satuan. Biarkan fixture hanya untuk pengujian atau demo terpisah                        |
| [Layanan](../../apps/web/services/contracts.ts)                                                                     | Sumber pembacaan dan transisi mock sinkron        | Buat perintah asinkron, pembacaan status dan stream terpisah setelah C07–C13. Jangan membuat mutasi server seolah transisi lokal   |
| [Ruang kerja](../../apps/web/features/command-center/CommandCenter.tsx)                                             | Lokasi, jam, mode pembanding, panel               | Pisahkan pilihan lokal dari rujukan server. Batalkan pembacaan lama saat konteks berubah                                           |
| [Peta](../../apps/web/features/corridor/CorridorMap.tsx) dan [waktu](../../apps/web/features/timeline/Timeline.tsx) | SVG, daftar, putar dan jeda                       | MapLibre ketika geometri layak. Perbarui properti fitur, jangan membuat ulang peta di setiap jam. Sediakan SVG dan daftar cadangan |
| [Keputusan](../../apps/web/features/approval/Workbench.tsx)                                                         | Edit, kunci, tinjau dan kesiapan lokal            | Tanggapi revisi, pemeriksaan tertunda dan konflik server. Pertahankan fokus dan posisi kerja                                       |
| [Status publik](../../apps/web/app/status/tukad-badung/page.tsx)                                                    | Satu rute, penyimpanan peramban                   | Gunakan slug dan respons anonim yang disanitasi. Uji lewat perangkat terpisah                                                      |

## Urutan setelah acuan siap

- **FE-02.** Hubungkan sesi dan pembacaan dengan adapter. Periksa data parsial, kedaluwarsa dan kegagalan HTTP. Jangan mengalihkan kegagalan server diam-diam ke contoh.
- **FE-03.** Tangani tujuan bahasa alami, SSE, status proses dan perintah berversi. Aktivasi tombol berdasarkan izin serta hasil validasi yang masih berlaku, dengan pemeriksaan ulang oleh server.
- **FE-04.** Formulir perubahan master, peta dan perbandingan. Uji label bertumpuk, atribusi, daftar teks dan kontrol menggunakan keyboard. Periksa satuan dan urutan longitude/latitude.
- **FE-05.** Tampilkan hambatan dan draf pengganti secara eksplisit. Pisahkan cache per koridor, mode, sesi dan versi. Uji reset serta QR anonim.
- **FE-06.** Ambil screenshot aktual dari SHA yang sama dengan video. Beri A4 3–6 gambar, keterangan satu baris, jam demo, asal data dan batas klaim.

## Menjalankan frontend

Dari root pada lingkungan dengan Node.js 24 LTS (min. 20.9+) dan pnpm, gunakan terminal pertama berikut.

```sh
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

Buka alamat yang dicetak Next.js. Untuk pengujian dari terminal lain, masuk ke `apps/web` lalu jalankan perintah berikut. Playwright memakai Chrome lokal dan server 3017 sesuai [konfigurasi](../../apps/web/playwright.config.ts). Untuk pengujian pada server yang sudah berjalan, pastikan `BASE_URL` merujuk aplikasi uji yang benar.

```sh
pnpm format:check
pnpm lint
pnpm typecheck
pnpm test
pnpm build
pnpm test:e2e
```

Periksa layar memuat, kosong, galat, data hilang dan data lama dengan parameter `?scenario=loading`, `empty`, `error`, `missing` dan `stale` pada pusat kendali. Catat bukti untuk Q09, Q10 dan Q17. [Panduan modul](../../apps/web/README.md) memuat langkah tambahan.

**Latihan juri.** Peragakan pemilihan satu segmen, perubahan jam, koreksi draf, hasil ditolak dan dampak terhadap petak. Jelaskan apa yang terjadi bila sesi terputus.

## Instruksi awal untuk sesi AI pribadi

```text
Saya A3 Subakti. Mulai FE-01. Baca docs/agents/workflow.md, docs/team/03-FRONTEND-GEOSPATIAL.md,
docs/DESIGN.md, docs/07-UX-FLOW.md, docs/06-API-CONTRACT.md dan apps/web/AGENTS.md.
Bandingkan kondisi lokal dengan cabang acuan. Uji alur yang tersedia di browser,
catat celah adapter dan data yang harus disepakati A1/A2, serta siapkan tugas uji A4.
Jangan membuat endpoint, hasil model atau geometri palsu. Pertahankan perubahan lokal,
batasi perubahan pada pekerjaan frontend yang diizinkan dan jangan commit atau push.
```
