"""Idempotent seed for demo dataset `hujan-hulu-v1` (SYNTHETIC_DEMO).

Menanamkan:
- 1 koridor (`cor-tukad-badung`, slug `tukad-badung-gajah-mada`)
- 5 zona (`hulu`, `subak`, `induk`, `retensi`, `hilir`)
- 4 pintu berarah (`T-01`..`T-04`)
- 6 petak (`P-01`..`P-06`)
- 2 klaster ekonomi (`CL-01`, `CL-02`) dengan `overlap_status = 'UNKNOWN'`
- 1 publikasi baseline `PUBLISHED` untuk rute poster QR demo (C12 Opsi B)
"""

from __future__ import annotations

import json
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

from subakti_api.auth.security import hash_password
from subakti_api.config import settings

CORRIDOR_ID = "cor-tukad-badung"
PUBLIC_SLUG = "tukad-badung-gajah-mada"

ZONES = [
    ("hulu", "Hulu Penatih", "UPSTREAM_INFLOW", 25.0, "sm"),
    ("subak", "Subak Sembung", "IRRIGATION_CHANNEL", 8.0, "sm"),
    ("induk", "Induk Renon", "MAIN_CHANNEL", 20.0, "sm"),
    ("retensi", "Kolam Retensi", "RETENTION_BASIN", None, None),
    ("hilir", "Gajah Mada", "DOWNSTREAM_DRAINAGE", 10.0, "sm"),
]

GATES = [
    ("T-01", "Sembung", "hulu", "subak", 40),
    ("T-02", "Renon", "hulu", "induk", 70),
    ("T-03", "Retensi", "induk", "retensi", 30),
    ("T-04", "Gajah Mada", "induk", "hilir", 60),
]

PARCELS = [
    ("P-01", "Tempek A", "T-01", "subak", "PERSEMAIAN"),
    ("P-02", "Tempek B", "T-01", "subak", "VEGETATIF"),
    ("P-03", "Tempek C", "T-01", "subak", "PANEN"),
    ("P-04", "Tempek D", "T-02", "induk", "VEGETATIF"),
    ("P-05", "Tempek E", "T-02", "induk", "PERSEMAIAN"),
    ("P-06", "Tempek F", "T-02", "induk", "PANEN"),
]

CLUSTERS = [
    ("CL-01", "Pertokoan Gajah Mada", "hilir", 80),
    ("CL-02", "Pasar Badung", "hilir", 60),
]

# 2 demo coordinators + 2 demo gatekeepers with distinct assigned gates (per 09-TEST-PLAN.md Q01)
DEMO_USERS = [
    (
        "usr-demo-coord-1",
        "coord-demo-1",
        "Koordinator Demo 1",
        "COORDINATOR",
        [CORRIDOR_ID],
        None,
    ),
    (
        "usr-demo-coord-2",
        "coord-demo-2",
        "Koordinator Demo 2",
        "COORDINATOR",
        [CORRIDOR_ID],
        None,
    ),
    (
        "usr-demo-gate-t01",
        "gate-t01-demo",
        "Penjaga Pintu T-01 (Sembung)",
        "GATEKEEPER",
        [CORRIDOR_ID],
        "T-01",
    ),
    (
        "usr-demo-gate-t04",
        "gate-t04-demo",
        "Penjaga Pintu T-04 (Gajah Mada)",
        "GATEKEEPER",
        [CORRIDOR_ID],
        "T-04",
    ),
]

