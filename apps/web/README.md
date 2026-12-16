# Subakti · Atlas Tata Air

Prototipe frontend untuk koordinator tata air. Semua kondisi jaringan dan jadwal di sini sintetis. Aplikasi tidak menyampaikan peringatan resmi dan tidak mengoperasikan infrastruktur.

## Menjalankan lokal

Gunakan Node.js 24 LTS (min. 20.9+) dan pnpm dari folder ini. Jalankan `pnpm install --frozen-lockfile`, kemudian `pnpm dev`. Buka alamat yang dicetak Next.js. Di halaman awal `/`, pilih lokasi pada ilustrasi, geser jam di peta, lalu bandingkan jadwal pada bagian cara kerja AI. **Buka demo** menuju `/command-center`. Tidak ada kredensial atau variabel lingkungan yang dibutuhkan.

## Mencoba alur

1. Amati segmen Gajah Mada pada pukul 16.00 WITA. Pilih saluran atau temuku melalui peta atau daftar Jaringan. Tekan tombol panah pada penggeser waktu untuk memeriksa slot lain.
2. Tekan **Susun rencana AI**, lalu **Tinjau draf**. Bandingkan jadwal awal dan usulan pada jam yang sama. Periksa perubahan kondisi petak sawah dan buka jadwal 24 jam untuk meninjau seluruh bukaan.
3. Ubah bukaan dan coba kunci nilai. Dalam skenario ini 100% memicu contoh penolakan. Nilai tersebut khusus pengujian UI. Kembalikan nilai semula agar proyeksi contoh tersedia lagi.
4. Setujui dan coba laporkan satu hambatan. Periksa rencana pengganti dan setujui kembali. Konfirmasikan kesiapan setiap pintu yang diwajibkan.
5. Buka **Status publik** di tab lain. Hanya jadwal final simulasi yang tersimpan di localStorage untuk peramban dan origin yang sama. Muat ulang pusat kendali membuang draf sementara. **Mulai ulang** dari status final menghapus pratinjau versi tersebut.

## Keputusan teknis

- Next.js App Router dan TypeScript, CSS Modules dan CSS Variables (`styles/tokens.css`), bukan Tailwind CSS. Atkinson Hyperlegible Next untuk operasi. Newsreader untuk judul pengantar dan lokasi publik.
- `features/landing` memakai ilustrasi `subak.webp` yang dibuat menggunakan AI generatif (wajib dideklarasikan pada Surat Pernyataan Orisinalitas dan Pitch Deck). Titik pada ilustrasi menautkan kategori lokasi ke peta skematik. Pratinjau hanya membaca contoh melalui `loadDemoPreview`. Grafik Gajah Mada berfokus pada pukul 12.00–20.00 WITA. Demo pusat kendali selalu dimulai pada puncak hujan di hulu dengan Gajah Mada terpilih.
- features/corridor memakai SVG skematik orisinal. Titik gambar tidak boleh dipakai sebagai koordinat GPS. MapLibre dan GeoJSON menunggu data tim yang terverifikasi.
- domain memuat model tampilan. fixtures/hujan-hulu.ts memasok 24 slot per jam WITA. Timestamp berarti awal interval. Beban adalah persen kapasitas aman model. Segmen, waktu dan pilihan perbandingan dibagi oleh semua tampilan.
- services/mock.ts mengatur skenario lokal tanpa agen atau solver. Setelah perubahan manual yang tidak cocok dengan contoh, beban dan status petak terkait menjadi tidak tersedia. Satu hambatan mengunci pintu pada bukaan awal dan mengecualikannya dari daftar konfirmasi pengganti. Aturan sementara ini perlu dikonfirmasi dengan tim.
- services/http.ts menerima fungsi permintaan dan pemetaan respons untuk pembacaan jaringan. Integrasi nyata memerlukan OpenAPI, versi dan validasi revisi, SSE, otoritas peran, audit, aturan kesiapan, serta publikasi server. Jangan menghubungkan transisi sinkron mock ke operasi produksi.
- Sumber cuaca, kebijakan kedaluwarsa, topologi, definisi baseline, pemerataan, satuan dan dampak ekonomi masih perlu disepakati. Tampilan publik saat ini hanya pratinjau lokal. Login, master data dan sandbox tetap bagian MVP tahap berikutnya.

## Struktur dan serah terima

Lihat [AGENTS.md](./AGENTS.md) untuk batas tanggung jawab, lokasi komponen,
konvensi dan prosedur verifikasi bagi pengembang maupun agent lain.
Gunakan `pnpm format` untuk merapikan source dan `pnpm format:check` untuk
memeriksa format tanpa mengubah berkas. Lockfile dikelola oleh pnpm.

## Pengujian

Jalankan `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build` dan `pnpm test:e2e`. Playwright menggunakan Chrome lokal dan server di port 3017. Gunakan PW_CHANNEL untuk channel lain atau BASE_URL untuk server yang sudah berjalan. Untuk pemeriksaan manual tambahkan `?scenario=loading`, `empty`, `error`, `missing` atau `stale` pada URL pusat kendali. Loading sengaja ditahan untuk inspeksi.

## Sumber dan bantuan

- [Next.js](https://github.com/vercel/next.js) dan [React](https://github.com/facebook/react) berlisensi MIT. [Lucide](https://github.com/lucide-icons/lucide) menyediakan ikon dengan lisensi ISC dan MIT untuk ikon turunan Feather.
- [Fontsource](https://github.com/fontsource/fontsource) memasok font lokal [Atkinson Hyperlegible Next](https://github.com/googlefonts/atkinson-hyperlegible-next) dan [Newsreader](https://productiontype.com/font/newsreader) berlisensi SIL OFL. Lihat LICENSE pada paket terpasang.
- [Vitest](https://github.com/vitest-dev/vitest) dan [Playwright](https://github.com/microsoft/playwright) untuk pengujian. Versi terkunci dalam pnpm-lock.yaml.
- Codex membantu analisis, pembuatan kode antarmuka, ilustrasi skematik, skenario simulasi dan pengujian. Tim perlu meninjau keputusan dan mendeklarasikan bantuan ini sesuai panduan lomba.
