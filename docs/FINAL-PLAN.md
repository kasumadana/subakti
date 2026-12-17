# Rencana bersama menuju demonstrasi Subakti

[Indeks](00-README.md) · [Tiket](10-DELIVERY-PLAN.md) · [Keputusan terbuka](DECISIONS.md)

## Hasil yang ingin dibuktikan

Seorang koordinator menemukan jam ketika saluran perdagangan berisiko kelebihan beban. Ia meminta agen mempertimbangkan kebutuhan sawah, memeriksa perubahan usulan, mengunci satu nilai dan menunggu pemeriksaan ulang. Setelah persetujuan, petugas melaporkan hambatan. Rencana lama kehilangan kelayakan untuk diterbitkan. Versi baru harus melewati pemeriksaan, persetujuan dan kesiapan lagi. Pengunjung anonim akhirnya melihat satu jadwal yang sah dari perangkat berbeda.

Jalankan alur dasar tanpa hambatan dahulu. Gunakan laporan sumbatan untuk menguji apakah keputusan manusia dan status lama benar-benar dihormati.

## Rapat pertama · 30 menit yang diusulkan

| Menit | Pemimpin  | Hasil tertulis                                                                                                              |
| ----- | --------- | --------------------------------------------------------------------------------------------------------------------------- |
| 0–5   | A3        | Semua membuka versi yang sama. Identifikasi perbedaan antarmuka lokal dengan GitHub                                         |
| 5–12  | A1 dan A2 | Satu gambar hubungan saluran, ID pintu dan petak, unit, definisi satu slot, sumber data dan cara menangani data kosong      |
| 12–20 | A2 dan A3 | Pilih bentuk snapshot pertama, cara membedakan sesi demo dari sandbox, versi dan satu kasus penolakan                       |
| 20–25 | A4        | Pisahkan fakta kejadian dari dugaan sebab. Tentukan pertanyaan untuk pengurus Subak dan pedagang                            |
| 25–30 | Semua     | Tetapkan penanggung jawab integrasi, cabang dasar, satu tiket per orang, waktu pertukaran contoh dan tempat menyimpan bukti |

Catat hasil di [DECISIONS](DECISIONS.md). Keputusan yang belum bisa dibuat diberi nama penanggung jawab dan bukti yang masih kurang. Tidak perlu menunggu seluruh keputusan untuk memulai pengujian komponen.

## Jalur integrasi

| Tahap dan target internal | Yang harus bisa ditunjukkan pada satu versi                                                                                                          | Jika gagal                                                                                      |
| ------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| G0 · 16–18 Des            | Empat anggota menjelaskan contoh waktu dan satuan yang sama. A1 membaca masukan kecil, A2 menyiapkan skema, A3 mendekode contoh, A4 memulai validasi | Gunakan jaringan mini sintetis dengan ID stabil. Tunda klaim geografi dan manfaat               |
| G1 · 19–22 Des            | Baca koridor dan cuaca melalui server. Kandidat valid lolos pemeriksa terpisah. Kandidat yang sengaja rusak ditolak                                  | Bedakan data tidak cukup, model keliru, batas waktu dan kondisi tidak layak. Simpan kasus gagal |
| G2 · 23–26 Des            | Dari perintah ke panggilan alat nyata, draf, koreksi, persetujuan, kesiapan dan satu final. Riwayat tetap ada setelah muat ulang                     | Perbaiki proses yang putus sebelum memperindah demo. Jangan mengganti alat dengan narasi        |
| G3 · 27–30 Des            | Hak akses, pembaruan master, peta, ketiga skenario sandbox, hambatan dan publik lintas perangkat lulus pada lingkungan uji                           | Prioritaskan penghalang P0. Laporkan setiap F yang masih simulasi atau belum diuji              |
| G4 · 31 Des–2 Jan         | Pengujian ulang pada calon rilis, latihan juri, bukti riset, sumber, izin aset dan draf berkas                                                       | Bekukan penambahan, perbaiki regresi kritis, uji ulang komponen terdampak                       |
| G5 · 3–5 Jan              | Versi yang sama di repositori, aplikasi dan video. Ketua memverifikasi enam item melalui dasbor                                                      | Siapkan jeda untuk unggah ulang sebelum tenggat. Jangan mengumumkan lolos sebelum ada bukti     |

Target internal 5 Januari 2027. Tenggat, pembekuan dan kewajiban akses mengikuti [panduan lomba](COMPETITION.md). Periode ini adalah rencana kapasitas tim, bukan laporan progres.

## Jalur kritis dan kerja paralel

```mermaid
flowchart LR
  D[ID, unit dan horizon] --> S[Snapshot dan cuaca]
  D --> V[Solver dan validator]
  D --> U[Adapter dan layar]
  S --> R[Agen dan jejak nyata]
  V --> R
  R --> H[Ubah, validasi dan setujui]
  U --> H
  H --> K[Kesiapan petugas]
  K -->|Hambatan| R
  K -->|Semua siap| P[Final dan tampilan publik]
  P --> Q[Uji rilis]
  F[Riset dan bukti] --> D
  F --> Q
  X[Isolasi demo dan sandbox] --> Q
```

A4 dapat memulai wawancara tanpa menunggu server. A1 memakai kasus kecil yang dapat dihitung di kertas. A2 merancang otorisasi dan transaksi memakai contoh dari A1. A3 menguji penerjemahan data, alur kosong dan akses keyboard tanpa memasang URL layanan yang belum ada.

## Aturan prioritas bila waktu sempit

1. Dahulukan koreksi jika ada jalur yang melewati persetujuan, menerbitkan draf, membocorkan data, mencampur sandbox, atau menyajikan angka salah satuan.
2. Setelah itu pulihkan jalur utama, pemicu otomatis, perencanaan ulang, tiga skenario, peta dan bukti seluruh F01–F12. Tidak ada F yang dicoret diam-diam.
3. Hentikan terlebih dahulu pekerjaan kosmetik dan eksperimen di luar kebutuhan yang telah disepakati. Perubahan ruang lingkup harus dibahas tim.
4. Saat uji rutin, pilih satu anggota yang tidak mengerjakan tiket untuk mencoba hasilnya dari awal dengan panduan pengguna. Catat di [laporan QA](qa/REPORT.md).

## Pertanyaan sebelum menyatakan siap

- Bisakah A1 membuktikan alat mana yang benar-benar dipanggil dan mengapa model tidak boleh langsung mengotorisasi?
- Bisakah A2 menunjukkan penolakan versi usang dan satu transaksi publikasi tanpa data pribadi?
- Bisakah A3 menunjukkan lokasi, waktu, dampak pertanian dan alasan suatu tindakan dinonaktifkan?
- Bisakah A4 menunjukkan klaim yang didukung sumber, satu temuan yang mengubah keputusan produk bila ada, dan batas generalisasi?
- Bisakah juri mengulangi semua ini tanpa akses ke perangkat pengembang?
