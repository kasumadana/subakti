"""F12 anonymous public corridor status endpoint (strict allowlist projection)."""

from __future__ import annotations

import hashlib
import json

from fastapi import APIRouter, Response

from subakti_api.auth.dependencies import DbSession
from subakti_api.schemas.public import PublicCorridorResponse, PublicPublicationState
from subakti_api.services.public_service import get_public_corridor_status

router = APIRouter(prefix="/api/v1/public/corridors", tags=["public"])


def _compute_etag(payload: PublicCorridorResponse) -> str:
    canonical = json.dumps(
        payload.model_dump(by_alias=True, mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return f'W/"{digest}"'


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
        response.headers["ETag"] = _compute_etag(result)
        response.headers["Cache-Control"] = "no-cache"
    else:
        response.headers["Cache-Control"] = "no-store"
    return result
