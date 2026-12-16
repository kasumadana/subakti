# 04 · Model data dan integritas keputusan

[Indeks](00-README.md) · [Arsitektur](03-ARCHITECTURE.md) · [Keputusan](DECISIONS.md)

**Pemilik** A2. Diagram konseptual untuk meninjau kardinalitas dan kebutuhan transaksi. Nama fisik, migrasi, peran basis data dan struktur tambahan masih usulan. Sepuluh entitas inti MVP belum cukup untuk seluruh bukti audit dan pemisahan sesi.

```mermaid
erDiagram
  CORRIDORS ||--o{ ZONES : berisi
  CORRIDORS ||--o{ GATES : memiliki
  ZONES ||--o{ GATES : asal
  ZONES ||--o{ GATES : tujuan
  GATES ||--o{ PARCELS : melayani
  GATES o|--o{ USERS : penugasan
  CORRIDORS ||--o{ WEATHER_SNAPSHOTS : prakiraan
  CORRIDORS ||--o{ AGENT_RUNS : konteks
  AGENT_RUNS ||--o{ SCHEDULE_VERSIONS : mengusulkan
  SCHEDULE_VERSIONS ||--o{ SCHEDULE_ALLOCATIONS : rincian
  GATES ||--o{ SCHEDULE_ALLOCATIONS : bukaan
  SCHEDULE_VERSIONS ||--o{ GATE_READINESS : menunggu
  GATES ||--o{ GATE_READINESS : konfirmasi
  ZONES ||--o{ ECONOMIC_CLUSTERS : paparan
  SCHEDULE_VERSIONS ||--o{ AUDIT_EVENTS : keputusan
```

Dua hubungan terakhir mewakili kebutuhan yang belum tertampung penuh dalam sepuluh tabel awal. Peristiwa audit juga perlu bisa merujuk perubahan master atau proses sebelum ada jadwal. Diagram menunjukkan hubungan bisnis, bukan syarat setiap log memiliki versi jadwal.

## Kamus entitas inti

| Entitas                | Identitas dan data yang diperlukan                                                                                   | Pemeriksaan                                                                                                    |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `users`                | ID identitas, peran, koridor yang diizinkan, tugas pintu                                                             | Jaga referensi ke penyedia identitas. Tentukan penugasan tunggal atau relasi tugas berversi untuk banyak pintu |
| `corridors`            | ID, nama, slug publik, zona waktu, status siaga dan sumbernya                                                        | Slug unik. Status tidak berasal otomatis dari warna UI                                                         |
| `zones`                | ID koridor dan zona, tipe, kapasitas aman, debit dasar, satuan, geometri dan asalnya                                 | Kapasitas positif untuk perhitungan rasio. Geometri boleh tidak ada, mode skematik tetap berfungsi             |
| `gates`                | ID stabil, zona asal dan tujuan, kapasitas, bukaan aktual, waktu observasi dan kondisi                               | Kedua zona satu koridor. Bedakan nilai aktual dari jadwal. Identitas pintu tidak dihasilkan dari nama layar    |
| `parcels`              | ID, pintu suplai, tempek, luas ha, fase, kebutuhan, satuan dan periode                                               | Fase serta kebutuhan bertanggal. Nilai kosong tidak sama dengan kebutuhan nol                                  |
| `weather_snapshots`    | ID prakiraan, lokasi hulu/hilir, sumber, waktu ambil, interval, jumlah presipitasi dan satuan                        | Kombinasi lokasi, versi dan interval unik. Hindari menimpa input proses lama saat prakiraan berubah            |
| `agent_runs`           | ID, koridor, mode, konteks isolasi, pemicu, versi masukan, referensi proses induk, status, biaya panggilan dan waktu | Dapat dibuka setelah gangguan. Jejak yang ditayangkan terpisah dari data pribadi                               |
| `schedule_versions`    | Identitas versi, urutan, revisi, proses, konteks, status, validasi, dampak, pemberi persetujuan dan waktu            | Simpan isi yang disetujui. Identitas revisi tidak berubah maknanya setelah persetujuan                         |
| `schedule_allocations` | Versi, revisi, pintu, awal interval, bukaan dan kunci                                                                | Unik per kombinasi tersebut. Verifikasi kelengkapan seluruh pintu × 24 sebelum persetujuan                     |
| `gate_readiness`       | Versi dan revisi yang disetujui, pintu, pelapor, keadaan, alasan dan waktu                                           | Satu keadaan efektif per kewajiban. Riwayat perubahan tetap ada dan tidak diwariskan ke versi baru             |

