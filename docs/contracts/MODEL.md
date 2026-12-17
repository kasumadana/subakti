# Model simulasi, satuan dan metrik

[Indeks](../00-README.md) · [Agen](../05-AI-SPEC.md) · [Keputusan C02–C06](../DECISIONS.md)

A1 menulis model, A2 menjaga tipe data, A3 menyajikan hasil dan A4 memeriksa dasar klaim. Persamaan berikut untuk rancangan perangkat lunak dan pengujian data sintetis. Belum ada kalibrasi, verifikasi jaringan atau kewenangan untuk mengatur pintu di lapangan.

## Kamus besaran

| Besaran             | Konvensi usulan                                                                                                                                   | Kesalahan yang harus ditolak                                                                   |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Waktu               | 24 interval satu jam. Awal inklusif dan akhir eksklusif, ISO 8601 dengan offset. UI WITA `Asia/Makassar`                                          | Menyamakan tanggal ambil dengan waktu berlaku, menggandakan jam, melupakan pergantian hari     |
| Cuaca               | Jumlah presipitasi mm selama interval, nilai rata-rata per jam hanya jika intervalnya satu jam. Simpan variabel sumber, lokasi dan waktu ambil    | Menjumlahkan mm dengan m³/detik. Menganggap data kosong sama dengan tidak hujan                |
| Debit dan kapasitas | m³/detik pada mode fisik atau satuan model konsisten bila belum tersedia. Rasio beban = 100 × debit proyeksi / kapasitas aman                     | Membagi dengan kapasitas nol, memberi satuan fisik pada indeks tanpa kalibrasi                 |
| Bukaan              | Aktual hasil observasi dipisah dari awal, usulan dan disetujui. Variabel keputusan 0–100% dengan langkah 10 poin                                  | Menafsirkan bukaan 60% sebagai beban saluran 60% atau membulatkan observasi lapangan diam-diam |
| Petak               | Luas ha, fase, kebutuhan dan volume terpenuhi pada horizon sama. Debit rata-rata m³/detik × 3.600 detik menghasilkan volume m³ per jam pengamatan | Menggabungkan kuota harian dengan satu slot tanpa akumulasi                                    |
| Klaster             | ID stabil, jumlah unit unik, batas paparan yang terdefinisi, sumber dan periode                                                                   | Mengalikan unit usaha yang sama dengan jumlah jam terpapar lalu menyebut hasilnya jumlah usaha |

