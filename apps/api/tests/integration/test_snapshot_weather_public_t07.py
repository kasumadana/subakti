"""Integration tests for T-07: multi-corridor list, snapshots, Open-Meteo, public API, RBAC."""

from __future__ import annotations

import json
import os
import subprocess
import sys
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
from subakti_api.errors import ApiError
from subakti_api.main import app
from subakti_api.schemas.auth import SessionMode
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


def _create_ops_session(engine) -> tuple[str, dict[str, str]]:
    raw_token, token_hash = generate_session_token()
    now_utc = datetime.now(UTC)
    with engine.begin() as conn:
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
    return raw_token, {"Authorization": f"Bearer {raw_token}"}


def _cleanup_ops_session(engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM auth_sessions WHERE id = 'ses-ops-coord-t07'"))
        conn.execute(text("DELETE FROM users WHERE id = 'usr-ops-coord-t07'"))


def test_rbac_unauthenticated_and_cross_corridor_rejected(seeded_db) -> None:
    with TestClient(app) as anon, TestClient(app) as coord, TestClient(app) as gate:
        # Unauthenticated -> 401
        r_list_unauth = anon.get("/api/v1/corridors")
        assert r_list_unauth.status_code == 401
        assert r_list_unauth.json()["error"]["code"] == "UNAUTHENTICATED"

        r_snap_unauth = anon.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot")
        assert r_snap_unauth.status_code == 401
        assert r_snap_unauth.json()["error"]["code"] == "UNAUTHENTICATED"

        # Authenticated coordinator -> only allowed corridors listed + private, no-store
        _demo_login(coord, "coord_1")
        r_list = coord.get("/api/v1/corridors")
        assert r_list.status_code == 200, r_list.text
        assert r_list.headers.get("Cache-Control") == "private, no-store"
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
        assert r_gate_snap.headers.get("Cache-Control") == "private, no-store"
        gate_snap = r_gate_snap.json()
        assert [g["gateId"] for g in gate_snap["topology"]["gates"]] == ["T-01"]
        assert all(p["supplyGateId"] == "T-01" for p in gate_snap["topology"]["parcels"])

        r_gate_refresh = gate.post(f"/api/v1/corridors/{CORRIDOR_ID}/weather/refresh")
        assert r_gate_refresh.status_code == 403
        assert r_gate_refresh.json()["error"]["code"] == "FORBIDDEN_ROLE"


def test_full_snapshot_demo_fixture_complete_and_decision_slots_open(seeded_db) -> None:
    with TestClient(app) as client:
        _demo_login(client, "coord_1")
        resp = client.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot")
        assert resp.status_code == 200, resp.text
        assert resp.headers.get("Cache-Control") == "private, no-store"
        snap = resp.json()

        assert snap["schemaVersion"] == "0.3.0"
        assert snap["snapshotId"].startswith(f"snap_{CORRIDOR_ID}_v1_")
        assert snap["inputSnapshotHash"].startswith("sha256:")
        assert snap["corridor"]["corridorId"] == CORRIDOR_ID
        assert snap["corridor"]["timezone"] == "Asia/Makassar"
        assert snap["horizon"]["slotCount"] == 24
        assert snap["horizon"]["intervalMinutes"] == 60
        assert snap["horizon"]["frozenThrough"] == "2026-12-15T14:00:00+08:00"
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
        # 13:00-14:00 is past observation; 16:00-17:00 peak is an active decision slot.
        assert wx["series"][13]["isPastObservation"] is True
        assert wx["series"][16]["isPastObservation"] is False
        assert wx["series"][16]["upstreamPrecipitation"] == {"value": 35.0, "unit": "mm"}
        assert wx["series"][16]["downstreamPrecipitation"] == {"value": 14.0, "unit": "mm"}

        topo = snap["topology"]
        assert topo["sourceSupply"]["zoneId"] == "hulu"
        assert topo["sourceSupply"]["inflowBySlot"] is None
        assert topo["sourceSupply"]["missingReason"] == "PENDING_C03_SCENARIO"
        assert topo["runoffCoefficient"]["value"] is None
        assert topo["runoffCoefficient"]["missingReason"] == "PENDING_C03_SCENARIO"
        assert len(topo["zones"]) == 5
        zones_by_id = {z["zoneId"]: z for z in topo["zones"]}
        assert zones_by_id["hilir"]["baseFlow"]["includesRunoff"] is False
        assert zones_by_id["hilir"]["baseFlow"]["value"] is None
        assert zones_by_id["hilir"]["baseFlow"]["missingReason"] == "INSUFFICIENT_DATA"
        assert zones_by_id["retensi"]["baseFlow"] is None
        assert len(topo["gates"]) == 4
        assert len(topo["parcels"]) == 6
        assert len(topo["clusters"]) == 2

        issue_codes = {i["code"] for i in snap["dataIssues"]}
        assert "WEATHER_DATA_STALE" not in issue_codes
        assert "MISSING_ZONE_CAPACITY" not in issue_codes
        assert "MISSING_ZONE_BASE_FLOW" in issue_codes


def test_partial_snapshot_evaluates_stale_weather_and_missing_zone_capacity(seeded_db) -> None:
    stale_fetched_at = datetime.now(UTC) - timedelta(hours=4)
    tz = ZoneInfo("Asia/Makassar")
    slot_start = datetime(2026, 12, 15, 16, 0, tzinfo=tz)
    slot_end = datetime(2026, 12, 15, 17, 0, tzinfo=tz)

    with TestClient(app) as client:
        session_info = _demo_login(client, "coord_1")
        iso_id = session_info["isolationSessionId"]

        with seeded_db.begin() as conn:
            conn.execute(text("UPDATE zones SET safe_capacity = NULL WHERE id = 'hilir'"))
            conn.execute(
                text("DELETE FROM weather_snapshots WHERE corridor_id = :cid"),
                {"cid": CORRIDOR_ID},
            )
            conn.execute(
                text(
                    """
                    INSERT INTO weather_snapshots (
                        id, corridor_id, mode, isolation_session_id,
                        source, source_variable, fetched_at, freshness, completeness
                    )
                    VALUES (
                        'wx-stale-partial-1', :cid, 'DEMO', :iso_id,
                        'OPEN_METEO', 'precipitation', :fetched_at, 'STALE', 'PARTIAL'
                    )
                    """
                ),
                {"cid": CORRIDOR_ID, "iso_id": iso_id, "fetched_at": stale_fetched_at},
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
            assert "MISSING_ZONE_BASE_FLOW" in issues_by_code
            assert issues_by_code["MISSING_ZONE_BASE_FLOW"]["severity"] == "WARNING"
        finally:
            with seeded_db.begin() as conn:
                conn.execute(text("UPDATE zones SET safe_capacity = 10.0 WHERE id = 'hilir'"))
                conn.execute(
                    text("DELETE FROM weather_snapshots WHERE id = 'wx-stale-partial-1'")
                )


def test_open_meteo_adapter_success_and_failure_fallback_strictly_isolated(seeded_db) -> None:
    session_factory = sessionmaker(bind=seeded_db, autoflush=False, autocommit=False)
    tz = ZoneInfo("Asia/Makassar")
    horizon = date(2026, 12, 15)
    start = datetime(2026, 12, 15, 1, 0, tzinfo=tz)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(24)]

    def ok_handler(request: httpx.Request) -> httpx.Response:
        lat = float(request.url.params["latitude"])
        base = 20.0 if abs(lat - (-8.618)) < 0.01 else 8.0
        return httpx.Response(
            200,
            json={
                "hourly_units": {"precipitation": "mm"},
                "hourly": {"time": times, "precipitation": [base + i * 0.5 for i in range(24)]},
            },
        )

    def fail_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": True, "reason": "upstream down"})

    with TestClient(app) as demo_a, TestClient(app) as demo_b, TestClient(app) as ops_client:
        sess_a = _demo_login(demo_a, "coord_1")
        _demo_login(demo_b, "coord_2")
        iso_a = sess_a["isolationSessionId"]
        _, ops_headers = _create_ops_session(seeded_db)

        try:
            with session_factory() as db:
                # 1. Success path in DEMO session A: persists OPEN_METEO + 48 slots
                with httpx.Client(transport=httpx.MockTransport(ok_handler)) as mock_ok:
                    wx_ok = fetch_and_store_weather(
                        db,
                        corridor_id=CORRIDOR_ID,
                        tz_name="Asia/Makassar",
                        mode=SessionMode.DEMO,
                        isolation_session_id=iso_a,
                        horizon_date=horizon,
                        use_fixture=False,
                        http_client=mock_ok,
                    )
                assert wx_ok.source == "OPEN_METEO"
                assert wx_ok.freshness == "FRESH"
                assert wx_ok.completeness == "COMPLETE"
                assert len(wx_ok.series) == 24
                assert wx_ok.series[16].upstream_precipitation.value == 28.0
                assert wx_ok.series[16].downstream_precipitation.value == 16.0

                slot_count = db.execute(
                    text(
                        "SELECT COUNT(*) FROM weather_snapshot_slots "
                        "WHERE weather_snapshot_id = :wid"
                    ),
                    {"wid": wx_ok.weather_snapshot_id},
                ).scalar_one()
                assert slot_count == 48

                # 2. Failure path in DEMO session A: fallback SYNTHETIC_FIXTURE/UNAVAILABLE
                with httpx.Client(transport=httpx.MockTransport(fail_handler)) as mock_fail:
                    wx_fallback = fetch_and_store_weather(
                        db,
                        corridor_id=CORRIDOR_ID,
                        tz_name="Asia/Makassar",
                        mode=SessionMode.DEMO,
                        isolation_session_id=iso_a,
                        horizon_date=horizon,
                        use_fixture=False,
                        allow_fixture_fallback=True,
                        http_client=mock_fail,
                    )
                assert wx_fallback.source == "SYNTHETIC_FIXTURE"
                assert wx_fallback.freshness == "UNAVAILABLE"
                assert wx_fallback.fallback_reason == "UPSTREAM_WEATHER_UNAVAILABLE"

            # DEMO session A sees its UNAVAILABLE fallback
            snap_a = demo_a.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot").json()
            assert snap_a["weather"]["freshness"] == "UNAVAILABLE"
            assert "WEATHER_DATA_UNAVAILABLE" in {i["code"] for i in snap_a["dataIssues"]}

            # DEMO session B is NOT polluted by session A's fallback
            snap_b = demo_b.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot").json()
            assert snap_b["weather"]["freshness"] == "FRESH"
            assert snap_b["weather"]["weatherSnapshotId"].startswith("wx_demo_")

            # OPERATIONAL snapshot is NOT polluted by DEMO session A's fallback
            ops_snap = ops_client.get(
                f"/api/v1/corridors/{CORRIDOR_ID}/snapshot", headers=ops_headers
            ).json()
            assert ops_snap["weather"]["weatherSnapshotId"] is None
            assert ops_snap["weather"]["completeness"] == "MISSING"

            # OPERATIONAL list_corridors does NOT count demo-baseline as published
            ops_list = ops_client.get("/api/v1/corridors", headers=ops_headers).json()
            assert ops_list["items"][0]["hasPublishedSchedule"] is False

            # Public demo-baseline freshness is NOT poisoned by DEMO session A's fallback
            pub = TestClient(app).get(f"/api/v1/public/corridors/{PUBLIC_SLUG}").json()
            assert pub["freshness"] == "FRESH"
        finally:
            with seeded_db.begin() as conn:
                conn.execute(
                    text("DELETE FROM weather_snapshots WHERE corridor_id = :cid"),
                    {"cid": CORRIDOR_ID},
                )
            _cleanup_ops_session(seeded_db)


def test_unknown_corridor_coordinates_rejected_without_fixture_pollution(seeded_db) -> None:
    session_factory = sessionmaker(bind=seeded_db, autoflush=False, autocommit=False)
    with session_factory() as db:
        with pytest.raises(ApiError) as exc_info:
            fetch_and_store_weather(
                db,
                corridor_id="cor-other",
                tz_name="Asia/Makassar",
                mode=SessionMode.DEMO,
                isolation_session_id="demo-other-coord",
                use_fixture=False,
                allow_fixture_fallback=True,
            )
        assert exc_info.value.status_code == 422
        assert exc_info.value.code == "WEATHER_COORDINATES_UNAVAILABLE"

        count = db.execute(
            text("SELECT COUNT(*) FROM weather_snapshots WHERE corridor_id = 'cor-other'")
        ).scalar_one()
        assert count == 0


def test_public_corridor_allowlist_alias_headers_and_no_demo_fallback(seeded_db) -> None:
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
        # 1. Canonical slug without login: no-cache + ETag
        r_pub = anon.get(f"/api/v1/public/corridors/{PUBLIC_SLUG}")
        assert r_pub.status_code == 200, r_pub.text
        assert r_pub.headers.get("Cache-Control") == "no-cache"
        assert r_pub.headers.get("ETag")
        pub = r_pub.json()
        assert pub["publicationState"] == "PUBLISHED"
        assert pub["corridor"]["publicSlug"] == PUBLIC_SLUG
        assert len(pub["schedule"]) == 24
        assert pub["curatedSummary"]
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

        # 5. OPERATIONAL UNPUBLISHED MUST NOT fall back to DEMO demo-baseline
        try:
            with seeded_db.begin() as conn:
                conn.execute(
                    text(
                        """
                        INSERT INTO corridor_publications (
                            id, corridor_id, mode, isolation_session_id,
                            publication_state, active_version_id, published_at,
                            public_payload_projection_json
                        )
                        VALUES (
                            'pub-ops-unpub-test', :cid, 'OPERATIONAL', '',
                            'UNPUBLISHED', NULL, now(), '{}'::jsonb
                        )
                        """
                    ),
                    {"cid": CORRIDOR_ID},
                )
            r_ops_unpub = anon.get(f"/api/v1/public/corridors/{PUBLIC_SLUG}")
            assert r_ops_unpub.status_code == 200
            assert r_ops_unpub.json()["publicationState"] == "UNPUBLISHED"
            assert r_ops_unpub.json()["schedule"] is None
            assert r_ops_unpub.headers.get("Cache-Control") == "no-store"

            # 6. OPERATIONAL PUBLISHED with active_version_id=NULL MUST NOT be exposed
            with seeded_db.begin() as conn:
                conn.execute(
                    text(
                        """
                        UPDATE corridor_publications
                           SET publication_state = 'PUBLISHED',
                               active_version_id = NULL,
                               public_payload_projection_json = '{"schedule": []}'::jsonb
                         WHERE id = 'pub-ops-unpub-test'
                        """
                    )
                )
            r_ops_null = anon.get(f"/api/v1/public/corridors/{PUBLIC_SLUG}")
            assert r_ops_null.status_code == 200
            assert r_ops_null.json()["publicationState"] == "UNPUBLISHED"
            assert r_ops_null.json()["schedule"] is None
        finally:
            with seeded_db.begin() as conn:
                conn.execute(
                    text("DELETE FROM corridor_publications WHERE id = 'pub-ops-unpub-test'")
                )


def test_operational_isolation_and_horizon_date_alignment(seeded_db) -> None:
    now_utc = datetime.now(UTC)
    tz = ZoneInfo("Asia/Makassar")
    _, headers = _create_ops_session(seeded_db)

    with seeded_db.begin() as conn:
        conn.execute(
            text("DELETE FROM weather_snapshots WHERE corridor_id = :cid"),
            {"cid": CORRIDOR_ID},
        )
        # Seed a DEMO FRESH SYNTHETIC_FIXTURE row scoped to demo-baseline
        conn.execute(
            text(
                """
                INSERT INTO weather_snapshots (
                    id, corridor_id, mode, isolation_session_id,
                    source, source_variable, fetched_at, freshness, completeness
                )
                VALUES (
                    'wx-demo-fresh-iso', :cid, 'DEMO', 'demo-baseline',
                    'SYNTHETIC_FIXTURE', 'precipitation', :fetched_at, 'FRESH', 'COMPLETE'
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
                VALUES ('wx-demo-fresh-iso', 'UPSTREAM', :s, :e, 35.0, NULL)
                """
            ),
            {
                "s": datetime(2026, 12, 15, 16, 0, tzinfo=tz),
                "e": datetime(2026, 12, 15, 17, 0, tzinfo=tz),
            },
        )

    try:
        with TestClient(app) as client:
            # 1. Operational mode MUST reject useFixture=true
            r_fix = client.post(
                f"/api/v1/corridors/{CORRIDOR_ID}/weather/refresh?useFixture=true",
                headers=headers,
            )
            assert r_fix.status_code == 403
            assert r_fix.json()["error"]["code"] == "FORBIDDEN_SCOPE"

            # 2. Operational snapshot MUST NOT read DEMO weather
            r_ops_snap = client.get(
                f"/api/v1/corridors/{CORRIDOR_ID}/snapshot",
                headers=headers,
            )
            assert r_ops_snap.status_code == 200, r_ops_snap.text
            ops_snap = r_ops_snap.json()
            assert ops_snap["weather"]["weatherSnapshotId"] is None
            assert ops_snap["weather"]["completeness"] == "MISSING"
            assert "WEATHER_DATA_MISSING" in {i["code"] for i in ops_snap["dataIssues"]}

            # 3. Matching vs mismatched horizonDate
            with seeded_db.begin() as conn:
                conn.execute(
                    text(
                        """
                        INSERT INTO weather_snapshots (
                            id, corridor_id, mode, isolation_session_id,
                            source, source_variable, fetched_at, freshness, completeness
                        )
                        VALUES (
                            'wx-ops-20261215', :cid, 'OPERATIONAL', '',
                            'OPEN_METEO', 'precipitation', :fetched_at, 'FRESH', 'COMPLETE'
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
                        VALUES ('wx-ops-20261215', 'UPSTREAM', :s, :e, 12.0, NULL)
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
            assert mismatch_snap["weather"]["fallbackReason"] == "NO_WEATHER_FOR_HORIZON"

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
        _cleanup_ops_session(seeded_db)


def test_snapshot_id_differs_by_role_and_parcel_max_demand_rule(seeded_db) -> None:
    try:
        with seeded_db.begin() as conn:
            conn.execute(
                text(
                    """
                    UPDATE parcels
                       SET min_demand = 1.0, max_demand = NULL, demand_unit = 'sm*slot'
                     WHERE id = 'P-01'
                    """
                )
            )
            conn.execute(
                text(
                    """
                    UPDATE parcels
                       SET min_demand = 0.0, max_demand = NULL, demand_unit = 'sm*slot'
                     WHERE id = 'P-03'
                    """
                )
            )

        with TestClient(app) as coord, TestClient(app) as gate:
            _demo_login(coord, "coord_1")
            _demo_login(gate, "gate_t01")

            c_snap = coord.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot").json()
            g_snap = gate.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot").json()

            # Role-scoped topologies MUST produce distinct snapshotId and inputSnapshotHash.
            assert c_snap["snapshotId"] != g_snap["snapshotId"]
            assert c_snap["inputSnapshotHash"] != g_snap["inputSnapshotHash"]

            parcels = {p["parcelId"]: p for p in c_snap["topology"]["parcels"]}
            # Non-PANEN (P-01 PERSEMAIAN) with maxDemand=None is unbounded, NOT missing.
            assert parcels["P-01"]["missingReason"] is None
            # PANEN (P-03) with maxDemand=None IS missing (harvest protection).
            assert parcels["P-03"]["missingReason"] == "INSUFFICIENT_DATA"

            missing_parcel_targets = {
                i["target"]
                for i in c_snap["dataIssues"]
                if i["code"] == "MISSING_PARCEL_DEMAND"
            }
            assert "parcel:P-01" not in missing_parcel_targets
            assert "parcel:P-03" in missing_parcel_targets
    finally:
        with seeded_db.begin() as conn:
            conn.execute(
                text(
                    """
                    UPDATE parcels
                       SET min_demand = NULL, max_demand = NULL, demand_unit = NULL
                     WHERE id IN ('P-01', 'P-03')
                    """
                )
            )


def test_active_locks_loaded_and_scoped_by_session(seeded_db) -> None:
    tz = ZoneInfo("Asia/Makassar")
    lock_slot = datetime(2026, 12, 15, 16, 0, tzinfo=tz)

    with TestClient(app) as c1, TestClient(app) as c2:
        s1 = _demo_login(c1, "coord_1")
        _demo_login(c2, "coord_2")
        iso_1 = s1["isolationSessionId"]

        with seeded_db.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO agent_runs (
                        id, corridor_id, mode, isolation_session_id,
                        trigger_type, input_snapshot_id, status
                    )
                    VALUES (
                        'run-lock-t07', :cid, 'DEMO', :iso_id,
                        'COMMAND', 'snap-init', 'AWAITING_DECISION'
                    )
                    """
                ),
                {"cid": CORRIDOR_ID, "iso_id": iso_1},
            )
            conn.execute(
                text(
                    """
                    INSERT INTO schedule_versions (
                        id, corridor_id, run_id, draft_key, version_number,
                        current_revision, mode, isolation_session_id, status
                    )
                    VALUES (
                        'ver-lock-t07', :cid, 'run-lock-t07', 'dk-lock-1', 1,
                        1, 'DEMO', :iso_id, 'DRAFT'
                    )
                    """
                ),
                {"cid": CORRIDOR_ID, "iso_id": iso_1},
            )
            conn.execute(
                text(
                    """
                    INSERT INTO schedule_revisions (
                        version_id, revision, input_snapshot_hash, solver_status,
                        candidate_hash, validation_status, validator_version
                    )
                    VALUES (
                        'ver-lock-t07', 1, 'sha256:in', 'OPTIMAL',
                        'sha256:cand', 'VALID', 'v1'
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO schedule_allocations (
                        version_id, revision, kind, gate_id, slot_start,
                        opening_pct, is_locked, locked_by
                    )
                    VALUES (
                        'ver-lock-t07', 1, 'PROPOSED', 'T-04', :slot_start,
                        30, true, 'usr-demo-coord-1'
                    )
                    """
                ),
                {"slot_start": lock_slot},
            )

        try:
            snap_1 = c1.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot").json()
            assert len(snap_1["locks"]) == 1
            assert snap_1["locks"][0]["gateId"] == "T-04"
            assert snap_1["locks"][0]["openingPct"] == 30
            assert snap_1["locks"][0]["lockedBy"] == "usr-demo-coord-1"

            snap_2 = c2.get(f"/api/v1/corridors/{CORRIDOR_ID}/snapshot").json()
            assert snap_2["locks"] == []
        finally:
            with seeded_db.begin() as conn:
                conn.execute(text("DELETE FROM schedule_versions WHERE id = 'ver-lock-t07'"))
                conn.execute(text("DELETE FROM agent_runs WHERE id = 'run-lock-t07'"))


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

        # GET /snapshot must not expose a mutating refreshWeather query parameter.
        snap_params = paths["/api/v1/corridors/{corridor_id}/snapshot"]["get"].get(
            "parameters", []
        )
        assert "refreshWeather" not in {p["name"] for p in snap_params}

        schemas = spec["components"]["schemas"]
        for expected in (
            "CorridorListResponse",
            "CorridorSnapshotResponse",
            "WeatherSnapshotOut",
            "WeatherSlotOut",
            "DataIssueOut",
            "QuantityOut",
            "NullableQuantityOut",
            "SourceSupplyOut",
            "ZoneBaseFlowOut",
            "HorizonOut",
            "PublicCorridorResponse",
        ):
            assert expected in schemas, f"Schema '{expected}' hilang dari /openapi.json"
