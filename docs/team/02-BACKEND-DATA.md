# Anggota 2 · Backend dan data

[Indeks](../00-README.md) · [Tiket BE-01–BE-07](../10-DELIVERY-PLAN.md) · [Arsitektur](../03-ARCHITECTURE.md) · [Model data](../04-ERD.md) · [Kontrak](../06-API-CONTRACT.md)

**Tujuanmu** memastikan seluruh anggota melihat keputusan yang sama dan hanya pihak berwenang dapat mengubahnya. Pegang FastAPI, PostgreSQL/Supabase, akses Open-Meteo, audit, pemulihan, autentikasi dan operasi layanan. Fokus F01–F03, F07–F08, F11–F12 serta transport F04 dan data peta F09–F10.

## Mulai hari ini · BE-01

1. Periksa cabang yang disepakati. Konfirmasi D01 bersama A1 sebelum membuat direktori, manifest atau migrasi pertama. Catat versi Python, pengelola paket dan cara menjalankan setelah dipilih.
2. Sepakati ID yang menghubungkan koridor, zona, kedua ujung pintu dan petak. Buat contoh satu snapshot sah dan satu respons parsial dengan waktu, unit, versi dan sumber. Kirim ke A1 dan A3 sebelum seluruh endpoint selesai.
3. Tinjau perbedaan sepuluh tabel inti dengan kebutuhan klaster, audit, revisi, titik jeda dan isolasi. Usulkan migrasi yang bisa diuji pada basis data pengembangan kosong. Jangan menulis ke layanan bersama tanpa izin.
4. Petakan kewenangan dan batas sesi di [matriks](../MULTI-ROLE-PLAN.md). Bahas siapa pemilik QR demo, apakah tiap pengunjung memiliki data terpisah dan bagaimana dua perangkat membaca versi yang sama.
5. Siapkan rencana reproduksi seed 5 zona, 4 pintu, 6 petak, 2 klaster. Pisahkan ID yang berasal dari contoh dengan koordinat yang sudah diverifikasi. A1 dan A3 memeriksa satu kasus dari ujung ke ujung.

## Urutan pengerjaan

| Tahap | Fokus                                                                        | Hasil yang diterima tim                                                                                               |
| ----- | ---------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| BE-02 | Identitas, hak objek, lingkungan demo, migrasi dan perubahan master          | OpenAPI dan contoh sukses/gagal, akun uji terbatas lewat mekanisme aman, bukti perubahan tercatat                     |
| BE-03 | Adapter cuaca dan pembacaan jaringan                                         | Dua lokasi, waktu awal interval konsisten, sumber dan kondisi lama/hilang. Dokumentasikan atribut yang belum tersedia |
| BE-04 | Memulai proses, membaca status dan menyampaikan peristiwa                    | Snapshot dan posisi yang sesuai, pengulangan aman, autentikasi stream dan pemulihan tanpa run ganda                   |
| BE-05 | Pemeriksaan ulang, persetujuan, laporan lapangan, versi pengganti dan publik | Transaksi yang dapat diaudit dan diuji dengan dua klien. Status akhir tidak bergantung pada browser pertama           |
| BE-06 | Sandbox, QR lintas perangkat dan lingkungan integrasi                        | Kendala terbaru memicu satu proses. Reset tidak mengubah operasi. Uji publik dari perangkat tanpa sesi                |
| BE-07 | Kandidat rilis, migrasi, cadangan, kesiapan layanan                          | [Manifest dan pengujian rilis](../RELEASE-RUNBOOK.md) yang dapat dilakukan ulang oleh tim                             |

## Invarian transaksi yang harus bisa kamu buktikan

- Sesi menentukan aktor. Pintu, koridor dan versi diperiksa bersama otorisasi. Aksi yang satu tidak dapat dipakai untuk berpindah sesi atau sandbox.
- Persetujuan berlaku untuk revisi valid yang tepat. Draf yang diverifikasi memakai konteks usang tidak boleh lewat.
- Kesiapan berulang tidak menambah penghitung. Hambatan tidak mewariskan persetujuan. Perubahan final dan audit konsisten bila penyimpanan gagal.
- Endpoint publik memakai proyeksi eksplisit. Menghapus data di sisi UI saja tidak mencegah kebocoran dalam respons jaringan.
- Hasil yang terputus di tengah permintaan direkonsiliasi dengan versi dan kunci deduplikasi. Jangan melakukan percobaan perubahan ulang tanpa mengetahui identitas aksi.

## Paket antarmuka untuk rekan

Setiap kemampuan yang tersedia disertai versi, cara menjalankan dari lingkungan bersih, nama konfigurasi tanpa nilai rahasia, contoh sah dan gagal, kebijakan akses, aturan waktu, cara membersihkan data uji dan tes otomatis. A3 menguji decoder. A1 menguji semantik. A4 memeriksa informasi yang boleh tampil pada publikasi.

**Latihan juri.** Tunjukkan audit dari satu revisi, penolakan versi usang, hasil dua konfirmasi serentak dan bukti bahwa koridor aktif tidak berubah ketika sandbox direset.

## Instruksi awal untuk sesi AI pribadi

```text
Saya A2 Subakti. Kerjakan BE-01 saja. Baca docs/agents/workflow.md, docs/team/02-BACKEND-DATA.md,
docs/03-ARCHITECTURE.md, docs/04-ERD.md, docs/06-API-CONTRACT.md dan docs/DECISIONS.md.
Periksa repo dan dependensi nyata. Tawarkan susunan modul Python untuk disepakati A1,
contoh snapshot cukup untuk A1/A3, contoh galat, kebutuhan migrasi dan tes isolasi.
Pisahkan draft kontrak dari API yang tersedia. Jangan membuat kredensial, menyentuh data
bersama atau mengubah frontend dan solver. Laporkan bukti serta pertanyaan lintas peran.
Jangan commit, push atau deploy.
```
