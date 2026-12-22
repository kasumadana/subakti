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
from subakti_api.planning.contracts import FrozenSnapshot
from subakti_api.schemas.auth import SessionMode
from subakti_api.services.planning_adapters import (
    _GLOBAL_SAVER,
    DbWeatherPort,
    build_frozen_snapshot_dict,
)
from subakti_api.services.snapshot_service import build_corridor_snapshot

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

        r_mismatch_horizon = client.post(
            "/api/v1/runs",
            json={**req_body, "horizonDate": "2026-12-20"},
        )
        assert r_mismatch_horizon.status_code == 409
        assert r_mismatch_horizon.json()["error"]["code"] == "IDEMPOTENCY_PAYLOAD_MISMATCH"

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

        # Duplicate change key rejected (422 VALIDATION_ERROR)
        r_dup = client.patch(
            f"/api/v1/drafts/{version_id}",
            json={
                "expectedRevision": 2,
                "changes": [
                    {"gateId": "T-04", "slotStart": sample_slot, "openingPct": 20},
                    {"gateId": "T-04", "slotStart": sample_slot, "openingPct": 30},
                ],
            },
        )
        assert r_dup.status_code == 422
        assert r_dup.json()["error"]["code"] == "VALIDATION_ERROR"

        # Patch a DIFFERENT gate at sample_slot -> rev 3 VALID & prior T-04 lock preserved
        t01_opening = next(
            a["openingPct"]
            for a in rev2["allocations"]
            if a["gateId"] == "T-01" and a["slotStart"] == sample_slot
        )
        r_patch_other = client.patch(
            f"/api/v1/drafts/{version_id}",
            json={
                "expectedRevision": 2,
                "changes": [
                    {
                        "gateId": "T-01",
                        "slotStart": sample_slot,
                        "openingPct": t01_opening,
                        "isLocked": False,
                    }
                ],
            },
        )
        assert r_patch_other.status_code == 200, r_patch_other.text
        rev3_valid = r_patch_other.json()
        assert rev3_valid["currentRevision"] == 3
        assert rev3_valid["validationStatus"] == "VALID"
        t04_after = next(
            a
            for a in rev3_valid["allocations"]
            if a["gateId"] == "T-04" and a["slotStart"] == sample_slot
        )
        assert t04_after["isLocked"] is True
        assert t04_after["openingPct"] == 20

        # 6. Invalid override (off-grid 55%) -> rev 4 INVALID -> approve blocked 422 with violations
        r_patch_bad = client.patch(
            f"/api/v1/drafts/{version_id}",
            json={
                "expectedRevision": 3,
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
        rev4_bad = r_patch_bad.json()
        assert rev4_bad["validationStatus"] == "INVALID"

        r_approve_bad = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={"expectedRevision": 4, "candidateHash": rev4_bad["candidateHash"]},
        )
        assert r_approve_bad.status_code == 422
        err_bad = r_approve_bad.json()["error"]
        assert err_bad["code"] == "VALIDATION_FAILED"
        assert len(err_bad["violations"]) >= 1
        assert err_bad["violations"][0]["code"] == "GRID_VIOLATION"

        # Stale approve hash -> 409
        r_approve_stale = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={"expectedRevision": 1, "candidateHash": rev1_hash},
        )
        assert r_approve_stale.status_code == 409
        assert r_approve_stale.json()["error"]["code"] == "REVISION_CONFLICT"

        # 7. Fix back to valid -> rev 5 VALID -> approve (with idempotencyKey) -> readiness -> FINAL
        r_patch_fix = client.patch(
            f"/api/v1/drafts/{version_id}",
            json={
                "expectedRevision": 4,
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
        rev5 = r_patch_fix.json()
        assert rev5["currentRevision"] == 5
        assert rev5["validationStatus"] == "VALID"

        r_approve = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={
                "expectedRevision": 5,
                "candidateHash": rev5["candidateHash"],
                "idempotencyKey": "idem-app-1",
            },
        )
        assert r_approve.status_code == 200, r_approve.text
        approved = r_approve.json()
        assert approved["planStatus"] == "APPROVED_PENDING_READINESS"
        required_gates = [g["gateId"] for g in approved["readiness"]]
        assert len(required_gates) == 4
        assert all(g["state"] == "PENDING" for g in approved["readiness"])

        # Idempotent approve replay + payload mismatch check
        r_app_replay = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={
                "expectedRevision": 5,
                "candidateHash": rev5["candidateHash"],
                "idempotencyKey": "idem-app-1",
            },
        )
        assert r_app_replay.status_code == 200

        r_app_mismatch = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={
                "expectedRevision": 4,
                "candidateHash": rev4_bad["candidateHash"],
                "idempotencyKey": "idem-app-1",
            },
        )
        assert r_app_mismatch.status_code == 409
        assert r_app_mismatch.json()["error"]["code"] == "IDEMPOTENCY_PAYLOAD_MISMATCH"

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

        # AI-06 reproducibility metadata + DEMO final public projection labels/timezone
        with seeded_db.connect() as conn:
            run_meta = (
                conn.execute(
                    text(
                        """
                        SELECT solver_params_json, num_workers, time_limit_sec, random_seed
                        FROM agent_runs WHERE id = :rid
                        """
                    ),
                    {"rid": run_id},
                )
                .mappings()
                .one()
            )
            assert run_meta["solver_params_json"] is not None
            assert run_meta["num_workers"] is not None
            assert run_meta["time_limit_sec"] is not None
            assert run_meta["random_seed"] is not None

            demo_proj = conn.execute(
                text(
                    """
                    SELECT public_payload_projection_json
                    FROM corridor_publications
                    WHERE active_version_id = :vid
                    """
                ),
                {"vid": version_id},
            ).scalar_one()
            assert demo_proj["executionKind"] == "DEMO_FINAL_SCHEDULE"
            assert demo_proj["source"] == "DEMO_SOLVER"
            assert demo_proj["schedule"][0]["slotStart"].endswith("+08:00")

        # List endpoints work without N+1 errors or duplicates
        r_runs = client.get("/api/v1/runs")
        assert r_runs.status_code == 200
        run_ids_listed = [r["runId"] for r in r_runs.json()]
        assert len(run_ids_listed) == len(set(run_ids_listed))
        assert run_id in run_ids_listed

        r_drafts = client.get("/api/v1/drafts")
        assert r_drafts.status_code == 200
        assert any(d["versionId"] == version_id for d in r_drafts.json())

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
        sbx_body = {
            "corridorId": CORRIDOR_ID,
            "idempotencyKey": "idem-sbx-t09",
            "sandboxScenario": {"rainfallMultiplier": 1.2, "blockedGateIds": ["T-03"]},
        }
        r_sbx = client.post("/api/v1/runs", headers=sandbox_coord, json=sbx_body)
        assert r_sbx.status_code == 202

        r_sbx_mismatch = client.post(
            "/api/v1/runs",
            headers=sandbox_coord,
            json={
                **sbx_body,
                "sandboxScenario": {"rainfallMultiplier": 2.5, "blockedGateIds": ["T-03"]},
            },
        )
        assert r_sbx_mismatch.status_code == 409
        assert r_sbx_mismatch.json()["error"]["code"] == "IDEMPOTENCY_PAYLOAD_MISMATCH"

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
        # Snapshot-blocked gate T-03 MUST be excluded from readiness obligations
        sbx_readiness_gates = [g["gateId"] for g in r_sbx_app.json()["readiness"]]
        assert "T-03" not in sbx_readiness_gates
        assert len(sbx_readiness_gates) == 3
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


