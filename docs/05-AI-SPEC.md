# 05 · Agen, kontrak alat dan kendali manusia

[Indeks](00-README.md) · [Model dan pemeriksaan](contracts/MODEL.md) · [Contoh](contracts/EXAMPLES.md) · [Panduan A1](team/01-AI-OPTIMIZATION.md)

**Status** Target MVP. LangGraph, CP-SAT dan validator belum ada pada versi acuan. Model bahasa, penyedia, biaya, jenis penyimpanan titik jeda dan format tipe masih harus ditetapkan tim.

## Satu tujuan, tiga pemicu

- **Perintah.** “Periksa beban Gajah Mada sore ini dan usulkan jadwal yang tetap memenuhi kebutuhan persemaian.” Ubah menjadi tujuan terstruktur berisi koridor berizin, rujukan waktu, kebutuhan dan batasan. Minta klarifikasi bila tanggal atau lokasi ambigu.
- **Anomali prakiraan.** A2 mendeteksi perubahan menurut aturan yang disetujui. Lampirkan versi prakiraan, lokasi dan ID kejadian. Cegah duplikasi dari pembacaan berulang prakiraan yang sama.
- **Laporan petugas.** A2 memeriksa penugasan dan versi, mencatat pintu terhambat, membatalkan kelayakan persetujuan lama dan memulai proses baru yang menaut ke proses semula.

Agen hanya dapat menggunakan alat yang diizinkan pada konteks server. Teks tujuan tidak bisa menetapkan peran, mengganti mode, melonggarkan batas keras atau mengabaikan pemeriksaan. Tidak ada alat untuk menyetujui, mengonfirmasi kesiapan, mengubah status publik, atau menerbitkan final.

## Alat internal target

Skema Pydantic yang disepakati harus menolak masukan tidak lengkap. Nama berikut mengacu pada peran alat di MVP. Transport dan bentuk respons final ditentukan A1 bersama A2.

| Alat                                    | Masukan → keluaran minimum                                                                                    | Bukti yang dapat ditampilkan                                      |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| `get_corridor_snapshot`                 | ID berizin, tanggal → versi topologi, zona, pintu, petak, kendala, data ekonomi                               | Jumlah objek, waktu dan sumber                                    |
| `fetch_micro_weather`                   | Koridor, horizon, konteks → prakiraan hulu dan hilir dengan versi dan interval                                | Sumber, kebaruan dan rentang jam                                  |
| `assess_flood_and_crop_risk`            | Snapshot, cuaca, jadwal awal → proyeksi setiap slot, kapasitas terlampaui, kekurangan dan kelebihan per petak | Segmen, petak, besaran, ambang dan jam yang memicu tinjauan       |
| `optimize_gate_schedule`                | Masukan beku, kunci, kebijakan → status CP-SAT, kandidat bila tersedia, durasi dan alasan ringkas             | Status penyelesaian dan jumlah alokasi. Bedakan layak dan optimal |
| `validate_hydraulic_plan`               | Kandidat, data asli dan kunci → revisi yang diperiksa, hasil, daftar pelanggaran                              | Pintu atau zona, jam dan alasan yang aman                         |
| `evaluate_economic_and_fairness_impact` | Dua jadwal dengan asumsi sama → pasangan metrik dan definisi, cakupan dan batas                               | Selisih beban, pemenuhan, pemerataan dan paparan bila tersedia    |
| `request_human_approval`                | Referensi kandidat valid dan ringkasan → draf tersimpan melalui A2, ID versi dan titik jeda                   | Permintaan tinjauan, versi dan perubahan yang perlu diperiksa     |

Data sintetis tetap dapat melewati alat nyata. Rekam asal data dan jenis eksekusi secara terpisah. Jangan mengirim masukan pribadi, log internal, token, prompt mentah atau penalaran privat ke UI. Tampilkan masukan relevan yang diizinkan, tindakan aktual, hasil dan alasan keputusan dalam bahasa pengguna.

## Alur dan batas biaya

