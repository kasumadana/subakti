"""0006 add agent_run_events, run snapshot/outcome columns, and revision rationales

Revision ID: 0006_run_events_and_snapshots
Revises: 0005_weather_snapshot_isolation
Create Date: 2026-12-21 11:30:00+08:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_run_events_and_snapshots"
down_revision: str | Sequence[str] | None = "0005_weather_snapshot_isolation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_run_events",
        sa.Column(
            "run_id",
            sa.Text(),
            sa.ForeignKey("agent_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("payload_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("run_id", "seq", name="pk_agent_run_events"),
    )

    op.add_column("agent_runs", sa.Column("instruction", sa.Text(), nullable=True))
    op.add_column("agent_runs", sa.Column("outcome", sa.Text(), nullable=True))
    op.add_column("agent_runs", sa.Column("reason", sa.Text(), nullable=True))
    op.add_column(
        "agent_runs",
        sa.Column("frozen_snapshot_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("agent_runs", sa.Column("idempotency_key", sa.Text(), nullable=True))
    op.add_column("agent_runs", sa.Column("idempotency_payload_hash", sa.Text(), nullable=True))
    op.create_index(
        "uq_agent_runs_scope_idempotency",
        "agent_runs",
        ["corridor_id", "mode", "isolation_session_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )

    op.add_column(
        "schedule_versions",
        sa.Column("approval_idempotency_key", sa.Text(), nullable=True),
    )
    op.add_column(
        "schedule_versions",
        sa.Column("approval_payload_hash", sa.Text(), nullable=True),
    )
    op.create_index(
        "uq_schedule_versions_approval_idem",
        "schedule_versions",
        ["corridor_id", "mode", "isolation_session_id", "approval_idempotency_key"],
        unique=True,
        postgresql_where=sa.text("approval_idempotency_key IS NOT NULL"),
    )

    op.add_column(
        "schedule_revisions",
        sa.Column(
            "rationales_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("schedule_revisions", "rationales_json")

    op.drop_index("uq_schedule_versions_approval_idem", table_name="schedule_versions")
    op.drop_column("schedule_versions", "approval_payload_hash")
    op.drop_column("schedule_versions", "approval_idempotency_key")

    op.drop_index("uq_agent_runs_scope_idempotency", table_name="agent_runs")
    op.drop_column("agent_runs", "idempotency_payload_hash")
    op.drop_column("agent_runs", "idempotency_key")
    op.drop_column("agent_runs", "frozen_snapshot_json")
    op.drop_column("agent_runs", "reason")
    op.drop_column("agent_runs", "outcome")
    op.drop_column("agent_runs", "instruction")

    op.drop_table("agent_run_events")
