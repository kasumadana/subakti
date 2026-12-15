# Subakti

Subakti adalah prototipe tata kelola air yang mendukung keputusan manusia dengan
bantuan agen AI. Frontend saat ini menyediakan Command Center dengan peta
skematik, linimasa, dan alur keputusan berbasis data simulasi.

## Memulai frontend

Gunakan Node.js 22 dan pnpm. Dari `apps/web`, jalankan `pnpm install --frozen-lockfile`
dan `pnpm dev`. Panduan alur, batas simulasi, dan pengujian tersedia di
[README frontend](./apps/web/README.md).

## Bekerja bersama

- Baca [panduan frontend](./apps/web/AGENTS.md) sebelum mengubah antarmuka.
- Frontend berada di `apps/web`. Lokasi modul dan kontrak integrasi dijelaskan
  dalam README frontend.
- Koordinasikan perubahan kontrak dengan pemilik backend dan AI. Modul backend,
  agen, solver, dan database dapat ditambahkan oleh pemiliknya sesuai kesepakatan tim.
- Dokumen lokal pribadi, kredensial, dan hasil build tidak masuk Git.