def test_restart_resilient_resume_updates_agent_run(seeded_db) -> None:
    with TestClient(app) as client:
        _demo_login(client, "coord_1")

        r_start = client.post(
            "/api/v1/runs",
            json={"corridorId": CORRIDOR_ID, "instruction": "Uji restart checkpointer."},
        )
        assert r_start.status_code == 202
        run_id = r_start.json()["runId"]
        run_detail = client.get(f"/api/v1/runs/{run_id}").json()
        version_id = run_detail["draftVersionId"]
        draft = client.get(f"/api/v1/drafts/{version_id}").json()

        # Simulate process restart losing in-memory LangGraph checkpoints.
        _GLOBAL_SAVER.storage.clear()

        r_app = client.post(
            f"/api/v1/drafts/{version_id}/approve",
            json={
                "expectedRevision": draft["currentRevision"],
                "candidateHash": draft["candidateHash"],
            },
        )
        assert r_app.status_code == 200

        after_run = client.get(f"/api/v1/runs/{run_id}").json()
        assert after_run["status"] == "COMPLETED"
        assert after_run["outcome"] == "HUMAN_APPROVED"
        assert after_run["finishedAt"] is not None
        assert any(ev["eventType"] == "human_decision" for ev in after_run["trace"])


def test_ops_gatekeeper_blocked_replan_preserves_locks_and_excludes_gate(seeded_db) -> None:
    cid = "cor-ops-replan-t09"
    slug = "ops-replan-t09"
    now = datetime.now(UTC)
    day_start = now.astimezone(WITA).replace(hour=0, minute=0, second=0, microsecond=0)
    with seeded_db.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO corridors (id, name, public_slug, timezone, origin)
                VALUES (:id, 'Koridor Replan Ops', :slug, 'Asia/Makassar', 'OPERATIONAL_SEED')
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
                VALUES
                    (:z_src, :cid, 'Hulu', 'UPSTREAM_INFLOW', 30.0, 'sm', 2.0,
                     'SYNTHETIC_MODEL', 'OPERATIONAL_SEED'),
                    (:z_dst, :cid, 'hilir', 'DOWNSTREAM_DRAINAGE', 25.0, 'sm', 2.0,
                     'SYNTHETIC_MODEL', 'OPERATIONAL_SEED')
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {"cid": cid, "z_src": f"{cid}-src", "z_dst": f"{cid}-dst"},
        )
        conn.execute(
            text(
                """
                INSERT INTO gates (
                    id, corridor_id, name, from_zone_id, to_zone_id, max_discharge,
                    actual_opening_pct, observed_at, condition, origin
                )
                VALUES
                    (:g1, :cid, 'Pintu 1', :z_src, :z_dst, 10.0, 40, :obs,
                     'OPERATIONAL', 'OPERATIONAL_SEED'),
                    (:g2, :cid, 'Pintu 2', :z_src, :z_dst, 10.0, 20, :obs,
                     'OPERATIONAL', 'OPERATIONAL_SEED')
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "cid": cid,
                "g1": f"{cid}-g1",
                "g2": f"{cid}-g2",
                "z_src": f"{cid}-src",
                "z_dst": f"{cid}-dst",
                "obs": now,
            },
        )
        conn.execute(
            text(
                """
                INSERT INTO economic_clusters (
                    id, corridor_id, zone_id, name, unit_count, overlap_status, origin
                )
                VALUES
                    (:c1, :cid, :z_dst, 'Klaster Terverifikasi', 5,
                     'DISJOINT_VERIFIED', 'OPERATIONAL_SEED'),
                    (:c2, :cid, :z_dst, 'Klaster Belum Diketahui', 8,
                     'UNKNOWN', 'OPERATIONAL_SEED')
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {"cid": cid, "c1": f"{cid}-c1", "c2": f"{cid}-c2", "z_dst": f"{cid}-dst"},
        )
        wx_id = f"wx_{cid}_ops"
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
            {"wx_id": wx_id, "cid": cid, "now": now},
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
                        VALUES (:wx_id, :role, :s_start, :s_end, 4.0, NULL)
                        ON CONFLICT DO NOTHING
                        """
                    ),
                    {"wx_id": wx_id, "role": role, "s_start": s_start, "s_end": s_end},
                )

    coord = _create_session(
        seeded_db,
        user_id="usr-ops-replan-coord",
        role="COORDINATOR",
        mode=SessionMode.OPERATIONAL,
        corridor_ids=[cid],
        isolation_session_id="",
    )
    gk1 = _create_session(
        seeded_db,
        user_id="usr-ops-replan-g1",
        role="GATEKEEPER",
        mode=SessionMode.OPERATIONAL,
        corridor_ids=[cid],
        assigned_gate_id=f"{cid}-g1",
        isolation_session_id="",
    )
    gk2 = _create_session(
        seeded_db,
        user_id="usr-ops-replan-g2",
        role="GATEKEEPER",
        mode=SessionMode.OPERATIONAL,
        corridor_ids=[cid],
        assigned_gate_id=f"{cid}-g2",
        isolation_session_id="",
    )

    # Verify cluster mapping & SANDBOX rainfallMultiplier on non-NULL base_flow and DbWeatherPort
    from sqlalchemy.orm import sessionmaker

    from subakti_api.schemas.auth import UserRole
    from subakti_api.services.auth_service import AuthenticatedSession

    sf = sessionmaker(bind=seeded_db)
    with sf() as db:
        snap_out = build_corridor_snapshot(
            db,
            corridor_id=cid,
            session=AuthenticatedSession(
                session_id="ses-unit-sbx",
                user_id="usr-ops-replan-coord",
                username="u",
                display_name="u",
                role=UserRole.COORDINATOR,
                allowed_corridor_ids=(cid,),
                assigned_gate_id=None,
                is_demo=False,
                mode=SessionMode.SANDBOX,
                isolation_session_id="sbx-check-rain",
                expires_at=now + timedelta(hours=1),
            ),
            now=now,
        )
    # Re-build snapshot_out using OPERATIONAL weather (since SANDBOX has ephemeral fixture)
    with sf() as db:
        ops_snap_out = build_corridor_snapshot(
            db,
            corridor_id=cid,
            session=AuthenticatedSession(
                session_id="ses-unit-ops",
                user_id="usr-ops-replan-coord",
                username="u",
                display_name="u",
                role=UserRole.COORDINATOR,
                allowed_corridor_ids=(cid,),
                assigned_gate_id=None,
                is_demo=False,
                mode=SessionMode.OPERATIONAL,
                isolation_session_id="",
                expires_at=now + timedelta(hours=1),
            ),
            now=now,
        )
    frozen_dict = build_frozen_snapshot_dict(ops_snap_out, mode=SessionMode.OPERATIONAL)
    frozen = FrozenSnapshot.model_validate(frozen_dict)
    by_cluster = {c.id: c.unit_ids for c in frozen.clusters}
    assert by_cluster[f"{cid}-c1"] is not None
    assert len(set(by_cluster[f"{cid}-c1"])) == 5
    assert by_cluster[f"{cid}-c2"] is None

    # DbWeatherPort scales rainfall when mode=SANDBOX and rainfall_multiplier != 1.0
    wx_scaled = DbWeatherPort(
        ops_snap_out, mode=SessionMode.SANDBOX, rainfall_multiplier=2.5
    ).get_forecast(corridor_id=cid, slot_starts=frozen.slot_starts)
    assert wx_scaled.points[0].upstream_mm == 10
    assert wx_scaled.points[0].downstream_mm == 10

    # Non-NULL base_flow on hilir zone still reacts to rainfall_multiplier in SANDBOX
    sbx_ops_shaped = ops_snap_out.model_copy(
        update={
            "topology": ops_snap_out.topology.model_copy(
                update={
                    "zones": [
                        z.model_copy(update={"zone_id": "hilir"})
                        if z.zone_id == f"{cid}-dst"
                        else z
                        for z in ops_snap_out.topology.zones
                    ],
                    "gates": [
                        g.model_copy(update={"to_zone_id": "hilir"})
                        for g in ops_snap_out.topology.gates
                    ],
                    "clusters": [
                        c.model_copy(update={"zone_id": "hilir"})
                        for c in ops_snap_out.topology.clusters
                    ],
                }
            )
        }
    )
    frozen_scaled = FrozenSnapshot.model_validate(
        build_frozen_snapshot_dict(
            sbx_ops_shaped, mode=SessionMode.SANDBOX, rainfall_multiplier=2.0
        )
    )
    hilir_zone = next(z for z in frozen_scaled.zones if z.id == "hilir")
    # base_flow was 2.0 sm (20) + round(4.0 * 3.0 * (2.0 - 1.0)) = 32
    assert hilir_zone.base_flow[0].value == 32
    assert snap_out.corridor.corridor_id == cid

    with TestClient(app) as client:
        # 1. Start run, lock g1 slot 0 in rev 2, approve rev 2
        r_run = client.post(
            "/api/v1/runs",
            headers=coord,
            json={"corridorId": cid, "instruction": "Jadwal 2 pintu ops."},
        )
        assert r_run.status_code == 202
        run_id = r_run.json()["runId"]
        ver_id = client.get(f"/api/v1/runs/{run_id}", headers=coord).json()["draftVersionId"]
        draft = client.get(f"/api/v1/drafts/{ver_id}", headers=coord).json()
        slot0 = draft["allocations"][0]["slotStart"]

        r_lock = client.patch(
            f"/api/v1/drafts/{ver_id}",
            headers=coord,
            json={
                "expectedRevision": draft["currentRevision"],
                "changes": [
                    {
                        "gateId": f"{cid}-g1",
                        "slotStart": slot0,
                        "openingPct": 30,
                        "isLocked": True,
                    }
                ],
            },
        )
        assert r_lock.status_code == 200, r_lock.text
        rev2 = r_lock.json()
        assert rev2["validationStatus"] == "VALID"

        r_app = client.post(
            f"/api/v1/drafts/{ver_id}/approve",
            headers=coord,
            json={
                "expectedRevision": rev2["currentRevision"],
                "candidateHash": rev2["candidateHash"],
            },
        )
        assert r_app.status_code == 200
        assert {g["gateId"] for g in r_app.json()["readiness"]} == {f"{cid}-g1", f"{cid}-g2"}

        # 2. Gatekeeper for g2 reports BLOCKED -> full-corridor replan triggered
        r_blk = client.post(
            f"/api/v1/drafts/{ver_id}/readiness",
            headers=gk2,
            json={
                "gateId": f"{cid}-g2",
                "state": "BLOCKED",
                "issueType": "MECHANICAL_FAILURE",
            },
        )
        assert r_blk.status_code == 200, r_blk.text
        replan_run_id = r_blk.json()["replanRunId"]
        assert replan_run_id is not None

        replan_run = client.get(f"/api/v1/runs/{replan_run_id}", headers=coord).json()
        assert replan_run["triggerType"] == "GATE_BLOCKED"
        replan_ver = replan_run["draftVersionId"]
        assert replan_ver is not None
        replan_draft = client.get(f"/api/v1/drafts/{replan_ver}", headers=coord).json()
        assert {a["gateId"] for a in replan_draft["allocations"]} == {f"{cid}-g1", f"{cid}-g2"}
        g1_slot0 = next(
            a
            for a in replan_draft["allocations"]
            if a["gateId"] == f"{cid}-g1" and a["slotStart"] == slot0
        )
        assert g1_slot0["isLocked"] is True
        assert g1_slot0["openingPct"] == 30

        # 3. Approve replan -> g2 MUST be excluded from readiness; g1 READY -> FINAL & PUBLISHED
        r_re_app = client.post(
            f"/api/v1/drafts/{replan_ver}/approve",
            headers=coord,
            json={
                "expectedRevision": replan_draft["currentRevision"],
                "candidateHash": replan_draft["candidateHash"],
            },
        )
        assert r_re_app.status_code == 200
        assert [g["gateId"] for g in r_re_app.json()["readiness"]] == [f"{cid}-g1"]

        r_fin = client.post(
            f"/api/v1/drafts/{replan_ver}/readiness",
            headers=gk1,
            json={"gateId": f"{cid}-g1", "state": "READY"},
        )
        assert r_fin.status_code == 200
        assert r_fin.json()["finalized"] is True
        assert r_fin.json()["published"] is True
        assert r_fin.json()["draft"]["planStatus"] == "FINAL"
