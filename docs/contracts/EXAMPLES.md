# Contoh lintas modul untuk uji kontrak

[Kontrak](../06-API-CONTRACT.md) · [Model](MODEL.md) · [Tes](../09-TEST-PLAN.md)

Seluruh contoh adalah **potongan sintetis untuk diskusi**. Belum menjadi format jaringan resmi. Nilai ilustratif aplikasi dan kasus unit kecil sengaja dipisahkan. Jangan memasang contoh sebagai hasil alat, respons produksi atau hasil wawancara.

## Kasus A · Satu waktu yang sama di tiga layar

Acuan pengembang adalah [data contoh hujan hulu](../../apps/web/fixtures/hujan-hulu.ts). Dataset `hujan-hulu-v1` memuat 5 segmen, 4 temuku, 6 kelompok petak, 2 klaster dengan 80 dan 60 unit sintetis. Horizon 15 Desember 2026 WITA. Peta dan grafik memakai ID yang stabil.

| Awal slot WITA | Hujan hulu mm/jam | Gajah Mada awal | Contoh usulan | T-04 awal → usulan |
| -------------- | ----------------- | --------------- | ------------- | ------------------ |
| 14.00          | 19                | 86%             | 86%           | 60% → 60%          |
| 15.00          | 29                | 110%            | 81%           | 60% → 20%          |
| 16.00          | 35                | 128%            | 89%           | 60% → 20%          |
| 17.00          | 26                | 116%            | 86%           | 60% → 20%          |
| 18.00          | 14                | 97%             | 97%           | 60% → 60%          |

Pukul 16.00 kapasitas contoh 10 m³/detik. Rasio 128% berarti 12,8 m³/detik pada model tersebut. Warna usulan 89% masih berarti mendekati batas. Periksa juga P-03 dan P-06 yang berubah dari air berlebih menjadi kering untuk fase panen. Alokasi semua pintu tersedia pada berkas sumber. Dataset UI tidak mempunyai seluruh masukan yang dibutuhkan solver. Jangan menjadikan 20% sebagai jawaban wajib solver.

```json
{
  "snapshotId": "sim-s1",
  "source": "FIXTURE",
  "timezone": "Asia/Makassar",
  "slotStart": "2026-12-15T16:00:00+08:00",
  "slotEnd": "2026-12-15T17:00:00+08:00",
  "zoneId": "hilir",
  "capacity": { "value": 10, "unit": "m3/s" },
  "baselineLoadPct": 128,
  "proposedLoadPct": 89,
  "exposedUnits": null,
  "missingReason": "METRIC_NOT_DEFINED"
}
```

Verifikasi A3 harus mempertahankan nilai kosong. Jika satuan tidak dikenali, jangan menampilkan debit hasil konversi. A2 harus mengirim status data yang tidak lengkap secara eksplisit.

## Kasus B · Uji aritmetika yang independen dari peta

Gunakan satu zona dan satu pintu, satu slot untuk tes unit saja. Semua debit di bawah adalah unit sintetis yang sama. Kapasitas 10, aliran tetap 4, debit maksimum pintu 10, tanpa limpasan tambahan. Hubungan linear pada contoh menghasilkan `4 + 10 × bukaan/100`.

| Perubahan kasus                                   | Hasil yang diharapkan dari pemeriksa                                             |
| ------------------------------------------------- | -------------------------------------------------------------------------------- |
| Bukaan 60%                                        | Beban 10, tepat batas. Tidak melanggar syarat kapasitas                          |
| Bukaan 70%                                        | Beban 11, pelanggaran batas walau format valid                                   |
| Bukaan 55%                                        | Ditolak pada grid keputusan meskipun debit di bawah batas                        |
| Kunci 50%, kandidat 40%                           | Ditolak karena melanggar kunci                                                   |
| Pintu terhambat aktual 70% dan kapasitas tetap 10 | Tidak ada penyesuaian yang memenuhi kedua syarat pada model satu pintu. Eskalasi |
| Kapasitas hilang                                  | Data tidak cukup. Jangan mengeluarkan skor 0 atau menganggap model tidak layak   |

Tes integrasi memakai 24 slot lengkap, seluruh ID dan batas petak. A1 menguji angka di atas dengan pemeriksa terpisah. A2 menguji penolakan payload tidak lengkap. A3 menguji alasan yang muncul. A4 memastikan angka ini tidak digunakan sebagai bukti lapangan.

## Kasus C · Jejak terputus

```json
{
  "runId": "demo-r1",
  "eventId": "demo-r1-e3",
  "sequence": 3,
  "kind": "tool.completed",
  "tool": "fetch_micro_weather",
  "occurredAt": "2026-12-15T14:01:08+08:00",
  "summary": "Contoh prakiraan tersedia untuk dua lokasi.",
  "dataKind": "FIXTURE",
  "execution": "SIMULATED"
}
```

Berikan urutan 1, 2, 2, 4 ke konsumen pengujian. Render nomor 2 sekali. Nomor 4 memicu rekonsiliasi untuk celah 3. Jika snapshot sudah mewakili 1–4, lanjutkan setelah 4. Peristiwa dari proses lain tidak boleh masuk. Ulangi pada layanan nyata dengan bukti alat terpisah. Jangan memulai proses baru hanya karena jaringan putus.

## Kasus D · Revisi dan dua koordinator

```json
{
  "versionId": "demo-v1",
  "expectedRevision": 2,
  "gateId": "T-04",
  "slotStart": "2026-12-15T16:00:00+08:00",
  "openingPct": 30,
  "locked": true,
  "requestKey": "demo-action-17"
}
```

A mengirim perubahan di atas. Server menyimpan revisi 3 dan memeriksa ulang. B masih melihat revisi 2 dan mencoba menyetujui. Contoh hasil kegagalan yang harus dapat diterjemahkan UI berikut tidak menetapkan status HTTP.

```json
{
  "code": "REVISION_CONFLICT",
  "message": "Rencana berubah. Tinjau revisi terbaru.",
  "currentRevision": 3,
  "retryable": false,
  "correlationId": "demo-c17"
}
```

A mengirim ulang permintaan identik karena respons pertama hilang. Tidak boleh ada revisi 4 akibat pengulangan tersebut. Hasil validasi revisi 2 yang datang terlambat tidak membuka persetujuan revisi 3. Ulangi dengan kunci permintaan sama tetapi isi berbeda dan periksa penolakan.

## Kasus E · Hambatan dan publik

1. Mulai dengan koridor demo tanpa publikasi. Pastikan QR dari peramban lain tidak menampilkan jadwal.
2. Setelah persetujuan atas versi 1, konfirmasi satu pintu. Laporkan sumbatan di pintu lain. Ulangi laporan yang sama untuk menguji deduplikasi.
3. Pastikan satu proses pengganti terbentuk. Konfirmasi sisa versi 1 yang terlambat harus ditolak. Versi 2 belum memiliki persetujuan atau kesiapan.
4. Selesaikan pemeriksaan versi 2, persetujuan dan semua kewajiban yang ditentukan server. Jangan menebak pintu mana yang boleh dikecualikan sebelum C09.
5. Pastikan satu publikasi sah terlihat di perangkat lain. Bandingkan respons dengan daftar izin atribut. Jalankan ulang di sandbox dan pastikan respons publik aktif tidak berubah.

Simpan hasil nyata melalui [format laporan](../qa/REPORT.md).
