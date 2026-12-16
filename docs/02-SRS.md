# 02 · Persyaratan dan keterlacakan F01–F12

[Indeks](00-README.md) · [Kondisi kode](qa/BASELINE.md) · [Uji penerimaan](09-TEST-PLAN.md)

Semua baris adalah **P0 produk**. Kolom hasil merinci cara menilai penerimaan tim. Kolom kondisi menggambarkan batas kerja yang terlihat pada 16 Desember 2026, termasuk perubahan lokal A3. A1–A4 merujuk [empat pemilik](MULTI-ROLE-PLAN.md).

| ID  | Hasil minimum yang dapat diperiksa                                                                                                                                                 | Penanggung jawab dan mitra | Kondisi awal                                                          | Uji |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------- | --------------------------------------------------------------------- | --- |
| F01 | Koordinator masuk dengan kredensial, akses demo sekali klik terisolasi, server menolak aksi di luar peran                                                                          | A2 + A3                    | Akses langsung prototipe. Landing lokal. Belum ada sesi server        | Q01 |
| F02 | Baca koridor, zona, pintu, petak, klaster. Koordinator dapat memperbarui kapasitas, fase dan kondisi pintu. Perubahan tercatat dan konteks lama diperiksa                          | A2 + A3                    | Data contoh hanya baca                                                | Q02 |
| F03 | Prakiraan Open-Meteo di hulu dan hilir mempunyai koordinat yang dapat dipertanggungjawabkan, interval, waktu ambil, sumber. Contoh pengganti berlabel DEMO                         | A2 + A1, A3                | Deret sintetis. Kasus data lama dan hilang lokal                      | Q03 |
| F04 | Instruksi bahasa alami dan pemicu perubahan kondisi menghasilkan eksekusi agen dengan jejak SSE nyata sampai jeda persetujuan atau galat terjelaskan                               | A1 + A2, A3                | Satu skenario tetap, tanpa model, koneksi SSE atau masukan bebas      | Q04 |
| F05 | CP-SAT menghasilkan alokasi semua pintu per jam dengan batas fisik, fase tanam dan kunci. Kondisi tidak layak dibedakan dari habis waktu                                           | A1 + A2                    | Angka contoh statis                                                   | Q05 |
| F06 | Pemeriksa independen menghitung ulang seluruh syarat untuk versi dan revisi yang tepat, menolak sebelum draf sah dan sesudah perubahan                                             | A1 + A2                    | Satu penolakan 100% buatan UI                                         | Q06 |
| F07 | Koordinator membandingkan awal/usulan, mengedit dan mengunci, menerima pemeriksaan ulang, menolak atau menyetujui tepat satu revisi valid                                          | A2 + A3, A1                | Interaksi lokal sinkron                                               | Q07 |
| F08 | Petugas yang sah atau simulator terisolasi menyatakan kesiapan per pintu. Hambatan memicu penyesuaian otomatis dan persetujuan ulang. Final hanya sesudah seluruh syarat terpenuhi | A2 + A1, A3                | Transisi simulasi, belum ada penugasan server                         | Q08 |
| F09 | MapLibre GL JS dan GeoJSON valid menunjukkan saluran, pintu, intensitas beban, legenda dan perbandingan. SVG skematik serta daftar tersedia ketika peta gagal                      | A3 + A2, A4                | SVG dan daftar ada, MapLibre serta data geografis belum siap          | Q09 |
| F10 | Putar, jeda atau pilih 24 slot WITA. Segmen, beban, prakiraan, bukaan, kondisi petak dan detail memakai waktu yang sama                                                            | A3 + A2                    | Tersedia pada data contoh                                             | Q10 |
| F11 | Jalankan hujan ekstrem hulu, sumbatan Gajah Mada dan kekeringan pada sandbox. Bandingkan dampak dan reset tanpa mengubah operasi atau publik                                       | A2 + A1, A3                | Belum ada sandbox. Parameter keadaan UI tidak memenuhi F11            | Q11 |
| F12 | QR tanpa login menyajikan peta status koridor, risiko bersumber, jadwal final, waktu berlaku dan ringkasan keputusan tersaring lintas perangkat                                    | A2 + A3, A4                | Satu rute pratinjau di peramban yang sama, belum ada publikasi server | Q12 |

## Persyaratan lintas fitur

| ID  | Syarat                      | Cara menerima                                                                                                                               |
| --- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| N01 | Integritas keputusan        | Tidak ada final ganda, pelolosan revisi usang, atau mutasi oleh agen di luar kewenangan. Q13                                                |
| N02 | Asal data                   | Setiap keluaran dapat ditautkan ke koridor, mode, waktu, versi masukan dan definisi metrik. Q03, Q14                                        |
| N03 | Kinerja agen                | Batas produk 10 panggilan alat dan 3 percobaan solver per proses. Target ke draf kurang dari 15 detik. Catat kondisi uji dan kegagalan. Q04 |
| N04 | Ketahanan                   | Koneksi putus, layanan cuaca gagal, data tidak lengkap dan penyimpanan gagal tidak boleh menghasilkan sukses palsu. Q03, Q15                |
| N05 | Privasi dan isolasi         | Tanpa kredensial pada klien atau jejak mentah untuk publik. Sandbox dan demo tidak memengaruhi operasi. Q01, Q11, Q12, Q16                  |
| N06 | Aksesibilitas dan kejelasan | Navigasi keyboard, alternatif teks, bukti lima ukuran layar, pengujian tugas pengguna awam. Q09, Q10, Q17                                   |
| N07 | Kesiapan kompetisi          | Alur bekerja dari perangkat bersih, eksekusi alat terlihat, berkas dan aplikasi konsisten dengan versi yang diserahkan. Q18                 |

## Cara mengubah status

Catat hasil baru di [laporan](qa/REPORT.md) disertai SHA, lingkungan dan acuan Q. Bedakan **belum ada**, **simulasi**, **komponen diuji**, **terintegrasi**, dan **diterima**. Gunakan status diterima hanya jika uji positif, negatif dan integrasi pada versi yang dirujuk memiliki bukti dan peninjau. Perubahan kontrak membuka kembali tes terdampak. Status diterima oleh tim tidak menyatakan kelulusan lomba atau sertifikasi lapangan.
