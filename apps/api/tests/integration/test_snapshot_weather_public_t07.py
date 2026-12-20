"""Integration tests for T-07: multi-corridor list, snapshots, Open-Meteo, public API, RBAC."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi.testclient import TestClient
from migrations.seeds.demo_hujan_hulu import CORRIDOR_ID, PUBLIC_SLUG, seed_demo_hujan_hulu
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from subakti_api.auth.security import generate_session_token
from subakti_api.config import settings
from subakti_api.main import app
from subakti_api.services.weather import fetch_and_store_weather

API_ROOT = Path(__file__).resolve().parents[2]
DATABASE_URL = os.getenv("DATABASE_URL") or settings.database_url


@pytest.fixture(scope="module")
def seeded_db():
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))

    env = {**os.environ, "DATABASE_URL": DATABASE_URL}
    result = subprocess.run(
        ["uv", "run", "alembic", "upgrade", "head"],
        cwd=API_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"alembic upgrade head gagal:\n{result.stdout}\n{result.stderr}"

    with engine.begin() as conn:
        seed_demo_hujan_hulu(conn)
        conn.execute(
            text(
                """
                INSERT INTO corridors (id, name, public_slug)
                VALUES ('cor-other', 'Koridor Perkotaan Lain', 'koridor-lain')
                ON CONFLICT (id) DO NOTHING
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO zones (id, corridor_id, name, zone_type, safe_capacity, capacity_unit)
                VALUES ('z-other', 'cor-other', 'Drainase Lain', 'DOWNSTREAM_DRAINAGE', 12.0, 'sm')
                ON CONFLICT (id) DO NOTHING
                """
            )
        )

    yield engine
    engine.dispose()


def _demo_login(client: TestClient, persona: str) -> dict:
    resp = client.post("/api/v1/auth/demo", json={"persona": persona})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_rbac_unauthenticated_and_cross_corridor_rejected(seeded_db) -> None:
    with TestClient(app) as anon, TestClient(app) as coord, TestClient(app) as gate:
        # Unauthenticated -> 401
        r_list_unauth = anon.get("/api/v1/corridors")
        assert r_list_unauth.status_code == 401
        assert r_list_unauth.json()["error"]["code"] == "UNAUTHENTICATED"

        r_snap_unauth = anon.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot")
        assert r_snap_unauth.status_code == 401
        assert r_snap_unauth.json()["error"]["code"] == "UNAUTHENTICATED"

        # Authenticated coordinator -> only allowed corridors listed
        _demo_login(coord, "coord_1")
        r_list = coord.get("/api/v1/corridors")
        assert r_list.status_code == 200, r_list.text
        body = r_list.json()
        assert body["mode"] == "DEMO"
        assert [c["corridorId"] for c in body["items"]] == [CORRIDOR_ID]
        item = body["items"][0]
        assert item["publicSlug"] == PUBLIC_SLUG
        assert item["zoneCount"] == 5
        assert item["gateCount"] == 4
        assert item["parcelCount"] == 6
        assert item["clusterCount"] == 2
        assert item["hasPublishedSchedule"] is True

        # Cross-corridor snapshot -> 403 FORBIDDEN_CORRIDOR
        r_forb_cor = coord.get("/api/v1/corridors/cor-other/snapshot")
        assert r_forb_cor.status_code == 403
        assert r_forb_cor.json()["error"]["code"] == "FORBIDDEN_CORRIDOR"

        # Gatekeeper -> scoped gates/parcels on snapshot, forbidden on weather refresh
        _demo_login(gate, "gate_t01")
        r_gate_snap = gate.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot")
        assert r_gate_snap.status_code == 200, r_gate_snap.text
        gate_snap = r_gate_snap.json()
        assert [g["gateId"] for g in gate_snap["topology"]["gates"]] == ["T-01"]
        assert all(p["supplyGateId"] == "T-01" for p in gate_snap["topology"]["parcels"])

        r_gate_snap_refresh = gate.get(
            f"/api/v1/corridors/{CORRIDOR_ID}/snapshot?refreshWeather=true"
        )
        assert r_gate_snap_refresh.status_code == 403
        assert r_gate_snap_refresh.json()["error"]["code"] == "FORBIDDEN_ROLE"

        r_gate_refresh = gate.post(f"/api/v1/corridors/{CORRIDOR_ID}/weather/refresh")
        assert r_gate_refresh.status_code == 403
        assert r_gate_refresh.json()["error"]["code"] == "FORBIDDEN_ROLE"


def test_full_snapshot_demo_fixture_complete(seeded_db) -> None:
    with TestClient(app) as client:
        _demo_login(client, "coord_1")
        resp = client.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot")
        assert resp.status_code == 200, resp.text
        snap = resp.json()

        assert snap["schemaVersion"] == "0.3.0"
        assert snap["snapshotId"].startswith(f"snap_{CORRIDOR_ID}_")
        assert snap["inputSnapshotHash"].startswith("sha256:")
        assert snap["corridor"]["corridorId"] == CORRIDOR_ID
        assert snap["corridor"]["timezone"] == "Asia/Makassar"
        assert snap["horizon"]["slotCount"] == 24
        assert snap["horizon"]["intervalMinutes"] == 60
        assert snap["baselinePolicy"]["initialOpenings"] == {
            "T-01": 40,
            "T-02": 70,
            "T-03": 30,
            "T-04": 60,
        }

        wx = snap["weather"]
        assert wx["source"] == "SYNTHETIC_FIXTURE"
        assert wx["freshness"] == "FRESH"
        assert wx["completeness"] == "COMPLETE"
        assert len(wx["series"]) == 24
        assert wx["series"][16]["upstreamPrecipitation"] == {"value": 35.0, "unit": "mm"}
        assert wx["series"][16]["downstreamPrecipitation"] == {"value": 14.0, "unit": "mm"}

        assert len(snap["topology"]["zones"]) == 5
        assert len(snap["topology"]["gates"]) == 4
        assert len(snap["topology"]["parcels"]) == 6
        assert len(snap["topology"]["clusters"]) == 2

        issue_codes = {i["code"] for i in snap["dataIssues"]}
        assert "WEATHER_DATA_STALE" not in issue_codes
        assert "MISSING_ZONE_CAPACITY" not in issue_codes


def test_partial_snapshot_evaluates_stale_weather_and_missing_zone_capacity(seeded_db) -> None:
    stale_fetched_at = datetime.now(UTC) - timedelta(hours=4)
    tz = ZoneInfo("Asia/Makassar")
    slot_start = datetime(2026, 12, 15, 16, 0, tzinfo=tz)
    slot_end = datetime(2026, 12, 15, 17, 0, tzinfo=tz)

    with seeded_db.begin() as conn:
        # Remove safe_capacity on non-retention zone 'hilir' to trigger MISSING_ZONE_CAPACITY
        conn.execute(text("UPDATE zones SET safe_capacity = NULL WHERE id = 'hilir'"))
        # Insert a stale, partial OPEN_METEO snapshot
        conn.execute(
            text("DELETE FROM weather_snapshots WHERE corridor_id = :cid"),
            {"cid": CORRIDOR_ID},
        )
        conn.execute(
            text(
                """
                INSERT INTO weather_snapshots (
                    id, corridor_id, source, source_variable, fetched_at, freshness, completeness
                )
                VALUES (
                    'wx-stale-partial-1', :cid, 'OPEN_METEO', 'precipitation',
                    :fetched_at, 'STALE', 'PARTIAL'
                )
                """
            ),
            {"cid": CORRIDOR_ID, "fetched_at": stale_fetched_at},
        )
        conn.execute(
            text(
                """
                INSERT INTO weather_snapshot_slots (
                    weather_snapshot_id, location_role, slot_start, slot_end,
                    precipitation_mm, missing_reason
                )
                VALUES
                    ('wx-stale-partial-1', 'UPSTREAM', :s, :e, 35.0, NULL),
                    ('wx-stale-partial-1', 'DOWNSTREAM', :s, :e, NULL, 'PROVIDER_SLOT_MISSING')
                """
            ),
            {"s": slot_start, "e": slot_end},
        )

    try:
        with TestClient(app) as client:
            _demo_login(client, "coord_1")
            resp = client.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot")
            assert resp.status_code == 200, resp.text
            snap = resp.json()

            assert snap["weather"]["weatherSnapshotId"] == "wx-stale-partial-1"
            assert snap["weather"]["freshness"] == "STALE"
            assert snap["weather"]["completeness"] == "PARTIAL"
            assert len(snap["weather"]["series"]) == 1
            assert snap["weather"]["series"][0]["downstreamPrecipitation"] is None
            assert snap["weather"]["series"][0]["missingReason"] == "PROVIDER_SLOT_MISSING"

            issues_by_code = {i["code"]: i for i in snap["dataIssues"]}
            assert "WEATHER_DATA_STALE" in issues_by_code
            assert issues_by_code["WEATHER_DATA_STALE"]["severity"] == "BLOCKING_FOR_PLANNING"
            assert "WEATHER_DATA_PARTIAL" in issues_by_code
            assert "MISSING_ZONE_CAPACITY" in issues_by_code
            assert issues_by_code["MISSING_ZONE_CAPACITY"]["target"] == "zone:hilir"
            assert issues_by_code["MISSING_ZONE_CAPACITY"]["severity"] == "BLOCKING_FOR_PLANNING"
    finally:
        with seeded_db.begin() as conn:
            conn.execute(text("UPDATE zones SET safe_capacity = 10.0 WHERE id = 'hilir'"))


def test_open_meteo_adapter_success_and_failure_fallback_persistence(seeded_db) -> None:
    session_factory = sessionmaker(bind=seeded_db, autoflush=False, autocommit=False)
    tz = ZoneInfo("Asia/Makassar")
    horizon = date(2026, 12, 15)
    start = datetime(2026, 12, 15, 1, 0, tzinfo=tz)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(24)]

    def ok_handler(request: httpx.Request) -> httpx.Response:
        lat = float(request.url.params["latitude"])
        # Distinguish upstream vs downstream by latitude
        base = 20.0 if abs(lat - (-8.618)) < 0.01 else 8.0
        return httpx.Response(
            200,
            json={"hourly": {"time": times, "precipitation": [base + i * 0.5 for i in range(24)]}},
        )

    def fail_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": True, "reason": "upstream down"})

    with session_factory() as db:
        # 1. Success path: persists OPEN_METEO + 48 slots
        with httpx.Client(transport=httpx.MockTransport(ok_handler)) as mock_ok:
            wx_ok = fetch_and_store_weather(
                db,
                corridor_id=CORRIDOR_ID,
                tz_name="Asia/Makassar",
                horizon_date=horizon,
                use_fixture=False,
                http_client=mock_ok,
            )
        assert wx_ok.source == "OPEN_METEO"
        assert wx_ok.freshness == "FRESH"
        assert wx_ok.completeness == "COMPLETE"
        assert len(wx_ok.series) == 24
        assert wx_ok.series[16].upstream_precipitation is not None
        assert wx_ok.series[16].upstream_precipitation.value == 28.0
        assert wx_ok.series[16].downstream_precipitation is not None
        assert wx_ok.series[16].downstream_precipitation.value == 16.0

        slot_count = db.execute(
            text(
                "SELECT COUNT(*) FROM weather_snapshot_slots WHERE weather_snapshot_id = :wid"
            ),
            {"wid": wx_ok.weather_snapshot_id},
        ).scalar_one()
        assert slot_count == 48

        # 2. Failure path: falls back to SYNTHETIC_FIXTURE labeled UNAVAILABLE (never safe)
        with httpx.Client(transport=httpx.MockTransport(fail_handler)) as mock_fail:
            wx_fallback = fetch_and_store_weather(
                db,
                corridor_id=CORRIDOR_ID,
                tz_name="Asia/Makassar",
                horizon_date=horizon,
                use_fixture=False,
                allow_fixture_fallback=True,
                http_client=mock_fail,
            )
        assert wx_fallback.source == "SYNTHETIC_FIXTURE"
        assert wx_fallback.freshness == "UNAVAILABLE"
        assert wx_fallback.fallback_reason == "UPSTREAM_WEATHER_UNAVAILABLE"

    # Snapshot after fallback must report WEATHER_DATA_UNAVAILABLE as BLOCKING_FOR_PLANNING
    with TestClient(app) as client:
        _demo_login(client, "coord_1")
        snap_resp = client.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot")
        assert snap_resp.status_code == 200
        snap = snap_resp.json()
        assert snap["weather"]["freshness"] == "UNAVAILABLE"
        codes = {i["code"]: i for i in snap["dataIssues"]}
        assert "WEATHER_DATA_UNAVAILABLE" in codes
        assert codes["WEATHER_DATA_UNAVAILABLE"]["severity"] == "BLOCKING_FOR_PLANNING"


def test_public_corridor_anonymous_allowlist_alias_and_unpublished(seeded_db) -> None:
    # Inject forbidden fields into JSONB to verify strict allowlist strips them
    with seeded_db.begin() as conn:
        row = conn.execute(
            text(
                """
                SELECT public_payload_projection_json
                FROM corridor_publications
                WHERE id = 'pub-demo-tukad-badung-baseline'
                """
            )
        ).scalar_one()
        polluted = {
            **row,
            "operatorContact": "+62-812-secret",
            "rawNotes": "Catatan internal rahasia",
            "drafts": [{"version": 99}],
            "approvedBy": "usr-secret-coord",
        }
        conn.execute(
            text(
                """
                UPDATE corridor_publications
                   SET public_payload_projection_json = CAST(:payload AS jsonb)
                 WHERE id = 'pub-demo-tukad-badung-baseline'
                """
            ),
            {"payload": json.dumps(polluted)},
        )

    with TestClient(app) as anon:
        # 1. Canonical slug without login
        r_pub = anon.get(f"/api/v1/public/corridors/{PUBLIC_SLUG}")
        assert r_pub.status_code == 200, r_pub.text
        pub = r_pub.json()
        assert pub["publicationState"] == "PUBLISHED"
        assert pub["corridor"]["publicSlug"] == PUBLIC_SLUG
        assert len(pub["schedule"]) == 24
        assert pub["curatedSummary"]
        # Forbidden fields MUST NOT leak
        for forbidden in ("operatorContact", "rawNotes", "drafts", "approvedBy"):
            assert forbidden not in pub
        assert "+62-812-secret" not in r_pub.text
        assert "Catatan internal rahasia" not in r_pub.text

        # 2. Alias slug (C12: tukad-badung -> tukad-badung-gajah-mada)
        r_alias = anon.get("/api/v1/public/corridors/tukad-badung")
        assert r_alias.status_code == 200
        assert r_alias.json()["corridor"]["publicSlug"] == PUBLIC_SLUG

        # 3. Unpublished corridor returns explicit UNPUBLISHED state with schedule=null
        r_unpub = anon.get("/api/v1/public/corridors/koridor-lain")
        assert r_unpub.status_code == 200
        unpub = r_unpub.json()
        assert unpub["publicationState"] == "UNPUBLISHED"
        assert unpub["schedule"] is None
        assert r_unpub.headers.get("Cache-Control") == "no-store"

        # 4. Unknown slug -> 404
        r_404 = anon.get("/api/v1/public/corridors/slug-tidak-ada")
        assert r_404.status_code == 404
        assert r_404.json()["error"]["code"] == "CORRIDOR_NOT_FOUND"


def test_operational_isolation_and_horizon_date_alignment(seeded_db) -> None:
    raw_token, token_hash = generate_session_token()
    now_utc = datetime.now(UTC)
    tz = ZoneInfo("Asia/Makassar")

    with seeded_db.begin() as conn:
        conn.execute(
            text("DELETE FROM weather_snapshots WHERE corridor_id = :cid"),
            {"cid": CORRIDOR_ID},
        )
        conn.execute(
            text(
                """
                INSERT INTO users (
                    id, username, display_name, role, allowed_corridor_ids,
                    assigned_gate_id, is_demo, is_active
                )
                VALUES (
                    'usr-ops-coord-t07', 'ops-coord-t07', 'Koordinator Operasi',
                    'COORDINATOR', :corridors, NULL, false, true
                )
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {"corridors": [CORRIDOR_ID]},
        )
        conn.execute(
            text(
                """
                INSERT INTO auth_sessions (
                    id, token_hash, user_id, mode, isolation_session_id,
                    created_at, expires_at, last_seen_at
                )
                VALUES (
                    'ses-ops-coord-t07', :token_hash, 'usr-ops-coord-t07',
                    'OPERATIONAL', '', :now, :exp, :now
                )
                ON CONFLICT (id) DO UPDATE
                   SET token_hash = EXCLUDED.token_hash,
                       expires_at = EXCLUDED.expires_at,
                       revoked_at = NULL
                """
            ),
            {
                "token_hash": token_hash,
                "now": now_utc,
                "exp": now_utc + timedelta(hours=2),
            },
        )
        # Seed a DEMO FRESH SYNTHETIC_FIXTURE row in weather_snapshots
        conn.execute(
            text(
                """
                INSERT INTO weather_snapshots (
                    id, corridor_id, source, source_variable, fetched_at, freshness, completeness
                )
                VALUES (
                    'wx-demo-fresh-iso', :cid, 'SYNTHETIC_FIXTURE', 'precipitation',
                    :fetched_at, 'FRESH', 'COMPLETE'
                )
                """
            ),
            {"cid": CORRIDOR_ID, "fetched_at": now_utc},
        )
        conn.execute(
            text(
                """
                INSERT INTO weather_snapshot_slots (
                    weather_snapshot_id, location_role, slot_start, slot_end,
                    precipitation_mm, missing_reason
                )
                VALUES (
                    'wx-demo-fresh-iso', 'UPSTREAM', :s, :e, 35.0, NULL
                )
                """
            ),
            {
                "s": datetime(2026, 12, 15, 16, 0, tzinfo=tz),
                "e": datetime(2026, 12, 15, 17, 0, tzinfo=tz),
            },
        )

    headers = {"Authorization": f"Bearer {raw_token}"}
    try:
        with TestClient(app) as client:
            # 1. Operational mode MUST reject useFixture=true
            r_fix = client.post(
                f"/api/v1/corridors/{CORRIDOR_ID}/weather/refresh?useFixture=true",
                headers=headers,
            )
            assert r_fix.status_code == 403
            assert r_fix.json()["error"]["code"] == "FORBIDDEN_SCOPE"

            # 2. Operational snapshot MUST NOT read DEMO FRESH SYNTHETIC_FIXTURE
            r_ops_snap = client.get(
                f"/api/v1/corridors/{CORRIDOR_ID}/snapshot",
                headers=headers,
            )
            assert r_ops_snap.status_code == 200, r_ops_snap.text
            ops_snap = r_ops_snap.json()
            assert ops_snap["weather"]["weatherSnapshotId"] is None
            assert ops_snap["weather"]["completeness"] == "MISSING"
            issue_codes = {i["code"] for i in ops_snap["dataIssues"]}
            assert "WEATHER_DATA_MISSING" in issue_codes

            # 3. Insert operational OPEN_METEO weather for 2026-12-15; requesting 2026-12-16
            #    must return WEATHER_DATA_MISSING with NO_WEATHER_FOR_HORIZON (not mismatched date)
            with seeded_db.begin() as conn:
                conn.execute(
                    text(
                        """
                        INSERT INTO weather_snapshots (
                            id, corridor_id, source, source_variable,
                            fetched_at, freshness, completeness
                        )
                        VALUES (
                            'wx-ops-20261215', :cid, 'OPEN_METEO', 'precipitation',
                            :fetched_at, 'FRESH', 'COMPLETE'
                        )
                        """
                    ),
                    {"cid": CORRIDOR_ID, "fetched_at": now_utc + timedelta(seconds=1)},
                )
                conn.execute(
                    text(
                        """
                        INSERT INTO weather_snapshot_slots (
                            weather_snapshot_id, location_role, slot_start, slot_end,
                            precipitation_mm, missing_reason
                        )
                        VALUES (
                            'wx-ops-20261215', 'UPSTREAM', :s, :e, 12.0, NULL
                        )
                        """
                    ),
                    {
                        "s": datetime(2026, 12, 15, 16, 0, tzinfo=tz),
                        "e": datetime(2026, 12, 15, 17, 0, tzinfo=tz),
                    },
                )

            r_mismatch = client.get(
                f"/api/v1/corridors/{CORRIDOR_ID}/snapshot?horizonDate=2026-12-16",
                headers=headers,
            )
            assert r_mismatch.status_code == 200, r_mismatch.text
            mismatch_snap = r_mismatch.json()
            assert mismatch_snap["weather"]["weatherSnapshotId"] is None
            assert mismatch_snap["weather"]["completeness"] == "MISSING"
            assert mismatch_snap["weather"]["fallbackReason"] == "NO_WEATHER_FOR_HORIZON"
            assert "WEATHER_DATA_MISSING" in {i["code"] for i in mismatch_snap["dataIssues"]}

            # Requesting matching horizonDate 2026-12-15 returns the operational snapshot
            r_match = client.get(
                f"/api/v1/corridors/{CORRIDOR_ID}/snapshot?horizonDate=2026-12-15",
                headers=headers,
            )
            assert r_match.status_code == 200, r_match.text
            assert r_match.json()["weather"]["weatherSnapshotId"] == "wx-ops-20261215"
    finally:
        with seeded_db.begin() as conn:
            conn.execute(
                text("DELETE FROM weather_snapshots WHERE corridor_id = :cid"),
                {"cid": CORRIDOR_ID},
            )
            conn.execute(text("DELETE FROM auth_sessions WHERE id = 'ses-ops-coord-t07'"))
            conn.execute(text("DELETE FROM users WHERE id = 'usr-ops-coord-t07'"))


def test_openapi_schema_matches_model_contract() -> None:
    with TestClient(app) as client:
        resp = client.get("/openapi.json")
        assert resp.status_code == 200
        spec = resp.json()

        paths = spec["paths"]
        assert "/api/v1/corridors" in paths
        assert "/api/v1/corridors/{corridor_id}/snapshot" in paths
        assert "/api/v1/corridors/{corridor_id}/weather/refresh" in paths
        assert "/api/v1/public/corridors/{slug}" in paths
        assert "/api/v1/auth/demo" in paths

        schemas = spec["components"]["schemas"]
        for expected in (
            "CorridorListResponse",
            "CorridorSnapshotResponse",
            "WeatherSnapshotOut",
            "WeatherSlotOut",
            "DataIssueOut",
            "QuantityOut",
            "HorizonOut",
            "PublicCorridorResponse",
        ):
            assert expected in schemas, f"Schema '{expected}' hilang dari /openapi.json"
