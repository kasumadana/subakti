# 09 · Rencana pengujian dan penerimaan

[Indeks](00-README.md) · [Fitur](02-SRS.md) · [Kondisi awal](qa/BASELINE.md) · [Formulir hasil](qa/REPORT.md)

**Semua Q di bawah adalah rencana uji.** Bukti yang sudah ada di frontend hanya mencakup sebagian perilaku simulasi. Jangan menandai layanan lulus berdasarkan rekaman UI atau karena proses kompilasi berhasil.

## Persiapan

1. Catat versi kode, skema, seed, konfigurasi model, lingkungan dan tanggal. Gunakan data uji terisolasi yang bisa dikembalikan ke keadaan awal. Jangan memakai data produksi untuk uji kegagalan.
2. Siapkan dua koordinator demo, dua tugas penjaga berbeda, satu peramban anonim dan satu sandbox. A2 menyediakan identitas terbatas setelah autentikasi tersedia. Hindari memasukkan rahasia ke laporan.
3. Gunakan [kasus A–E](contracts/EXAMPLES.md) sebagai titik temu. Tambahkan masukan lengkap untuk solver, cuaca gagal, data kosong, kejadian terlambat, tugas salah pintu dan layanan terputus.
4. Pisahkan hasil pengujian komponen, kontrak, server terintegrasi, pemakaian browser dan uji bersama pengguna. Lampirkan hasil gagal sebelum dan sesudah perbaikan.

## Matriks pengujian

| ID  | Pemimpin | Lakukan                                                                                                                         | Harapan dan bukti                                                                                                                       |
| --- | -------- | ------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| Q01 | A2       | Masuk, coba akses cepat di dua sesi, keluar dan ulang aksi lama. Gunakan penjaga untuk aksi koordinator                         | Penolakan server untuk hak yang salah dan sesi lama. Data antar-demo terisolasi. Simpan status dan ID korelasi                          |
| Q02 | A2       | Ubah satu kapasitas, fase dan status pintu, lalu baca ulang. Kirim masukan tidak valid dan revisi lama                          | Perubahan sah terlihat pada konteks baru dan audit. Input keliru tidak tersimpan. Draf bergantung konteks lama tidak lolos diam-diam    |
| Q03 | A2       | Ambil dua prakiraan per jam. Uji tengah malam, sampel hilang, jam ganda, jadwal kedaluwarsa, kegagalan penyedia dan versi baru  | 24 interval sejajar. Nilai hilang tetap kosong. Demo berlabel terpisah. Anomali yang sama tidak memicu dua proses                       |
| Q04 | A1       | Kirim tujuan, parafrasa, permintaan ambigu dan pemicu otomatis. Rekam panggilan alat dan jeda nyata                             | Tujuan sah menghasilkan tindakan teramati, batas 10/3 dihormati, persetujuan tak pernah otomatis. Tautkan ID proses, durasi dan hasil   |
| Q05 | A1       | Jalankan kasus mini lalu 24 jam penuh, kendala berlawanan, waktu habis, masukan tidak lengkap                                   | Semua kombinasi pintu dan waktu terisi sekali bila ada solusi. Bedakan layak, optimal, tidak layak, invalid dan belum diketahui         |
| Q06 | A1       | Ubah hasil di luar solver. Rusak satu slot, grid, kunci, pintu terhambat, proteksi panen dan kapasitas                          | Pemeriksa kedua menolak masing-masing kasus dengan jam, ID dan sebab. Tidak ada permintaan persetujuan sah untuk kasus gagal            |
| Q07 | A3       | Edit, kunci satu slot, berpindah jam, tolak, kemudian setujui draf baru. Simulasikan respons validasi terlambat                 | Pengguna melihat revisi tepat. Draf salah dan belum diperiksa tidak bisa disetujui. Persetujuan berhenti di tahap menunggu              |
| Q08 | A2       | Konfirmasi sebagian, lapor sumbatan, ulang laporan, kirim konfirmasi lama. Tinjau dan setujui pengganti                         | Satu proses pengganti, tanpa pewarisan kesiapan. Penjaga tidak bisa mengonfirmasi pintu orang lain. Final sekali setelah syarat lengkap |
| Q09 | A3       | Bandingkan garis GeoJSON dan ID, ganti lapisan, pilih lewat daftar dan keyboard, matikan peta dasar, beri geometri invalid      | Warna dan teks tepat pada 79%, 80%, 100%, 101% dan kosong. Alternatif SVG tetap dapat dipakai. Atribusi terlihat                        |
| Q10 | A3       | Pilih temuku, putar hingga akhir 24 jam, jeda, bandingkan awal dan usulan, buka detail lalu kembali                             | Waktu WITA, cuaca, beban dan petak tetap sinkron. Tidak ada perubahan nilai saat hanya menyorot waktu                                   |
| Q11 | A2       | Ambil kondisi awal operasi, jalankan tiga skenario, ubah dan reset di sandbox. Buka ulang operasi dan QR                        | ID, status, alokasi dan publikasi operasi identik sebelum/sesudah. Jejak sandbox terpisah                                               |
| Q12 | A3       | Buka QR di perangkat lain sebelum persetujuan, setelah sebagian siap, sesudah final dan saat menunggu pengganti                 | Hanya publikasi layak tampil. Periksa sumber, waktu, izin atribut, versi, kondisi kosong serta kegagalan jaringan                       |
| Q13 | A2       | Dua pengguna memutuskan revisi berbeda. Ulang aksi setelah respons hilang. Kirim konfirmasi terakhir dan hambatan berdekatan    | Konflik jelas, tidak ada final ganda. Urutan peristiwa, audit dan keberlakuan versi sesuai hasil transaksi                              |
| Q14 | A1       | Jalankan pasangan awal dan usulan dengan horizon sama lalu berbeda. Uji indeks Jain, populasi kosong dan klaster tumpang tindih | Tidak ada perbandingan lintas asumsi, nol palsu, hitungan ganda atau klaim nilai uang tanpa dukungan                                    |
| Q15 | A2       | Kirim ulang peristiwa, lewati satu nomor urut, putuskan sambungan, buka ulang tab, mulai ulang proses saat jeda                 | Aplikasi memulihkan snapshot tanpa mengulangi tindakan atau mencampur sesi. Satu persetujuan sah melanjutkan satu proses                |
| Q16 | A2       | Uji daftar atribut publik, izin audit, kegagalan penyimpanan serta permintaan agen yang melampaui peran                         | Catatan terlindungi, perubahan kritis yang gagal tidak diakui sukses, bukti bebas rahasia                                               |
| Q17 | A4       | Jalankan tugas [riset](research/FIELDWORK.md) dengan A3. Uji keyboard, pembesaran, perangkat dan viewport acuan                 | Catat keberhasilan mandiri, kebingungan, bantuan, waktu dan dampak perbaikan. Jangan membuat kutipan                                    |
| Q18 | A4       | Dari perangkat bersih ikuti README, buka tautan demo, jalankan satu alur penuh, pindai QR dan periksa materi                    | Satu versi bisa diulang tanpa akses pengembang. Tunjukkan eksekusi nyata, titik keputusan, kesiapan dan bukti publikasi                 |

