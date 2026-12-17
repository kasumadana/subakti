"""0003 schema hardening from A1 review (isolation, immutability, current_revision)

Revision ID: 0003_schema_hardening_a1
Revises: 0002_auth_sessions
Create Date: 2026-12-16 20:52:00+08:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_schema_hardening_a1"
down_revision: str | Sequence[str] | None = "0002_auth_sessions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ISOLATION_CHECK_EXPR = "(mode = 'OPERATIONAL') = (isolation_session_id = '')"


def upgrade() -> None:
    # 1. Standardize isolation_session_id to NOT NULL DEFAULT '' + mode consistency CHECK
    op.execute(
        """
        UPDATE corridor_publications
           SET isolation_session_id = 'demo-baseline'
         WHERE mode = 'DEMO' AND isolation_session_id = '';
        """
    )

    for table in ("agent_runs", "schedule_versions", "audit_events"):
        if table == "audit_events":
            op.execute("ALTER TABLE audit_events DISABLE TRIGGER trg_audit_events_append_only;")
        op.execute(
            f"""
            UPDATE {table}
               SET isolation_session_id = CASE
                   WHEN mode = 'OPERATIONAL' THEN ''
                   ELSE COALESCE(NULLIF(isolation_session_id, ''), 'legacy-isolated')
               END
             WHERE isolation_session_id IS NULL
                OR (mode <> 'OPERATIONAL' AND isolation_session_id = '')
                OR (mode = 'OPERATIONAL' AND isolation_session_id <> '');
            """
        )
        if table == "audit_events":
            op.execute("ALTER TABLE audit_events ENABLE TRIGGER trg_audit_events_append_only;")
        op.alter_column(
            table,
            "isolation_session_id",
            existing_type=sa.Text(),
            nullable=False,
            server_default="",
        )
        op.create_check_constraint(
            f"ck_{table}_isolation_mode",
            table,
            ISOLATION_CHECK_EXPR,
        )

    for table in ("auth_sessions", "corridor_publications"):
        op.create_check_constraint(
            f"ck_{table}_isolation_mode",
            table,
            ISOLATION_CHECK_EXPR,
        )

    # 2. Enforce schedule_revisions immutability (block UPDATE; allow CASCADE DELETE)
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_schedule_revisions_update()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'schedule_revisions is immutable; UPDATE is prohibited';
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_schedule_revisions_immutable
        BEFORE UPDATE ON schedule_revisions
        FOR EACH ROW
        EXECUTE FUNCTION prevent_schedule_revisions_update();
        """
    )

    # 3. Tighten approval guard: also require approved_revision = current_revision (Kasus D)
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_schedule_approval_valid()
        RETURNS TRIGGER AS $$
        DECLARE
            rev_status TEXT;
            rev_hash TEXT;
        BEGIN
            IF NEW.status IN ('APPROVED_PENDING_READINESS', 'FINAL') THEN
                IF NEW.approved_revision IS NULL OR NEW.approved_candidate_hash IS NULL THEN
                    RAISE EXCEPTION
                        'Approval requires approved_revision and approved_candidate_hash';
                END IF;

                IF NEW.approved_revision <> NEW.current_revision THEN
                    RAISE EXCEPTION
                        'Cannot approve stale revision % (current_revision is %) on version %',
                        NEW.approved_revision, NEW.current_revision, NEW.id;
                END IF;

                SELECT validation_status, candidate_hash
                  INTO rev_status, rev_hash
                  FROM schedule_revisions
                 WHERE version_id = NEW.id AND revision = NEW.approved_revision;

                IF rev_status IS NULL THEN
                    RAISE EXCEPTION 'Approved revision % does not exist for version %',
                        NEW.approved_revision, NEW.id;
                END IF;

                IF rev_status <> 'VALID' THEN
                    RAISE EXCEPTION 'Cannot approve version % revision % with validation_status=%',
                        NEW.id, NEW.approved_revision, rev_status;
                END IF;

                IF rev_hash <> NEW.approved_candidate_hash THEN
                    RAISE EXCEPTION 'Candidate hash mismatch on approval for version % revision %',
                        NEW.id, NEW.approved_revision;
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )


def downgrade() -> None:
    # Restore 0001 version of enforce_schedule_approval_valid (without current_revision check)
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_schedule_approval_valid()
        RETURNS TRIGGER AS $$
        DECLARE
            rev_status TEXT;
            rev_hash TEXT;
        BEGIN
            IF NEW.status IN ('APPROVED_PENDING_READINESS', 'FINAL') THEN
                IF NEW.approved_revision IS NULL OR NEW.approved_candidate_hash IS NULL THEN
                    RAISE EXCEPTION
                        'Approval requires approved_revision and approved_candidate_hash';
                END IF;

                SELECT validation_status, candidate_hash
                  INTO rev_status, rev_hash
                  FROM schedule_revisions
                 WHERE version_id = NEW.id AND revision = NEW.approved_revision;

                IF rev_status IS NULL THEN
                    RAISE EXCEPTION 'Approved revision % does not exist for version %',
                        NEW.approved_revision, NEW.id;
                END IF;

                IF rev_status <> 'VALID' THEN
                    RAISE EXCEPTION 'Cannot approve version % revision % with validation_status=%',
                        NEW.id, NEW.approved_revision, rev_status;
                END IF;

                IF rev_hash <> NEW.approved_candidate_hash THEN
                    RAISE EXCEPTION 'Candidate hash mismatch on approval for version % revision %',
                        NEW.id, NEW.approved_revision;
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )

    op.execute("DROP TRIGGER IF EXISTS trg_schedule_revisions_immutable ON schedule_revisions;")
    op.execute("DROP FUNCTION IF EXISTS prevent_schedule_revisions_update();")

    for table in ("corridor_publications", "auth_sessions"):
        op.drop_constraint(f"ck_{table}_isolation_mode", table, type_="check")

    for table in ("audit_events", "schedule_versions", "agent_runs"):
        op.drop_constraint(f"ck_{table}_isolation_mode", table, type_="check")
        op.alter_column(
            table,
            "isolation_session_id",
            existing_type=sa.Text(),
            nullable=True,
            server_default=None,
        )
