"""Multi-corridor listing, frozen snapshot, and weather refresh endpoints."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text

from subakti_api.auth.dependencies import (
    DbSession,
    ensure_coordinator,
    ensure_corridor_access,
    get_current_session,
)
from subakti_api.errors import ApiError
from subakti_api.schemas.auth import SessionMode
from subakti_api.schemas.snapshot import (
    CorridorListResponse,
    CorridorSnapshotResponse,
    WeatherSnapshotOut,
)
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.snapshot_service import build_corridor_snapshot, list_corridors
from subakti_api.services.weather import fetch_and_store_weather

CurrentSession = Annotated[AuthenticatedSession, Depends(get_current_session)]

router = APIRouter(prefix="/api/v1/corridors", tags=["corridors-snapshot"])


@router.get(
    "",
    response_model=CorridorListResponse,
    summary="Daftar koridor dalam cakupan sesi terautentikasi",
)
def get_corridors(
    session: CurrentSession,
    db: DbSession,
) -> CorridorListResponse:
    return list_corridors(db, session=session)


@router.get(
    "/{corridor_id}/snapshot",
    response_model=CorridorSnapshotResponse,
    summary="Susun frozen snapshot koridor lengkap beserta evaluasi dataIssues",
)
def get_corridor_snapshot(
    corridor_id: str,
    session: CurrentSession,
    db: DbSession,
    horizon_date: Annotated[date | None, Query(alias="horizonDate")] = None,
    refresh_weather: Annotated[bool, Query(alias="refreshWeather")] = False,
) -> CorridorSnapshotResponse:
    if refresh_weather:
        ensure_coordinator(corridor_id, session)
    else:
        ensure_corridor_access(corridor_id, session)
    return build_corridor_snapshot(
        db,
        corridor_id=corridor_id,
        session=session,
        horizon_date=horizon_date,
        refresh_weather=refresh_weather,
    )


@router.post(
    "/{corridor_id}/weather/refresh",
    response_model=WeatherSnapshotOut,
    summary="Ambil prakiraan cuaca Open-Meteo (dengan fallback fixture bila gagal) dan simpan",
)
def refresh_corridor_weather(
    corridor_id: str,
    session: CurrentSession,
    db: DbSession,
    horizon_date: Annotated[date | None, Query(alias="horizonDate")] = None,
    use_fixture: Annotated[bool, Query(alias="useFixture")] = False,
) -> WeatherSnapshotOut:
    ensure_coordinator(corridor_id, session)
    if use_fixture and session.mode == SessionMode.OPERATIONAL:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN_SCOPE",
            message="Fixture cuaca sintetis tidak diizinkan pada mode OPERATIONAL.",
        )
    corridor = (
        db.execute(
            text("SELECT timezone FROM corridors WHERE id = :corridor_id"),
            {"corridor_id": corridor_id},
        )
        .mappings()
        .first()
    )
    if not corridor:
        raise ApiError(
            status_code=404,
            code="CORRIDOR_NOT_FOUND",
            message=f"Koridor '{corridor_id}' tidak ditemukan.",
        )

    return fetch_and_store_weather(
        db,
        corridor_id=corridor_id,
        tz_name=corridor["timezone"],
        horizon_date=horizon_date,
        use_fixture=use_fixture,
        allow_fixture_fallback=True,
    )
