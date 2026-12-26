"""Integration tests for T-12: 0007_hardening, idempotency_keys, sandbox isolation, SSE headers."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from migrations.seeds.demo_hujan_hulu import CORRIDOR_ID, seed_demo_hujan_hulu
from sqlalchemy import create_engine, text

from subakti_api.auth.security import generate_session_token
from subakti_api.config import settings
from subakti_api.main import app
from subakti_api.schemas.auth import SessionMode

API_ROOT = Path(__file__).resolve().parents[2]
DATABASE_URL = os.getenv("DATABASE_URL") or settings.database_url
WITA = ZoneInfo("Asia/Makassar")


@pytest.fixture(scope="module")
def hardened_db():
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))

    env = {**os.environ, "DATABASE_URL": DATABASE_URL}
    for cmd in (
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        [sys.executable, "-m", "alembic", "downgrade", "0006_run_events_and_snapshots"],
        [sys.executable, "-m", "alembic", "upgrade", "head"],
    ):
        result = subprocess.run(cmd, cwd=API_ROOT, env=env, capture_output=True, text=True)
        assert result.returncode == 0, f"{cmd} gagal:\n{result.stdout}\n{result.stderr}"

    with engine.begin() as conn:
        seed_demo_hujan_hulu(conn)
        seed_demo_hujan_hulu(conn)

    yield engine
    engine.dispose()


def _create_user_session(
    engine,
    *,
    user_id: str,
    role: str,
    mode: SessionMode,
    corridor_ids: list[str],
    assigned_gate_id: str | None = None,
    isolation_session_id: str = "",
) -> dict[str, str]:
    raw_token, token_hash = generate_session_token()
    expires_at = datetime.now(UTC) + timedelta(hours=2)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO users (
                    id, username, display_name, role, allowed_corridor_ids,
                    assigned_gate_id, is_demo, is_active
                )
                VALUES (:id, :u, :d, :role, :corridors, :gate, :is_demo, true)
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "id": user_id,
                "u": user_id,
                "d": user_id,
                "role": role,
                "corridors": corridor_ids,
                "gate": assigned_gate_id,
                "is_demo": mode != SessionMode.OPERATIONAL,
            },
        )
        conn.execute(
            text(
                """
                INSERT INTO auth_sessions (
                    id, user_id, token_hash, mode, isolation_session_id, expires_at
                )
                VALUES (:sid, :uid, :thash, :mode, :iso, :exp)
                """
            ),
            {
                "sid": f"ses_{user_id}_{token_hash[:8]}",
                "uid": user_id,
                "thash": token_hash,
                "mode": mode.value,
                "iso": isolation_session_id,
                "exp": expires_at,
            },
        )
    return {"Authorization": f"Bearer {raw_token}"}


def _seed_infeasible_corridor(engine, cid: str, slug: str) -> None:
    now = datetime.now(UTC)
    day_start = now.astimezone(WITA).replace(hour=0, minute=0, second=0, microsecond=0)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO corridors (id, name, public_slug, timezone, origin)
                VALUES (:id, 'Koridor Tanpa Cuaca', :slug, 'Asia/Makassar', 'OPERATIONAL_SEED')
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {"id": cid, "slug": slug},
        )
        conn.execute(
            text(
                """
                INSERT INTO zones (
                    id, corridor_id, name, zone_type, safe_capacity, capacity_unit,
                    base_flow, unit_basis, origin
                )
                VALUES (:z1, :cid, 'Hulu', 'UPSTREAM_INFLOW', 10.0, 'sm', 1.0,
                        'SYNTHETIC_MODEL', 'OPERATIONAL_SEED'),
                       (:z2, :cid, 'Hilir', 'DOWNSTREAM_DRAINAGE', 10.0, 'sm', 1.0,
                        'SYNTHETIC_MODEL', 'OPERATIONAL_SEED')
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {"cid": cid, "z1": f"{cid}-src", "z2": f"{cid}-dst"},
        )
        conn.execute(
            text(
                """
                INSERT INTO gates (
                    id, corridor_id, name, from_zone_id, to_zone_id, max_discharge,
                    actual_opening_pct, observed_at, condition, origin
                )
                VALUES (:g1, :cid, 'Pintu 1', :z1, :z2, 10.0, 20, :obs,
                        'OPERATIONAL', 'OPERATIONAL_SEED')
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "cid": cid,
                "g1": f"{cid}-g1",
                "z1": f"{cid}-src",
                "z2": f"{cid}-dst",
                "obs": now,
            },
        )
        # Intentionally NO weather snapshot to exercise Scenario 3 safe escalation.
        _ = day_start


def test_readiness_idempotency_and_sse_headers(hardened_db) -> None:
    with TestClient(app) as client:
        r_demo = client.post("/api/v1/auth/demo", json={"persona": "coord_1"})
        assert r_demo.status_code == 200

        r_run = client.post(
            "/api/v1/runs",
            json={
                "corridorId": CORRIDOR_ID,
                "instruction": "Optimalkan bukaan pintu untuk menjaga kapasitas hilir.",
            },
        )
        assert r_run.status_code == 202
        run_id = r_run.json()["runId"]

        with client.stream("GET", f"/api/v1/runs/{run_id}/stream") as stream:
            assert stream.status_code == 200
            assert stream.headers.get("x-accel-buffering") == "no"
            assert "no-transform" in (stream.headers.get("cache-control") or "")
            stream.read()

        detail = client.get(f"/api/v1/runs/{run_id}").json()
        ver_id = detail["draftVersionId"]
        assert ver_id is not None
        draft = client.get(f"/api/v1/drafts/{ver_id}").json()
        assert draft["validationStatus"] == "VALID"

        r_app = client.post(
            f"/api/v1/drafts/{ver_id}/approve",
            json={
                "expectedRevision": draft["currentRevision"],
                "candidateHash": draft["candidateHash"],
            },
        )
        assert r_app.status_code == 200

        # Replay READY with same idempotencyKey returns identical payload.
        rd_body = {"gateId": "T-01", "state": "READY", "idempotencyKey": "idem-rd-t01"}
        r1 = client.post(f"/api/v1/drafts/{ver_id}/readiness", json=rd_body)
        assert r1.status_code == 200, r1.text
        r2 = client.post(f"/api/v1/drafts/{ver_id}/readiness", json=rd_body)
        assert r2.status_code == 200, r2.text
        assert r1.json() == r2.json()

        # Reusing key with different state fails with 409 IDEMPOTENCY_PAYLOAD_MISMATCH.
        r_bad = client.post(
            f"/api/v1/drafts/{ver_id}/readiness",
            json={"gateId": "T-01", "state": "BLOCKED", "idempotencyKey": "idem-rd-t01"},
        )
        assert r_bad.status_code == 409
        assert r_bad.json()["error"]["code"] == "IDEMPOTENCY_PAYLOAD_MISMATCH"

        # Confirm remaining gates -> FINAL.
        for gate_id in ("T-02", "T-03", "T-04"):
            rr = client.post(
                f"/api/v1/drafts/{ver_id}/readiness",
                json={"gateId": gate_id, "state": "READY"},
            )
            assert rr.status_code == 200
        assert rr.json()["finalized"] is True


def test_sandbox_lifecycle_and_isolated_reset_q11(hardened_db) -> None:
    with hardened_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO corridor_publications (
                    id, corridor_id, mode, isolation_session_id,
                    publication_state, public_payload_projection_json
                )
                VALUES (
                    'pub-ops-keep', :cid, 'OPERATIONAL', '', 'PUBLISHED',
                    CAST(:payload AS jsonb)
                )
                ON CONFLICT (corridor_id, mode, isolation_session_id) DO NOTHING
                """
            ),
            {"cid": CORRIDOR_ID, "payload": '{"schemaVersion":"0.3.0","keep":true}'},
        )

    coord = _create_user_session(
        hardened_db,
        user_id="usr-sbx-coord",
        role="COORDINATOR",
        mode=SessionMode.DEMO,
        corridor_ids=[CORRIDOR_ID],
        isolation_session_id="demo_sbx_parent",
    )

    with TestClient(app) as client:
        r_sbx = client.post(
            "/api/v1/sandbox/sessions",
            headers=coord,
            json={"corridorId": CORRIDOR_ID, "scenarioKey": "extreme-rain"},
        )
        assert r_sbx.status_code == 201, r_sbx.text
        sbx = r_sbx.json()
        sbx_id = sbx["sandboxSessionId"]
        sbx_headers = {"Authorization": f"Bearer {sbx['accessToken']}"}

        r_cur = client.get("/api/v1/sandbox/sessions/current", headers=sbx_headers)
        assert r_cur.status_code == 200
        assert r_cur.json()["sandboxSessionId"] == sbx_id

        r_run = client.post(
            "/api/v1/runs",
            headers=sbx_headers,
            json={
                "corridorId": CORRIDOR_ID,
                "instruction": "Uji skenario hujan ekstrem sandbox.",
                "sandboxScenario": {"rainfallMultiplier": 1.5, "blockedGateIds": ["T-03"]},
            },
        )
        assert r_run.status_code == 202, r_run.text

        # Reset sandbox with idempotency key twice.
        r_rst1 = client.post(
            "/api/v1/sandbox/sessions/current/reset",
            headers=sbx_headers,
            json={"idempotencyKey": "idem-sbx-reset-1"},
        )
        assert r_rst1.status_code == 200, r_rst1.text
        assert r_rst1.json()["resetCount"] == 1
        assert r_rst1.json()["deletedCounts"]["agent_runs"] == 1
        assert r_rst1.json()["deduplicated"] is False

        r_rst2 = client.post(
            "/api/v1/sandbox/sessions/current/reset",
            headers=sbx_headers,
            json={"idempotencyKey": "idem-sbx-reset-1"},
        )
        assert r_rst2.status_code == 200
        assert r_rst2.json()["deduplicated"] is True
        assert r_rst2.json()["resetCount"] == 1

    with hardened_db.connect() as conn:
        ops_keep = conn.execute(
            text(
                "SELECT public_payload_projection_json->>'keep' FROM corridor_publications "
                "WHERE corridor_id = :cid AND mode = 'OPERATIONAL' AND isolation_session_id = ''"
            ),
            {"cid": CORRIDOR_ID},
        ).scalar_one()
        assert ops_keep == "true"

        remaining_runs = conn.execute(
            text("SELECT count(*) FROM agent_runs WHERE isolation_session_id = :iso"),
            {"iso": sbx_id},
        ).scalar_one()
        assert remaining_runs == 0

        audit_count = conn.execute(
            text(
                "SELECT count(*) FROM audit_events "
                "WHERE isolation_session_id = :iso AND action = 'SANDBOX_RESET'"
            ),
            {"iso": sbx_id},
        ).scalar_one()
        assert audit_count == 1


