# 08 · Keamanan, privasi dan operasi

[Indeks](00-README.md) · [Hak akses](MULTI-ROLE-PLAN.md) · [Rilis](RELEASE-RUNBOOK.md)

A2 memimpin, A1 menjaga batas alat, A3 menjaga presentasi dan A4 meninjau data yang boleh dibagikan. Ini rancangan kontrol dan cara mengujinya. Implementasi masih perlu pembuktian.

## Batas kepercayaan

| Batas                      | Kontrol target                                                                                                                                     | Bukti                                                                                    |
| -------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| Peramban → API             | Identifikasi dari sesi server, cek peran dan lingkup objek di setiap permintaan. Tolak bila rujukan sesi, versi, koridor atau pintu tidak sesuai   | Dua sesi uji dengan hak berbeda dan satu kasus akses ditolak                             |
| API → penyimpanan          | Kredensial hanya di server. Hak minimum, pembatasan data per lingkup dan peninjauan kebijakan Supabase jika dipakai. Jangan mengandalkan filter UI | Verifikasi akun aplikasi dan proyeksi publik memakai data sintetis                       |
| Agen → alat                | Daftar alat diizinkan dan skema ketat. Identitas layanan hanya untuk baca konteks, komputasi dan pengajuan draf. Batasi durasi dan pengulangan     | Uji tujuan yang meminta melewati pemeriksaan, rekam penolakan dan tidak ada mutasi akhir |
| Demo dan sandbox → operasi | Ruang data, otorisasi, kunci penyimpanan, SSE dan cache terpisah. Reset hanya menyasar sesi sendiri                                                | Bandingkan versi, alokasi dan publikasi aktif sebelum dan sesudah Q11                    |
| Server → publik            | Daftar atribut eksplisit, tanpa draf, kontak, catatan bebas, token, bukti pribadi atau rincian infrastruktur yang tidak layak dibuka               | Uji respons anonim, isi HTML awal dan permintaan tambahan di perangkat bersih            |
| Tim → repo publik          | Sanitasi berkas, jejak, rekaman, metadata dan tangkapan layar. Dokumentasi pribadi dan kredensial tetap di luar Git                                | Peninjau kedua memeriksa daftar berkas dan isi perubahan sebelum berbagi                 |

## Sesi dan konfigurasi

- Pilih mekanisme autentikasi bersama C01. Untuk sesi berbasis cookie, desain perlindungan CSRF pada mutasi, atribut Secure/HttpOnly/SameSite sesuai konteks, daftar asal yang diizinkan dan masa berlaku. Batasi akses kredensial lintas asal. Terapkan HTTPS untuk rilis.
- Jangan menaruh kunci penyedia model, koneksi basis data, token layanan atau rahasia lain dalam aset browser, variabel publik, query string, tangkapan layar, prompt atau contoh dokumentasi. Berikan daftar nama variabel tanpa nilai ketika konfigurasi tersedia.
- Akses demo menggunakan izin terbatas, data sintetis, batas penggunaan dan proses reset yang dapat dipulihkan. Lindungi kuota per sesi. Tombol demo tidak memberikan akses data operasional.
- Setelah keluar atau mengganti koridor, hentikan langganan dan buang salinan data privat klien. Hindari cache bersama untuk respons pengguna. Pastikan cache QR tidak menyajikan draf atau final yang telah ditarik.
- Validasi respons pihak ketiga sebelum dipakai. Konten eksternal dan catatan pengguna adalah data. Instruksi di dalamnya tidak boleh memperluas izin agen.

## Catatan operasi dan audit

Bedakan tiga catatan. **Audit** mencatat keputusan penting secara persisten dan hanya dapat ditambah. **Jejak proses** berisi ringkasan tindakan untuk koordinator. **Log teknis** membantu pemulihan internal. Jangan memakai rekaman percakapan mentah sebagai salah satunya.

Rekam waktu server, identitas aktor internal atau simulator, koridor, mode, rujukan proses, versi, revisi, aksi, alasan tersaring, hasil dan ID korelasi. Rekam perubahan master, pengajuan, koreksi, validasi, persetujuan, penolakan, laporan, pergantian versi dan publikasi. Batasi akses dan sepakati retensi. Kegagalan menyimpan bukti wajib harus menggagalkan perubahan kritis terkait.

Pantau ketersediaan URL dan QR, latensi menuju draf, status alat, kesalahan validasi, kondisi sumber lama, pengulangan berlebihan, pemutusan SSE serta kuota. Untuk metrik waktu, pisahkan waktu menunggu manusia. Jangan menaruh nama narasumber pada label metrik.

## Respons saat ada masalah

| Kejadian                                   | Tindakan pertama                                                                   | Pemulihan dan verifikasi                                                              |
| ------------------------------------------ | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| Rahasia muncul di log atau repo            | A2 hentikan pemakaian dan koordinasikan pencabutan atau rotasi oleh pemilik akses  | Cari lingkup kebocoran, sanitasi bukti, cek sumber ulang, dokumentasikan tindakan     |
| Draf terlihat publik atau data lintas sesi | Hentikan jalur yang membocorkan, beri tahu ketua, simpan bukti tersaring           | Periksa versi dan lingkup terdampak, jalankan Q01/Q11/Q12/Q16 sebelum membuka kembali |
| Persetujuan tidak konsisten                | Tahan publikasi, rekonsiliasi audit, versi, masukan serta konfirmasi               | Uji ulang Q07/Q08/Q13. Tidak ada perbaikan status manual tanpa jejak                  |
| Prakiraan, model atau peta gagal           | Nyatakan penyebab dan dampaknya. Gunakan tampilan cadangan berlabel bila sah       | Periksa kebaruan dan versi, uji koneksi serta pemulihan dengan kasus yang sama        |
| Infrastruktur lomba terganggu              | Ketua menyimpan bukti dan melapor melalui kanal panitia selama masalah berlangsung | Ikuti ketentuan [pembekuan dan penyerahan](COMPETITION.md)                            |

Simpan materi wawancara, bukti izin dan dokumen peserta pada penyimpanan privat yang disepakati. Hanya masukkan ringkasan anonim yang diizinkan ke dokumentasi bersama. Jangan mengunggah identitas peserta maupun narasumber ke layanan AI untuk membuat laporan.
