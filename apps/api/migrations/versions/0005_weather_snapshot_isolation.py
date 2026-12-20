"""0005 isolate weather_snapshots by mode and isolation_session_id

Revision ID: 0005_weather_snapshot_isolation
Revises: 0004_rev_delete_draft_guard
Create Date: 2026-12-21 00:20:00+08:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_weather_snapshot_isolation"
down_revision: str | Sequence[str] | None = "0004_rev_delete_draft_guard"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ISOLATION_CHECK_EXPR = "(mode = 'OPERATIONAL') = (isolation_session_id = '')"


def upgrade() -> None:
    op.add_column(
        "weather_snapshots",
        sa.Column("mode", sa.Text(), nullable=False, server_default="OPERATIONAL"),
    )
    op.add_column(
        "weather_snapshots",
        sa.Column("isolation_session_id", sa.Text(), nullable=False, server_default=""),
    )

    op.execute(
        """
        UPDATE weather_snapshots
           SET mode = 'DEMO',
               isolation_session_id = 'demo-baseline'
         WHERE source = 'SYNTHETIC_FIXTURE';
        """
    )

    op.create_check_constraint(
        "ck_weather_snapshots_mode",
        "weather_snapshots",
        "mode IN ('OPERATIONAL', 'DEMO', 'SANDBOX')",
    )
    op.create_check_constraint(
        "ck_weather_snapshots_isolation_mode",
        "weather_snapshots",
        ISOLATION_CHECK_EXPR,
    )
    op.create_index(
        "ix_weather_snapshots_scope",
        "weather_snapshots",
        ["corridor_id", "mode", "isolation_session_id", "fetched_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_weather_snapshots_scope", table_name="weather_snapshots")
    op.drop_constraint(
        "ck_weather_snapshots_isolation_mode",
        "weather_snapshots",
        type_="check",
    )
    op.drop_constraint(
        "ck_weather_snapshots_mode",
        "weather_snapshots",
        type_="check",
    )
    op.drop_column("weather_snapshots", "isolation_session_id")
    op.drop_column("weather_snapshots", "mode")
