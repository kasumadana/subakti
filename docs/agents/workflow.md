# Bekerja dari sesi pengembangan yang berbeda

[Indeks](../00-README.md) · [Pembagian tim](../MULTI-ROLE-PLAN.md) · [Serah terima](handoff.md)

Dokumen ini bisa diberikan kepada pengembang atau asisten pemrograman apa pun. Setiap anggota tetap memahami, memeriksa dan bertanggung jawab atas hasilnya. Tidak ada ketergantungan pada akun, perangkat, model AI atau riwayat percakapan anggota lain.

## Sebelum mulai

1. Buka [rencana bersama](../FINAL-PLAN.md), [tiket](../10-DELIVERY-PLAN.md) dan panduan anggota yang sesuai. Baca aturan repositori dan aturan terdekat pada modul yang akan disentuh.
2. Periksa cabang, commit, perubahan lokal dan struktur nyata. Perintah baca dari root berikut tidak mengubah cabang.

```sh
git status --short --branch
git rev-parse HEAD
git branch -a
git log -3 --oneline
git ls-files
```

3. Tentukan satu tiket, syarat penerimaan Q, pemilik berkas dan pemeriksa. Konfirmasikan dengan tim bahwa tidak ada orang lain mengubah berkas yang sama, terutama kontrak, migrasi dan berkas pengunci.
4. Periksa [register](../DECISIONS.md). Jangan menganggap struktur direktori usulan, bentuk API, angka contoh atau status pengujian lokal sebagai hasil yang telah tersedia di cabangmu.

## Saat mengerjakan

- Usulan alur Git untuk anggota adalah satu cabang per tiket dari basis yang telah disetujui. Contoh `feat/ai-02-solver`, `feat/be-03-weather`, `feat/fe-03-approval`, `docs/rs-02-evidence`. Jangan menjadikan cabang frontend seseorang sebagai basis semua pekerjaan tanpa membandingkannya dengan cabang tim.
- Gunakan perubahan kecil yang dapat diuji sendiri. Pekerjaan paralel aman bila pemilik, masukan, keluaran dan kasus uji sudah jelas. Jika suatu kontrak terbuka, sediakan contoh diskusi dan tes terisolasi yang tetap berguna.
- Tetapkan satu penulis skema. Produsen memberi contoh sukses dan gagal. Konsumen menguji keduanya. Catat cara migrasi sebelum menghapus atau mengganti atribut yang digunakan modul lain.
- Pertahankan perubahan yang telah ada. Jangan melakukan reset, membersihkan direktori, menimpa pekerjaan rekan atau mengubah layanan yang bukan milik tiket. Asisten memerlukan arahan eksplisit untuk commit, push, merge, deployment, penggunaan layanan berbayar atau mutasi data bersama.
- Jangan menyertakan dokumen perorangan, PDF panitia, kredensial, data mentah riset, tangkapan layar berisi identitas atau keluaran build. Tinjau nama dan isi berkas yang hendak dibagikan. Masukkan hanya berkas relevan secara eksplisit.

## Sebelum mengakhiri sesi

Laporkan berkas, keputusan, perubahan kontrak, kasus uji, hasil, batasan dan satu langkah berikutnya. Bedakan hal yang terlihat dari hasil yang masih diasumsikan. Simpan catatan bantuan AI untuk A4. Bila tes tidak bisa dijalankan, berikan sebab dan pekerjaan yang tetap berhasil diperiksa. Gunakan [format penerusan](handoff.md).

## Instruksi awal yang dapat disalin

```text
Saya anggota [1/2/3/4] tim Subakti. Kerjakan tiket [ID] saja.
Baca docs/00-README.md, docs/10-DELIVERY-PLAN.md, panduan peran saya di docs/team,
docs/DECISIONS.md dan bagian teknis terkait. Periksa aturan modul dan keadaan Git.
Cocokkan masukan dan keluaran tiket dengan kode di cabang ini.
Sebutkan berkas sasaran dan kriteria penerimaan, lalu kerjakan bagian yang saya izinkan.
Jaga perubahan anggota lain. Jangan mengarang API, hasil alat, angka riset atau status final.
Jangan commit, push, merge, deploy atau mengubah data bersama tanpa arahan eksplisit.
Jalankan pemeriksaan yang relevan. Akhiri dengan format docs/agents/handoff.md.
```

Tambahkan paragraf khusus dari panduan anggota untuk menentukan hasil pertama. Peran anggota tim bukan izin untuk menjalankan beberapa asisten secara otomatis.