BASELINE_PUBLIC_PROJECTION = {
    "schemaVersion": "0.3.0-draft",
    "corridor": {
        "name": "Tukad Badung — Gajah Mada",
        "publicSlug": PUBLIC_SLUG,
        "timezone": "Asia/Makassar",
    },
    "publicationState": "PUBLISHED",
    "versionNumber": 1,
    "effectiveFrom": "2026-12-15T00:00:00+08:00",
    "publishedAt": "2026-12-15T14:00:00+08:00",
    "source": "SYNTHETIC_DEMO_FIXTURE",
    "executionKind": "ILLUSTRATIVE_SEED",
    "freshness": "FRESH",
    "modelStatus": {
        "code": "ADVISORY_ONLY",
        "note": (
            "Contoh jadwal demo awal (ilustrasi fixture); bukan keluaran solver "
            "dan bukan pernyataan resmi banjir."
        ),
    },
    "geometryMode": "SCHEMATIC_ONLY",
    "schedule": [
        {
            "slotStart": f"2026-12-15T{hour:02d}:00:00+08:00",
            "slotEnd": (
                f"2026-12-15T{hour + 1:02d}:00:00+08:00"
                if hour < 23
                else "2026-12-16T00:00:00+08:00"
            ),
            "openings": (
                {"T-01": 50, "T-02": 60, "T-03": 60, "T-04": 20}
                if 15 <= hour <= 17
                else {"T-01": 40, "T-02": 70, "T-03": 30, "T-04": 60}
            ),
        }
        for hour in range(24)
    ],
    "curatedSummary": (
        "Ilustrasi awal pengalihan sementara ke kolam retensi pukul 15.00–18.00 WITA."
    ),
    "usageNotice": "Hanya untuk informasi demonstrasi operasional koridor.",
}