[Open-Meteo](https://open-meteo.com/en/docs) mendefinisikan `precipitation` per jam sebagai jumlah selama satu jam sebelumnya. Bila data penyedia berlabel 17.00 WITA, uji pemetaan ke interval 16.00–17.00 WITA pada aplikasi. Untuk hari kalender, pastikan sampel akhir hari berikutnya tercakup. Periksa kembali bila penyedia atau variabel berubah. Waktu ambil tetap terpisah.

## Batas wajib dan asumsi yang belum tersedia

1. Tentukan jaringan berarah, kapasitas, aliran dasar, pasokan, penampungan, batas pelepasan dan pemetaan petak. Tentukan apakah penundaan aliran diabaikan dan beri label penyederhanaan. Satu cabang yang menerima air harus mempunyai sumber. Model tanpa batas ketersediaan dan neraca dapat menciptakan air atau membuangnya.
2. Syarat minimum hilir untuk setiap zona dan jam adalah aliran masuk efektif ditambah limpasan yang belum tercakup tidak melebihi kapasitas aman. Definisikan terlebih dahulu aliran apa yang sudah termasuk dalam debit dasar. Hindari perhitungan ganda.
3. Hubungan linear debit maksimum × fraksi bukaan pada MVP adalah penyederhanaan. Koefisien konversi hujan ke limpasan, volume retensi, pasokan dan batas fase panen belum tersedia dalam prototipe. Jangan menganggap kolam dapat menampung tanpa batas. Bila data tidak cukup, kembalikan alasan atau gunakan model sintetis yang terdokumentasi.
4. Pintu terhambat atau dirawat ditahan pada nilai aktual yang dinyatakan model. Kunci koordinator harus dipatuhi. Jika kunci bertentangan dengan kondisi baru atau aktual tidak tepat pada grid, laporkan konflik dan minta keputusan. Jangan menggeser nilai tanpa persetujuan.
5. Definisikan kebutuhan minimum dan batas atas setiap fase, termasuk proteksi panen. Bedakan batas wajib dari sasaran pemerataan. Bila tidak ada solusi, eskalasikan. Menghasilkan semua nol untuk menghindari luapan tidak memenuhi kebutuhan petak.

## Optimasi dan pemeriksa kedua

CP-SAT memakai bilangan bulat. Pilih skala tetap, catat pembulatan dan uji batas di kedua sisi kapasitas. Uji sasaran margin hilir, deviasi pemenuhan dan perubahan bukaan antarjam. Urutan, prioritas dan bobot harus disepakati. Jangan mengizinkan skor sasaran melanggar kendala wajib. Untuk pengujian ulang simpan versi OR-Tools, parameter, jumlah pekerja, batas waktu dan seed. Uji kelayakan serta nilai sasaran bila ada beberapa solusi setara.

[Status CP-SAT](https://developers.google.com/optimization/cp/cp_solver) memisahkan `OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `MODEL_INVALID` dan `UNKNOWN`. Hanya dua status awal memberi kandidat untuk diperiksa. Ketidakpastian akibat batas waktu tidak membuktikan infeasibilitas.

Validator harus membaca kembali alokasi dan masukan beku, lalu memeriksa kelengkapan, duplikasi, rentang, grid, kunci, bukaan aktual terhambat, neraca, batas fisik, kebutuhan serta proteksi panen. Gunakan jalur perhitungan terpisah, tanpa menerima nilai benar/salah dari solver. Keluarkan kode, objek, slot, nilai, ambang, satuan dan revisi yang diperiksa. A2 menolak hasil untuk hash atau revisi yang berbeda.

## Cara melaporkan dampak

- **Pembanding.** Usulan awal memakai jadwal awal yang berlaku atau skenario eksplisit mempertahankan bukaan awal jika disepakati. Catat definisi, versi dan sumbernya. Kedua sisi wajib memakai cuaca, topologi, horizon dan unit yang sama. Jika salah satunya berubah, hitung ulang kedua sisi.
- **Beban.** 128% ke 89% berarti turun 39 poin persentase dalam contoh. Nilai 89% masih berada di rentang mendekati batas pada UI. Tidak ada kesimpulan probabilitas banjir.
- **Pemenuhan.** Usulan untuk dibahas adalah rasio volume diterima terhadap kebutuhan positif per petak, dibatasi maksimum satu untuk mengukur kecukupan. Catat kelebihan secara terpisah agar tidak menyembunyikan kerugian fase panen. Tentukan perlakuan petak nol kebutuhan serta pembobotan luas.
- **Pemerataan.** [Indeks Jain](https://arxiv.org/abs/cs/9809099) untuk vektor pemenuhan yang disepakati adalah `J = (Σdᵢ)² / (n × Σdᵢ²)`. Kumpulan kosong atau penyebut nol memberi nilai tidak tersedia dan alasan. Contoh uji [1, 1] memberi 1, [1, 0] memberi 0,5, [0,5 dan 0,5] memberi 1 walau pasokan baru setengah kebutuhan. Tampilkan juga kecukupan dan petak kurang air.
- **Ekonomi.** Usulan hitung himpunan unik unit usaha yang berpotensi terpapar setidaknya satu kali selama horizon menurut ambang yang disepakati. Bandingkan jumlah awal dan usulan. Jika hanya ada agregat klaster, butuh bukti tanpa tumpang tindih atau nyatakan keterbatasan dan tahan agregat. Pengurangan paparan model tidak membuktikan usaha selamat atau nilai uang tertentu.

Sebelum C06 disepakati, kirim nilai kosong beserta alasan untuk metrik yang belum valid. Simpan definisi dan versi metode bersama nilai agar poster, UI, API dan proposal merujuk angka yang sama.
