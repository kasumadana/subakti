"""Anonymous public corridor projection service (F12 / C12 strict allowlist)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from subakti_api.errors import ApiError
from subakti_api.schemas.public import (
    PublicCorridorInfo,
    PublicCorridorResponse,
    PublicModelStatus,
    PublicPublicationState,
    PublicScheduleSlot,
)
from subakti_api.schemas.snapshot import WeatherFreshness
from subakti_api.services.weather import evaluate_weather_freshness

# Public slug aliases agreed in C12 (BE-01 Section 6).
PUBLIC_SLUG_ALIASES: dict[str, str] = {
    "tukad-badung": "tukad-badung-gajah-mada",
}


def _resolve_public_freshness(
    db: Session,
    *,
    corridor_id: str,
    stored_freshness: str | None,
    now: datetime,
    publication_mode: str = "DEMO",
) -> WeatherFreshness:
    isolation_session_id = "" if publication_mode == "OPERATIONAL" else "demo-baseline"
    wx = (
        db.execute(
            text(
                """
                SELECT fetched_at, freshness, source
                FROM weather_snapshots
                WHERE corridor_id = :corridor_id
                  AND mode = :mode
                  AND isolation_session_id = :isolation_session_id
                ORDER BY fetched_at DESC, id DESC
                LIMIT 1
                """
            ),
            {
                "corridor_id": corridor_id,
                "mode": publication_mode,
                "isolation_session_id": isolation_session_id,
            },
        )
        .mappings()
        .first()
    )
    if wx is not None:
        freshness, _ = evaluate_weather_freshness(
            db_freshness=wx["freshness"],
            fetched_at=wx["fetched_at"],
            now=now,
            source=wx["source"],
        )
        return freshness

    if stored_freshness in {f.value for f in WeatherFreshness}:
        return WeatherFreshness(stored_freshness)
    return WeatherFreshness.UNKNOWN


def _extract_allowlisted_schedule(raw_schedule: Any) -> list[PublicScheduleSlot] | None:
    if not isinstance(raw_schedule, list):
        return None
    slots: list[PublicScheduleSlot] = []
    for item in raw_schedule:
        if not isinstance(item, dict):
            continue
        slot_start = item.get("slotStart")
        slot_end = item.get("slotEnd")
        if slot_start is None or slot_end is None:
            continue
        openings_raw = item.get("openings")
        if not isinstance(openings_raw, dict):
            continue
        clean_openings = {str(k): int(v) for k, v in openings_raw.items()}
        slots.append(
            PublicScheduleSlot(
                slotStart=slot_start,
                slotEnd=slot_end,
                openings=clean_openings,
            )
        )
    return slots


def _unpublished_response(
    *,
    corridor_info: PublicCorridorInfo,
    freshness: WeatherFreshness,
) -> PublicCorridorResponse:
    return PublicCorridorResponse(
        schemaVersion="0.3.0",
        corridor=corridor_info,
        publicationState=PublicPublicationState.UNPUBLISHED,
        versionNumber=None,
        effectiveFrom=None,
        publishedAt=None,
        source="NONE",
        executionKind="NONE",
        freshness=freshness,
        modelStatus=PublicModelStatus(
            code="NO_ACTIVE_SCHEDULE",
            note="Belum ada jadwal final yang dipublikasikan untuk koridor ini.",
        ),
        geometryMode="SCHEMATIC_ONLY",
        schedule=None,
        curatedSummary=None,
        usageNotice="Informasi publik koridor; belum ada jadwal final aktif.",
    )


def get_public_corridor_status(
    db: Session,
    *,
    slug: str,
    now: datetime | None = None,
) -> PublicCorridorResponse:
    """Return strict allowlisted public corridor projection without authentication.

    Rules (06-API-CONTRACT.md, 08-SECURITY-OPS.md, BE-01.md C12):
    - Checks `OPERATIONAL` (`isolation_session_id = ''`) first without filtering
      `publication_state`: if an operational row exists, it MUST be `PUBLISHED` with
      a linked `FINAL` `schedule_versions` row; otherwise returns `UNPUBLISHED`
      (NEVER falls back to `DEMO` `demo-baseline`).
    - Only when NO operational row exists does it serve the static `DEMO` poster
      baseline (`isolation_session_id = 'demo-baseline'`).
    - Never leaks `SANDBOX`, per-session `DEMO`, `DRAFT`, `REJECTED`, operator contacts,
      internal user IDs, or raw notes.
    """
    canonical_slug = PUBLIC_SLUG_ALIASES.get(slug, slug)
    corridor = (
        db.execute(
            text(
                """
                SELECT id, name, public_slug, timezone
                FROM corridors
                WHERE public_slug = :slug
                """
            ),
            {"slug": canonical_slug},
        )
        .mappings()
        .first()
    )
    if not corridor:
        raise ApiError(
            status_code=404,
            code="CORRIDOR_NOT_FOUND",
            message=f"Koridor publik '{slug}' tidak ditemukan.",
        )

    current_time = now or datetime.now(UTC)
    corridor_info = PublicCorridorInfo(
        name=corridor["name"],
        publicSlug=corridor["public_slug"],
        timezone=corridor["timezone"],
    )

    ops_pub = (
        db.execute(
            text(
                """
                SELECT
                    cp.mode,
                    cp.publication_state,
                    cp.active_version_id,
                    cp.published_at,
                    cp.public_payload_projection_json,
                    sv.version_number AS linked_version_number,
                    sv.status AS linked_version_status
                FROM corridor_publications cp
                LEFT JOIN schedule_versions sv ON sv.id = cp.active_version_id
                WHERE cp.corridor_id = :corridor_id
                  AND cp.mode = 'OPERATIONAL'
                  AND cp.isolation_session_id = ''
                LIMIT 1
                """
            ),
            {"corridor_id": corridor["id"]},
        )
        .mappings()
        .first()
    )

    if ops_pub is not None:
        is_valid_ops_final = (
            ops_pub["publication_state"] == "PUBLISHED"
            and ops_pub["active_version_id"] is not None
            and ops_pub["linked_version_status"] == "FINAL"
        )
        if not is_valid_ops_final:
            freshness = _resolve_public_freshness(
                db,
                corridor_id=corridor["id"],
                stored_freshness=None,
                now=current_time,
                publication_mode="OPERATIONAL",
            )
            return _unpublished_response(corridor_info=corridor_info, freshness=freshness)
        pub = ops_pub
    else:
        pub = (
            db.execute(
                text(
                    """
                    SELECT
                        cp.mode,
                        cp.publication_state,
                        cp.active_version_id,
                        cp.published_at,
                        cp.public_payload_projection_json,
                        sv.version_number AS linked_version_number,
                        sv.status AS linked_version_status
                    FROM corridor_publications cp
                    LEFT JOIN schedule_versions sv ON sv.id = cp.active_version_id
                    WHERE cp.corridor_id = :corridor_id
                      AND cp.mode = 'DEMO'
                      AND cp.isolation_session_id = 'demo-baseline'
                      AND cp.publication_state = 'PUBLISHED'
                      AND (cp.active_version_id IS NULL OR sv.status = 'FINAL')
                    LIMIT 1
                    """
                ),
                {"corridor_id": corridor["id"]},
            )
            .mappings()
            .first()
        )
        if not pub:
            freshness = _resolve_public_freshness(
                db,
                corridor_id=corridor["id"],
                stored_freshness=None,
                now=current_time,
                publication_mode="OPERATIONAL",
            )
            return _unpublished_response(corridor_info=corridor_info, freshness=freshness)

    raw = pub["public_payload_projection_json"] or {}
    model_status_raw = raw.get("modelStatus") if isinstance(raw.get("modelStatus"), dict) else {}
    model_status = PublicModelStatus(
        code=str(model_status_raw.get("code") or "ADVISORY_ONLY"),
        note=str(
            model_status_raw.get("note")
            or "Jadwal terpublikasi bersifat informasi operasional koridor."
        ),
    )

    freshness = _resolve_public_freshness(
        db,
        corridor_id=corridor["id"],
        stored_freshness=raw.get("freshness"),
        now=current_time,
        publication_mode=str(pub["mode"]),
    )

    version_number = (
        int(pub["linked_version_number"])
        if pub["linked_version_number"] is not None
        else (int(raw["versionNumber"]) if raw.get("versionNumber") is not None else None)
    )

    return PublicCorridorResponse(
        schemaVersion="0.3.0",
        corridor=corridor_info,
        publicationState=PublicPublicationState.PUBLISHED,
        versionNumber=version_number,
        effectiveFrom=raw.get("effectiveFrom"),
        publishedAt=raw.get("publishedAt") or pub["published_at"],
        source=str(raw.get("source") or "SYNTHETIC_DEMO_FIXTURE"),
        executionKind=str(raw.get("executionKind") or "FINAL_SCHEDULE"),
        freshness=freshness,
        modelStatus=model_status,
        geometryMode=str(raw.get("geometryMode") or "SCHEMATIC_ONLY"),
        schedule=_extract_allowlisted_schedule(raw.get("schedule")),
        curatedSummary=(
            str(raw["curatedSummary"]) if raw.get("curatedSummary") is not None else None
        ),
        usageNotice=str(
            raw.get("usageNotice") or "Hanya untuk informasi operasional koridor."
        ),
    )
