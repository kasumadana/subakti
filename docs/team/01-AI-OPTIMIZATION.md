# Anggota 1 · AI dan optimasi

[Indeks](../00-README.md) · [Tiket AI-01–AI-06](../10-DELIVERY-PLAN.md) · [Agen](../05-AI-SPEC.md) · [Model](../contracts/MODEL.md) · [Contoh](../contracts/EXAMPLES.md)

**Tujuanmu** menghasilkan keputusan yang dapat diperiksa. Agen menerjemahkan tujuan menjadi rangkaian alat. CP-SAT mencari kandidat, pemeriksa kedua dapat menolaknya, dan manusia dapat mengubah keputusan. Fokus F04–F06, dengan tanggung jawab lintas F03, F07, F08 dan F11.

## Mulai hari ini · AI-01

1. Baca [keputusan](../DECISIONS.md) C02–C06, C08 dan D01–D02. Sepakati dengan A2 lokasi paket, siapa menjaga skema dan cara mengirim contoh.
2. Gambar satu jaringan kecil. Beri ID zona asal/tujuan, pintu, petak, satuan, batas aman dan interval. Tandai mana yang harus dari data, mana yang hanya asumsi untuk tes.
3. Hitung manual kasus B pada [contoh](../contracts/EXAMPLES.md). Buat tabel masukan serta harapan untuk kapasitas tepat batas, melebihi batas, kunci bertentangan dan input kosong. Mintalah A2 mengulang hitungan dengan definisi yang ditulis.
4. Pisahkan contoh kecil dari kasus 24 jam. Minta A2 melengkapi debit dasar, pasokan, status aktual, volume retensi, kebutuhan dan batas panen yang belum ada di data UI.
5. Serahkan kamus satuan kepada A2, label pelanggaran kepada A3, dan batas klaim kepada A4. Belum perlu memilih penyedia model untuk menyelesaikan bagian matematis.

## Urutan pengerjaan

| Tahap | Buat                                                                                      | Periksa sebelum menyerahkan                                                                                                                                                             |
| ----- | ----------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| AI-02 | Model integer dan solver, kemudian modul pemeriksa terpisah yang membaca kandidat         | Uji alokasi hilang atau duplikat, persentase salah, kendala kunci, pintu bermasalah, kapasitas, pasokan dan fase panen. Tunjukkan contoh yang disabotase datanya lalu ditolak pemeriksa |
| AI-03 | Evaluasi pasangan awal/usulan dengan asumsi identik                                       | Kasus rasio nol, pemerataan tinggi tetapi defisit, data klaster tumpang tindih dan perbandingan tidak sah                                                                               |
| AI-04 | Graf LangGraph, alat bertipe, status tersaring, batas jumlah panggilan dan jeda persisten | Instruksi bebas dan parafrasa memicu kerja sesuai tujuan. Jalur ambigu berhenti aman. Mulai ulang tidak menggandakan draf                                                               |
| AI-05 | Pemicu ulang untuk perubahan prakiraan dan hambatan, beserta kasus sandbox                | Kendala terbaru diterapkan, persetujuan lama tidak terbawa, kegagalan dapat dijelaskan                                                                                                  |
| AI-06 | Laporan kandidat serta latihan kepemilikan kode                                           | Cantumkan versi solver dan model, asumsi, hasil, jumlah panggilan, waktu, kegagalan dan batas generalisasi                                                                              |

## Antarmuka yang harus dijaga

**Terima dari A2** masukan yang terikat ID proses, sesi dan versi. Jangan mengambil keputusan hak akses dari teks tujuan. Sepakati representasi cuaca tidak lengkap, kondisi tidak layak, perubahan master saat proses berjalan dan respons pemeriksaan lama.

**Kirim ke A2** tipe untuk hasil kandidat, bukti pemeriksaan revisi yang sama, ringkasan tindakan, dampak, durasi dan alasan bila tak ada solusi. A2 memegang transaksi dan konsistensi data. Jangan memberi alat kemampuan mengubah persetujuan atau publikasi.

**Kirim ke A3** satu contoh sukses, satu kegagalan dan satu kondisi menunggu untuk tiap tahap yang terlihat. A3 perlu mengetahui label aman, unit, ID objek dan jam masalah. Jangan kirim penalaran privat model.

**Kirim ke A4** penjelasan satu kasus yang bisa ditunjukkan dalam video. Bedakan penggunaan AI selama pengembangan dengan model yang benar-benar dieksekusi produk.

## Pemeriksaan akhir

- [ ] Q04, Q05, Q06, Q14 dan bagian terkait Q08/Q11/Q15 dijalankan pada lingkungan yang disebutkan.
- [ ] Setiap hasil sah dapat direproduksi dari versi masukan. Angka data contoh tidak dipakai sebagai jawaban wajib.
- [ ] Panggilan alat gagal dan optimasi berulang masuk hitungan 10/3. Tidak ada validasi yang dilompati untuk mengejar target waktu.
- [ ] Perubahan manusia memperbarui dampak atau menandainya tak tersedia. Tidak ada angka lama yang dipakai sebagai hasil revisi baru.

**Latihan juri.** Tunjukkan satu keputusan yang berasal dari agen, satu angka yang berasal dari solver, satu kandidat yang ditolak validator dan satu keputusan yang hanya dapat dibuat manusia.

## Instruksi awal untuk sesi AI pribadi

```text
Saya A1 Subakti. Mulai AI-01 dari docs/10-DELIVERY-PLAN.md. Baca docs/agents/workflow.md,
docs/team/01-AI-OPTIMIZATION.md, docs/05-AI-SPEC.md dan docs/contracts.
Periksa struktur yang tersedia, lalu susun contoh domain terkecil untuk dibahas A2,
skala satuan, hitungan pembanding dan kasus negatif yang dapat direproduksi.
Pisahkan aturan MVP dari asumsi model. Jangan membuat layanan API, mengubah UI,
menentukan data lapangan sendiri atau mengarang keluaran solver. Laporkan keputusan terbuka,
bukti pemeriksaan dan kebutuhan A2/A3/A4. Jangan commit atau push.
```
