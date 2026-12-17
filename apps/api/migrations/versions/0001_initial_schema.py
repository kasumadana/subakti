"""0001 initial vertical slice schema (BE-01/BE-02)

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-16 15:45:00+08:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. corridors
    op.create_table(
        "corridors",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("public_slug", sa.Text(), nullable=False, unique=True),
        sa.Column("timezone", sa.Text(), nullable=False, server_default="Asia/Makassar"),
        sa.Column("alert_status", sa.Text(), nullable=False, server_default="NORMAL"),
        sa.Column("alert_source", sa.Text(), nullable=False, server_default="SYNTHETIC_DEMO"),
        sa.Column("master_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("origin", sa.Text(), nullable=False, server_default="SYNTHETIC_DEMO"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("master_version >= 1", name="ck_corridors_master_version_pos"),
    )

    # 2. zones
    op.create_table(
        "zones",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("zone_type", sa.Text(), nullable=False),
        sa.Column("safe_capacity", sa.Numeric(12, 4), nullable=True),
        sa.Column("capacity_unit", sa.Text(), nullable=True),
        sa.Column("unit_basis", sa.Text(), nullable=False, server_default="SYNTHETIC_MODEL"),
        sa.Column("base_flow", sa.Numeric(12, 4), nullable=True),
        sa.Column("retention_volume", sa.Numeric(14, 4), nullable=True),
        sa.Column("initial_volume", sa.Numeric(14, 4), nullable=True),
        sa.Column("release_limit", sa.Numeric(12, 4), nullable=True),
        sa.Column("geometry_geojson", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("geometry_source", sa.Text(), nullable=False, server_default="NONE"),
        sa.Column("origin", sa.Text(), nullable=False, server_default="SYNTHETIC_DEMO"),
        sa.UniqueConstraint("corridor_id", "id", name="uq_zones_corridor_id_id"),
        sa.CheckConstraint(
            "safe_capacity IS NULL OR safe_capacity > 0",
            name="ck_zones_safe_capacity_positive",
        ),
        sa.CheckConstraint(
            "retention_volume IS NULL OR retention_volume > 0",
            name="ck_zones_retention_volume_positive",
        ),
        sa.CheckConstraint(
            "unit_basis IN ('SYNTHETIC_MODEL', 'PHYSICAL_CALIBRATED')",
            name="ck_zones_unit_basis",
        ),
    )

    # 3. gates (composite FKs enforce both endpoints belong to the same corridor)
    op.create_table(
        "gates",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("from_zone_id", sa.Text(), nullable=False),
        sa.Column("to_zone_id", sa.Text(), nullable=False),
        sa.Column("max_discharge", sa.Numeric(12, 4), nullable=True),
        sa.Column("actual_opening_pct", sa.Integer(), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("condition", sa.Text(), nullable=False, server_default="OPERATIONAL"),
        sa.Column("origin", sa.Text(), nullable=False, server_default="SYNTHETIC_DEMO"),
        sa.UniqueConstraint("corridor_id", "id", name="uq_gates_corridor_id_id"),
        sa.ForeignKeyConstraint(
            ["corridor_id", "from_zone_id"],
            ["zones.corridor_id", "zones.id"],
            name="fk_gates_from_zone_same_corridor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["corridor_id", "to_zone_id"],
            ["zones.corridor_id", "zones.id"],
            name="fk_gates_to_zone_same_corridor",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("from_zone_id <> to_zone_id", name="ck_gates_distinct_zones"),
        sa.CheckConstraint(
            "actual_opening_pct IS NULL OR (actual_opening_pct BETWEEN 0 AND 100)",
            name="ck_gates_actual_opening_range",
        ),
        sa.CheckConstraint(
            "condition IN ('OPERATIONAL', 'BLOCKED', 'MAINTENANCE')",
            name="ck_gates_condition",
        ),
    )

    # 4. users (COORDINATOR | GATEKEEPER only; SYSTEM_AGENT removed per D01)
    op.create_table(
        "users",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("external_auth_id", sa.Text(), nullable=True, unique=True),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column(
            "allowed_corridor_ids",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        sa.Column(
            "assigned_gate_id",
            sa.Text(),
            sa.ForeignKey("gates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("role IN ('COORDINATOR', 'GATEKEEPER')", name="ck_users_role"),
    )

    # 5. parcels
    op.create_table(
        "parcels",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("supply_gate_id", sa.Text(), nullable=False),
        sa.Column("zone_id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("area_ha", sa.Numeric(12, 4), nullable=True),
        sa.Column("phase", sa.Text(), nullable=False),
        sa.Column("min_demand", sa.Numeric(12, 4), nullable=True),
        sa.Column("max_demand", sa.Numeric(12, 4), nullable=True),
        sa.Column("demand_unit", sa.Text(), nullable=True),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("origin", sa.Text(), nullable=False, server_default="SYNTHETIC_DEMO"),
        sa.ForeignKeyConstraint(
            ["corridor_id", "supply_gate_id"],
            ["gates.corridor_id", "gates.id"],
            name="fk_parcels_supply_gate_same_corridor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["corridor_id", "zone_id"],
            ["zones.corridor_id", "zones.id"],
            name="fk_parcels_zone_same_corridor",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("area_ha IS NULL OR area_ha > 0", name="ck_parcels_area_positive"),
        sa.CheckConstraint(
            "min_demand IS NULL OR max_demand IS NULL OR max_demand >= min_demand",
            name="ck_parcels_demand_bounds",
        ),
    )

    # 6. economic_clusters
    op.create_table(
        "economic_clusters",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("zone_id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("unit_count", sa.Integer(), nullable=False),
        sa.Column("overlap_status", sa.Text(), nullable=False, server_default="UNKNOWN"),
        sa.Column("exposure_threshold_pct", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("method", sa.Text(), nullable=False, server_default="UNIQUE_UNITS_AT_LEAST_ONCE"),
        sa.Column("source", sa.Text(), nullable=False, server_default="SYNTHETIC_DEMO"),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("origin", sa.Text(), nullable=False, server_default="SYNTHETIC_DEMO"),
        sa.ForeignKeyConstraint(
            ["corridor_id", "zone_id"],
            ["zones.corridor_id", "zones.id"],
            name="fk_clusters_zone_same_corridor",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("unit_count >= 0", name="ck_clusters_unit_count_nonneg"),
        sa.CheckConstraint(
            "overlap_status IN ('DISJOINT_VERIFIED', 'UNKNOWN')",
            name="ck_clusters_overlap_status",
        ),
    )

    # 7. weather_snapshots (header)
    op.create_table(
        "weather_snapshots",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("source_variable", sa.Text(), nullable=False, server_default="precipitation"),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("freshness", sa.Text(), nullable=False),
        sa.Column("completeness", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "freshness IN ('FRESH', 'STALE', 'UNKNOWN')", name="ck_weather_freshness"
        ),
        sa.CheckConstraint(
            "completeness IN ('COMPLETE', 'PARTIAL', 'MISSING')",
            name="ck_weather_completeness",
        ),
    )

    # 8. weather_snapshot_slots (detail)
    op.create_table(
        "weather_snapshot_slots",
        sa.Column(
            "weather_snapshot_id",
            sa.Text(),
            sa.ForeignKey("weather_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("location_role", sa.Text(), nullable=False),
        sa.Column("slot_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("slot_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("precipitation_mm", sa.Numeric(10, 3), nullable=True),
        sa.Column("missing_reason", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint(
            "weather_snapshot_id",
            "location_role",
            "slot_start",
            name="pk_weather_snapshot_slots",
        ),
        sa.CheckConstraint("slot_end > slot_start", name="ck_weather_slot_order"),
        sa.CheckConstraint(
            "location_role IN ('UPSTREAM', 'DOWNSTREAM')",
            name="ck_weather_location_role",
        ),
        sa.CheckConstraint(
            "(precipitation_mm IS NULL) = (missing_reason IS NOT NULL)",
            name="ck_weather_null_requires_reason",
        ),
    )

    # 9. agent_runs
    op.create_table(
        "agent_runs",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("isolation_session_id", sa.Text(), nullable=True),
        sa.Column("trigger_type", sa.Text(), nullable=False),
        sa.Column("input_snapshot_id", sa.Text(), nullable=False),
        sa.Column(
            "parent_run_id",
            sa.Text(),
            sa.ForeignKey("agent_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("tool_calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("solver_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ortools_version", sa.Text(), nullable=True),
        sa.Column("solver_params_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("num_workers", sa.Integer(), nullable=True),
        sa.Column("time_limit_sec", sa.Numeric(8, 2), nullable=True),
        sa.Column("random_seed", sa.Integer(), nullable=True),
        sa.Column("tool_schema_version", sa.Text(), nullable=True),
        sa.Column("llm_provider", sa.Text(), nullable=True),
        sa.Column("llm_model", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("mode IN ('OPERATIONAL', 'DEMO', 'SANDBOX')", name="ck_runs_mode"),
        sa.CheckConstraint("tool_calls BETWEEN 0 AND 10", name="ck_runs_tool_calls_budget"),
        sa.CheckConstraint(
            "solver_attempts BETWEEN 0 AND 3", name="ck_runs_solver_attempts_budget"
        ),
    )

    # 10. schedule_versions
    op.create_table(
        "schedule_versions",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "run_id",
            sa.Text(),
            sa.ForeignKey("agent_runs.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("draft_key", sa.Text(), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("current_revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("isolation_session_id", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("approved_revision", sa.Integer(), nullable=True),
        sa.Column("approved_candidate_hash", sa.Text(), nullable=True),
        sa.Column(
            "approved_by",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "superseded_by_version_id",
            sa.Text(),
            sa.ForeignKey("schedule_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("run_id", "draft_key", name="uq_schedule_versions_run_draft_key"),
        sa.CheckConstraint(
            "mode IN ('OPERATIONAL', 'DEMO', 'SANDBOX')", name="ck_schedule_versions_mode"
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'REJECTED', 'APPROVED_PENDING_READINESS', 'FINAL', 'SUPERSEDED')",
            name="ck_schedule_versions_status",
        ),
    )

    # 11. schedule_revisions (immutable revision records)
    op.create_table(
        "schedule_revisions",
        sa.Column(
            "version_id",
            sa.Text(),
            sa.ForeignKey("schedule_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("input_snapshot_hash", sa.Text(), nullable=False),
        sa.Column("solver_status", sa.Text(), nullable=False),
        sa.Column("candidate_hash", sa.Text(), nullable=False),
        sa.Column("validation_status", sa.Text(), nullable=False),
        sa.Column("validator_version", sa.Text(), nullable=False),
        sa.Column(
            "violations_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("impact_metrics_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("metric_definition_version", sa.Text(), nullable=True),
        sa.Column("baseline_ref", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("version_id", "revision", name="pk_schedule_revisions"),
        sa.CheckConstraint(
            "solver_status IN ('OPTIMAL', 'FEASIBLE', 'INFEASIBLE', 'MODEL_INVALID', 'UNKNOWN')",
            name="ck_revisions_solver_status",
        ),
        sa.CheckConstraint(
            "validation_status IN ('PENDING', 'VALID', 'INVALID', 'UNAVAILABLE')",
            name="ck_revisions_validation_status",
        ),
    )

    # Q06 guard trigger: approval requires a VALID revision with matching candidate_hash
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_schedule_approval_valid()
        RETURNS TRIGGER AS $$
        DECLARE
            rev_status TEXT;
            rev_hash TEXT;
        BEGIN
            IF NEW.approved_revision IS NOT NULL
               OR NEW.status IN ('APPROVED_PENDING_READINESS', 'FINAL') THEN
                IF NEW.approved_revision IS NULL OR NEW.approved_candidate_hash IS NULL THEN
                    RAISE EXCEPTION
                        'Approval requires approved_revision and approved_candidate_hash';
                END IF;

                SELECT validation_status, candidate_hash
                  INTO rev_status, rev_hash
                  FROM schedule_revisions
                 WHERE version_id = NEW.id
                   AND revision = NEW.approved_revision;

                IF rev_status IS NULL THEN
                    RAISE EXCEPTION 'Referenced revision % does not exist for version %',
                        NEW.approved_revision, NEW.id;
                END IF;

                IF rev_status <> 'VALID' THEN
                    RAISE EXCEPTION 'Cannot approve revision % with validation_status=%',
                        NEW.approved_revision, rev_status;
                END IF;

                IF rev_hash <> NEW.approved_candidate_hash THEN
                    RAISE EXCEPTION 'Candidate hash mismatch on approval for version % revision %',
                        NEW.id, NEW.approved_revision;
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_schedule_versions_approval_guard
        BEFORE INSERT OR UPDATE ON schedule_versions
        FOR EACH ROW
        EXECUTE FUNCTION enforce_schedule_approval_valid();
        """
    )

    # 12. schedule_allocations (kind separates ACTUAL, BASELINE, PROPOSED, APPROVED)
    op.create_table(
        "schedule_allocations",
        sa.Column("version_id", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column(
            "gate_id",
            sa.Text(),
            sa.ForeignKey("gates.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("slot_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opening_pct", sa.Integer(), nullable=False),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("locked_by", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint(
            "version_id",
            "revision",
            "kind",
            "gate_id",
            "slot_start",
            name="pk_schedule_allocations",
        ),
        sa.ForeignKeyConstraint(
            ["version_id", "revision"],
            ["schedule_revisions.version_id", "schedule_revisions.revision"],
            name="fk_allocations_revision",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "kind IN ('ACTUAL', 'BASELINE', 'PROPOSED', 'APPROVED')",
            name="ck_allocations_kind",
        ),
        sa.CheckConstraint("opening_pct BETWEEN 0 AND 100", name="ck_allocations_opening_range"),
    )

    # 13. gate_readiness
    op.create_table(
        "gate_readiness",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "version_id",
            sa.Text(),
            sa.ForeignKey("schedule_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("approved_revision", sa.Integer(), nullable=False),
        sa.Column(
            "gate_id",
            sa.Text(),
            sa.ForeignKey("gates.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "reported_by",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("issue_type", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "reported_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("is_effective", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.CheckConstraint(
            "state IN ('PENDING', 'READY', 'BLOCKED')", name="ck_gate_readiness_state"
        ),
    )

    op.create_index(
        "uq_gate_readiness_effective",
        "gate_readiness",
        ["version_id", "approved_revision", "gate_id"],
        unique=True,
        postgresql_where=sa.text("is_effective = true"),
    )

    # 14. audit_events (append-only enforced via DB trigger)
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("isolation_session_id", sa.Text(), nullable=True),
        sa.Column("actor_id", sa.Text(), nullable=True),
        sa.Column("actor_role", sa.Text(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("target_type", sa.Text(), nullable=False),
        sa.Column("target_id", sa.Text(), nullable=False),
        sa.Column("before_ref", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after_ref", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("correlation_id", sa.Text(), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("mode IN ('OPERATIONAL', 'DEMO', 'SANDBOX')", name="ck_audit_mode"),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_audit_events_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'audit_events is append-only; % is prohibited', TG_OP;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_audit_events_append_only
        BEFORE UPDATE OR DELETE ON audit_events
        FOR EACH ROW
        EXECUTE FUNCTION prevent_audit_events_mutation();
        """
    )

    # 15. corridor_publications (atomic active pointer per corridor/mode/session)
    op.create_table(
        "corridor_publications",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "corridor_id",
            sa.Text(),
            sa.ForeignKey("corridors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("isolation_session_id", sa.Text(), nullable=False, server_default=""),
        sa.Column("publication_state", sa.Text(), nullable=False, server_default="PUBLISHED"),
        sa.Column(
            "active_version_id",
            sa.Text(),
            sa.ForeignKey("schedule_versions.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "public_payload_projection_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "corridor_id",
            "mode",
            "isolation_session_id",
            name="uq_corridor_publications_scope",
        ),
        sa.CheckConstraint(
            "mode IN ('OPERATIONAL', 'DEMO', 'SANDBOX')", name="ck_publications_mode"
        ),
        sa.CheckConstraint(
            "publication_state IN ('PUBLISHED', 'UNPUBLISHED')",
            name="ck_publications_state",
        ),
    )

    # Query-driven indexes
    op.create_index("ix_zones_corridor", "zones", ["corridor_id"])
    op.create_index("ix_gates_corridor", "gates", ["corridor_id"])
    op.create_index("ix_parcels_corridor", "parcels", ["corridor_id"])
    op.create_index("ix_clusters_corridor", "economic_clusters", ["corridor_id"])
    op.create_index("ix_runs_corridor_created", "agent_runs", ["corridor_id", "created_at"])
    op.create_index("ix_audit_corridor_occurred", "audit_events", ["corridor_id", "occurred_at"])


def downgrade() -> None:
    op.drop_index("ix_audit_corridor_occurred", table_name="audit_events")
    op.drop_index("ix_runs_corridor_created", table_name="agent_runs")
    op.drop_index("ix_clusters_corridor", table_name="economic_clusters")
    op.drop_index("ix_parcels_corridor", table_name="parcels")
    op.drop_index("ix_gates_corridor", table_name="gates")
    op.drop_index("ix_zones_corridor", table_name="zones")

    op.drop_table("corridor_publications")

    op.execute("DROP TRIGGER IF EXISTS trg_audit_events_append_only ON audit_events;")
    op.execute("DROP FUNCTION IF EXISTS prevent_audit_events_mutation();")
    op.drop_table("audit_events")

    op.drop_index("uq_gate_readiness_effective", table_name="gate_readiness")
    op.drop_table("gate_readiness")
    op.drop_table("schedule_allocations")

    op.execute("DROP TRIGGER IF EXISTS trg_schedule_versions_approval_guard ON schedule_versions;")
    op.execute("DROP FUNCTION IF EXISTS enforce_schedule_approval_valid();")
    op.drop_table("schedule_revisions")
    op.drop_table("schedule_versions")

    op.drop_table("agent_runs")
    op.drop_table("weather_snapshot_slots")
    op.drop_table("weather_snapshots")
    op.drop_table("economic_clusters")
    op.drop_table("parcels")
    op.drop_table("users")
    op.drop_table("gates")
    op.drop_table("zones")
    op.drop_table("corridors")
