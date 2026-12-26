"""Tes migrasi, seed idempotent, constraint integritas, dan isolasi pada Postgres dev kosong."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from migrations.seeds.demo_hujan_hulu import CORRIDOR_ID, seed_demo_hujan_hulu
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, InternalError, ProgrammingError

from subakti_api.config import settings

API_ROOT = Path(__file__).resolve().parents[2]
DATABASE_URL = os.getenv("DATABASE_URL") or settings.database_url


@pytest.fixture(scope="module")
def db_engine():
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    # Reset skema ke kosong lalu jalankan alembic upgrade head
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
    yield engine
    engine.dispose()


def test_seed_is_idempotent_on_double_run(db_engine) -> None:
    with db_engine.begin() as conn:
        seed_demo_hujan_hulu(conn)
    with db_engine.begin() as conn:
        seed_demo_hujan_hulu(conn)

    with db_engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM corridors")).scalar_one() == 1
        assert conn.execute(text("SELECT count(*) FROM zones")).scalar_one() == 5
        assert conn.execute(text("SELECT count(*) FROM gates")).scalar_one() == 4
        assert conn.execute(text("SELECT count(*) FROM parcels")).scalar_one() == 6
        assert conn.execute(text("SELECT count(*) FROM economic_clusters")).scalar_one() == 2
        pub = conn.execute(
            text(
                "SELECT publication_state, public_payload_projection_json->>'source' "
                "FROM corridor_publications WHERE corridor_id = :cid AND mode = 'DEMO'"
            ),
            {"cid": CORRIDOR_ID},
        ).one()
        assert pub == ("PUBLISHED", "SYNTHETIC_DEMO_FIXTURE")


def test_rejects_cross_corridor_gate(db_engine) -> None:
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO corridors (id, name, public_slug) "
                "VALUES ('cor-other', 'Koridor Lain', 'koridor-lain') ON CONFLICT DO NOTHING"
            )
        )
        conn.execute(
            text(
                "INSERT INTO zones (id, corridor_id, name, zone_type) "
                "VALUES ('z-other', 'cor-other', 'Zona Lain', 'MAIN_CHANNEL') "
                "ON CONFLICT DO NOTHING"
            )
        )

    with pytest.raises(IntegrityError):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO gates (id, corridor_id, name, from_zone_id, to_zone_id) "
                    "VALUES ('T-BAD', :cid, 'Pintu Lintas', 'z-other', 'hilir')"
                ),
                {"cid": CORRIDOR_ID},
            )


def test_rejects_weather_null_without_missing_reason(db_engine) -> None:
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO weather_snapshots "
                "(id, corridor_id, source, fetched_at, freshness, completeness) "
                "VALUES ('wx-test-1', :cid, 'OPEN_METEO', now(), 'FRESH', 'PARTIAL') "
                "ON CONFLICT DO NOTHING"
            ),
            {"cid": CORRIDOR_ID},
        )

    with pytest.raises(IntegrityError):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO weather_snapshot_slots "
                    "(weather_snapshot_id, location_role, slot_start, slot_end, "
                    "precipitation_mm, missing_reason) "
                    "VALUES ('wx-test-1', 'UPSTREAM', '2026-12-15T16:00:00+08:00', "
                    "'2026-12-15T17:00:00+08:00', NULL, NULL)"
                )
            )


def test_rejects_duplicate_draft_and_invalid_revision_approval(db_engine) -> None:
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (id, role, allowed_corridor_ids) "
                "VALUES ('usr-coord-1', 'COORDINATOR', ARRAY['cor-tukad-badung']) "
                "ON CONFLICT DO NOTHING"
            )
        )
        conn.execute(
            text(
                "INSERT INTO agent_runs "
                "(id, corridor_id, mode, isolation_session_id, trigger_type, input_snapshot_id, "
                "status, tool_calls, solver_attempts) "
                "VALUES ('run-q15', :cid, 'DEMO', 'demo-test-1', 'COMMAND', 'snap-1', "
                "'AWAITING_DECISION', 7, 1) "
                "ON CONFLICT DO NOTHING"
            ),
            {"cid": CORRIDOR_ID},
        )
        conn.execute(
            text(
                "INSERT INTO schedule_versions "
                "(id, corridor_id, run_id, draft_key, version_number, current_revision, "
                "mode, isolation_session_id, status) "
                "VALUES ('ver-1', :cid, 'run-q15', 'dk-1', 1, 1, 'DEMO', 'demo-test-1', 'DRAFT') "
                "ON CONFLICT DO NOTHING"
            ),
            {"cid": CORRIDOR_ID},
        )
        conn.execute(
            text(
                "INSERT INTO schedule_revisions "
                "(version_id, revision, input_snapshot_hash, solver_status, candidate_hash, "
                "validation_status, validator_version) "
                "VALUES ('ver-1', 1, 'sha256:in', 'FEASIBLE', 'sha256:cand-bad', 'INVALID', 'v1') "
                "ON CONFLICT DO NOTHING"
            )
        )

    # Q15: duplicate (run_id, draft_key) rejected
    with pytest.raises(IntegrityError):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO schedule_versions "
                    "(id, corridor_id, run_id, draft_key, version_number, current_revision, "
                    "mode, isolation_session_id, status) "
                    "VALUES ('ver-dup', :cid, 'run-q15', 'dk-1', 2, 1, 'DEMO', 'demo-test-1', "
                    "'DRAFT')"
                ),
                {"cid": CORRIDOR_ID},
            )

    # Q06: approving an INVALID revision rejected by trigger
    with pytest.raises((InternalError, ProgrammingError, IntegrityError)):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE schedule_versions "
                    "SET status = 'APPROVED_PENDING_READINESS', "
                    "approved_revision = 1, "
                    "approved_candidate_hash = 'sha256:cand-bad', "
                    "approved_by = 'usr-coord-1' "
                    "WHERE id = 'ver-1'"
                )
            )


def test_audit_events_is_append_only(db_engine) -> None:
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO audit_events "
                "(id, corridor_id, mode, isolation_session_id, actor_role, action, target_type, "
                "target_id, outcome, correlation_id) "
                "VALUES ('aud-1', :cid, 'DEMO', 'demo-test-1', 'COORDINATOR', 'TEST_ACTION', "
                "'CORRIDOR', :cid, 'SUCCESS', 'corr-1') "
                "ON CONFLICT DO NOTHING"
            ),
            {"cid": CORRIDOR_ID},
        )

    with pytest.raises((InternalError, ProgrammingError)):
        with db_engine.begin() as conn:
            conn.execute(text("UPDATE audit_events SET outcome = 'TAMPERED' WHERE id = 'aud-1'"))

    with pytest.raises((InternalError, ProgrammingError)):
        with db_engine.begin() as conn:
            conn.execute(text("DELETE FROM audit_events WHERE id = 'aud-1'"))


def test_sandbox_reset_does_not_affect_operational_publication(db_engine) -> None:
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO corridor_publications "
                "(id, corridor_id, mode, isolation_session_id, publication_state, "
                "public_payload_projection_json) "
                "VALUES "
                "('pub-ops-1', :cid, 'OPERATIONAL', '', 'PUBLISHED', '{\"v\": 1}'::jsonb), "
                "('pub-sbx-1', :cid, 'SANDBOX', 'sbx-99', 'PUBLISHED', '{\"v\": 99}'::jsonb) "
                "ON CONFLICT (corridor_id, mode, isolation_session_id) DO NOTHING"
            ),
            {"cid": CORRIDOR_ID},
        )
        # Simulate sandbox reset
        conn.execute(
            text(
                "DELETE FROM corridor_publications "
                "WHERE mode = 'SANDBOX' AND isolation_session_id = 'sbx-99'"
            )
        )

    with db_engine.connect() as conn:
        ops = conn.execute(
            text(
                "SELECT public_payload_projection_json->>'v' "
                "FROM corridor_publications "
                "WHERE corridor_id = :cid AND mode = 'OPERATIONAL' AND isolation_session_id = ''"
            ),
            {"cid": CORRIDOR_ID},
        ).scalar_one()
        assert ops == "1"


def test_isolation_session_mode_check_enforced(db_engine) -> None:
    # DEMO without isolation_session_id rejected
    with pytest.raises(IntegrityError):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO agent_runs "
                    "(id, corridor_id, mode, isolation_session_id, trigger_type, "
                    "input_snapshot_id, status) "
                    "VALUES ('run-bad-demo', :cid, 'DEMO', '', 'COMMAND', 'snap-x', 'QUEUED')"
                ),
                {"cid": CORRIDOR_ID},
            )

    # OPERATIONAL with non-empty isolation_session_id rejected
    with pytest.raises(IntegrityError):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO agent_runs "
                    "(id, corridor_id, mode, isolation_session_id, trigger_type, "
                    "input_snapshot_id, status) "
                    "VALUES ('run-bad-ops', :cid, 'OPERATIONAL', 'unexpected', "
                    "'COMMAND', 'snap-x', 'QUEUED')"
                ),
                {"cid": CORRIDOR_ID},
            )


def test_schedule_revisions_immutable_and_stale_approval_rejected(db_engine) -> None:
    # 1. UPDATE on schedule_revisions must be rejected by trigger
    with pytest.raises((InternalError, ProgrammingError)):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE schedule_revisions "
                    "SET validation_status = 'VALID' "
                    "WHERE version_id = 'ver-1' AND revision = 1"
                )
            )

    # 2. Approving stale revision (approved_revision != current_revision) rejected (Kasus D)
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO schedule_versions "
                "(id, corridor_id, run_id, draft_key, version_number, current_revision, "
                "mode, isolation_session_id, status) "
                "VALUES ('ver-stale', :cid, 'run-q15', 'dk-stale', 3, 2, 'DEMO', "
                "'demo-test-1', 'DRAFT') "
                "ON CONFLICT DO NOTHING"
            ),
            {"cid": CORRIDOR_ID},
        )
        conn.execute(
            text(
                "INSERT INTO schedule_revisions "
                "(version_id, revision, input_snapshot_hash, solver_status, candidate_hash, "
                "validation_status, validator_version) "
                "VALUES "
                "('ver-stale', 1, 'sha256:in', 'OPTIMAL', 'sha256:rev1', 'VALID', 'v1'), "
                "('ver-stale', 2, 'sha256:in', 'OPTIMAL', 'sha256:rev2', 'VALID', 'v1') "
                "ON CONFLICT DO NOTHING"
            )
        )

    with pytest.raises((InternalError, ProgrammingError, IntegrityError)):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE schedule_versions "
                    "SET status = 'APPROVED_PENDING_READINESS', "
                    "approved_revision = 1, "
                    "approved_candidate_hash = 'sha256:rev1', "
                    "approved_by = 'usr-coord-1' "
                    "WHERE id = 'ver-stale'"
                )
            )

    # 3. Direct DELETE on schedule_revisions rejected (Catatan B)
    with pytest.raises((InternalError, ProgrammingError)):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "DELETE FROM schedule_revisions "
                    "WHERE version_id = 'ver-stale' AND revision = 1"
                )
            )

    # 4. DRAFT with non-null approved_revision/hash rejected (Catatan C)
    with pytest.raises(IntegrityError):
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE schedule_versions "
                    "SET approved_revision = 2, approved_candidate_hash = 'sha256:bogus' "
                    "WHERE id = 'ver-stale'"
                )
            )

    # 5. CASCADE DELETE via parent schedule_versions still succeeds (Catatan B)
    with db_engine.begin() as conn:
        conn.execute(text("DELETE FROM schedule_versions WHERE id = 'ver-stale'"))
    with db_engine.connect() as conn:
        remaining = conn.execute(
            text("SELECT count(*) FROM schedule_revisions WHERE version_id = 'ver-stale'")
        ).scalar_one()
        assert remaining == 0
