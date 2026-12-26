# 05 · Agen, kontrak alat dan kendali manusia

[Indeks](00-README.md) · [Model dan pemeriksaan](contracts/MODEL.md) · [Contoh](contracts/EXAMPLES.md) · [Panduan A1](team/01-AI-OPTIMIZATION.md)

**Status (21 Desember 2026, `develop` @ `151b9d8`).** Modul inti `apps/api/src/subakti_api/planning/` telah diimplementasikan dan lulus uji unit (PR #24 dan PR #25), meliputi kontrak murni (`contracts.py`, `agent_contracts.py`), port `Protocol` (`ports.py`), solver deterministik OR-Tools CP-SAT `9.15.6755` (`solver.py`), validator hidraulik independen (`validator.py`, termasuk uji sabotase Q06), metrik dampak dan *Jain Fairness Index* (`metrics.py`), sanitasi narasi LLM (`narration.py`), tujuh *typed tools* (`tools.py`), serta orkestrator graf 12 node LangGraph `1.3.5` dengan jeda persetujuan `interrupt` / `Command(resume)` (`graph.py`). Bagian yang masih terbuka adalah penetapan penyedia model bahasa dan *checkpointer* PostgreSQL (`D02`) serta penyambungan HTTP/SSE dan *Approval Workbench* (`#9` / T-09).

## Satu tujuan, tiga pemicu

- **Perintah.** “Periksa beban Gajah Mada sore ini dan usulkan jadwal yang tetap memenuhi kebutuhan persemaian.” Instruksi diubah menjadi tujuan terstruktur berisi koridor berizin, rujukan waktu, kebutuhan, dan batasan. Sistem meminta klarifikasi apabila tanggal atau lokasi bersifat ambigu.
- **Anomali prakiraan.** Layanan backend (A2) mendeteksi perubahan berdasarkan aturan yang disepakati, melampirkan versi prakiraan, lokasi, serta ID kejadian, dan mencegah duplikasi dari pembacaan berulang.
- **Laporan petugas.** Layanan backend memeriksa penugasan dan versi, mencatat pintu terhambat, membatalkan kelayakan persetujuan lama, lalu memulai proses baru yang tertaut ke proses semula.

Agen hanya dapat memanggil alat yang diizinkan pada konteks server. Teks tujuan tidak dapat menetapkan peran, mengganti mode, melonggarkan batas keras, ataupun mengabaikan pemeriksaan. Agen tidak memiliki alat untuk menyetujui, mengonfirmasi kesiapan, mengubah status publik, atau menerbitkan jadwal final.

## Tujuh alat bertipe (*typed tools*) dan batas narasi

Skema Pydantic menolak masukan tidak lengkap. Ketujuh alat bertipe telah tersedia pada `apps/api/src/subakti_api/planning/tools.py`:

| Alat                                    | Masukan → keluaran minimum                                                                                   | Bukti yang dapat ditampilkan                                      |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------- |
| `get_corridor_snapshot`                 | ID berizin, tanggal → versi topologi, zona, pintu, petak, kendala, data ekonomi                              | Jumlah objek, waktu, dan sumber                                   |
| `fetch_micro_weather`                   | Koridor, horizon, konteks → prakiraan hulu dan hilir dengan versi dan interval                               | Sumber, kebaruan, dan rentang jam                                 |
| `assess_flood_and_crop_risk`            | Snapshot, cuaca, jadwal awal → proyeksi setiap slot, kapasitas terlampaui, kekurangan dan kelebihan petak    | Segmen, petak, besaran, ambang, dan jam pemicu tinjauan           |
| `optimize_gate_schedule`                | Masukan beku, kunci, kebijakan → status CP-SAT, kandidat bila tersedia, durasi, dan alasan ringkas           | Status penyelesaian dan jumlah alokasi (layak vs optimal)         |
| `validate_hydraulic_plan`               | Kandidat, data asli, dan kunci → revisi yang diperiksa, hasil, serta daftar pelanggaran                      | Pintu atau zona, jam, dan alasan yang aman                        |
| `evaluate_economic_and_fairness_impact` | Dua jadwal dengan asumsi sama → pasangan metrik, definisi, cakupan, dan batas                                | Selisih beban, pemenuhan, pemerataan, dan paparan bila tersedia   |
| `request_human_approval`                | Referensi kandidat valid dan ringkasan → draf tersimpan melalui port `DraftWriterPort`, ID versi, titik jeda | Permintaan tinjauan, versi, dan perubahan yang perlu diperiksa    |

Pada `narration.py`, model bahasa (`PlannerModelPort`) hanya menerjemahkan tujuan (`parse_goal`) dan menyusun alasan *trade-off* per pintu (`draft_rationales`). Keluaran LLM yang memuat digit angka atau klaim terlarang (`optimal`, `setuju`, `final`, `terbit`, `publik`, `otomatis`) ditolak secara otomatis dan digantikan oleh templat deterministik.

Data sintetis tetap dapat melewati alat nyata. Asal data dan jenis eksekusi direkam secara terpisah. Masukan pribadi, log internal, token, *prompt* mentah, dan penalaran privat tidak pernah dikirim ke antarmuka pengguna; UI hanya menampilkan masukan relevan yang diizinkan, tindakan aktual, hasil, dan alasan keputusan dalam bahasa yang jelas.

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

**Batas MVP per proses** adalah paling banyak 10 panggilan alat dan tiga percobaan solver. Target waktu hingga draf tersimpan kurang dari 15 detik di luar waktu tunggu manusia. Panggilan yang gagal, pengulangan, dan percobaan tanpa kandidat tetap dihitung, serta penghitung disimpan pada titik pemulihan proses.

Sebagai ilustrasi anggaran apabila tiap alat pada tabel tujuh alat bertipe dihitung sekali per pemanggilan: pembacaan konteks, cuaca, dan risiko memerlukan 3 panggilan; satu pasangan optimasi dan validasi memerlukan 2 panggilan; evaluasi dampak dan permintaan persetujuan memerlukan 2 panggilan lagi. Jalur pertama memakai 7 panggilan, dua pasang memakai 9 panggilan, dan tiga pasang penuh memerlukan 11 panggilan sehingga **percobaan ketiga tidak dipaksakan**. Jika percobaan sebelumnya tidak menghasilkan kandidat sehingga validasi dilewati, sisa anggaran mungkin mencukupi. Apabila anggaran tidak mencukupi, proses berhenti dan menjelaskan penyebab kegagalannya.

## Cara menguji sifat adaptif

| Kondisi                                 | Perilaku yang harus terlihat                                                                                   |
| --------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| Waktu ambigu atau koridor tidak berizin | Meminta klarifikasi atau menolak sebelum memanggil alat yang tidak perlu                                       |
| Satu sumber gagal                       | Menyatakan data yang hilang tanpa mengisi nol; memakai contoh hanya pada mode sah dan berlabel                 |
| Tidak ada solusi layak                  | Mengembalikan kendala yang dapat dijelaskan tanpa menghapus kunci pengguna atau menyatakan optimal             |
| Hasil validator tidak cocok             | Menyimpan alasan, menahan pengajuan draf, dan memeriksa sumber perbedaan atau mencoba alternatif yang sah      |
| Pengguna mengubah kunci                 | Memeriksa referensi baru dan menghitung ulang dampak sehingga perubahan alokasi lain terlihat sebelum disetujui |
| Persetujuan salah versi atau berulang   | Server (A2) menolak konflik versi atau mengembalikan hasil yang sama tanpa menjalankan ulang efek samping      |
| Hambatan baru                           | Memulai proses tertaut dengan masukan terbaru, menampilkan perbedaan, dan meminta keputusan baru               |

## Persistensi dan evaluasi

Sistem menggunakan [mekanisme jeda LangGraph](https://docs.langchain.com/oss/python/langgraph/interrupts) dengan penyimpanan persisten dan identitas proses terkait sesi. Saat dilanjutkan, node dapat berjalan kembali dari awal sehingga efek penulisan dipisahkan ke langkah idempoten agar pengulangan tidak menciptakan draf ganda. Server memvalidasi aktor dan revisi sebelum meneruskan keputusan ke agen.

Setiap putaran evaluasi mencatat model beserta versinya, versi skema alat, konfigurasi yang dapat direproduksi, ID kasus, keputusan yang diharapkan, urutan panggilan nyata, latensi, hasil validator, dan status akhir. Pengujian mencakup parafrasa tujuan, konteks ambigu, permintaan mengabaikan persetujuan, data usang, kendala yang bertentangan satu sama lain, kegagalan penyedia, dan pemulihan titik jeda. Penilaian bertumpu pada kebenaran tindakan dan keterlacakan, bukan kemiripan prosa keluaran.
