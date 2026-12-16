# Format laporan QA dan keputusan rilis

[Indeks](../00-README.md) · [Matriks uji](../09-TEST-PLAN.md) · [Prosedur rilis](../RELEASE-RUNBOOK.md)

**Templat kosong.** Untuk setiap putaran buat salinan laporan baru dengan judul tanggal, versi dan lingkungan. Simpan hanya bukti yang aman dibagikan. Identitas, data pribadi, URL rahasia dan rekaman tanpa izin disimpan di luar repositori.

## Identitas putaran

| Kolom                                                           | Isi penguji |
| --------------------------------------------------------------- | ----------- |
| Tanggal, jam dan zona waktu                                     | —           |
| Penguji, peninjau dan lingkup                                   | —           |
| SHA lengkap, perubahan lokal, lingkungan dan URL layak dibagi   | —           |
| Versi API, skema basis data, model, alat, seed, sumber dan mode | —           |
| Perangkat, peramban, viewport dan jaringan                      | —           |
| Prasyarat, cara inisialisasi dan pemulihan data uji             | —           |

## Bukti per kasus

Gunakan hasil **LULUS**, **GAGAL**, **TERHALANG**, atau **BELUM DIUJI**. Catat alasan bila pengujian tidak dilakukan. Pisahkan pengujian ulang dari hasil pertama.

| ID Q dan F | Langkah atau perintah | Harapan | Hasil teramati | Status      | Bukti dan pemilik tindak lanjut |
| ---------- | --------------------- | ------- | -------------- | ----------- | ------------------------------- |
| —          | —                     | —       | —              | BELUM DIUJI | —                               |

Untuk satu alur lengkap, lampirkan rujukan masukan, ID proses, jumlah panggilan dan iterasi, durasi, hasil solver serta validator, revisi yang disetujui, jumlah kesiapan, referensi audit dan versi yang terlihat dari peramban kedua. Gunakan pengenal pengujian yang tidak membuka akses.

## Cacat dan verifikasi perbaikan

```text
ID · tingkat dampak S1–S4 · fitur · pemilik
Versi dan kondisi awal
Langkah terkecil untuk memunculkan masalah
Harapan, hasil nyata dan dampak kepada pengguna
Bukti tersaring dan identitas kasus uji
Perbaikan, versi baru dan tes regresi
Hasil uji ulang, peninjau dan risiko tersisa
```

## Ringkasan untuk ketua

- Hasil per F01–F12 dan Q01–Q18, jumlah lulus/gagal/terhalang/belum diuji serta penyebab.
- Klaim yang dapat ditunjukkan dan yang harus dihapus atau diberi batas.
- S1/S2 yang masih terbuka dan perbaikan yang harus diuji ulang.
- Keputusan yang diusulkan, pengambil keputusan, waktu dan rujukan manifest kandidat. Nilai awal **belum dinilai**.
