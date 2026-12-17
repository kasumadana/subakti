# Kesiapan Software Development Tech League 2026

[Indeks](00-README.md) · [Rencana](FINAL-PLAN.md) · [Prosedur rilis](RELEASE-RUNBOOK.md) · [Sumber dan atribusi](research/REFERENCES.md)

Ringkasan kerja dari **Guidebook Software Development Tech League 2026** yang tersedia pada 16 Desember 2026. Angka halaman mengikuti nomor tercetak. Ketentuan resmi dan pengumuman terbaru panitia berlaku bila ada perbedaan. Ketua memeriksa [Dashboard Peserta](https://league.gdgocipb.com) dan [kanal resmi](https://gdgocipb.com) sebelum mengunggah. Panduan ini tidak menyatakan berkas sudah dibuat atau dikirim.

## Jadwal panitia dan sasaran tim

| Waktu                      | Kegiatan                                                                                                    |
| -------------------------- | ----------------------------------------------------------------------------------------------------------- |
| 7 Des 2026–6 Jan 2027      | Periode pengerjaan. Ketentuan pengembangan agen dan orisinalitas berlaku                                    |
| 5 Jan 2027                 | Target internal menyelesaikan unggahan dan verifikasi. Bukan tenggat panitia                                |
| 6 Jan 2027 pukul 23.59 WIB | Batas preliminary dan pembekuan karya. Di Bali setara 7 Jan pukul 00.59 WITA. Gunakan jam server dasbor     |
| 7–10 Jan                   | Seleksi preliminary                                                                                         |
| 11 Jan                     | Pengumuman finalis. Jika lolos, konfirmasi kehadiran paling lambat pukul 23.59 WIB                          |
| 12 Jan                     | Pertemuan teknis finalis                                                                                    |
| 16 Jan pukul 23.59 WIB     | Batas unggah materi presentasi final                                                                        |
| 17 Jan                     | Final daring melalui Zoom                                                                                   |
| 11–19 Jan                  | Voting. Pastikan aplikasi, video dan pratinjau QR masih dapat diakses hingga minimal 19 Jan pukul 23.59 WIB |
| 20 dan 30 Jan              | Pengumuman hasil dan penghargaan. Panitia menganjurkan ketersediaan aplikasi hingga kegiatan penghargaan    |

Acuan halaman 5, 8–9, 17–18 dan 21–22. Ketua yang didaftarkan menjadi wakil pengiriman. Unggah melalui dasbor. Bila bermasalah, dokumentasikan segera dan laporkan lewat Bantuan serta narahubung resmi saat masalah berlangsung, sesuai halaman 26. Jangan menunggu pengumuman perpanjangan.

## Enam item preliminary

| Item               | Pemilik bahan                    | Ketentuan penting                                                                                                                        | Verifikasi                                                                                                                                                           |
| ------------------ | -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Proposal teknis    | A4 dengan seluruh tim            | PDF maksimal 10 MB, nama `SoftDev_Nama Tim_Nama Ketua Tim_Proposal`                                                                      | Struktur dan format halaman 16, [sampul resmi](https://ipb.link/cover-proposal-tech-league)                                                                          |
| Poster karya       | A4 dan A3                        | JPG/PNG maksimal 5 MB, potret 4:5, 1080 × 1350 px, `SoftDev_Nama Tim_Nama Ketua Tim_Poster`                                              | Identitas tim, judul, arsitektur atau fitur utama, UI aktual, QR tanpa login. Halaman 18                                                                             |
| Surat orisinalitas | Ketua, A4 mengumpulkan deklarasi | PDF maksimal 2 MB, `SoftDev_Nama Tim_Nama Ketua Tim_Orisinalitas`                                                                        | [Templat resmi](https://ipb.link/orisinalitas-tech-league), tanda tangan ketua, meterai, nama lengkap, NIM/NISN dan tanggal. Berkas pribadi tidak di Git. Halaman 19 |
| Tautan repositori  | A2 dan pemilik modul             | GitHub/GitLab publik, kode sesuai kandidat, README 9 bagian                                                                              | Coba dari akun yang tidak mempunyai hak pengembang. Halaman 17                                                                                                       |
| Tautan aplikasi    | A2 dan A3                        | Aplikasi web aktif, dapat diuji mandiri tanpa hambatan otorisasi atau melalui akses demo                                                 | Buka dari jaringan dan perangkat lain. Pastikan kuota dan sesi mencukupi. Halaman 17                                                                                 |
| Tautan video       | A4 dan demonstrator              | 90 detik–3 menit, minimal 720p, satu rekaman layar berkelanjutan, YouTube _unlisted_ atau Google Drive dengan akses lihat melalui tautan | Versi sama dengan kode dan aplikasi. Tampilkan alur, eksekusi alat nyata dan kendali manusia. Halaman 18                                                             |

Panitia mengizinkan QR ke pratinjau video, repositori atau situs. Subakti menargetkan halaman status koridor tanpa login untuk QR. Jangan menganggap pratinjau localStorage dapat dibaca dari ponsel juri.

### Struktur proposal

1. **A. Sampul** sesuai templat.
2. **B. Latar belakang** dengan satu pelanggan utama, positioning lintas koridor agro-urban dan perkotaan (_topology-agnostic_, `parcels` opsional `0..N`), skenario contoh validasi awal Koridor Tukad Badung – Gajah Mada (banjir 10 Sep 2025; menegaskan kawasan niaga Gajah Mada–Pasar Badung tidak memiliki persawahan, sedangkan Subak/P3A berada di zona hulu/penyangga), masalah ekonomi digital, data dan bukti lapangan serta ruang lingkup.
3. **C. Solusi** berisi bentuk produk, 3–5 fitur utama, pembanding serta tanggung jawab agen dan manusia.
4. **D. Rancangan teknis** dengan arsitektur, alur pengguna dan agen, model, alat, API, versi teknologi dan dependensi yang benar-benar dipakai.
5. **E. Rencana pengerjaan** berisi pembagian kerja dan waktu pelaksanaan.
6. **F. Dampak dan keberlanjutan** dengan metode ukur, hasil yang tersedia, batas, kemungkinan implementasi dan rencana sesudah lomba.
7. **G. Kesimpulan dan saran** sesuai capaian aktual.
8. **H. Daftar pustaka** gaya IEEE, maksimal 1 halaman.
9. **I. Lampiran** maksimal 5 halaman, wajib 3–6 screenshot aplikasi berjalan dengan keterangan satu baris per gambar. Diagram teknis dan kode maksimal 10 baris per blok boleh ditambahkan tanpa memindahkan narasi inti ke lampiran.

Maksimal 10 halaman isi di luar sampul, pustaka dan lampiran. A4 potret, Times New Roman 14 pt judul dan 12 pt isi, spasi 1,5, rata kiri-kanan. Margin kiri 4 cm, atas, kanan dan bawah 3 cm. Kode hanya pada lampiran, Courier New 10 pt. Gunakan bahasa Indonesia yang baik dan istilah asing teknis dicetak miring sesuai halaman 13.

### Sembilan bagian README yang harus diperiksa

- [ ] Identitas dan pengantar proyek.
- [ ] Fitur utama yang tersedia.
- [ ] Teknologi berikut versi.
- [ ] Prasyarat sistem.
- [ ] Variabel lingkungan tanpa nilai rahasia.
- [ ] Instalasi dan langkah awal dari salinan baru.
- [ ] Contoh pemakaian dari tujuan ke keputusan.
- [ ] Akses atau kredensial demo yang memang aman dibagikan.
- [ ] Lisensi dan kredit sumber.

README saat audit berfokus pada frontend. Lengkapi setelah layanan tersedia. Jangan mengarang kredensial, URL, hasil pengujian atau lisensi proyek tim.

## Pembuktian sesuai bobot penilaian

| Preliminary, halaman 23    | Bobot | Bukti yang disiapkan                                                                |
| -------------------------- | ----- | ----------------------------------------------------------------------------------- |
| Agen AI dan kolaborasi     | 25%   | A1/A2 menunjukkan alat nyata, cabang adaptif, jeda, revisi dan persetujuan manusia  |
| Fungsi dan kualitas teknis | 20%   | A2/A3 menunjukkan aplikasi lengkap, akses juri, hasil uji dan README                |
| Masalah dan nilai solusi   | 20%   | A4 menyampaikan bukti masalah, satu pelanggan utama dan pembanding yang jujur       |
| Arsitektur dan rekayasa    | 15%   | Diagram sesuai kode dan bukti batas tanggung jawab solver, validator, server dan UI |
| UI/UX dan poster           | 10%   | A3/A4 menunjukkan alur, hasil penggunaan dan QR yang berfungsi                      |
| Dampak dan keberlanjutan   | 10%   | A1/A4 menjelaskan metode, keterbatasan dan rencana validasi lanjutan                |

## Usulan latihan video 150 detik

| Waktu         | Tampilkan pada versi terintegrasi                                                               |
| ------------- | ----------------------------------------------------------------------------------------------- |
| 0–15 detik    | Masalah pengguna, koridor, data sintetis dan akses demo                                         |
| 15–35 detik   | Jam kritis, arti beban, kebutuhan sawah dan tujuan                                              |
| 35–65 detik   | Eksekusi alat nyata oleh agen, hasil pemeriksaan, draf dan jeda                                 |
| 65–95 detik   | Peta awal dan usulan pada jam sama, dampak petak, satu koreksi atau kunci dan pemeriksaan ulang |
| 95–120 detik  | Keputusan manusia, status menunggu, konfirmasi petugas simulasi dan hasil server                |
| 120–140 detik | Buka QR dari konteks bersih, perlihatkan versi yang sama dan ringkasan publik                   |
| 140–150 detik | Batas model dan manfaat yang sudah terukur                                                      |

Sesuaikan narasi dengan durasi aktual tanpa memotong percobaan gagal. Rekam ulang dari awal bila perlu. Gunakan data dummy atau data terbuka sesuai lisensi. Hindari memperlihatkan rahasia dan identitas. Siapkan skenario sumbatan serta sandbox untuk latihan pendalaman.

## Orisinalitas dan peran anggota

Halaman 11–13 dan 19–20 mengatur tanggung jawab tim, bantuan AI, aset, data pribadi dan orisinalitas. Deklarasikan bantuan AI sesuai penggunaan aktual pada surat, termasuk penggunaan AI generatif untuk ilustrasi `apps/web/features/landing/subak.webp` (juga dicantumkan pada Pitch Deck). Pisahkan alat bantu pengembangan dari agen yang dipakai produk. Catat karya sebelumnya bila ada, bagian yang diadaptasi dan pengembangan agen selama kompetisi. Karya yang pernah menang tidak memenuhi ketentuan. Cantumkan semua sumber, data, pustaka dan aset. Gunakan materi yang berhak dipakai. Jika ragu tentang cakupan bantuan AI, ketua meminta penjelasan panitia dan tidak menyembunyikan penggunaan.

Anggota tim sendiri bertanggung jawab atas pekerjaan inti dan harus menguasai kode. Hindari menyerahkan materi dari pihak luar sebagai hasil tim. Materi yang mengandung data pribadi harus mengikuti persetujuan tertulis sesuai panduan. Jangan mempublikasikan dokumen peserta atau catatan mentah wawancara.

## Jika lolos final

- A4 menyiapkan `SoftDev_Nama Tim_Nama Ketua Tim_PitchDeck`, PDF maksimal 20 MB dan maksimal 15 slide di luar sampul serta lampiran. Sertakan pustaka utama, lisensi dan deklarasi bantuan AI. Gunakan data sintetis atau publik terbuka sesuai lisensi.
- Alokasi 10 menit presentasi termasuk demo dan 10 menit tanya jawab. Hanya anggota terdaftar yang menjalankan sesi. Siapkan video cadangan atas versi beku. Pemulihan teknis maksimal 2 menit dengan waktu presentasi tetap berjalan.
- Bobot final halaman 24 adalah 30% eksekusi agen langsung, 25% penguasaan teknis dan tanya jawab, 20% fungsi dan stabilitas, 15% presentasi dan materi, 10% UI/UX dan kesiapan pengguna.
- Latih satu kali tiap anggota menjelaskan pekerjaan anggota lain. Ikuti [aturan pembekuan](RELEASE-RUNBOOK.md). Jangan mengubah kode untuk menyesuaikan presentasi setelah tenggat.
