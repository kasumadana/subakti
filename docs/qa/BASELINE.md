# Kondisi awal untuk pengembang dan penguji

[Indeks](../00-README.md) · [Matriks P0](../02-SRS.md) · [Rencana QA](../09-TEST-PLAN.md)

**Tanggal pemeriksaan 16 Desember 2026.** Ini catatan keadaan saat panduan disusun. Bandingkan lagi dengan cabang yang benar-benar digunakan. Jangan menggunakan laporan ini sebagai hasil uji kandidat rilis.

## Pembaruan setelah audit

Commit lokal `7eff020` memasang pemeriksaan sebelum commit. Commit `9c985a2` menyertakan halaman pengantar, simulasi agen dan tes tambahan. Periksa `git log -1 --oneline 9c985a2` pada salinan tim untuk melihat apakah commit tersebut sudah tersedia. Izin publikasi ilustrasi masih perlu dikonfirmasi. Tabel berikut mencatat keadaan sebelum kedua commit dibuat.

## Dua keadaan yang berbeda

| Sumber                                                                                                  | Yang ada pada saat diperiksa                                                                                                                  | Dampak bagi rekan                                                                                                                                                                 |
| ------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Commit 7d7875a](https://github.com/kasumadana/subakti/commit/7d7875a981d32d2967f1bc63d6497eb0d52e2acc) | Acuan di `main` GitHub dan HEAD lokal cabang `feature/frontend-command-center` saat audit. Root mengarahkan ke pusat kendali                  | Pengembang yang mengklon acuan tersebut dapat membuka `/command-center` dan `/status/tukad-badung`                                                                                |
| Perubahan lokal setelah acuan                                                                           | Pengantar interaktif, peta pratinjau, panel peran AI, perubahan teks serta tes tambahan                                                       | Periksa apakah `apps/web/features/landing` dan `apps/web/tests/landing.spec.ts` sudah termasuk pada cabang yang diterima. Aset lokal juga harus disertakan dengan izin yang jelas |
| Belum terlihat pada acuan                                                                               | Layanan FastAPI, migrasi basis data, LangGraph, CP-SAT, pemeriksa independen, integrasi cuaca nyata, MapLibre, master data, login dan sandbox | Minta pemilik memeriksa cabang terbaru. Jangan memanggil endpoint asumsi atau menyebut layanan tersedia                                                                           |

## Bukti yang pernah direkam

Catatan sesi frontend sebelumnya melaporkan 10 uji unit dan 16 uji browser lulus pada persiapan commit awal. Sesi landing lokal kemudian melaporkan 10 uji unit dan 23 uji browser lulus termasuk navigasi pengantar, peta dan contoh keputusan. Tidak ada SHA tersendiri untuk perubahan lokal tersebut. Bukti ini hanya mencakup prototipe, bukan integrasi server, pengujian lapangan atau sertifikasi aksesibilitas. Jalankan ulang pada kandidat tim.

## Hal yang bisa mengecoh penguji

1. [Adapter HTTP](../../apps/web/services/http.ts) hanya menerima fungsi permintaan dan decoder. Belum ada login, alur mutasi, SSE atau otorisasi di dalamnya.
2. [Mock](../../apps/web/services/mock.ts) menolak bukaan contoh 100% untuk menguji UI. Grid model mengizinkan 100% bila syarat fisik terpenuhi. Angka contoh tidak boleh menjadi aturan validator.
3. Mengubah nilai di luar jadwal contoh dapat mengosongkan proyeksi. Penanda lulus simulasi tidak berarti batas fisik sudah dihitung ulang.
4. Penanganan sumbatan contoh mengecualikan sebuah pintu dari konfirmasi pengganti. Kebijakan server belum diputuskan. Jangan menyalinnya otomatis.
5. [Pratinjau publik](../../apps/web/services/public-preview.ts) memakai localStorage pada origin yang sama. Tab lain pada peramban tersebut dapat berbagi data. Perangkat lain tidak menerima jadwal dari sana.
6. Peta skematik memakai koordinat gambar. Satu ID `segmentId` pada pintu contoh tidak cukup menggantikan hubungan asal dan tujuan untuk solver.
7. Kumpulan contoh berisi 140 unit usaha sintetis. Belum ada perhitungan paparan tervalidasi atau pengukuran ekonomi lapangan.

## Cara mereproduksi dengan aman

Dari root, jalankan `git status -sb` dan `git rev-parse HEAD`. Periksa perubahan tidak terlacak. Ikuti [panduan frontend](../../apps/web/README.md). Uji jalur langsung `/command-center` untuk kedua keadaan. Gunakan profil peramban uji terpisah saat memeriksa perubahan pada pratinjau. Catat hasil baru di [laporan](REPORT.md) tanpa menimpa catatan historis ini.