## Kebutuhan tambahan yang harus diputuskan sebelum migrasi

1. **Klaster.** Dua klaster dapat menunjuk satu zona. Usulan simpan `economic_clusters` tersendiri dengan ID, zona, jumlah unit, batas paparan, metode, sumber dan tanggal. Hindari menjumlahkan agregat zona bersama rincian yang sama.
2. **Riwayat.** Gunakan catatan tambahan yang hanya dapat ditambah untuk aktor, aksi, referensi sebelum/sesudah, konteks, waktu server, hasil dan ID korelasi. Pisahkan arsip audit dari ringkasan SSE yang dapat diputar ulang. Verifikasi akun aplikasi tidak dapat memperbarui atau menghapus audit.
3. **Revisi.** Alternatif berupa salinan revisi tak berubah atau riwayat perubahan yang cukup untuk merekonstruksinya. Tentukan bagaimana menyimpan bukti pemeriksaan lama, hasil tidak valid, daftar kewajiban dan identitas masukan. Satu nomor versi saja tidak mencegah dua pengedit menimpa revisi.
4. **Penyimpanan tambahan.** Pilih bentuk pencatatan deduplikasi permintaan, posisi SSE, titik jeda agen, sesi sandbox, serta penunjuk publikasi aktif. Boleh memakai mekanisme yang sudah tersedia bila dapat diuji. Bahas melalui C01, C07–C13.
5. **Geometri dan waktu.** Bedakan ID domain dengan ID gambar. Simpan tanggal dan jam berzona, bukan hanya angka 0–23. Data tim dan data demo mempunyai asal serta versi yang berbeda.

## Transaksi yang menentukan kebenaran

| Aksi              | Pemeriksaan dalam transaksi                                                                                            | Hasil yang boleh terlihat                                                                                                   |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Edit atau kunci   | Kunci baris atau cek revisi bersyarat. Pastikan draf masih dapat diubah dan rujukan tepat                              | Revisi berikutnya menunggu validasi. Hasil lama tidak sah untuk revisi itu                                                  |
| Setujui           | Verifikasi aktor, revisi terbaru, konteks yang masih berlaku dan validasi yang cocok                                   | Satu bukti persetujuan dan daftar pintu wajib. Belum final                                                                  |
| Hambatan          | Verifikasi penugasan, catat fakta terbaru dan identitas kejadian, cegah versi terdampak dilanjutkan                    | Satu permintaan penyesuaian yang dapat dipulihkan. Publik tidak menerima draf baru                                          |
| Kesiapan terakhir | Serialisasikan terhadap laporan hambatan. Baca ulang persetujuan, versi, kelayakan, daftar kewajiban dan status aktual | Seluruh syarat lolos → simpan final, audit dan penunjuk publikasi atomik. Jika salah satu gagal, batalkan perubahan terkait |

Jika laporan tiba **setelah** transaksi final, pertahankan catatan final dan buat peristiwa baru yang bisa mengubah keberlakuannya. Tim harus menentukan apa yang tampil bagi publik selama tinjauan ulang. Jangan menimpa riwayat atau menampilkan status aman dari data yang sudah diragukan.

## Pengujian skema

A2 menguji migrasi dari kosong dan dari versi uji sebelumnya. Ulang seed dua kali tanpa duplikasi. Uji alokasi ganda, pintu di koridor berbeda, revisi historis, koneksi terputus saat menyimpan, dua konfirmasi terakhir serentak dan reset sandbox bersamaan dengan pembacaan publik. Tinjau indeks berdasarkan kueri koridor dan waktu, proses dan urutan peristiwa, versi dan pintu, serta slug publik. Catat rencana pemulihan sebelum perubahan data.
