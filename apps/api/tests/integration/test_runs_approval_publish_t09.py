"""Integration tests for T-09: POST /runs, SSE trace, override, approve, readiness, publish."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from migrations.seeds.demo_hujan_hulu import CORRIDOR_ID, PUBLIC_SLUG, seed_demo_hujan_hulu
from sqlalchemy import create_engine, text

from subakti_api.auth.security import generate_session_token
from subakti_api.config import settings
from subakti_api.main import app
from subakti_api.schemas.auth import SessionMode

API_ROOT = Path(__file__).resolve().parents[2]
DATABASE_URL = os.getenv("DATABASE_URL") or settings.database_url
WITA = ZoneInfo("Asia/Makassar")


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

    yield engine
    engine.dispose()


def _demo_login(client: TestClient, persona: str) -> dict:
    resp = client.post("/api/v1/auth/demo", json={"persona": persona})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _create_session(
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
                VALUES (
                    :id, :username, :display_name, :role, :corridors,
                    :gate_id, :is_demo, true
                )
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "id": user_id,
                "username": user_id,
                "display_name": user_id,
                "role": role,
                "corridors": corridor_ids,
                "gate_id": assigned_gate_id,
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
                "sid": f"ses_{user_id}_{mode.value}_{token_hash[:8]}",
                "uid": user_id,
                "thash": token_hash,
                "mode": mode.value,
                "iso": isolation_session_id,
                "exp": expires_at,
            },
        )
    return {"Authorization": f"Bearer {raw_token}"}


def _parse_sse(raw_text: str) -> list[dict[str, str]]:
    events: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in raw_text.splitlines():
        if not line:
            if current:
                events.append(current)
                current = {}
            continue
        if line.startswith(":"):
            continue
        key, _, val = line.partition(":")
        current[key.strip()] = val.lstrip()
    if current:
        events.append(current)
    return events


def _seed_operational_corridor(engine, corridor_id: str, slug: str) -> None:
    now = datetime.now(UTC)
    day_start = now.astimezone(WITA).replace(hour=0, minute=0, second=0, microsecond=0)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO corridors (id, name, public_slug, timezone, origin)
                VALUES (:id, 'Koridor Ops Uji', :slug, 'Asia/Makassar', 'OPERATIONAL_SEED')
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {"id": corridor_id, "slug": slug},
        )
        conn.execute(
            text(
                """
                INSERT INTO zones (
                    id, corridor_id, name, zone_type, safe_capacity, capacity_unit,
                    base_flow, unit_basis, origin
                )
                VALUES
                    (:z_src, :cid, 'Hulu Ops', 'UPSTREAM_INFLOW', 25.0, 'sm', 4.0,
                     'SYNTHETIC_MODEL', 'OPERATIONAL_SEED'),
                    (:z_dst, :cid, 'Hilir Ops', 'DOWNSTREAM_DRAINAGE', 10.0, 'sm', 4.0,
                     'SYNTHETIC_MODEL', 'OPERATIONAL_SEED')
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {"cid": corridor_id, "z_src": f"{corridor_id}-src", "z_dst": f"{corridor_id}-dst"},
        )
        conn.execute(
            text(
                """
                INSERT INTO gates (
                    id, corridor_id, name, from_zone_id, to_zone_id, max_discharge,
                    actual_opening_pct, observed_at, condition, origin
                )
                VALUES (
                    :gid, :cid, 'Pintu Ops 1', :z_src, :z_dst, 10.0,
                    40, :obs, 'OPERATIONAL', 'OPERATIONAL_SEED'
                )
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "gid": f"{corridor_id}-g1",
                "cid": corridor_id,
                "z_src": f"{corridor_id}-src",
                "z_dst": f"{corridor_id}-dst",
                "obs": now,
            },
        )
        wx_id = f"wx_{corridor_id}_ops"
        conn.execute(
            text(
                """
                INSERT INTO weather_snapshots (
                    id, corridor_id, source, source_variable, fetched_at,
                    freshness, completeness, mode, isolation_session_id
                )
                VALUES (
                    :wx_id, :cid, 'OPEN_METEO', 'precipitation', :now,
                    'FRESH', 'COMPLETE', 'OPERATIONAL', ''
                )
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {"wx_id": wx_id, "cid": corridor_id, "now": now},
        )
        for hour in range(24):
            s_start = day_start + timedelta(hours=hour)
            s_end = s_start + timedelta(hours=1)
            for role in ("UPSTREAM", "DOWNSTREAM"):
                conn.execute(
                    text(
                        """
                        INSERT INTO weather_snapshot_slots (
                            weather_snapshot_id, location_role, slot_start, slot_end,
                            precipitation_mm, missing_reason
                        )
                        VALUES (:wx_id, :role, :s_start, :s_end, 2.0, NULL)
                        ON CONFLICT DO NOTHING
                        """
                    ),
                    {"wx_id": wx_id, "role": role, "s_start": s_start, "s_end": s_end},
                )


def test_demo_full_lifecycle_sse_override_conflict_approve_readiness_and_publish(seeded_db) -> None:
    with TestClient(app) as client:
        _demo_login(client, "coord_1")

        # 1. Start run (202 Accepted) + idempotency replay check
        req_body = {
            "corridorId": CORRIDOR_ID,
            "instruction": "Optimalkan bukaan pintu untuk menjaga kapasitas hilir pukul 16:00.",
            "idempotencyKey": "idem-demo-lifecycle-1",
        }
        r_start = client.post("/api/v1/runs", json=req_body)
        assert r_start.status_code == 202, r_start.text
        accepted = r_start.json()
        run_id = accepted["runId"]
        assert accepted["deduplicated"] is False

        r_replay = client.post("/api/v1/runs", json=req_body)
        assert r_replay.status_code == 202
        assert r_replay.json()["runId"] == run_id
        assert r_replay.json()["deduplicated"] is True

        r_mismatch = client.post(
            "/api/v1/runs",
            json={**req_body, "instruction": "Instruksi berbeda"},
        )
        assert r_mismatch.status_code == 409
        assert r_mismatch.json()["error"]["code"] == "IDEMPOTENCY_PAYLOAD_MISMATCH"

        # 2. SSE trace streaming + Last-Event-ID resume
        r_sse = client.get(f"/api/v1/runs/{run_id}/stream")
        assert r_sse.status_code == 200
        events = _parse_sse(r_sse.text)
        assert len(events) >= 4
        event_names = [e.get("event") for e in events]
        assert "run_started" in event_names
        assert "draft_created" in event_names
        assert "run_finished" in event_names

        first_id = events[0]["id"]
        r_resume = client.get(
            f"/api/v1/runs/{run_id}/stream",
            headers={"Last-Event-ID": first_id},
        )
        resumed_events = _parse_sse(r_resume.text)
        assert all(int(e["id"]) > int(first_id) for e in resumed_events)

        # 3. Inspect run & draft
        run_detail = client.get(f"/api/v1/runs/{run_id}").json()
        assert run_detail["status"] == "AWAITING_APPROVAL"
        assert run_detail["outcome"] == "AWAITING_HUMAN_APPROVAL"
        version_id = run_detail["draftVersionId"]
        assert version_id is not None

        draft = client.get(f"/api/v1/drafts/{version_id}").json()
        assert draft["planStatus"] == "DRAFT"
        assert draft["validationStatus"] == "VALID"
        assert draft["solverStatus"] in ("OPTIMAL", "FEASIBLE")
        rev1_hash = draft["candidateHash"]
        sample_slot = draft["allocations"][0]["slotStart"]

        # 4. Valid override + lock -> rev 2 VALID
        r_patch_ok = client.patch(
            f"/api/v1/drafts/{version_id}",
            json={
                "expectedRevision": 1,
                "changes": [
                    {
                        "gateId": "T-04",
                        "slotStart": sample_slot,
                        "openingPct": 20,
                        "isLocked": True,
                    }
                ],
            },
        )
        assert r_patch_ok.status_code == 200, r_patch_ok.text
        rev2 = r_patch_ok.json()
        assert rev2["currentRevision"] == 2
        assert rev2["validationStatus"] == "VALID"

        # 5. Stale revision conflict (409 REVISION_CONFLICT)
        r_stale = client.patch(
            f"/api/v1/drafts/{version_id}",
            json={
                "expectedRevision": 1,
                "changes": [{"gateId": "T-04", "slotStart": sample_slot, "openingPct": 10}],
            },
        )
        assert r_stale.status_code == 409
        assert r_stale.json()["error"]["code"] == "REVISION_CONFLICT"
        assert r_stale.json()["error"]["currentRevision"] == 2

        # 6. Invalid override (off-grid 55%) -> rev 3 INVALID -> approve blocked 422
        r_patch_bad = client.patch(
            f"/api/v1/drafts/{version_id}",
            json={
                "expectedRevision": 2,
                "changes": [
                    {
                        "gateId": "T-04",
                        "slotStart": sample_slot,
                        "openingPct": 55,
                        "isLocked": False,
                    }
                ],
            },
        )
        assert r_patch_bad.status_code == 200
        rev3 = r_patch_bad.json()
        assert rev3["validationStatus"] == "INVALID"

        r_approve_bad = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={"expectedRevision": 3, "candidateHash": rev3["candidateHash"]},
        )
        assert r_approve_bad.status_code == 422
        assert r_approve_bad.json()["error"]["code"] == "VALIDATION_FAILED"

        # Stale approve hash -> 409
        r_approve_stale = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={"expectedRevision": 1, "candidateHash": rev1_hash},
        )
        assert r_approve_stale.status_code == 409
        assert r_approve_stale.json()["error"]["code"] == "REVISION_CONFLICT"

        # 7. Fix back to valid -> rev 4 VALID -> approve -> readiness -> FINAL
        r_patch_fix = client.patch(
            f"/api/v1/drafts/{version_id}",
            json={
                "expectedRevision": 3,
                "changes": [
                    {
                        "gateId": "T-04",
                        "slotStart": sample_slot,
                        "openingPct": 20,
                        "isLocked": False,
                    }
                ],
            },
        )
        assert r_patch_fix.status_code == 200
        rev4 = r_patch_fix.json()
        assert rev4["currentRevision"] == 4
        assert rev4["validationStatus"] == "VALID"

        r_approve = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={"expectedRevision": 4, "candidateHash": rev4["candidateHash"]},
        )
        assert r_approve.status_code == 200, r_approve.text
        approved = r_approve.json()
        assert approved["planStatus"] == "APPROVED_PENDING_READINESS"
        required_gates = [g["gateId"] for g in approved["readiness"]]
        assert len(required_gates) == 4
        assert all(g["state"] == "PENDING" for g in approved["readiness"])

        # Confirm first 3 gates -> still pending
        for gid in required_gates[:-1]:
            r_rd = client.post(
                f"/api/v1/drafts/{version_id}/readiness",
                json={"gateId": gid, "state": "READY"},
            )
            assert r_rd.status_code == 200
            assert r_rd.json()["finalized"] is False

        # Confirm last gate -> atomic FINAL + PUBLISHED
        r_final = client.post(
            f"/api/v1/drafts/{version_id}/readiness",
            json={"gateId": required_gates[-1], "state": "READY"},
        )
        assert r_final.status_code == 200, r_final.text
        final_body = r_final.json()
        assert final_body["finalized"] is True
        assert final_body["published"] is True
        assert final_body["draft"]["planStatus"] == "FINAL"

        # Audit trail contains patch, approve, readiness, finalize
        with seeded_db.connect() as conn:
            actions = set(
                conn.execute(
                    text("SELECT action FROM audit_events WHERE corridor_id = :cid"),
                    {"cid": CORRIDOR_ID},
                )
                .scalars()
                .all()
            )
        assert {
            "DRAFT_PATCHED",
            "DRAFT_APPROVED",
            "GATE_READINESS_READY",
            "SCHEDULE_FINALIZED",
        } <= actions


