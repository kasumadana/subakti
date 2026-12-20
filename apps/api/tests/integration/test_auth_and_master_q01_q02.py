"""Tes integrasi Q01 (auth/RBAC/isolasi demo) dan Q02 (master data berversi & audit)."""

from __future__ import annotations

import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from migrations.seeds.demo_hujan_hulu import CORRIDOR_ID, seed_demo_hujan_hulu
from sqlalchemy import create_engine, text

from subakti_api.config import settings
from subakti_api.main import app

API_ROOT = Path(__file__).resolve().parents[2]
DATABASE_URL = os.getenv("DATABASE_URL") or settings.database_url


@pytest.fixture(scope="module")
def seeded_db():
    demo_pw = secrets.token_urlsafe(12)
    old_demo_pw = os.environ.get("SUBAKTI_DEMO_PASSWORD")
    os.environ["SUBAKTI_DEMO_PASSWORD"] = demo_pw

    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))

    env = {**os.environ, "DATABASE_URL": DATABASE_URL}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=API_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"alembic upgrade head gagal:\n{result.stdout}\n{result.stderr}"

    with engine.begin() as conn:
        seed_demo_hujan_hulu(conn)
        # Tambahkan koridor kedua untuk uji penolakan lintas koridor (Q01 & Q02)
        conn.execute(
            text(
                """
                INSERT INTO corridors (id, name, public_slug)
                VALUES ('cor-other', 'Koridor Lain', 'koridor-lain')
                ON CONFLICT (id) DO NOTHING
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO zones (id, corridor_id, name, zone_type, safe_capacity, capacity_unit)
                VALUES ('z-other', 'cor-other', 'Zona Lain', 'MAIN_CHANNEL', 15.0, 'sm')
                ON CONFLICT (id) DO NOTHING
                """
            )
        )

    yield {"engine": engine, "demo_pw": demo_pw}
    if old_demo_pw is None:
        os.environ.pop("SUBAKTI_DEMO_PASSWORD", None)
    else:
        os.environ["SUBAKTI_DEMO_PASSWORD"] = old_demo_pw
    engine.dispose()


def _demo_login(client: TestClient, persona: str) -> dict:
    resp = client.post("/api/v1/auth/demo", json={"persona": persona})
    assert resp.status_code == 200, resp.text
    assert resp.headers.get("X-Request-Id")
    return resp.json()


def test_q01_login_logout_replay_rejected_and_cookie_or_bearer(seeded_db) -> None:
    # 1. Login dengan username & password (cookie HttpOnly otomatis tersimpan di TestClient)
    with TestClient(app) as client:
        bad = client.post(
            "/api/v1/auth/login",
            json={"username": "coord-demo-1", "password": f"{seeded_db['demo_pw']}-invalid"},
        )
        assert bad.status_code == 401
        assert bad.json()["error"]["code"] == "INVALID_CREDENTIALS"
        assert bad.json()["error"]["correlationId"] == bad.headers["X-Request-Id"]

        ok = client.post(
            "/api/v1/auth/login",
            json={"username": "coord-demo-1", "password": seeded_db["demo_pw"]},
        )
        assert ok.status_code == 200
        body = ok.json()
        token = body["accessToken"]
        assert body["user"]["role"] == "COORDINATOR"
        assert body["mode"] == "DEMO"

        # Cookie auth berfungsi pada /me
        me_cookie = client.get("/api/v1/auth/me")
        assert me_cookie.status_code == 200
        assert me_cookie.json()["sessionId"] == body["sessionId"]

        # Logout mencabut sesi di server
        out = client.post("/api/v1/auth/logout")
        assert out.status_code == 200
        assert out.json()["revoked"] is True

        # Ulangi aksi lama dengan Bearer token yang sudah dicabut -> wajib ditolak 401
        replay = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert replay.status_code == 401
        assert replay.json()["error"]["code"] == "SESSION_REVOKED"
        assert replay.json()["error"]["correlationId"]