def test_scenario_3_missing_weather_escalates_without_draft(hardened_db) -> None:
    cid = "cor-no-weather-t12"
    _seed_infeasible_corridor(hardened_db, cid, "no-weather-t12")
    ops_coord = _create_user_session(
        hardened_db,
        user_id="usr-no-wx-coord",
        role="COORDINATOR",
        mode=SessionMode.OPERATIONAL,
        corridor_ids=[cid],
        isolation_session_id="",
    )

    with TestClient(app) as client:
        r_run = client.post(
            "/api/v1/runs",
            headers=ops_coord,
            json={"corridorId": cid, "instruction": "Susun jadwal tanpa cuaca."},
        )
        assert r_run.status_code == 202
        run_id = r_run.json()["runId"]
        detail = client.get(f"/api/v1/runs/{run_id}", headers=ops_coord).json()
        assert detail["draftVersionId"] is None
        assert detail["status"] == "FAILED"


def test_idempotency_keys_scoped_by_actor_and_evicts_expired(hardened_db) -> None:
    from sqlalchemy.orm import sessionmaker

    from subakti_api.services.idempotency import (
        IdempotencyScope,
        lookup_idempotency_record,
        store_idempotency_record,
    )

    _create_user_session(
        hardened_db,
        user_id="usr-idem-a",
        role="COORDINATOR",
        mode=SessionMode.OPERATIONAL,
        corridor_ids=[CORRIDOR_ID],
    )
    _create_user_session(
        hardened_db,
        user_id="usr-idem-b",
        role="COORDINATOR",
        mode=SessionMode.OPERATIONAL,
        corridor_ids=[CORRIDOR_ID],
    )
    scope_a = IdempotencyScope(CORRIDOR_ID, SessionMode.OPERATIONAL, "", "usr-idem-a", "ACT", "k1")
    scope_b = IdempotencyScope(CORRIDOR_ID, SessionMode.OPERATIONAL, "", "usr-idem-b", "ACT", "k1")

    sf = sessionmaker(bind=hardened_db, autoflush=False, autocommit=False)
    with sf() as db:
        assert (
            store_idempotency_record(
                db,
                scope_a,
                request_hash="sha256:a",
                response_status=200,
                response_body={"actor": "a"},
            )
            is None
        )
        assert (
            store_idempotency_record(
                db,
                scope_b,
                request_hash="sha256:b",
                response_status=200,
                response_body={"actor": "b"},
            )
            is None
        )
        db.commit()

        assert lookup_idempotency_record(db, scope_a, "sha256:a") == {"actor": "a"}
        assert lookup_idempotency_record(db, scope_b, "sha256:b") == {"actor": "b"}

        # Force expiry on scope_a and verify lookup evicts it instead of replaying.
        db.execute(
            text(
                "UPDATE idempotency_keys "
                "SET created_at = now() - interval '2 hours', "
                "    expires_at = now() - interval '1 hour' "
                "WHERE actor_id = 'usr-idem-a' AND idempotency_key = 'k1'"
            )
        )
        db.commit()
        assert lookup_idempotency_record(db, scope_a, "sha256:a") is None
        db.commit()

        remaining = db.execute(
            text(
                "SELECT count(*) FROM idempotency_keys "
                "WHERE actor_id = 'usr-idem-a' AND idempotency_key = 'k1'"
            )
        ).scalar_one()
        assert remaining == 0