def test_blocked_readiness_invalidates_pending_and_triggers_replan(seeded_db) -> None:
    with TestClient(app) as client:
        _demo_login(client, "coord_2")

        r_start = client.post(
            "/api/v1/runs",
            json={"corridorId": CORRIDOR_ID, "instruction": "Rencanakan ulang uji hambatan."},
        )
        assert r_start.status_code == 202
        run_id = r_start.json()["runId"]
        detail = client.get(f"/api/v1/runs/{run_id}").json()
        version_id = detail["draftVersionId"]
        draft = client.get(f"/api/v1/drafts/{version_id}").json()

        r_approve = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={
                "expectedRevision": draft["currentRevision"],
                "candidateHash": draft["candidateHash"],
            },
        )
        assert r_approve.status_code == 200

        r_block = client.post(
            f"/api/v1/drafts/{version_id}/readiness",
            json={
                "gateId": "T-03",
                "state": "BLOCKED",
                "issueType": "DEBRIS_BLOCKAGE",
                "note": "Sampah menumpuk di pintu T-03.",
            },
        )
        assert r_block.status_code == 200, r_block.text
        body = r_block.json()
        assert body["finalized"] is False
        assert body["published"] is False
        assert body["draft"]["planStatus"] == "SUPERSEDED"
        replan_id = body["replanRunId"]
        assert replan_id is not None

        replan = client.get(f"/api/v1/runs/{replan_id}").json()
        assert replan["triggerType"] == "GATE_BLOCKED"
        assert replan["parentRunId"] == run_id


