"""0004 guard direct delete on schedule_revisions and approval fields on DRAFT/REJECTED

Revision ID: 0004_rev_delete_draft_guard
Revises: 0003_schema_hardening_a1
Create Date: 2026-12-16 21:16:00+08:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_rev_delete_draft_guard"
down_revision: str | Sequence[str] | None = "0003_schema_hardening_a1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Catatan B: block direct DELETE on schedule_revisions while allowing ON DELETE CASCADE
    # when the parent schedule_versions row has already been deleted in the same statement.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_schedule_revisions_direct_delete()
        RETURNS TRIGGER AS $$
        BEGIN
            IF EXISTS (
                SELECT 1
                  FROM schedule_versions
                 WHERE id = OLD.version_id
            ) THEN
                RAISE EXCEPTION
                    'schedule_revisions is immutable; direct DELETE is prohibited';
            END IF;
            RETURN OLD;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_schedule_revisions_no_direct_delete
        BEFORE DELETE ON schedule_revisions
        FOR EACH ROW
        EXECUTE FUNCTION prevent_schedule_revisions_direct_delete();
        """
    )

    # Catatan C: DRAFT and REJECTED versions must not carry stale approval metadata.
    op.execute(
        """
        UPDATE schedule_versions
           SET approved_revision = NULL,
               approved_candidate_hash = NULL
         WHERE status IN ('DRAFT', 'REJECTED')
           AND (approved_revision IS NOT NULL OR approved_candidate_hash IS NOT NULL);
        """
    )
    op.create_check_constraint(
        "ck_schedule_versions_draft_no_approval",
        "schedule_versions",
        "status NOT IN ('DRAFT', 'REJECTED') "
        "OR (approved_revision IS NULL AND approved_candidate_hash IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_schedule_versions_draft_no_approval",
        "schedule_versions",
        type_="check",
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_schedule_revisions_no_direct_delete ON schedule_revisions;"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_schedule_revisions_direct_delete();")
