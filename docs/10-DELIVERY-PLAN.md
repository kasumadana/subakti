# 10 · Daftar kerja empat anggota

[Indeks](00-README.md) · [Urutan integrasi](FINAL-PLAN.md) · [Keputusan](DECISIONS.md) · [Serah terima](agents/handoff.md)

**Usulan jadwal mulai 16 Desember 2026.** Ini daftar pekerjaan, belum berupa issue GitHub atau laporan penyelesaian. Penanggung jawab mengikuti awalan tiket. AI = A1, BE = A2, FE = A3, RS = A4. Tanggal Desember merujuk 2026 dan Januari merujuk 2027. Ambil satu tugas aktif per orang. Tanda ketergantungan berarti hasil yang dibutuhkan untuk menutup tiket, bukan larangan memulai pekerjaan lokal.

## G0 · 16–18 Des · Samakan masukan

| Tiket                           | Butuh                                  | Hasil yang diserahkan dan penerima                                                                         | Bukti tutup                                                                        |
| ------------------------------- | -------------------------------------- | ---------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| AI-01 · F03, F05, F06           | Diskusi C02–C05                        | A2 menerima input kecil, unit, asumsi dan dua hasil manual. A3 mendapat makna nilai kosong                 | Kasus B dapat diperiksa orang kedua                                                |
| BE-01 · F01–F04                 | D01, diskusi C01–C05                   | A1/A3 menerima lokasi modul, skema contoh snapshot, identitas, waktu, kesalahan dan peran                  | Konsumen menandai atribut yang hilang. Satu skema dan seed awal dapat direproduksi |
| FE-01 · F01, F04, F09, F10, F12 | Acuan kode yang tersedia               | A2 menerima pemetaan model tampilan dan celah data. A4 menerima demonstrasi terbatas dan daftar aset lokal | Buktikan apa yang tersedia dari clone dan di lokal. Labeli simulasi                |
| RS-01 · F02, F07–F09, F12       | Persetujuan narasumber untuk wawancara | A1–A3 menerima daftar hipotesis, pertanyaan, temuan berizin bila tersedia dan hal yang belum terjawab      | Daftar sumber dan status bukti tanpa identitas pribadi                             |

## G1 · 19–22 Des · Data, model dan pembacaan

| Tiket                 | Butuh                | Hasil yang diserahkan dan penerima                                                                     | Bukti tutup                                       |
| --------------------- | -------------------- | ------------------------------------------------------------------------------------------------------ | ------------------------------------------------- |
| AI-02 · F05, F06      | AI-01, BE-01         | Solver dan pemeriksa independen pada horizon lengkap. A2 menerima status layak, tidak layak dan gagal  | Q05, Q06                                          |
| AI-03 · F05, F07, F11 | AI-02, C04, C06      | Perbandingan dampak beserta definisi dan batas. A3/A4 mendapat contoh yang dapat dipertanggungjawabkan | Q14                                               |
| BE-02 · F01, F02      | BE-01, C01           | Sesi, hak akses, penyimpanan master, perubahan berversi, seed dan audit untuk A3                       | Q01, Q02 di server                                |
| BE-03 · F03, F09, F10 | BE-01, C02, C05, C11 | Snapshot, cuaca, sumber geometri, data lama dan contoh respons untuk A1/A3                             | Q03 dan uji pembacaan bersama                     |
| FE-02 · F01–F03, F10  | BE-02, BE-03         | Akses demo dan login, adapter baca, tampilan kondisi sumber dan timeline terhadap server               | Q01, Q03, Q10 dari UI                             |
| RS-02 · F02, F09, F12 | RS-01                | Ringkasan anonim, pembanding praktik, koreksi label, validasi istilah, izin sumber dan aset            | A1–A3 meninjau, catat bagian yang masih hipotesis |

## G2 · 23–26 Des · Satu alur dari instruksi ke final