## Kapan menjalankan apa

- Setiap perubahan menjalankan tes unit di modul terdampak dan kasus negatif terkait. Perubahan skema diuji oleh produsen dan konsumen. A3 memakai [perintah frontend](team/03-FRONTEND-GEOSPATIAL.md).
- Saat G2, ulang jalur dari tujuan sampai final dengan server, penyimpanan persisten dan alat sungguhan. Pastikan hasil tidak hanya berasal dari cache browser.
- Saat G3 dan G4, jalankan seluruh matriks pada satu kandidat. Ukur latensi dari perintah diterima hingga draf bisa ditinjau atau kegagalan jelas. Catat pengulangan dingin dan hangat, jumlah percobaan, median, nilai terlama dan kegagalan. Jangan mengabaikan proses gagal.
- Saat G5, ulang Q18 dan kasus kritis pada URL yang akan diserahkan. Gunakan rekaman aktual, bukan pengganti bukti.

## Penentuan prioritas

**S1** meliputi kebocoran, hilangnya data, final tanpa otorisasi, kesiapan terlewati atau hasil publik salah. **S2** memblokir alur wajib, memuat informasi menyesatkan, atau menghilangkan akses demo. **S3** mengganggu tetapi ada jalur alternatif yang benar. **S4** bersifat kosmetik. Ini klasifikasi internal. Tahan rekomendasi rilis bila masih ada S1/S2, P0 belum dapat dibuktikan, atau syarat panitia belum terpenuhi.
