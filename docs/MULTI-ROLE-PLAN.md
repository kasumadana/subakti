# Pembagian pekerjaan dan hak pengguna

[Indeks](00-README.md) · [Kontrak](06-API-CONTRACT.md) · [Tiket](10-DELIVERY-PLAN.md)

## Siapa mengerjakan dan siapa meninjau

Pembagian disiplin mengikuti MVP. Peninjau dan lokasi direktori baru adalah usulan untuk empat anggota. Nomor anggota tidak menentukan ketua. Ketua yang didaftarkan mewakili tim ke panitia.

| Hasil                                                                             | Pemilik                                              | Peninjau dan hal yang diperiksa                                                                | Batas perubahan                                                                 |
| --------------------------------------------------------------------------------- | ---------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| [Agen, model, solver, validator](team/01-AI-OPTIMIZATION.md)                      | A1                                                   | A2 memeriksa masukan, galat, anggaran dan izin. A4 memeriksa klaim                             | Modul Python terisolasi. Tidak menulis status final atau mengubah skema sendiri |
| [Server, data, cuaca, otorisasi, rilis](team/02-BACKEND-DATA.md)                  | A2                                                   | A1 memeriksa unit dan topologi. A3 menguji kontrak dari klien                                  | API dan migrasi, antarmuka penyimpanan, SSE, audit, isolasi, hosting            |
| [Pengalaman pengguna dan peta](team/03-FRONTEND-GEOSPATIAL.md)                    | A3                                                   | A2 menguji batas akses. A4 menguji keterbacaan dan tugas pengguna                              | `apps/web`, komponen, adapter, tes browser. Tidak menghitung keputusan di UI    |
| [Validasi, proposal, poster, video dan materi final](team/04-PRODUCT-RESEARCH.md) | A4                                                   | A1 dan A2 mengoreksi penjelasan teknis. A3 memastikan gambar berasal dari aplikasi yang sesuai | Dokumen bersama yang disanitasi. Persetujuan dan data pribadi disimpan terpisah |
| Kontrak eksternal dan contoh                                                      | A2 menyelaraskan                                     | A1 memeriksa makna domain, A3 membuktikan konsumsi, A4 memeriksa istilah publik                | Catat kesepakatan sebelum mengubah konsumen                                     |
| Integrasi dan kandidat rilis                                                      | Usulan A2 mengoordinasi, ketua menyetujui penyerahan | Masing-masing pemilik menunjukkan bukti. A4 memeriksa enam item                                | Hak rilis dan akses akun perlu izin tersendiri                                  |

## Kesepakatan kerja lintas peran

| Dari → ke       | Kirim                                                                                         | Penerima memeriksa                                                                       |
| --------------- | --------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| A4 → A1, A2, A3 | Istilah pintu, alur kewenangan, bukti anonim dan koreksi topologi                             | Apakah perlu mengganti label saja, mengubah model atau membahas kembali ruang lingkup?   |
| A2 → A1         | Snapshot berversi, tipe input, sumber waktu, pintu bermasalah, kebutuhan tiap petak           | Satuan konsisten, ID tersambung, data hilang tidak dianggap nol                          |
| A1 → A2         | Hasil alat terstruktur, validasi, metrik dengan definisi dan alasan kegagalan                 | Hanya hasil untuk versi masukan yang tepat dapat menjadi draf                            |
| A2 → A3         | OpenAPI yang benar-benar dihasilkan, contoh sukses/galat, autentikasi, pola SSE dan pemulihan | Adapter bisa mendekode contoh dan mengembalikan tampilan aman bila bentuk tidak dikenali |
| A3 → A1, A2     | Langkah reproduksi, status, mode, ID korelasi tanpa rahasia, waktu WITA, layar terdampak      | Pisahkan cacat data, model, transport dan presentasi                                     |
| A1, A2, A3 → A4 | Bukti teruji pada kandidat yang sama, batas klaim, atribusi dan penggunaan bantuan AI         | Dapat menelusuri setiap gambar dan angka ke sumber                                       |
| A4 → ketua      | Paket penyerahan, daftar akses dan hasil latihan                                              | Periksa akses tanpa akun khusus, versi dan tenggat                                       |

## Siapa boleh melakukan apa di aplikasi

| Tindakan                          | Koordinator              | Penjaga                       | Agen                         | Publik                |
| --------------------------------- | ------------------------ | ----------------------------- | ---------------------------- | --------------------- |
| Lihat data kerja                  | Koridor berizin          | Pintu tugas                   | Konteks terbatas             | Hanya proyeksi publik |
| Ubah master                       | Sesuai cakupan           | Tidak                         | Tidak                        | Tidak                 |
| Mulai rencana                     | Ya                       | Laporan dapat memicu sistem   | Hanya proses berizin         | Tidak                 |
| Usulkan kandidat                  | Meminta dan mengoreksi   | Tidak                         | Melalui alat                 | Tidak                 |
| Ubah, kunci, tolak, setujui       | Ya, untuk versi yang sah | Tidak                         | Tidak                        | Tidak                 |
| Konfirmasi atau lapor             | Membaca hasil            | Pintu tugas dan versi terkait | Tidak                        | Tidak                 |
| Tetapkan FINAL atau status publik | Tidak langsung           | Tidak langsung                | Tidak                        | Tidak                 |
| Sandbox                           | Sesi berizin             | Tidak langsung                | Alat pada konteks terisolasi | Tidak                 |

Hanya server memutuskan finalisasi dari persetujuan dan kesiapan. Panel simulasi memakai identitas simulasi yang dapat diaudit. Satu orang boleh mendemonstrasikan dua peran pada data demo bila UI dan server membedakan perannya. Akses sebagai pengembang tidak otomatis memberi hak operasional.

## Bila dua orang butuh berkas sama

Tentukan satu penulis untuk perubahan bersama. Penulis kedua memberikan contoh uji atau ulasan pada tiket terkait. Bahas keputusan menyangkut kontrak melalui [register](DECISIONS.md) dan lampirkan perubahan produsen serta konsumen. Tidak perlu menyalin seluruh repositori untuk masing-masing anggota.