| Tiket                     | Butuh                       | Hasil yang diserahkan dan penerima                                                                                              | Bukti tutup                            |
| ------------------------- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| AI-04 · F04–F07           | AI-02, AI-03, BE-03, D02    | Graf persisten, alat bertipe, pemicu, batas biaya dan jeda keputusan yang bisa dipulihkan                                       | Q04, Q06 dan bagian agen Q15           |
| BE-04 · F04, F07          | BE-02, BE-03, C07, C10, C13 | Perintah, penerjemahan hasil agen, SSE, pemulihan, read model per versi serta deduplikasi                                       | Q04, Q13, Q15                          |
| BE-05 · F06–F08, F12      | BE-04, AI-02, C08, C09, C12 | Pemeriksaan ulang, persetujuan, kesiapan, audit dan publikasi final atomik. A3 menerima API proyeksi anonim                     | Q07, Q08, Q12, Q13, Q16                |
| FE-03 · F04, F06–F08, F12 | AI-04, BE-04, BE-05         | Tujuan, jejak nyata, edit/kunci, konflik, kesiapan dan pembacaan final pertama. Tampilkan hanya data server pada mode integrasi | Demonstrasi Q04, Q07, Q08, Q12 dan Q15 |
| RS-03 · F04, F07, F12     | FE-01, hasil berjalan G2    | Naskah uji awam, draf proposal B–F, daftar bukti yang hilang, hasil uji bila peserta tersedia                                   | Q17 awal. A1 dan A2 mengoreksi narasi  |

**Titik temu G2.** A2 membagikan potongan kontrak seawal mungkin agar A3 dapat menguji decoder sambil A1 menyelesaikan alat. Integrasikan satu koridor, satu revisi dan satu final terlebih dahulu. Bila pembagian beban A2 tidak cukup, pindahkan penyiapan data uji atau pengujian konsumen dengan persetujuan pemilik. Jangan memindahkan hak penulisan final ke frontend.

## G3 · 27–30 Des · Ketahanan dan kelengkapan

| Tiket                 | Butuh                      | Hasil yang diserahkan dan penerima                                                                         | Bukti tutup                                            |
| --------------------- | -------------------------- | ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| AI-05 · F04, F08, F11 | AI-04, BE-05               | Perencanaan ulang dari prakiraan baru dan hambatan, tiga skenario, penanganan tidak layak                  | Q04, Q08, Q11                                          |
| BE-06 · F08, F11, F12 | BE-05, C09, C12            | Isolasi sandbox, reset, pemicu ulang, QR stabil serta lingkungan uji yang disetujui                        | Q08, Q11–Q13 dan Q16                                   |
| FE-04 · F02, F09, F10 | BE-02, BE-03, C02          | Formulir master, peta GeoJSON beratribusi, perbandingan dan fallback SVG. Mulai bagian independen sejak G1 | Q02, Q09, Q10                                          |
| FE-05 · F08, F11, F12 | FE-03, BE-06, AI-05        | Tampilan versi pengganti, sandbox, halaman publik lintas perangkat dan keadaan gagal                       | Q08, Q11, Q12, Q17                                     |
| RS-04 · F01–F12       | RS-02, RS-03, aplikasi uji | Naskah demonstrasi dan poster awal, uji tugas ulang, daftar sumber serta bahan README                      | Alur dapat dipahami peninjau baru, kekurangan tercatat |

## G4 dan G5 · 31 Des–5 Jan · Bukti dan rilis

| Tiket | Pemilik | Keluaran                                                                                               | Peninjau              |
| ----- | ------- | ------------------------------------------------------------------------------------------------------ | --------------------- |
| AI-06 | A1      | Laporan evaluasi alat, kegagalan, parameter dan latensi pada kandidat. Siapkan penjelasan kode         | A2 dan A4             |
| BE-07 | A2      | Pemeriksaan migrasi, cadangan, pemulihan, akses eksternal, kuota, manifest dan prosedur rilis          | A1 dan ketua          |
| FE-06 | A3      | Regresi lima viewport, perangkat bersih, interaksi nyata, 3–6 gambar kandidat berizin dan pengujian QR | A4 dan A2             |
| RS-05 | A4      | Matriks Q01–Q18, bukti klaim, enam item lomba, latihan dan bukti akses                                 | Semua, ketua mengirim |

Selesaikan regresi pada 31 Des–2 Jan. Pada 3–5 Jan gunakan [prosedur rilis](RELEASE-RUNBOOK.md) dan [daftar penyerahan](COMPETITION.md). Setelah batas resmi, ikuti aturan pembekuan.

## Laporan harian yang cukup untuk melanjutkan kerja

Gunakan format `tiket · status · hasil dan bukti · hambatan/keputusan · penerima berikutnya`. Status internal yang disarankan adalah siap, dikerjakan, menunggu, ditinjau, terintegrasi dan teruji. Saat ada perubahan prioritas, perbarui satu catatan tim yang disepakati. Jangan membuat dua papan tugas yang saling bertentangan.