def test_q01_two_demo_sessions_isolated_and_gatekeeper_rbac(seeded_db) -> None:
    with TestClient(app) as c1, TestClient(app) as c2, TestClient(app) as g1:
        s1 = _demo_login(c1, "coord_1")
        s2 = _demo_login(c2, "coord_2")
        sg1 = _demo_login(g1, "gate_t01")

        # Dua sesi demo memiliki isolationSessionId berbeda; penjaga terikat ke T-01
        assert s1["sessionId"] != s2["sessionId"]
        assert s1["isolationSessionId"] != s2["isolationSessionId"]
        assert sg1["user"]["assignedGateId"] == "T-01"

        # Penjaga T-01 hanya melihat pintu tugasnya (T-01) pada master read
        g_master = g1.get(f"/api/v1/corridors/{CORRIDOR_ID}/master")
        assert g_master.status_code == 200
        assert [g["id"] for g in g_master.json()["gates"]] == ["T-01"]

        # Penjaga T-01 boleh baca detail T-01, tapi ditolak 403 pada T-04
        assert g1.get(f"/api/v1/corridors/{CORRIDOR_ID}/gates/T-01").status_code == 200
        forbidden_gate = g1.get(f"/api/v1/corridors/{CORRIDOR_ID}/gates/T-04")
        assert forbidden_gate.status_code == 403
        assert forbidden_gate.json()["error"]["code"] == "FORBIDDEN_GATE"
        assert forbidden_gate.json()["error"]["correlationId"]

        # Penjaga mencoba aksi koordinator (ubah zona & baca audit) -> 403 FORBIDDEN_ROLE
        forbidden_patch = g1.patch(
            f"/api/v1/corridors/{CORRIDOR_ID}/zones/hilir",
            json={"expectedMasterVersion": 1, "safeCapacity": 12.0},
        )
        assert forbidden_patch.status_code == 403
        assert forbidden_patch.json()["error"]["code"] == "FORBIDDEN_ROLE"

        forbidden_audit = g1.get(f"/api/v1/corridors/{CORRIDOR_ID}/audit-events")
        assert forbidden_audit.status_code == 403
        assert forbidden_audit.json()["error"]["code"] == "FORBIDDEN_ROLE"

        # Koordinator mencoba koridor di luar hak akses -> 403 FORBIDDEN_CORRIDOR
        forbidden_cor = c1.get("/api/v1/corridors/cor-other/master")
        assert forbidden_cor.status_code == 403
        assert forbidden_cor.json()["error"]["code"] == "FORBIDDEN_CORRIDOR"

        # Logout c1 tidak memengaruhi sesi c2, dan audit antar-sesi demo terisolasi
        assert c1.post("/api/v1/auth/logout").status_code == 200
        assert c2.get("/api/v1/auth/me").status_code == 200

        aud_c2 = c2.get(f"/api/v1/corridors/{CORRIDOR_ID}/audit-events")
        assert aud_c2.status_code == 200
        assert all(
            item["isolationSessionId"] == s2["isolationSessionId"]
            for item in aud_c2.json()["items"]
        )


