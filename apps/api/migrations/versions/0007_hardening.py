"""0007 hardening: generic idempotency_keys and isolated sandbox_sessions (T-12)

Revision ID: 0007_hardening
Revises: 0006_run_events_and_snapshots
Create Date: 2026-12-24 21:20:00+08:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_hardening"
down_revision: str | Sequence[str] | None = "0006_run_events_and_snapshots"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "idempotency_keys",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("isolation_session_id", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "actor_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("request_hash", sa.Text(), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=False),
        sa.Column("response_body_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "corridor_id",
            "mode",
            "isolation_session_id",
            "actor_id",
            "action",
            "idempotency_key",
            name="uq_idempotency_keys_scope",
        ),
        sa.CheckConstraint(
            "mode IN ('OPERATIONAL', 'DEMO', 'SANDBOX')",
            name="ck_idempotency_keys_mode",
        ),
        sa.CheckConstraint(
            "(mode = 'OPERATIONAL') = (isolation_session_id = '')",
            name="ck_idempotency_keys_isolation_mode",
        ),
        sa.CheckConstraint(
            "expires_at > created_at",
            name="ck_idempotency_keys_expiry_order",
        ),
    )
    op.create_index("ix_idempotency_keys_expires_at", "idempotency_keys", ["expires_at"])

    op.create_table(
        "sandbox_sessions",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "auth_session_id",
            sa.Text(),
            sa.ForeignKey("auth_sessions.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("scenario_key", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="ACTIVE"),
        sa.Column("reset_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("last_reset_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("id <> ''", name="ck_sandbox_sessions_id_nonempty"),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'CLOSED')",
            name="ck_sandbox_sessions_status",
        ),
        sa.CheckConstraint("reset_count >= 0", name="ck_sandbox_sessions_reset_count_nonneg"),
        sa.CheckConstraint(
            "expires_at > created_at",
            name="ck_sandbox_sessions_expiry_order",
        ),
    )
    op.create_index(
        "ix_sandbox_sessions_user_status",
        "sandbox_sessions",
        ["user_id", "status"],
    )
    op.create_index(
        "ix_sandbox_sessions_corridor_status",
        "sandbox_sessions",
        ["corridor_id", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_sandbox_sessions_corridor_status", table_name="sandbox_sessions")
    op.drop_index("ix_sandbox_sessions_user_status", table_name="sandbox_sessions")
    op.drop_table("sandbox_sessions")

    op.drop_index("ix_idempotency_keys_expires_at", table_name="idempotency_keys")
    op.drop_table("idempotency_keys")