def seed_demo_hujan_hulu(conn: Connection) -> None:
    conn.execute(
        text(
            """
            INSERT INTO corridors (
                id, name, public_slug, timezone, alert_status, alert_source,
                master_version, origin
            )
            VALUES (
                :id, :name, :slug, 'Asia/Makassar', 'WATCH', 'SYNTHETIC_DEMO',
                1, 'SYNTHETIC_DEMO'
            )
            ON CONFLICT (id) DO UPDATE
               SET name = EXCLUDED.name,
                   public_slug = EXCLUDED.public_slug,
                   updated_at = now()
             WHERE corridors.origin = 'SYNTHETIC_DEMO'
            """
        ),
        {
            "id": CORRIDOR_ID,
            "name": "Tukad Badung — Gajah Mada",
            "slug": PUBLIC_SLUG,
        },
    )

    for zone_id, name, zone_type, safe_capacity, capacity_unit in ZONES:
        conn.execute(
            text(
                """
                INSERT INTO zones (
                    id, corridor_id, name, zone_type, safe_capacity, capacity_unit,
                    unit_basis, geometry_source, origin
                )
                VALUES (
                    :id, :corridor_id, :name, :zone_type, :safe_capacity, :capacity_unit,
                    'SYNTHETIC_MODEL', 'NONE', 'SYNTHETIC_DEMO'
                )
                ON CONFLICT (id) DO UPDATE
                   SET name = EXCLUDED.name,
                       zone_type = EXCLUDED.zone_type,
                       safe_capacity = EXCLUDED.safe_capacity,
                       capacity_unit = EXCLUDED.capacity_unit
                 WHERE zones.origin = 'SYNTHETIC_DEMO'
                """
            ),
            {
                "id": zone_id,
                "corridor_id": CORRIDOR_ID,
                "name": name,
                "zone_type": zone_type,
                "safe_capacity": safe_capacity,
                "capacity_unit": capacity_unit,
            },
        )

    for gate_id, name, from_zone, to_zone, actual_pct in GATES:
        conn.execute(
            text(
                """
                INSERT INTO gates (
                    id, corridor_id, name, from_zone_id, to_zone_id,
                    actual_opening_pct, observed_at, condition, origin
                )
                VALUES (
                    :id, :corridor_id, :name, :from_zone, :to_zone,
                    :actual_pct, '2026-12-15T14:00:00+08:00', 'OPERATIONAL', 'SYNTHETIC_DEMO'
                )
                ON CONFLICT (id) DO UPDATE
                   SET name = EXCLUDED.name,
                       from_zone_id = EXCLUDED.from_zone_id,
                       to_zone_id = EXCLUDED.to_zone_id,
                       actual_opening_pct = EXCLUDED.actual_opening_pct
                 WHERE gates.origin = 'SYNTHETIC_DEMO'
                """
            ),
            {
                "id": gate_id,
                "corridor_id": CORRIDOR_ID,
                "name": name,
                "from_zone": from_zone,
                "to_zone": to_zone,
                "actual_pct": actual_pct,
            },
        )

    for parcel_id, name, supply_gate, zone_id, phase in PARCELS:
        conn.execute(
            text(
                """
                INSERT INTO parcels (
                    id, corridor_id, supply_gate_id, zone_id, name, phase, origin
                )
                VALUES (
                    :id, :corridor_id, :supply_gate, :zone_id, :name, :phase, 'SYNTHETIC_DEMO'
                )
                ON CONFLICT (id) DO UPDATE
                   SET name = EXCLUDED.name,
                       supply_gate_id = EXCLUDED.supply_gate_id,
                       zone_id = EXCLUDED.zone_id,
                       phase = EXCLUDED.phase
                 WHERE parcels.origin = 'SYNTHETIC_DEMO'
                """
            ),
            {
                "id": parcel_id,
                "corridor_id": CORRIDOR_ID,
                "supply_gate": supply_gate,
                "zone_id": zone_id,
                "name": name,
                "phase": phase,
            },
        )

    for cluster_id, name, zone_id, unit_count in CLUSTERS:
        conn.execute(
            text(
                """
                INSERT INTO economic_clusters (
                    id, corridor_id, zone_id, name, unit_count, overlap_status,
                    exposure_threshold_pct, method, source, effective_date, origin
                )
                VALUES (
                    :id, :corridor_id, :zone_id, :name, :unit_count, 'UNKNOWN',
                    100, 'UNIQUE_UNITS_AT_LEAST_ONCE', 'SYNTHETIC_DEMO',
                    '2026-12-15', 'SYNTHETIC_DEMO'
                )
                ON CONFLICT (id) DO UPDATE
                   SET name = EXCLUDED.name,
                       zone_id = EXCLUDED.zone_id,
                       unit_count = EXCLUDED.unit_count
                 WHERE economic_clusters.origin = 'SYNTHETIC_DEMO'
                """
            ),
            {
                "id": cluster_id,
                "corridor_id": CORRIDOR_ID,
                "zone_id": zone_id,
                "name": name,
                "unit_count": unit_count,
            },
        )

    conn.execute(
        text(
            """
            INSERT INTO corridor_publications (
                id, corridor_id, mode, isolation_session_id,
                publication_state, active_version_id, published_at,
                public_payload_projection_json
            )
            VALUES (
                'pub-demo-tukad-badung-baseline', :corridor_id, 'DEMO', 'demo-baseline',
                'PUBLISHED', NULL, '2026-12-15T14:00:00+08:00',
                CAST(:payload AS jsonb)
            )
            ON CONFLICT (corridor_id, mode, isolation_session_id) DO UPDATE
               SET publication_state = EXCLUDED.publication_state,
                   public_payload_projection_json = EXCLUDED.public_payload_projection_json
            """
        ),
        {
            "corridor_id": CORRIDOR_ID,
            "payload": json.dumps(BASELINE_PUBLIC_PROJECTION),
        },
    )

    demo_password = os.getenv("SUBAKTI_DEMO_PASSWORD")
    password_hash = (
        hash_password(demo_password, salt_hex="0123456789abcdef0123456789abcdef")
        if demo_password
        else None
    )

    for user_id, username, display_name, role, corridors, gate_id in DEMO_USERS:
        conn.execute(
            text(
                """
                INSERT INTO users (
                    id, username, display_name, role, allowed_corridor_ids,
                    assigned_gate_id, password_hash, is_demo, is_active
                )
                VALUES (
                    :id, :username, :display_name, :role, :corridors,
                    :gate_id, :password_hash, true, true
                )
                ON CONFLICT (id) DO UPDATE
                   SET username = EXCLUDED.username,
                       display_name = EXCLUDED.display_name,
                       role = EXCLUDED.role,
                       allowed_corridor_ids = EXCLUDED.allowed_corridor_ids,
                       assigned_gate_id = EXCLUDED.assigned_gate_id,
                       password_hash = EXCLUDED.password_hash,
                       is_active = true
                 WHERE users.is_demo = true
                """
            ),
            {
                "id": user_id,
                "username": username,
                "display_name": display_name,
                "role": role,
                "corridors": corridors,
                "gate_id": gate_id,
                "password_hash": password_hash,
            },
        )


def main() -> None:
    database_url = os.getenv("DATABASE_URL") or settings.database_url
    engine = create_engine(database_url, pool_pre_ping=True)
    with engine.begin() as conn:
        seed_demo_hujan_hulu(conn)
    print("Seeded demo_hujan_hulu successfully.")


if __name__ == "__main__":
    main()