def test_sandbox_isolation_and_rbac_and_operational_publish(seeded_db) -> None:
    ops_corridor = "cor-ops-t09"
    ops_slug = "ops-t09-slug"
    _seed_operational_corridor(seeded_db, ops_corridor, ops_slug)

    ops_coord = _create_session(
        seeded_db,
        user_id="usr-ops-coord-t09",
        role="COORDINATOR",
        mode=SessionMode.OPERATIONAL,
        corridor_ids=[ops_corridor],
        isolation_session_id="",
    )
    ops_gate = _create_session(
        seeded_db,
        user_id="usr-ops-gate-t09",
        role="GATEKEEPER",
        mode=SessionMode.OPERATIONAL,
        corridor_ids=[ops_corridor],
        assigned_gate_id=f"{ops_corridor}-g1",
        isolation_session_id="",
    )
    sandbox_coord = _create_session(
        seeded_db,
        user_id="usr-sbx-coord-t09",
        role="COORDINATOR",
        mode=SessionMode.SANDBOX,
        corridor_ids=[CORRIDOR_ID],
        isolation_session_id="sbx-iso-t09",
    )

    with TestClient(app) as client:
        # 1. sandboxScenario rejected outside SANDBOX
        r_forbid = client.post(
            "/api/v1/runs",
            headers=ops_coord,
            json={
                "corridorId": ops_corridor,
                "sandboxScenario": {"rainfallMultiplier": 2.0},
            },
        )
        assert r_forbid.status_code == 403
        assert r_forbid.json()["error"]["code"] == "FORBIDDEN_SCOPE"

        # 2. GATEKEEPER cannot start run
        r_gk = client.post(
            "/api/v1/runs", headers=ops_gate, json={"corridorId": ops_corridor}
        )
        assert r_gk.status_code == 403

        # 3. SANDBOX full lifecycle NEVER writes to corridor_publications
        r_sbx = client.post(
            "/api/v1/runs",
            headers=sandbox_coord,
            json={
                "corridorId": CORRIDOR_ID,
                "sandboxScenario": {"rainfallMultiplier": 1.2, "blockedGateIds": ["T-03"]},
            },
        )
        assert r_sbx.status_code == 202
        sbx_run = client.get(f"/api/v1/runs/{r_sbx.json()['runId']}", headers=sandbox_coord).json()
        sbx_ver = sbx_run["draftVersionId"]
        sbx_draft = client.get(f"/api/v1/drafts/{sbx_ver}", headers=sandbox_coord).json()
        r_sbx_app = client.post(
            f"/api/v1/drafts/{sbx_ver}/approve",
            headers=sandbox_coord,
            json={
                "expectedRevision": sbx_draft["currentRevision"],
                "candidateHash": sbx_draft["candidateHash"],
            },
        )
        assert r_sbx_app.status_code == 200
        for g in r_sbx_app.json()["readiness"]:
            r_rd = client.post(
                f"/api/v1/drafts/{sbx_ver}/readiness",
                headers=sandbox_coord,
                json={"gateId": g["gateId"], "state": "READY"},
            )
            assert r_rd.status_code == 200
            assert r_rd.json()["published"] is False

        with seeded_db.connect() as conn:
            sbx_pub_count = conn.execute(
                text(
                    """
                    SELECT COUNT(*) FROM corridor_publications
                    WHERE mode = 'SANDBOX' AND isolation_session_id = 'sbx-iso-t09'
                    """
                )
            ).scalar_one()
        assert sbx_pub_count == 0

        # 4. Cross-session isolation: ops_coord cannot see sandbox run
        assert client.get(f"/api/v1/runs/{sbx_run['runId']}", headers=ops_coord).status_code == 403

        # 5. OPERATIONAL full publish + separation of duties (COORDINATOR cannot confirm readiness)
        r_ops = client.post(
            "/api/v1/runs",
            headers=ops_coord,
            json={"corridorId": ops_corridor, "instruction": "Rencanakan operasi hari ini."},
        )
        assert r_ops.status_code == 202
        ops_run = client.get(f"/api/v1/runs/{r_ops.json()['runId']}", headers=ops_coord).json()
        ops_ver = ops_run["draftVersionId"]
        ops_draft = client.get(f"/api/v1/drafts/{ops_ver}", headers=ops_coord).json()

        r_ops_app = client.post(
            f"/api/v1/drafts/{ops_ver}/approve",
            headers=ops_coord,
            json={
                "expectedRevision": ops_draft["currentRevision"],
                "candidateHash": ops_draft["candidateHash"],
            },
        )
        assert r_ops_app.status_code == 200

        # COORDINATOR denied on OPERATIONAL readiness
        assert (
            client.post(
                f"/api/v1/drafts/{ops_ver}/readiness",
                headers=ops_coord,
                json={"gateId": f"{ops_corridor}-g1", "state": "READY"},
            ).status_code
            == 403
        )

        # Assigned GATEKEEPER confirms -> atomic FINAL + PUBLISHED -> live public endpoint
        r_ops_final = client.post(
            f"/api/v1/drafts/{ops_ver}/readiness",
            headers=ops_gate,
            json={"gateId": f"{ops_corridor}-g1", "state": "READY"},
        )
        assert r_ops_final.status_code == 200
        assert r_ops_final.json()["finalized"] is True
        assert r_ops_final.json()["published"] is True

        r_pub = client.get(f"/api/v1/public/corridors/{ops_slug}")
        assert r_pub.status_code == 200
        pub = r_pub.json()
        assert pub["publicationState"] == "PUBLISHED"
        assert pub["source"] == "OPERATIONAL"
        assert len(pub["schedule"]) == 24
        assert "user" not in json.dumps(pub).lower()
        assert PUBLIC_SLUG != ops_slug
