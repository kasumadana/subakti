# Subakti API (`apps/api`)

Backend FastAPI, migrasi database PostgreSQL (Alembic), seed idempotent, dan batas port modul perencanaan untuk proyek **Subakti**.

Referensi utama: [BE-01.md](../../docs/backend/BE-01.md) · [03-ARCHITECTURE.md](../../docs/03-ARCHITECTURE.md) · [04-ERD.md](../../docs/04-ERD.md) · [06-API-CONTRACT.md](../../docs/06-API-CONTRACT.md)

## Prasyarat

- **Python 3.12–3.13** (`requires-python = ">=3.12,<3.14"` di `pyproject.toml`, default lokal `3.12` lewat `.python-version`)
- **[`uv`](https://docs.astral.sh/uv/)** untuk manajemen environment & lockfile
- **Docker** (untuk menjalankan PostgreSQL 16 lokal yang terisolasi)

## Menjalankan dari Lingkungan Bersih

```sh
cd apps/api

# 1. Salin konfigurasi lokal lalu isi POSTGRES_PASSWORD & DATABASE_URL di .env (tidak di-commit)
cp .env.example .env

# 2. Pasang dependensi sesuai lockfile
uv sync --frozen

# 3. Jalankan PostgreSQL 16 dev lokal (kosong & terisolasi)
docker compose -f docker-compose.dev.yml up -d --wait

# 4. Jalankan migrasi skema
uv run alembic upgrade head

# 5. Isi data seed demo idempotent (hujan-hulu-v1 + baseline publikasi poster)
uv run python -m migrations.seeds.demo_hujan_hulu

# 6. Jalankan server API lokal
uv run uvicorn subakti_api.main:app --reload --host 127.0.0.1 --port 8000
```

Cek kesiapan layanan:

```sh
curl http://127.0.0.1:8000/healthz
```

## Pengujian & Linting

Pastikan container `postgres-dev` sedang berjalan sebelum menjalankan tes integrasi:

```sh
cd apps/api
uv run pytest -v
uv run ruff check .
```

Cakupan tes saat ini:
- `tests/unit/test_planning_boundary.py` — memastikan `subakti_api.planning` tidak mengimpor modul terlarang (`fastapi`, `sqlalchemy`, `psycopg`, `db`, `routers`, `auth`, `config`) dan `DraftWriterPort` hanya menyediakan `create_draft`.
- `tests/integration/test_schema_and_seed.py` — menguji `alembic upgrade head` pada skema kosong, seed idempotent 2×, penolakan pintu lintas koridor, validasi cuaca `NULL` tanpa `missing_reason`, penolakan draf ganda `(run_id, draft_key)` (Q15), trigger persetujuan hanya pada revisi `VALID` (Q06), `audit_events` *append-only*, serta isolasi reset sandbox terhadap publikasi operasional.

## Struktur Direktori & Batas Kepemilikan (D01)

```text
apps/api/
├── pyproject.toml              # Manifest Python (penulis tunggal uv.lock: A2)
├── uv.lock                     # Dependensi A1 diusulkan melalui PR
├── .env.example                # Daftar nama variabel konfigurasi (tanpa rahasia)
├── docker-compose.dev.yml      # PostgreSQL 16 dev lokal (127.0.0.1:54329)
├── alembic.ini
├── migrations/                 # Milik A2: migrasi Alembic & seed idempotent
│   ├── versions/
│   └── seeds/
├── src/subakti_api/
│   ├── main.py                 # Entrypoint FastAPI (A2)
│   ├── config.py               # Pengaturan env (A2)
│   ├── auth/                   # Sesi, RBAC, isolasi (A2)
│   ├── db/                     # Engine & sesi SQLAlchemy (A2)
│   ├── schemas/                # DTO HTTP, SSE, Public Projection, Error (A2)
│   ├── services/               # Transaksi, audit, cuaca, SSE, injeksi port A1 (A2)
│   ├── routers/                # Endpoint HTTP & SSE (A2)
│   └── planning/               # Milik A1: Protocol port, solver, validator, metrik, graf
└── tests/
    ├── unit/
    └── integration/
```

**Aturan keras:**
- `subakti_api.planning` dilarang mengimpor router, autentikasi, sesi DB/ORM langsung, atau kredensial. A2 menyuntikkan implementasi port (`Protocol`) dari `subakti_api.services`.
- Jangan pernah commit `.env` atau kredensial layanan bersama. Penyiapan database bersama (Supabase) mengikuti keputusan **D05** bersama ketua tim.

## Membersihkan Database Dev Lokal

```sh
cd apps/api
docker compose -f docker-compose.dev.yml down -v
```