def test_q02_master_updates_versioning_validation_conflict_and_audit(seeded_db) -> None:
    with TestClient(app) as client:
        session = _demo_login(client, "coord_1")
        headers = {"Authorization": f"Bearer {session['accessToken']}"}

        # Baca kondisi awal
        master_resp = client.get(f"/api/v1/corridors/{CORRIDOR_ID}/master", headers=headers)
        assert master_resp.status_code == 200
        v0 = master_resp.json()["masterVersion"]

        # 1. Ubah kapasitas zona (hilir)
        r_zone = client.patch(
            f"/api/v1/corridors/{CORRIDOR_ID}/zones/hilir",
            headers=headers,
            json={
                "expectedMasterVersion": v0,
                "safeCapacity": 11.5,
                "reason": "Penyesuaian kapasitas hilir Q02",
            },
        )
        assert r_zone.status_code == 200, r_zone.text
        v1 = r_zone.json()["masterVersion"]
        assert v1 == v0 + 1
        assert r_zone.json()["zone"]["safeCapacity"] == 11.5
        assert r_zone.json()["auditEventId"].startswith("aud_")

        # 2. Ubah fase petak (P-03)
        r_parcel = client.patch(
            f"/api/v1/corridors/{CORRIDOR_ID}/parcels/P-03",
            headers=headers,
            json={
                "expectedMasterVersion": v1,
                "phase": "VEGETATIF",
                "minDemand": 1.0,
                "maxDemand": 3.0,
                "demandUnit": "sm*slot",
            },
        )
        assert r_parcel.status_code == 200, r_parcel.text
        v2 = r_parcel.json()["masterVersion"]
        assert v2 == v1 + 1
        assert r_parcel.json()["parcel"]["phase"] == "VEGETATIF"

        # 3. Ubah status pintu (T-04 -> BLOCKED)
        r_gate = client.patch(
            f"/api/v1/corridors/{CORRIDOR_ID}/gates/T-04",
            headers=headers,
            json={
                "expectedMasterVersion": v2,
                "condition": "BLOCKED",
                "reason": "Simulasi sumbatan Q02",
            },
        )
        assert r_gate.status_code == 200, r_gate.text
        v3 = r_gate.json()["masterVersion"]
        assert v3 == v2 + 1
        assert r_gate.json()["gate"]["condition"] == "BLOCKED"

        # 4. Kirim masukan tidak valid (kapasitas <= 0 & maxDemand < minDemand) -> ditolak 422
        r_invalid_cap = client.patch(
            f"/api/v1/corridors/{CORRIDOR_ID}/zones/hilir",
            headers=headers,
            json={"expectedMasterVersion": v3, "safeCapacity": -5.0},
        )
        assert r_invalid_cap.status_code == 422
        assert r_invalid_cap.json()["error"]["code"] == "VALIDATION_ERROR"

        r_invalid_bounds = client.patch(
            f"/api/v1/corridors/{CORRIDOR_ID}/parcels/P-03",
            headers=headers,
            json={"expectedMasterVersion": v3, "minDemand": 5.0, "maxDemand": 2.0},
        )
        assert r_invalid_bounds.status_code == 422
        assert r_invalid_bounds.json()["error"]["code"] == "INVALID_DEMAND_BOUNDS"

        # 5. Kirim versi master lama (v0) -> ditolak 409 dengan currentRevision == v3
        r_stale = client.patch(
            f"/api/v1/corridors/{CORRIDOR_ID}/zones/hilir",
            headers=headers,
            json={"expectedMasterVersion": v0, "safeCapacity": 9.0},
        )
        assert r_stale.status_code == 409
        err = r_stale.json()["error"]
        assert err["code"] == "MASTER_VERSION_CONFLICT"
        assert err["currentRevision"] == v3

        # 6. Objek milik koridor lain -> ditolak 404 OBJECT_NOT_IN_CORRIDOR
        r_cross = client.patch(
            f"/api/v1/corridors/{CORRIDOR_ID}/zones/z-other",
            headers=headers,
            json={"expectedMasterVersion": v3, "safeCapacity": 20.0},
        )
        assert r_cross.status_code == 404
        assert r_cross.json()["error"]["code"] == "OBJECT_NOT_IN_CORRIDOR"

        # 7. Verifikasi pembacaan ulang & catatan audit lengkap (tidak ada input invalid tersimpan)
        r_after = client.get(f"/api/v1/corridors/{CORRIDOR_ID}/master", headers=headers)
        assert r_after.status_code == 200
        master_after = r_after.json()
        assert master_after["masterVersion"] == v3
        hilir = next(z for z in master_after["zones"] if z["id"] == "hilir")
        assert hilir["safeCapacity"] == 11.5

        r_audit = client.get(f"/api/v1/corridors/{CORRIDOR_ID}/audit-events", headers=headers)
        assert r_audit.status_code == 200
        actions = [item["action"] for item in r_audit.json()["items"]]
        assert "MASTER_ZONE_UPDATED" in actions
        assert "MASTER_PARCEL_UPDATED" in actions
        assert "MASTER_GATE_UPDATED" in actions
