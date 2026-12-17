# Subakti · Panduan tim

**16 Desember 2026 · MVP v1.0 · Empat anggota**

Subakti adalah **platform orkestrasi tata air lintas koridor agro-urban dan perkotaan** (_topology-agnostic_, dapat dikonfigurasi untuk berbagai DAS di Bali dan Indonesia). **Koridor Tukad Badung – Gajah Mada, Denpasar** merupakan salah satu skenario contoh validasi awal (_illustrative reference scenario_) berdasarkan kejadian banjir 10 September 2025, bukan batasan cakupan aplikasi. Kawasan niaga pusat kota Jalan Gajah Mada dan Pasar Badung tidak memiliki area persawahan; lahan pertanian Subak/P3A berada di zona hulu atau penyangga DAS, dan entitas petak (`parcels`) bersifat opsional (`0..N`) per koridor sehingga sistem mendukung baik koridor agro-urban maupun drainase perkotaan murni. Waktu aplikasi WITA. Jadwal panitia WIB.

Subakti membantu koordinator tata air menilai kebutuhan sawah (bila ada pada koridor) dan beban saluran hilir dalam satu keputusan. Agen mengatur pekerjaan, solver mengusulkan jadwal, validator memeriksa, koordinator memutuskan dan petugas mengonfirmasi kesiapan. Aplikasi tidak menggerakkan pintu air.

## Mulai dalam 15 menit

Jika menerima paket ZIP, ekstrak di direktori utama salinan repositori agar `docs/` sejajar dengan `apps/`. Jika sudah punya panduan versi lain, bandingkan dahulu sebelum menimpa perubahan rekan. Panduan bisa dibaca terpisah, tetapi tautan ke kode memerlukan salinan repositori.

1. Baca [peta pekerjaan](FINAL-PLAN.md). Cocokkan cabang dan commit dengan [catatan bukti](qa/BASELINE.md) agar tahu apa yang benar-benar bisa dijalankan.
2. Pilih satu baris di bawah. Baca panduan peran dan ambil tiket pertama di [daftar kerja](10-DELIVERY-PLAN.md). Kabari pemilik antarmuka yang akan menerima hasilmu.
3. Tinjau [keputusan terbuka](DECISIONS.md) yang memengaruhi tiket. Kerjakan tes atau contoh data terisolasi sambil menunggu keputusan bersama.
4. Untuk bantuan AI, gunakan [panduan sesi](agents/workflow.md) dan instruksi awal di berkas peran. Untuk mengirim hasil, gunakan [format serah terima](agents/handoff.md).

| Anggota                                                          | Mulai dari | Hasil pertama yang ditunggu anggota lain                                                        |
| ---------------------------------------------------------------- | ---------- | ----------------------------------------------------------------------------------------------- |
| [1 · AI dan optimasi](team/01-AI-OPTIMIZATION.md)                | AI-01      | Kamus satuan, satu masukan kecil, hasil valid dan contoh pelanggaran yang bisa diperiksa manual |
| [2 · Backend dan data](team/02-BACKEND-DATA.md)                  | BE-01      | Batas modul bersama, referensi identitas, bentuk snapshot, contoh galat dan rancangan hak akses |
| [3 · Frontend dan geospasial](team/03-FRONTEND-GEOSPATIAL.md)    | FE-01      | Pemetaan data ke layar, bukti alur simulasi dan daftar hal yang belum didukung server           |
| [4 · Produk, riset dan dokumentasi](team/04-PRODUCT-RESEARCH.md) | RS-01      | Hipotesis terurut, rencana wawancara berizin dan daftar klaim yang boleh dipakai                |

**Contoh pertama untuk semua peran.** Apa arti beban Gajah Mada 128% pada pukul 16.00 WITA dalam simulasi? A1 menjelaskan besaran dan batas, A2 menunjukkan sumber dan waktu, A3 menampilkan perubahan jika jadwal diganti, A4 menguji apakah pengguna membedakannya dari peluang banjir. Gunakan [contoh lintas modul](contracts/EXAMPLES.md) saat berdiskusi.

## Di mana mencari jawaban

| Pertanyaan                                         | Acuan utama                                                                                                              |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| Masalah siapa yang diselesaikan dan apa batasnya?  | [01 · Produk](01-PRD.md) dan [sumber serta batas klaim](research/REFERENCES.md)                                          |
| Apa kriteria F01–F12?                              | [02 · Persyaratan teruji](02-SRS.md)                                                                                     |
| Kode berada di mana, siapa yang memegang state?    | [03 · Arsitektur](03-ARCHITECTURE.md) dan [pembagian peran](MULTI-ROLE-PLAN.md)                                          |
| Data apa yang bertahan saat proses dimulai ulang?  | [04 · Model data dan integritas](04-ERD.md)                                                                              |
| Bagaimana agen, solver, dan pemeriksa bekerja?     | [05 · Spesifikasi AI](05-AI-SPEC.md) dan [model, unit, metrik](contracts/MODEL.md)                                       |
| Bagaimana proses antarmodul dan pemulihan koneksi? | [06 · Kontrak usulan](06-API-CONTRACT.md) dan [keputusan](DECISIONS.md)                                                  |
| Apa yang dilihat dan dilakukan pengguna?           | [07 · Alur pengguna](07-UX-FLOW.md) dan [Atlas Tata Air](DESIGN.md)                                                      |
| Bagaimana menjaga batas akses, audit dan data?     | [08 · Keamanan dan operasi](08-SECURITY-OPS.md)                                                                          |
| Bagaimana membuktikannya?                          | [09 · Uji penerimaan](09-TEST-PLAN.md), [laporan pengujian](qa/REPORT.md) dan [riset lapangan](research/FIELDWORK.md)    |
| Apa urutan kerja dan kapan produk boleh dirilis?   | [10 · Tiket dan dependensi](10-DELIVERY-PLAN.md), [prosedur rilis](RELEASE-RUNBOOK.md) dan [paket lomba](COMPETITION.md) |

## Cara membaca status

- **Wajib** mengikuti panduan panitia atau ruang lingkup MVP yang sudah ditetapkan. Perhatikan asal ketentuannya.
- **Teramati** berarti ada kode atau bukti yang bisa ditunjuk untuk versi tertentu. Bedakan versi lokal dan versi yang dapat diklon.
- **Usulan** adalah rekomendasi untuk dibahas. Nama kolom, format peristiwa, direktori baru, peninjau, dan tanggal internal masih dapat berubah.
- **Hipotesis** memerlukan bukti lapangan. **Target** memerlukan pengukuran. **Simulasi** menggunakan data contoh.

Jika ada konflik, aturan panitia mengatur penyerahan, PRD/SRS mengatur tujuan produk, dan kontrak berversi yang disetujui mengatur pertukaran data. Catat selisih implementasi dan spesifikasi sebagai pekerjaan terbuka. Jangan menyamakan respons contoh dengan API yang sudah tersedia. Dokumen bersama ini dapat dibaca tanpa paket pribadi anggota.
