# 06 · Kontrak integrasi untuk ditinjau bersama

[Indeks](00-README.md) · [Keputusan C01–C13](DECISIONS.md) · [Contoh pesan](contracts/EXAMPLES.md)

**Usulan, belum merupakan API berjalan.** A2 bertanggung jawab atas skema server, A1 atas semantik alat dan hasil, A3 atas adapter. Hindari menetapkan URL, metode, header khusus, enum penyedia, atau bentuk respons sukses sebagai kontrak final sebelum ada persetujuan. Kata kerja di bawah menyebut kemampuan. Sesudah disetujui, tautkan OpenAPI yang dihasilkan FastAPI dan versi skema SSE pada register.

## Aturan pertukaran

- Server menentukan identitas, hak akses, koridor dan konteks sesi yang sah. Setiap data kerja memuat cakupan koridor dan mode yang dapat diverifikasi. Penyimpanan, cache dan aliran peristiwa harus membedakan konteks demo, sandbox dan operasi.
- Gunakan ID stabil, waktu berzona, satuan eksplisit, sumber data dan versi skema. Ketiadaan nilai menyediakan alasan. Jangan menyimpulkan status dari string pesan.
- Bedakan `runId` untuk proses agen, `versionId` untuk satu rencana, `revision` untuk isi rencana yang diubah, `snapshotId` untuk masukan dan `eventId` untuk peristiwa. Jangan mencocokkan dengan waktu saja.
- Permintaan yang mengubah data menyertakan rujukan yang dilihat pengguna dan kunci pengulangan yang disepakati. Server menyimpan hasil menurut lingkup aktor, aksi dan konteks. Kunci sama dan isi sama mengembalikan hasil yang sama. Isi berbeda dengan kunci sama ditolak.
- Versi yang ditampilkan klien harus berasal dari respons yang sudah dipastikan server. Proyeksi untuk UI publik dibangun tersendiri dengan daftar atribut yang boleh dikirim.

## Kemampuan yang diperlukan

| Kemampuan                                  | Masukan minimum                                                             | Respons yang diperlukan                                                               | Tolak atau tahan bila                                         |
| ------------------------------------------ | --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| F01 masuk, demo, sesi, keluar              | Kredensial atau permintaan demo sesuai skema                                | Identitas aman, peran, cakupan, masa berlaku, mode dan cara mengakhiri sesi           | Identitas tidak sah atau sesi kedaluwarsa                     |
| F02 baca dan ubah master                   | Koridor, objek, versi master, perubahan eksplisit                           | Snapshot baru, waktu, dampak terhadap proses terkait                                  | Objek salah koridor, nilai tak sah, perubahan bersamaan       |
| F03 baca prakiraan                         | Koridor, horizon dan sumber yang diizinkan                                  | Seri berpasangan, versi, satuan, waktu ambil, kelengkapan dan kebaruan                | Koordinat tak layak, interval kurang, sumber tak berizin      |
| F04 mulai dan baca proses                  | Tujuan atau referensi pemicu, konteks, kunci deduplikasi                    | ID proses, status, rujukan snapshot, posisi peristiwa terakhir, galat atau versi draf | Tujuan tidak jelas, data kedaluwarsa, peran salah             |
| F04 berlangganan jejak                     | ID proses, autentikasi dan posisi terakhir                                  | Urutan peristiwa yang aman dan status akhir eksplisit                                 | Proses milik sesi lain atau sesi kedaluwarsa                  |
| F05–F06 baca kandidat yang telah diperiksa | ID proses atau versi dan revisi                                             | Alokasi, status pemeriksaan, pelanggaran dan metrik atau alasan tak tersedia          | Hasil tak cocok dengan masukan                                |
| F07 ubah nilai atau kunci                  | Versi, revisi yang diharapkan, ID pintu, awal slot, nilai dan cakupan kunci | Revisi baru, status pemeriksaan, dampak yang sesuai atau status menunggu              | Final, konflik kunci, nilai salah, revisi usang               |
| F07 setujui atau tolak                     | Versi, revisi, kunci pengulangan, alasan penolakan bila didukung            | Status tersimpan dan daftar kewajiban jika disetujui                                  | Tidak berwenang, draf usang, menyetujui hasil tak valid       |
| F08 lapor kesiapan atau hambatan           | Versi yang disetujui, pintu, keadaan, jenis dan catatan terbatas            | Kewajiban terkini, status server, ID proses baru bila ada hambatan                    | Pintu tidak ditugaskan, versi berubah, mode salah             |
| F09–F10 baca jaringan dan perbandingan     | Versi jaringan dan rencana, horizon                                         | Geometri dan sumber atau tanda skematik, nilai zona, pintu, petak dan cuaca per waktu | Horizon tidak cocok, ID tidak dikenal                         |
| F11 buka, jalankan dan reset sandbox       | Identitas sesi terisolasi, ID skenario dan parameter yang diizinkan         | Referensi salinan, sumber dan hasil khusus sesi                                       | Mencoba menyasar operasi aktif atau sesi lain                 |
| F12 baca status anonim                     | Slug publik, rujukan demo publik bila disepakati                            | Hanya proyeksi tersaring sesuai di bawah                                              | Koridor tidak dikenal atau rujukan tidak boleh dipublikasikan |
| Audit internal                             | Filter pada koridor dan rujukan berizin                                     | Aktor berizin, tindakan, waktu server, versi terkait, hasil                           | Hak atau cakupan tidak sesuai                                 |

**Tidak ada perintah finalisasi dari klien atau alat agen.** A2 memeriksa persetujuan dan kesiapan sebagai satu perubahan atomik.

