"""Multi-corridor listing, read-only frozen snapshot, and weather refresh endpoints."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from subakti_api.auth.dependencies import (
    DbSession,
    ensure_coordinator,
    ensure_corridor_access,
    get_current_session,
)
from subakti_api.schemas.snapshot import (
    CorridorListResponse,
    CorridorSnapshotResponse,
    WeatherSnapshotOut,
)
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.snapshot_service import build_corridor_snapshot, list_corridors
from subakti_api.services.weather import refresh_corridor_weather_snapshot

CurrentSession = Annotated[AuthenticatedSession, Depends(get_current_session)]

router = APIRouter(prefix="/api/v1/corridors", tags=["corridors-snapshot"])


@router.get(
    "",
    response_model=CorridorListResponse,
    summary="Daftar koridor dalam cakupan sesi terautentikasi",
)
def get_corridors(
    response: Response,
    session: CurrentSession,
    db: DbSession,
) -> CorridorListResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return list_corridors(db, session=session)


@router.get(
    "/{corridor_id}/snapshot",
    response_model=CorridorSnapshotResponse,
    summary="Susun frozen snapshot koridor (read-only) beserta evaluasi dataIssues",
)
def get_corridor_snapshot(
    corridor_id: str,
    response: Response,
    session: CurrentSession,
    db: DbSession,
    horizon_date: Annotated[date | None, Query(alias="horizonDate")] = None,
) -> CorridorSnapshotResponse:
    ensure_corridor_access(corridor_id, session)
    response.headers["Cache-Control"] = "private, no-store"
    return build_corridor_snapshot(
        db,
        corridor_id=corridor_id,
        session=session,
        horizon_date=horizon_date,
    )


@router.post(
    "/{corridor_id}/weather/refresh",
    response_model=WeatherSnapshotOut,
    summary="Ambil prakiraan cuaca Open-Meteo (dengan fallback fixture bila gagal) dan simpan",
)
def refresh_corridor_weather(
    corridor_id: str,
    response: Response,
    session: CurrentSession,
    db: DbSession,
    horizon_date: Annotated[date | None, Query(alias="horizonDate")] = None,
    use_fixture: Annotated[bool, Query(alias="useFixture")] = False,
) -> WeatherSnapshotOut:
    ensure_coordinator(corridor_id, session)
    response.headers["Cache-Control"] = "private, no-store"
    return refresh_corridor_weather_snapshot(
        db,
        corridor_id=corridor_id,
        session=session,
        horizon_date=horizon_date,
        use_fixture=use_fixture,
    )