```mermaid
flowchart TD
  I[Tujuan sah] --> C[Konteks dan prakiraan]
  C --> T{Data siap?}
  T -->|Tidak| E[Jelaskan kendala kepada koordinator]
  T -->|Ya| R[Nilai risiko]
  R --> S[Optimasi]
  S --> V{Kandidat valid?}
  V -->|Tidak| B{Alternatif sah dan anggaran cukup?}
  B -->|Ya| S
  B -->|Tidak| E
  V -->|Ya| M[Bandingkan dampak]
  M --> D[Simpan draf dan jeda]
  D -->|Ubah atau kunci| U[Periksa revisi baru]
  U -->|Tidak valid| K[Tunggu koreksi manusia]
  K --> U
  U -->|Valid| M
  D -->|Tolak| X[Tutup permintaan]
  D -->|Setujui| P[Server menunggu kesiapan]
```

**Batas MVP per proses** paling banyak 10 panggilan alat dan 3 percobaan solver. Target waktu ke draf kurang dari 15 detik di luar waktu tunggu manusia. Hitung panggilan yang gagal, pengulangan dan percobaan yang tidak menghasilkan kandidat. Simpan penghitung pada pemulihan proses.

Contoh perhitungan anggaran bila setiap alat di tabel dihitung sekali per pemanggilan. Konteks, cuaca dan risiko memakai 3. Satu pasang optimasi dan validasi memakai 2. Dampak dan permintaan persetujuan membutuhkan 2 lagi. Jalur pertama memerlukan 7, dua pasang memerlukan 9, tiga pasang penuh memerlukan 11. **Jangan memaksakan percobaan ketiga.** Bila belum ada kandidat sehingga validasi sebelumnya tidak dipanggil, anggaran mungkin masih cukup. Sisakan ruang untuk seluruh langkah wajib. Ketika anggaran tidak cukup, jelaskan kegagalan dan berhenti. A1 dan A2 menyepakati bagaimana revisi manusia membuka proses lanjutan terbatas yang tertaut tanpa menghapus riwayat atau menyiasati batas.

## Cara menguji sifat adaptif

| Kondisi                                 | Perilaku yang harus terlihat                                                                            |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| Waktu ambigu atau koridor tidak berizin | Minta klarifikasi atau tolak sebelum memanggil alat yang tak perlu                                      |
| Satu sumber gagal                       | Nyatakan data yang hilang. Jangan mengisi nol. Pilih contoh hanya di mode yang sah dan berlabel         |
| Tidak ada solusi layak                  | Kembalikan kendala yang dapat dijelaskan. Jangan menghapus kunci pengguna atau menyatakan optimal       |
| Hasil validator tidak cocok             | Simpan alasan, jangan ajukan draf itu. Periksa sumber perbedaan atau coba alternatif yang sah           |
| Pengguna mengubah kunci                 | Periksa referensi baru dan hitung ulang dampak. Perubahan alokasi lain harus terlihat sebelum disetujui |
| Persetujuan salah versi atau berulang   | A2 menolak atau mengembalikan hasil yang sama tanpa menjalankan ulang efek                              |
| Hambatan baru                           | Mulai proses tertaut dengan masukan terbaru. Tunjukkan perbedaan dan minta keputusan baru               |

## Persistensi dan evaluasi

Gunakan [mekanisme jeda LangGraph](https://docs.langchain.com/oss/python/langgraph/interrupts) dengan penyimpanan persisten dan identitas proses terkait sesi. Saat dilanjutkan, node dapat berjalan lagi dari awal. Pisahkan efek penulisan ke langkah idempoten. Pastikan pengulangan tidak menciptakan draf kedua. Server memvalidasi aktor dan revisi sebelum meneruskan keputusan ke agen.

Catat untuk setiap pengujian model dan versi, versi skema alat, konfigurasi yang dapat direproduksi, ID kasus, keputusan yang seharusnya, urutan panggilan nyata, latensi, hasil validator dan status terakhir. Uji parafrasa tujuan, konteks ambigu, permintaan mengabaikan persetujuan, data lama, kendala saling bertentangan, kegagalan penyedia dan pemulihan titik jeda. Nilai kebenaran tindakan dan keterlacakan, bukan kemiripan prosa keluaran.
