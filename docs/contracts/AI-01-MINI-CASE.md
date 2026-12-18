# AI-01 · Kasus mini untuk dibahas dengan A2

[Panduan A1](../team/01-AI-OPTIMIZATION.md) · [Model](MODEL.md) · [Contoh](EXAMPLES.md) · [Keputusan C02–C06](../DECISIONS.md)

**Status** Draf A1 untuk diskusi, belum disepakati. Seluruh angka sintetis dan hanya untuk menguji aritmetika. Bukan keluaran solver, bukan data lapangan dan bukan format jaringan resmi. Hitungan sudah diperiksa ulang dengan pecahan eksak. A2 diminta mengulang dengan definisi di bawah, tanpa melihat tabelnya lebih dulu.

## 1. Jaringan terkecil

```mermaid
flowchart LR
  SRC[Sumber · aliran tetap 4] --> Z[Z-HILIR · kapasitas aman 10]
  G1([G-1 · bukaan 0–100%, langkah 10]) -->|rilis = 10 × bukaan/100| Z
  G1 -.->|seluruh rilis diterima| P1[P-1 · petak]
```

| Objek     | ID       | Nilai                                                           | Asal                              |
| --------- | -------- | --------------------------------------------------------------- | --------------------------------- |
| Zona asal | `SRC`    | Aliran tetap 4 satuan model                                     | Asumsi tes. Data lapangan: **A2** |
| Zona uji  | `Z-HILIR`| Kapasitas aman 10 satuan model, beban ≤ kapasitas dianggap sah  | Asumsi tes                        |
| Pintu     | `G-1`    | Debit maksimum 10, bukaan 0–100%, langkah 10 poin, linear       | Asumsi MVP (MODEL.md butir 3)     |
| Petak     | `P-1`    | Dipakai hanya pada B2. Kebutuhan minimum `D` per slot           | Asumsi tes                        |
| Interval  | `s1`     | `2026-12-15T16:00:00+08:00` s.d. `17:00:00+08:00` (awal inklusif, akhir eksklusif) | Konvensi MODEL.md |

**Satuan model.** Debit dalam "satuan model" (sm), tanpa klaim m³/detik. Beban zona `L = 4 + 10 × bukaan/100`. Rasio beban `= 100 × L / kapasitas`. Volume petak per slot dalam sm·slot, belum dikonversi ke m³ sebelum ada kalibrasi.

**Skala integer CP-SAT.** Skala 10: `kapasitas = 100`, `aliran tetap = 40`, `L₁₀ = 40 + bukaan`. Skala 10 adalah yang terkecil agar `10 × bukaan/100` selalu bulat pada grid. Tanpa grid (misalnya bukaan 55) tetap bulat, jadi pemeriksa grid harus **terpisah** dari pemeriksa kapasitas. Tidak ada pembulatan diam-diam.

**Data atau asumsi.** Semua baris di atas adalah asumsi tes. Yang harus datang dari data nyata pada kasus 24 jam ada di bagian 4.

## 2. Kasus B · satu zona, satu pintu, satu slot

Tabel lengkap bukaan pada grid. Batas sah `bukaan ≤ 60`.

| Bukaan % | 0 | 10 | 20 | 30 | 40 | 50 | **60** | 70 | 80 | 90 | 100 |
| -------- | - | -- | -- | -- | -- | -- | ------ | -- | -- | -- | --- |
| Beban L  | 4 | 5  | 6  | 7  | 8  | 9  | **10** | 11 | 12 | 13 | 14  |
| Rasio %  | 40 | 50 | 60 | 70 | 80 | 90 | **100** | 110 | 120 | 130 | 140 |

### Tabel masukan dan harapan

