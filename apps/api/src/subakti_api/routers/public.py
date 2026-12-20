"""F12 anonymous public corridor status endpoint (strict allowlist projection)."""

from __future__ import annotations

from fastapi import APIRouter, Response

from subakti_api.auth.dependencies import DbSession
from subakti_api.schemas.public import PublicCorridorResponse, PublicPublicationState
from subakti_api.services.public_service import get_public_corridor_status

router = APIRouter(prefix="/api/v1/public/corridors", tags=["public"])


@router.get(
    "/{slug}",
    response_model=PublicCorridorResponse,
    summary="Baca status publik koridor tanpa login (proyeksi allowlist ketat)",
)
def read_public_corridor(
    slug: str,
    response: Response,
    db: DbSession,
) -> PublicCorridorResponse:
    result = get_public_corridor_status(db, slug=slug)
    if result.publication_state == PublicPublicationState.PUBLISHED:
        response.headers["Cache-Control"] = "public, max-age=30"
    else:
        response.headers["Cache-Control"] = "no-store"
    return result
