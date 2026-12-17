# Tiket, ulasan dan serah terima

[Indeks](../00-README.md) · [Daftar kerja](../10-DELIVERY-PLAN.md) · [Laporan QA](../qa/REPORT.md)

## Sebelum pengerjaan

```text
ID dan judul tiket
Pemilik / penerima / peninjau
Fitur F dan kasus Q
Cabang dasar dan SHA yang benar-benar dilihat
Kebutuhan pengguna dan hasil yang dapat diamati
Berkas dalam lingkup / batas yang tidak boleh disentuh
Masukan yang sudah tersedia / keputusan C atau D yang masih terbuka
Kriteria selesai termasuk satu kondisi gagal
```

## Setelah pengerjaan

```text
ID · status · tanggal dan zona waktu
Cabang · SHA teruji atau sebutkan perubahan lokal
Perubahan dan alasan, beserta lokasi berkas
Cara mencoba dari awal, data uji, mode dan hasil yang diharapkan
Kontrak berubah atau tetap · dampak ke produsen dan konsumen
Tes aktual, hasil dan rujukan bukti
Yang masih simulasi, gagal atau belum diperiksa
Cara membatalkan secara aman sebelum pembekuan
Bantuan AI dan sumber aset/library yang ditambahkan
Penerima berikutnya · tindakan konkret yang dibutuhkan
```

## Contoh pesan serah terima yang belum menyatakan hasil

> **BE-03 → FE-02, contoh format.** Kita perlu memastikan jam aplikasi menunjuk awal interval. Gunakan contoh akumulasi penyedia yang berakhir pukul 17.00 WITA. Harapan di layar adalah 16.00–17.00. C05 masih terbuka. Setelah skema diterima, uji satu sampel hilang dan pastikan layar tidak mengisinya dengan nol. Lampirkan hasil Q03.

## Daftar periksa peninjau

- [ ] Kebutuhan F dan skenario gagal punya bukti yang dapat diulang.
- [ ] Nama, satuan, waktu, sumber, izin dan versi sama di kedua sisi kontrak.
- [ ] Tidak ada jalan pintas yang melewati validasi, persetujuan atau kesiapan.
- [ ] Tes mencakup keadaan kosong atau galat yang relevan. Pengujian lokal tidak disebut pengujian rilis.
- [ ] Perubahan pribadi dan rahasia tidak ikut. Ketergantungan baru memiliki alasan, versi, sumber dan lisensi.
- [ ] Dokumentasi, dampak migrasi dan cara pemulihan sesuai kode yang diserahkan.
- [ ] Ada orang yang menerima hasil dan mengetahui keputusan apa yang masih diperlukan.

## Bila ada penghalang

Nyatakan keputusan terkecil yang dibutuhkan, pemiliknya, bukti yang tersedia, waktu dibutuhkan dan pekerjaan lain yang bisa berjalan. Gunakan tingkat dampak pada [rencana uji](../09-TEST-PLAN.md). Jangan menggabungkan status menunggu konfirmasi dengan hasil gagal.