| ID    | Masukan                                                      | Harapan pemeriksa                                              | Kode usulan            |
| ----- | ------------------------------------------------------------ | -------------------------------------------------------------- | ---------------------- |
| B-01  | Bukaan 60                                                    | L = 10, tepat batas. **Sah**                                   | `OK`                   |
| B-02  | Bukaan 70                                                    | L = 11 > 10, lebih 1 sm (rasio 110%). Format valid tetapi **ditolak** | `CAPACITY_EXCEEDED` |
| B-03  | Bukaan 55                                                    | Di luar grid, ditolak walau L = 9,5 < 10                       | `GRID_VIOLATION`       |
| B-04  | Bukaan 110 atau −10                                          | Di luar rentang 0–100                                          | `RANGE_VIOLATION`      |
| B-05  | Kunci 50, kandidat 40                                        | Melanggar kunci walau L = 8 sah                                | `LOCK_VIOLATION`       |
| B-06  | Kunci 50, kandidat 50                                        | **Sah**                                                        | `OK`                   |
| B-07  | Kunci 70                                                     | Kunci bertentangan dengan kapasitas. Tak ada solusi. Kunci **tidak dihapus**. Eskalasi | `INFEASIBLE_LOCK_CONFLICT` |
| B-08  | Pintu terhambat, aktual 70, kapasitas 10                     | Ditahan di 70, L = 11. Tak ada penyesuaian pada model satu pintu. Eskalasi, tidak menggeser nilai | `INFEASIBLE_BLOCKED_GATE` |
| B-09  | Pintu terhambat, aktual 55 (tidak pada grid)                 | Aktual tidak dibulatkan diam-diam. Laporkan konflik dan minta keputusan | `ACTUAL_OFF_GRID`  |
| B-10  | Kapasitas hilang (`null`)                                    | Data tidak cukup. Bukan skor 0, bukan "tidak layak"            | `INSUFFICIENT_DATA`    |
| B-11  | Kapasitas 0                                                  | Rasio tak terdefinisi. Tolak masukan, jangan bagi dengan nol   | `INVALID_CAPACITY`     |
| B-12  | Alokasi `G-1 × s1` hilang                                    | Kandidat tak lengkap                                           | `MISSING_ALLOCATION`   |
| B-13  | Alokasi `G-1 × s1` muncul dua kali (nilai sama maupun beda)  | Duplikasi ditolak                                              | `DUPLICATE_ALLOCATION` |
| B-14  | Kandidat kosong (`[]`)                                       | Sama dengan B-12, bukan "semua nol"                            | `MISSING_ALLOCATION`   |
| B-15  | Jaringan tanpa pintu, atau slot kosong                       | Model tidak valid, bukan "layak tanpa keputusan"               | `MODEL_INVALID`        |
| B-16  | Aliran tetap hilang                                          | Data tidak cukup. Tidak diisi 0                                | `INSUFFICIENT_DATA`    |

Kode di kolom terakhir hanya usulan untuk A3 menyusun label. A2 memegang daftar final.

## 3. B2 · menambah satu petak agar semua-nol tidak lolos

Tujuan: menunjukkan bahwa menutup pintu menghindari luapan tetapi melanggar kebutuhan. Asumsi tes: seluruh rilis `R = 10 × bukaan/100` diterima `P-1` tanpa kehilangan dan tanpa tunda.

| ID    | Kebutuhan minimum `D` | Rentang sah bukaan                                  | Harapan                                                                 |
| ----- | --------------------- | --------------------------------------------------- | ----------------------------------------------------------------------- |
| B2-01 | 6                     | `R ≥ 6` → bukaan ≥ 60, dan L ≤ 10 → bukaan ≤ 60. **Hanya 60** | Solver harus menghasilkan 60, tepat di kedua batas                   |
| B2-02 | 7                     | bukaan ≥ 70 dan bukaan ≤ 60. **Kosong**            | `INFEASIBLE`. Alasan: kebutuhan tak terpenuhi dalam batas kapasitas. Bukan semua nol |
| B2-03 | 6, kandidat semua nol | R = 0 < 6                                           | Ditolak `DEMAND_UNMET`, walau beban 4 jauh di bawah batas               |
| B2-04 | 6, batas atas panen `Dmax = 5` | `Dmax < D`                                 | Batas wajib saling bertentangan. `INFEASIBLE_CONSTRAINTS_CONFLICT`      |

**Pembanding dampak (C04).** Pembanding yang dipakai di sini adalah asumsi bernama "pertahankan bukaan awal 40".

| Sisi                    | Bukaan | R | Beban L | Rasio beban | Pemenuhan `min(1, R/D)` | Kelebihan `max(0, R−D)` |
| ----------------------- | ------ | - | ------- | ----------- | ----------------------- | ----------------------- |
| Awal (bukaan awal 40)   | 40     | 4 | 8       | 80%         | 4/6 ≈ 0,667             | 0                       |
| Usulan                  | 60     | 6 | 10      | 100%        | 1                       | 0                       |

Pelajaran: beban naik 20 poin persentase, tetapi itu yang memenuhi kebutuhan. Perbandingan hanya sah bila cuaca, topologi, horizon, satuan, dan **definisi pembanding** sama di kedua sisi. Rasio 100% adalah tepat batas, **bukan** probabilitas banjir.

**Jain, untuk C06.** Dengan satu petak `n = 1` selalu 1, jadi B2 tidak menguji pemerataan. Uji definisi terpisah pada vektor pemenuhan: `[1, 1] → 1`, `[1, 0] → 0,5`, `[0,5; 0,5] → 1` (pemerataan tinggi tetapi defisit, tampilkan kecukupan berdampingan), `[0, 0]` dan `[]` → **tidak tersedia** dengan alasan, bukan 0 atau 1.

