# Atlas Tata Air · Panduan antarmuka bersama

[Indeks](00-README.md) · [Alur pengguna](07-UX-FLOW.md) · [Token di kode](../apps/web/styles/tokens.css)

Keputusan desain di sini menjaga konsistensi Subakti ketika pengembang berbeda mengerjakan layar yang berbeda. A3 memelihara komponen dan A4 menguji pemahaman. Hak akses serta status bisnis tetap mengikuti kontrak server.

## Yang harus langsung terbaca

Pengguna perlu menemukan **lokasi, waktu, kondisi, asal data dan tindakan berikutnya**. Pada contoh Gajah Mada, lokasi yang dipilih di peta, jam pada grafik dan nilai di sampingnya harus menjelaskan objek yang sama. Persentase aliran saluran, bukaan pintu, peluang cuaca dan pemerataan adalah besaran berbeda.

## Pola tiap permukaan

| Permukaan     | Komposisi                                                                                                                        | Kriteria pemeriksaan                                                                                                         |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| Landing       | Pengantar editorial asimetris, ilustrasi dengan tautan bermakna, peta yang bisa dicoba, alur kolaborasi AI dan keputusan manusia | Pengunjung memahami tujuan sebelum masuk. Tiga bagian setinggi layar bila muat, akses demo dan status publik mudah ditemukan |
| Pusat kendali | Risiko dan daftar di kiri, peta dan waktu di tengah, detail atau rencana di kanan                                                | Saat berbagi layar 720p tindakan utama tetap dapat diakses. Panel detail dapat bergulir sendiri                              |
| Peta          | Arah jaringan, garis semantik, temuku, nama terpilih, legenda, atribusi dan alternatif daftar                                    | Perbesar, geser, pilih dari daftar dan kembali ke jaringan. Hindari label yang menutup titik penting                         |
| Data master   | Tabel dengan unit dan pencarian, formulir detail serta ringkasan sebelum simpan                                                  | Pengguna dapat membedakan observasi, data dasar, jadwal dan usulan                                                           |
| Sandbox       | Gunakan ruang kerja yang sama dengan konteks simulasi, pilihan skenario dan reset yang jelas                                     | Berpindah konteks tidak membawa draf atau aksi ke operasi                                                                    |
| Publik        | Lokasi, waktu, status bersumber dan jadwal final tersaring dalam urutan baca ponsel                                              | Bisa dipahami tanpa login, grafik penuh atau istilah internal agen                                                           |

## Tipografi dan warna

- **Inter Variable** untuk seluruh antarmuka, judul, dan teks isi, serta **JetBrains Mono Variable** (`tabular-nums`) untuk metrik, waktu, dan ID operasional. Muat lokal dan verifikasi berkas font yang benar-benar dirender.
- Pakai komponen **`@cloudflare/kumo`** (dengan `LinkProvider` + `TooltipProvider`), **`@phosphor-icons/react`**, [token bersama](../apps/web/styles/tokens.css), dan [gaya global](../apps/web/styles/globals.css). Nilai acuan kanvas `#fcfcfd`, permukaan utama `#ffffff`, panel samping `#f6f8fa`, hairline `#eaeef2`, tinta `#0f172a`, merek Tirta Cerulean `#0c6b78`, dan aksen laut dalam `#072a33`.
- Utamakan hierarki tanpa border berlapis (permukaan datar dengan satu garis pemisah tipis), teks ringkas yang langsung ke inti, dan animasi interaksi halus `140–220 ms` (`cubic-bezier(0.16, 1, 0.3, 1)`) yang menghormati `prefers-reduced-motion`.
- Acuan teks kerja 14–16 px, keterangan 12–13 px, judul panel 16–24 px. Gunakan langkah jarak 4/8/12/16/24/32/48/64 px dan area sentuh 44 px di mobile bila memungkinkan.
- Ukur kontras, fokus, pembesaran teks, pengurangan animasi dan navigasi keyboard sesuai [WCAG 2.2](https://www.w3.org/TR/WCAG22/). Target kontras teks biasa minimal 4,5:1. Kepatuhan membutuhkan pengujian.

| Beban model     | Label              | Token garis   | Arti                                                 |
| --------------- | ------------------ | ------------- | ---------------------------------------------------- |
| Di bawah 80%    | Di bawah batas     | `--map-safe`  | Belum mendekati batas visual                         |
| 80% sampai 100% | Mendekati batas    | `--map-watch` | Perlu perhatian, tepat 100% belum melampaui batas    |
| Di atas 100%    | Melebihi kapasitas | `--map-limit` | Melebihi kapasitas model pada jam terpilih           |
| Tidak tersedia  | Belum tersedia     | `--unknown`   | Tanda kosong dan garis berbeda. Jangan isi angka nol |

Ambang warna ini mengikuti [fungsi presentasi](../apps/web/domain/index.ts). Jangan menurunkan status siaga publik dari ambang visual. Tambahkan teks, simbol atau bentuk garis selain warna. Jangan membuat poligon banjir ilustratif yang tampak seperti hasil survei.

## Prinsip interaksi

1. Beri nama yang dipakai pengguna. Jelaskan temuku saat pertama muncul. Jelaskan perbedaan antara jadwal awal, bukaan aktual dan rencana yang diusulkan.
2. Agen memperlihatkan tujuan, alat yang dijalankan dan hasil yang bisa diperiksa. Pengguna dapat mengoreksi. Tampilkan keterbatasan dan status simulasi dekat tindakan, bukan sekadar di footer.
3. Hindari judul kecil dekoratif di atas heading, ikon AI dekoratif, border berlapis, deret kartu identik, efek cahaya, kaca berlebihan dan gradasi ungu. Utamakan hubungan visual saluran, waktu dan keputusan.
4. Di layar sempit, ringkas daftar menjadi pemilih, susun peta, timeline dan rincian secara vertikal. Fokus berpindah dengan jelas saat meninjau draf. Tombol tetap dapat dijangkau ketika papan ketik terbuka.
5. Validasi dengan screenshot nyata 1440×900, 1366×768, 1280×720, 1024×768 dan 390×844. Sertakan kasus data hilang, label panjang, hambatan, perbandingan dan QR. Bedakan emulasi dari perangkat fisik.

Alasan pemilihan pola dan batas adaptasi ada di [referensi riset](research/REFERENCES.md).
