# 01 · Produk dan batas manfaat

[Indeks](00-README.md) · [Persyaratan](02-SRS.md) · [Rujukan](research/REFERENCES.md)

**Pemilik pembaruan** A4 bersama A1–A3. Ruang lingkup mengikuti MVP Subakti v1.0 tanggal 15 Desember 2026.

## Masalah yang ditangani

Subakti adalah **platform orkestrasi tata air lintas koridor agro-urban dan perkotaan** (_topology-agnostic_, dapat dikonfigurasi untuk berbagai DAS di Bali dan Indonesia). **Koridor Tukad Badung – Gajah Mada, Denpasar** adalah salah satu skenario contoh validasi awal (_illustrative reference scenario_) berdasarkan kejadian banjir 10 September 2025, bukan batasan cakupan aplikasi.

Pengguna utama adalah **koordinator tata air** yang harus menyeimbangkan kebutuhan aliran pada jam yang sama: kebutuhan sawah Subak/P3A di zona hulu atau penyangga DAS (bila koridor memiliki entitas petak/`parcels` yang bersifat opsional `0..N`) dan batas kapasitas saluran di kawasan perdagangan hilir. Kawasan niaga pusat kota Jalan Gajah Mada dan Pasar Badung tidak memiliki area persawahan. Ketika prakiraan berubah atau sebuah pintu terhambat, keputusan lama perlu diperiksa lagi. Hubungan antarjaringan dan kewenangan lintas wilayah pada kasus Denpasar masih perlu validasi.

Banjir di Pasar Badung dan kawasan Gajah Mada pada 10 September 2025 terdokumentasi oleh [Pemprov Bali](https://www.baliprov.go.id/web/gubernur-koster-pimpin-langsung-proses-penyedotan-air-di-basement-pasar-badung-pastikan-keselamatan-warga/). Kajian [Rizqi dan Tambunan](https://doi.org/10.22146/mgi.112284) membahas cuaca, penggunaan lahan dan respons DAS. Keduanya tidak menetapkan bahwa tindakan pada satu temuku mengendalikan banjir kota.

**Hipotesis nilai ekonomi.** Koordinasi yang lebih cepat dan informasi yang dapat ditelusuri mungkin membantu pengelola koridor serta pedagang menyiapkan aktivitas usaha ketika kondisi berubah. Tanyakan keputusan riil apa yang akan berubah, informasi apa yang dipercaya, dan biaya keterlambatannya. Jangan mengubah jumlah usaha dalam data sintetis menjadi rupiah terselamatkan.

## Pengguna dan keputusan

| Orang                                   | Pertanyaan yang harus terjawab                                                                | Batas tanggung jawab                                                          |
| --------------------------------------- | --------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Koordinator atau Pekaseh dalam skenario | Di jam mana terjadi konflik, apa yang berubah pada sawah dan hilir, bolehkah saya mengoreksi? | Menyetujui atau menolak versi tepat dalam lingkup yang diizinkan              |
| Penjaga temuku                          | Pintu mana yang menjadi tugas saya dan bagaimana melaporkan sumbatan?                         | Melaporkan kesiapan atau hambatan pada pintu tugasnya                         |
| Pedagang atau warga                     | Koridor mana, kapan diperbarui, apakah jadwal sudah disahkan?                                 | Membaca informasi publik. Kondisi lapangan tetap mengikuti instansi berwenang |
| Juri                                    | Dapatkah saya mengulang alur, melihat alat bekerja dan menguji penolakan?                     | Mencoba data demo yang terisolasi                                             |

Peran Pekaseh dalam skenario adalah model kerja. Kewenangan terhadap drainase perkotaan, kemungkinan mengubah tiap bangunan bagi dan istilah lokal harus dikonfirmasi lewat [riset](research/FIELDWORK.md).

## Janji produk yang diuji

1. Pengunjung bisa memahami hubungan irigasi dan kawasan hilir dari pengantar, lalu mencoba peta atau membuka status publik tanpa akun.
2. Koordinator dapat menelusuri satu proyeksi dari cuaca, kapasitas dan fase tanam hingga penyesuaian jadwal.
3. Agen menerima tujuan tingkat tinggi, memilih alat, menanggapi kegagalan, dan berhenti pada keputusan manusia. Alat deterministik bertanggung jawab atas angka.
4. Pengguna dapat membandingkan beban, kondisi petak dan estimasi paparan pada horizon identik. Revisi memerlukan pemeriksaan ulang.
5. Setiap laporan hambatan yang sah dapat mengubah rencana. Keputusan lama tetap dapat diaudit. Publik hanya membaca informasi yang layak diterbitkan.

## Ukuran keberhasilan yang akan diukur

| Ukuran               | Cara menguji                                                                                                                        | Batas interpretasi                                       |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| Ketepatan pemahaman  | Minta peserta memilih saluran bermasalah, jam puncak, arti 128% dan siapa yang memutuskan. Catat benar, bantuan dan waktu per tugas | Tampilkan jumlah peserta dan kesalahan spesifik          |
| Beban kerja          | Bandingkan waktu dan langkah meninjau satu kasus yang sama dengan cara lama bila narasumber dapat menjelaskannya                    | Tanpa pembanding, laporkan waktu tugas saja              |
| Kualitas jadwal      | Bandingkan pelanggaran, kebutuhan terpenuhi, beban puncak dan stabilitas pada data serta asumsi sama                                | Hanya untuk model yang diuji                             |
| Keadilan dan ekonomi | Tampilkan distribusi pemenuhan, indeks Jain dan selisih paparan unit usaha sesuai [definisi](contracts/MODEL.md)                    | Tiada angka manfaat nyata tanpa bukti lapangan           |
| Keandalan            | Catat waktu ke draf, kegagalan, pengulangan, final ganda dan kebocoran antarlingkungan                                              | Laporkan sampel dan kegagalan, termasuk percobaan lambat |

## Batas MVP

Arsitektur _multi-corridor_ yang _topology-agnostic_ (mendukung koridor agro-urban maupun drainase perkotaan murni dengan `parcels` opsional `0..N`), dengan skenario rujukan awal Koridor Tukad Badung – Gajah Mada, 24 slot satu jam, otorisasi manusia, simulasi penjaga terisolasi, tiga skenario krisis, halaman publik, dan seluruh [F01–F12](02-SRS.md). Tidak ada aktuator, sensor fisik, SMS/WhatsApp, transaksi, asuransi, atau simulasi hidrodinamika 3D. Sistem tidak memberikan peringatan bencana resmi.

Pembeda yang perlu didemonstrasikan adalah kemampuan meninjau ulang **keputusan yang berubah**. Bandingkan dengan praktik koordinasi yang benar-benar ditemukan A4 dan pola alat yang dirujuk di [daftar sumber](research/REFERENCES.md). Hindari klaim keunggulan mutlak tanpa pengujian.