## 4. Dari contoh kecil ke 24 jam: hal yang harus datang dari data

Fixture UI `hujan-hulu-v1` hanya memuat kapasitas segmen, bukaan aktual per pintu, fase petak, hujan, dan persentase beban. Rasio beban di sana tidak bisa diturunkan dari model Kasus B (misalnya T-04 aktual 60% dengan beban 128% pukul 16.00) dan **tidak boleh** dianggap hasil model itu. Yang belum ada dan dibutuhkan solver:

| Kebutuhan                                       | Pemilik usulan | Catatan                                                   |
| ----------------------------------------------- | -------------- | --------------------------------------------------------- |
| Topologi berarah (ID zona asal → tujuan, pintu, petak) | A2 (C02) | Fixture hanya segmen datar, tanpa arah                    |
| Debit dasar per zona per jam                    | A2             | Termasuk apa saja yang sudah tercakup, agar tak dihitung ganda |
| Pasokan sumber dan batas pelepasan              | A2             | Tiap cabang penerima air harus punya sumber               |
| Debit maksimum tiap pintu dan fungsi bukaan     | A2             | Linear hanya penyederhanaan                               |
| Status aktual, terhambat, dan kunci per pintu per jam | A2 (C08, C09) | Aktual dipisah dari awal, usulan, dan disetujui     |
| Volume retensi, kondisi awal, dan batas         | A2             | Kolam tidak boleh dianggap tak terbatas                   |
| Koefisien hujan ke limpasan                     | A2 + A4        | Hanya sintetis terdokumentasi sampai ada sumber           |
| Kebutuhan minimum dan batas atas per fase petak, termasuk proteksi panen | A2 + A4 | Belum ada di UI |
| Pemetaan petak ke segmen, luas ha               | A2             | Dipakai pembobotan bila C06 memutuskan demikian           |
| Jadwal awal yang berlaku atau pembanding bernama | A1 + A2 (C04) | Dipakai sebagai sisi "awal" pada perbandingan           |

## 5. Penyerahan dan keputusan terbuka

| Ke | Yang diserahkan | Yang masih dibutuhkan |
| -- | --------------- | --------------------- |
| A2 | Bagian 1 (satuan, skala, interval), Kasus B dan B2, daftar data bagian 4 | Mengulang B-01–B-16 dan B2 dari definisi. Memutuskan bentuk representasi nilai kosong dan konflik kunci |
| A3 | Kode usulan di tabel B, makna `null` (tidak tersedia, bukan 0) | Teks pengguna per kode. A1 tidak menentukan teks |
| A4 | B dan B2 hanya aritmetika uji, sintetis | Menjaga agar tidak muncul sebagai bukti lapangan. Batas klaim "kapasitas tepat batas ≠ aman" |

**Keputusan terbuka untuk A1 + A2**

1. C03: apakah skala model tetap "sm" sampai ada data fisik, atau dikonversi ke m³/detik sejak awal?
2. C04: pembanding "pertahankan bukaan awal" atau jadwal aktif. Siapa yang memegang bukaan awal?
3. C05: hari kalender atau 24 jam bergulir. Bagaimana tepat batas antar-jam diperlakukan pada akumulasi retensi?
4. Beban tepat batas (`L = kapasitas`) sah atau perlu margin hilir? Dokumen model menyebut margin sebagai sasaran, bukan syarat. Draf ini memakai `≤`.
5. B-09: apakah aktual di luar grid boleh menjadi nilai tahan dengan label, atau selalu konflik?
6. D02 dan [05-AI-SPEC](../05-AI-SPEC.md): anggaran 10 panggilan hanya muat dua pasangan solver + validator (9). Tiga pasang penuh butuh 11. Tiga percobaan hanya mungkin bila satu percobaan tak menghasilkan kandidat. Perlu ditegaskan, terutama untuk proses lanjutan setelah revisi manusia.

## 6. Bukti dan batasan

- Terlihat: arithmetic B-01, B-02, B-03, B-05, B2-01, B2-02 dan tabel pembanding diperiksa dengan pecahan eksak pada sesi ini.
- Diasumsikan: seluruh konfigurasi jaringan, kode galat, dan perlakuan batas tepat.
- Belum ada: solver, pemeriksa independen, tes otomatis, kebijakan nilai kosong yang disepakati. Kolom "harapan" adalah spesifikasi, bukan hasil eksekusi.
