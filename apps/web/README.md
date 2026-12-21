# Subakti · Atlas Tata Air

Prototipe frontend untuk koordinator tata air. Semua kondisi jaringan dan jadwal di sini sintetis. Aplikasi tidak menyampaikan peringatan resmi dan tidak mengoperasikan infrastruktur.

## Menjalankan lokal

Gunakan Node.js 24 LTS (min. 20.9+) dan pnpm dari folder ini. Jalankan `pnpm install --frozen-lockfile`, kemudian `pnpm dev`. Buka alamat yang dicetak Next.js. Di halaman awal `/`, pilih lokasi pada ilustrasi, geser jam di peta, lalu bandingkan jadwal pada bagian cara kerja AI. **Buka demo** menuju `/bali`. Pilih **Buka pusat kendali** untuk masuk ke `/command-center`. Demo lokal tidak memerlukan kredensial. Rute poster `/status/tukad-badung-gajah-mada` dan alias `/status/tukad-badung` membuka pratinjau yang sama. Jika tersedia, tetapkan `SUBAKTI_API_ORIGIN` ke origin FastAPI tepercaya tanpa path sebelum build untuk meneruskan `/api/*`. Proxy ini belum mengaktifkan integrasi langsung atau SSE.

## Mencoba alur

1. Amati segmen Gajah Mada pada pukul 16.00 WITA. Pilih saluran atau temuku melalui peta atau daftar Jaringan. Tekan tombol panah pada penggeser waktu untuk memeriksa slot lain.
2. Tekan **Susun rencana AI**, lalu **Tinjau draf**. Bandingkan jadwal awal dan usulan pada jam yang sama. Periksa perubahan kondisi petak sawah dan buka jadwal 24 jam untuk meninjau seluruh bukaan.
3. Ubah bukaan dan coba kunci nilai. Dalam skenario ini 100% memicu contoh penolakan. Nilai tersebut khusus pengujian UI. Kembalikan nilai semula agar proyeksi contoh tersedia lagi.
4. Setujui dan coba laporkan satu hambatan. Periksa rencana pengganti dan setujui kembali. Konfirmasikan kesiapan setiap pintu yang diwajibkan.
5. Buka **Status publik** di tab lain. Hanya jadwal final simulasi yang tersimpan di localStorage untuk peramban dan origin yang sama. Muat ulang pusat kendali membuang draf sementara. **Mulai ulang** dari status final menghapus pratinjau versi tersebut.

## Keputusan teknis

