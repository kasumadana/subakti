# 07 · Alur pengguna dan isi layar

[Indeks](00-README.md) · [Desain](DESIGN.md) · [Akses per peran](MULTI-ROLE-PLAN.md)

**Pemilik** A3 bersama A4. Dokumen ini menjelaskan perilaku yang dituju. Lihat [baseline](qa/BASELINE.md) sebelum menyebut sebuah layar sudah tersedia.

## Dari pengunjung ke pengambil keputusan

| Titik masuk           | Pertanyaan pertama                                   | Langkah pengguna dan hasil                                                                                                                                  |
| --------------------- | ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/`                   | Untuk apa Subakti?                                   | Pilih hulu, sawah Subak atau hilir pada ilustrasi. Fokus berpindah ke lokasi terkait di peta skematik. Geser jam, pahami beban, lalu buka penjelasan AI     |
| `/#agen`              | Apa bedanya agen dan keputusan saya?                 | Tinjau prakiraan, contoh usulan dan siapa yang menyetujui. Grafik Gajah Mada menggunakan jam contoh tersendiri. Demo menandai penggunaan data tetap         |
| Akses demo atau masuk | Apakah perubahan ini berpengaruh pada kondisi nyata? | Pilih akses cepat ke sesi demo terisolasi atau masuk sebagai koordinator sesuai izin. Tentukan bentuk login setelah C01                                     |
| `/command-center`     | Di mana konflik perlu ditinjau?                      | Pilih saluran atau pintu, periksa jam, bandingkan alternatif dan buka tindakan berikutnya                                                                   |
| `/master-data`        | Data apa yang mendasari usulan?                      | Cari zona, pintu, petak atau klaster. Periksa nilai, satuan dan waktu. Sebelum menyimpan perubahan yang diizinkan, tunjukkan nilai lama, baru dan dampaknya |
| `/sandbox`            | Bagaimana bila kondisi memburuk?                     | Pilih skenario, periksa salinan masukan, jalankan, bandingkan dan reset. Label sandbox selalu terlihat                                                      |
| `/status/[koridor]`   | Apa yang sudah disahkan dan kapan berlaku?           | Buka lewat QR tanpa login. Baca nama koridor, status model, waktu, sumber, peta publik, ringkasan keputusan yang boleh dilihat dan jadwal final bila ada    |

Tiga bagian landing dibuat minimal setinggi layar. Jika pembesaran huruf atau terjemahan membuat isi lebih tinggi, biarkan halaman memanjang. Pertahankan gulir alami dan tautan langsung. Jangan memaksa pengguna awam masuk ke panel keputusan untuk membaca status.

## Alur inti koordinator

| Tahap               | Perlihatkan lebih dahulu                                                       | Tindakan utama                               | Jika syarat tidak terpenuhi                                                  |
| ------------------- | ------------------------------------------------------------------------------ | -------------------------------------------- | ---------------------------------------------------------------------------- |
| Menemukan risiko    | Nama saluran, jam, sumber, persentase dan ambang                               | Tinjau tujuan dan mulai penyusunan           | Jelaskan data lama/hilang, hentikan penyusunan yang bergantung padanya       |
| Menjalankan agen    | Tujuan, langkah aktual, jam data dan hasil alat tersaring                      | Ikuti proses atau kembali ke lokasi          | Pulihkan status, jangan menyusun dua kali                                    |
| Memahami usulan     | Apa yang berubah pada sawah dan hilir, jam, detail pintu dan hasil pemeriksaan | Tinjau draf                                  | Bila tak layak, tampilkan kendala dan opsi pemeriksaan manual                |
| Mengoreksi          | Nilai awal dan usulan, cakupan kunci, versi dan revisi                         | Ubah nilai atau kunci                        | Hilangkan dampak yang usang, periksa ulang dan tunjuk lokasi masalah         |
| Mengambil keputusan | Konsekuensi, jumlah pintu dan versi yang akan disetujui                        | Setujui atau tolak melalui konfirmasi        | Bila versi berubah, muat ulang dan minta keputusan baru                      |
| Menunggu petugas    | Berapa yang siap, pintu yang belum menjawab, waktu, kewenangan                 | Periksa progres atau buka simulator berlabel | Hambatan membawa pengguna ke perencanaan ulang                               |
| Meninjau pengganti  | Pemicu, perbedaan dari rencana semula dan validasi terbaru                     | Tinjau kemudian setujui ulang                | Jangan memakai konfirmasi atau persetujuan lama                              |
| Jadwal final        | Versi, waktu berlaku, sumber dan konfirmasi server                             | Buka tampilan publik                         | Jika publikasi bermasalah, jelaskan keadaan terpisah dari status operasional |

Ketika pengguna memeriksa lokasi lain di tengah proses, pilihan jam dan revisi harus tetap konsisten. Peta boleh berpindah dari awal ke usulan. Panel harus tetap menyebut jadwal yang sedang diubah. Membaca keterangan tidak mengubah bukaan.

## Dua alur yang sering tertukar

**Petugas.** Buka pintu tugas dan jadwal yang disetujui, lihat jam berlaku, pilih siap atau lapor hambatan, periksa hasil server. Bila sambungan putus, tampilkan “Konfirmasi belum dapat dipastikan. Periksa status terakhir.” Kiriman ulang memakai identitas aksi yang sama.

**Publik.** Beri ringkasan yang dapat dimengerti tanpa istilah teknis. Jelaskan bahwa 128% berarti aliran model 28% di atas kapasitas aman, bukan peluang banjir. Jangan meminta pengunjung memilih operasi teknis. Jika belum ada jadwal, sampaikan “Belum ada jadwal final untuk koridor ini.” Jika data lama, perlihatkan waktunya dan keterbatasan informasi.

## Alur krisis

- **Hujan ekstrem hulu** memperlihatkan mengapa beban meningkat dan perubahan di beberapa zona perlu ditinjau pada jam yang sama.
- **Penyumbatan Gajah Mada** di sandbox menguji perubahan kondisi fisik tanpa akses ke operasi. Laporan hambatan dalam alur keputusan menguji penggantian versi. Uji keduanya secara terpisah.
- **Kekeringan** memprioritaskan informasi defisit, kebutuhan fase dan pemerataan. Jangan memberi kesan semua kebutuhan terpenuhi hanya karena nilai pemerataan tinggi.

## Keadaan yang harus ada pada rancangan

Siapkan contoh layar memuat, kosong, gagal, data lama, data parsial, tanpa izin, konflik, proses terputus, tidak layak, draf salah, menunggu pemeriksaan, menunggu kesiapan dan belum final. Beri penyebab singkat dan satu cara melanjutkan. Kembalikan fokus setelah dialog ditutup, jeda pemutaran saat mengedit, dan pertahankan ID terpilih ketika urutan daftar berubah. Uji dengan [tugas pengguna](research/FIELDWORK.md).