## Pisahkan keadaan proses, rencana dan tampilan

| Lapisan     | Keadaan bisnis                                                                                 | Perilaku klien                                                                     |
| ----------- | ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| Proses agen | Diterima → mengerjakan alat → menunggu keputusan, gagal, tidak layak, selesai atau tergantikan | Tampilkan langkah nyata, penyebab berhenti dan tindakan pemulihan                  |
| Validasi    | Belum diperiksa, berlangsung, lolos, gagal, tidak tersedia                                     | Cocokkan revisi dan konteks. Sembunyikan angka yang kedaluwarsa, tahan persetujuan |
| Rencana     | Draf, ditolak, disetujui menunggu kesiapan, final, tergantikan                                 | Status persetujuan dan label awal/usulan harus dibedakan                           |
| Kesiapan    | Daftar wajib pada versi yang disetujui. Tiap pintu menunggu, siap atau terhambat               | Hitung terhadap daftar dari server. Jangan menganggap daftar kosong otomatis siap  |
| UI          | Memuat, tanpa data, galat, data lama, koneksi terputus, konflik, akses ditolak                 | Keadaan UI tidak mengesahkan tindakan bisnis                                       |

`APPROVED_PENDING` dan `APPROVED_PENDING_READINESS` pada rancangan berbeda menunjuk satu tahap bisnis. Usulan pilih yang kedua untuk pertukaran dan petakan skema penyimpanan melalui serializer. Jangan menerima dua nama seolah dua tahap yang berbeda. C07 masih terbuka.

## Siklus keputusan yang harus dipertahankan

1. Bekukan konteks untuk satu proses. Hanya kandidat yang sudah lolos pemeriksa independen untuk konteks itu dapat diajukan. Kondisi tidak layak tidak menghasilkan draf sah.
2. Perubahan pada draf membuat revisi baru. Tandai validasi sebelumnya usang. Simpan percobaan tidak valid untuk koreksi tanpa menggantikan revisi sah secara diam-diam. Hasil terlambat tidak boleh menimpa revisi berikutnya.
3. Tolak mengakhiri permintaan persetujuan dan tidak mengubah publikasi aktif. Persetujuan mengikat isi yang diperiksa beserta versi dan daftar petugas yang dibutuhkan.
4. Hambatan atau prakiraan baru yang memengaruhi keputusan memicu penilaian ulang di server. Rencana pengganti memiliki identitas baru, tidak mewarisi persetujuan maupun kesiapan. Riwayat tetap dapat ditelusuri.
5. Ketika versi terbaru masih sah dan seluruh konfirmasi yang diwajibkan diterima, server mencatat final dan audit. Publik tidak boleh melihat kondisi setengah tersimpan. Kebijakan pencabutan atau penandaan final lama yang terdampak harus dibahas di C09/C12.

## SSE dan pemulihan

Gunakan [SSE FastAPI](https://fastapi.tiangolo.com/tutorial/server-sent-events/) sebagai pengiriman satu arah. Pisahkan perintah HTTP dari langganan. A2 menentukan autentikasi yang cocok dengan klien. Hindari token di URL. Usulan alur pemulihan berikut membutuhkan pengujian bersama.

1. Baca status proses bersama posisi terakhir yang tercakup. Minta peristiwa sesudah posisi itu. Pastikan tidak ada celah antara pembacaan dan langganan.
2. Setiap peristiwa memiliki ID, nomor urut monoton per proses, referensi proses, waktu, jenis, ringkasan aman dan asal. Hanya gunakan keberhasilan bila berasal dari alat yang benar-benar selesai.
3. Abaikan duplikat. Bila nomor melompat, koneksi terputus atau riwayat token kedaluwarsa, tampilkan keadaan pemulihan dan sinkronkan lagi dari snapshot. Batasi percobaan berulang dan beri cara mencoba kembali.
4. Tutup langganan saat pindah sesi/konteks. Putusnya SSE tidak mengulang proses. Hasil perintah dengan respons hilang harus direkonsiliasi sebelum mengirim ulang.

## Galat dan DTO publik

Bentuk galat usulan berisi kode stabil, pesan aman, ID korelasi, petunjuk apakah bisa dicoba lagi, revisi terkini bila berizin, dan pelanggaran per objek/slot. Bedakan belum masuk, tidak berwenang, tidak ditemukan, konflik revisi, parameter salah, layanan tidak tersedia dan kegagalan model. Tim perlu memilih status HTTP di C13. Ketidaklayakan solver dapat menjadi hasil bisnis yang sah dari pembacaan proses.

Publik hanya menerima nama dan slug, waktu efektif dan terbit, sumber dan kebaruan, status model beserta keterangan, geometri yang aman dibagi, jadwal final yang berlaku, ringkasan keputusan terkurasi dan batas penggunaan. Saat belum ada final, keluarkan keadaan eksplisit tanpa alokasi rekaan. Pisahkan kondisi belum terbit, data lama dan layanan gagal. Jangan mengirim identitas petugas, riwayat draf, tujuan bebas, koordinat sensitif, catatan mentah atau rahasia. Cache harus diperbarui saat versi berubah.

## Syarat menyambungkan satu kemampuan

A2 memberi skema berversi, contoh sukses dan kesalahan, hak akses, data uji dan cara menjalankan. A1 mengonfirmasi makna besaran. A3 membuktikan decoder dan penanganan kesalahan. Jalankan uji terhadap server di lingkungan uji. Rekam selisih, versi, bukti dan peninjau di [laporan](qa/REPORT.md).