- Next.js App Router dan TypeScript, CSS Modules dan CSS Variables (`styles/tokens.css`), bukan Tailwind CSS. Atkinson Hyperlegible Next untuk operasi. Newsreader untuk judul pengantar dan lokasi publik.
- `features/landing` memakai ilustrasi `subak.webp` yang dibuat menggunakan AI generatif (wajib dideklarasikan pada Surat Pernyataan Orisinalitas dan Pitch Deck). Titik pada ilustrasi menautkan kategori lokasi ke peta skematik. Pratinjau hanya membaca contoh melalui `loadDemoPreview`. Grafik Gajah Mada berfokus pada pukul 12.00–20.00 WITA. Demo pusat kendali selalu dimulai pada puncak hujan di hulu dengan Gajah Mada terpilih.
- features/corridor memakai SVG skematik orisinal. Titik gambar tidak boleh dipakai sebagai koordinat GPS. Mode **Wilayah** memuat [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js) dan peta dasar [OpenStreetMap](https://www.openstreetmap.org/copyright) saat dipilih. Garis GeoJSON, titik, hubungan pintu dan angka di `fixtures/locations.ts` dan `fixtures/hujan-hulu.ts` adalah simulasi. Jangan gunakan sebagai geometri survei. Saat WebGL atau koneksi gagal, pilih **Gunakan skema**. Untuk penggunaan di luar demo, tinjau [kebijakan tile](https://operations.osmfoundation.org/policies/tiles/) dan pilih penyedia sesuai kapasitas.
- Pada desktop gunakan ikon panel di samping nama koridor dan waktu. Di ponsel, ketuk nama lokasi untuk berpindah saluran atau pintu. Menu **Peta**, **Rincian**, dan **Rencana AI** memiliki riwayat navigasi sendiri. Pemilih Bali menampilkan cakupan simulasi Tukad Badung. Pada jejak AI, pilih jam untuk memeriksa beban di peta. Saat usulan aktif, garis putus-putus abu-abu pada grafik adalah jadwal awal. Peta publik hanya menunjukkan hubungan saluran. Bukaan per jam tersedia sesudah finalisasi.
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

## Cakupan Bali dan akun

Tombol demo membuka `/bali`. Pilih jaringan untuk masuk ke pusat kendali. Tautan langsung ke lokasi dan rute QR publik tetap tersedia. Data contoh saat ini hanya mencakup Tukad Badung.

- Pemilih peran hanya untuk demonstrasi UI. Pengunjung membaca status publik. Koordinator meninjau jadwal di jaringan yang ditugaskan. Penjaga melihat contoh penugasan satu pintu. Setelah persetujuan, pilih **Buka tugas** di pusat kendali atau kembali ke peta Bali di tab yang sama dan pilih **Penjaga pintu** untuk mencoba T-04. Rencana simulasi hilang saat halaman dimuat ulang. Laporan sumbatan pertama membatalkan kesiapan dan memerlukan persetujuan ulang.
- Di draf pengelola, pilih **Tambah saluran** lalu masukkan petak yang dilayani. Model contoh menghubungkan satu pintu dan satu penjaga per saluran dengan maksimal empat penjaga. Ini hanya daftar hubungan lokal, belum memetakan geometri saluran.
- Pengelola wilayah adalah usulan peran baru. Pilih **Pengelola wilayah → Tambah jaringan**, tentukan titik di peta atau isi koordinat, lalu pilih koordinator, pintu pertama dan penjaga contoh. Draf dapat dikoreksi selama halaman terbuka. Data tidak dikirim, dipublikasikan atau disimpan setelah halaman dimuat ulang.
- Batas koordinat hanya menyaring titik di luar jangkauan tampilan Bali. Verifikasi batas administratif, jalur air, kapasitas dan kewenangan masih dibutuhkan sebelum aktivasi. Nama kabupaten tidak menentukan izin.
- Integrasi yang disarankan memakai identitas pribadi dan relasi akun dengan jaringan serta pintu tugas. Server perlu memeriksa setiap permintaan dan mencatat perubahan penugasan. Pemilih peran demo tidak boleh memberi akses ke layanan produksi. Belum ada endpoint yang diasumsikan untuk pembuatan wilayah atau undangan pengguna.

## Sinkronisasi cabang 21 Desember 2026

Branch `feat/fe-01-contracts-public` diselaraskan ke `origin/develop` (`151b9d8`) yang mencakup `BE-01`, `BE-02`, `BE-03` (PR #26 — API `v0.3.0`, snapshot read-only, Open-Meteo, dan proyeksi publik), `AI-01` (PR #24), serta `AI-02` (PR #25).

- `/master-data` (`F01`/`F02`) terhubung ke endpoint nyata `BE-02` (`services/auth.ts`, `services/master.ts`) dengan isolasi sesi demo 1-klik (`POST /api/v1/auth/demo`), penanganan konflik `409 MASTER_VERSION_CONFLICT`, aturan `maxDemand: null` non-`PANEN` = tanpa batas atas, dan riwayat audit.
- `/status/tukad-badung-gajah-mada`, `/status/tukad-badung` (alias), dan `/status/[slug]` kini membaca langsung `GET /api/v1/public/corridors/{slug}` (`services/public.ts`) tanpa login, tanpa `localStorage`, dan tanpa fallback diam-diam ke mock.
- `next.config.ts` meneruskan `/api/*` ke `SUBAKTI_API_ORIGIN` (default `http://127.0.0.1:8000`) untuk proxy same-origin cookie `HttpOnly`.
- `services/corridors.ts` & `services/snapshot.ts` mendukung daftar koridor, snapshot `v0.3.0` read-only (`horizon.frozenThrough`, `locks`, `topology.sourceSupply`, `runoffCoefficient`, `zones[].baseFlow`, `dataIssues`), serta `POST /api/v1/corridors/{id}/weather/refresh`.
- Sementara itu, `/`, `/bali`, dan `/command-center` **sengaja masih simulasi** menunggu `BE-04`/`BE-05` (Issue `#9 [T-09]`). Jangan hapus `services/mock.ts` atau `fixtures/` sebelum endpoint penggantinya aktif di `develop`.
- Jam sebelum pukul 14.00 WITA pada fixture adalah observasi. Kapasitas kolam belum tersedia. Beban ilustratif di peta berasal dari fixture, termasuk persentase kolam. Satuan model sm tidak dikonversi ke debit nyata.
- BE-02 hanya memiliki peran koordinator dan penjaga. Pilihan T-01 dan T-04 mengikuti penugasan contoh. Empat tugas di pusat kendali adalah simulator. Pengelola wilayah masih konsep lokal. Saluran drainase dapat tidak memiliki petak.
- QR menampilkan contoh awal terpisah dari hasil final lokal. Integrasi T-10 masih memerlukan snapshot, proses, SSE, konfirmasi dan endpoint publik. Jangan mengirim kredensial melalui demo ini.
