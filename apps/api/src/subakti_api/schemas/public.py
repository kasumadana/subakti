"""Strict allowlist Pydantic schemas for anonymous public corridor status (F12 / C12)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from subakti_api.schemas.snapshot import WeatherFreshness


class PublicPublicationState(StrEnum):
    PUBLISHED = "PUBLISHED"
    UNPUBLISHED = "UNPUBLISHED"


class PublicCorridorInfo(BaseModel):
    name: str
    public_slug: str = Field(alias="publicSlug")
    timezone: str

    model_config = {"populate_by_name": True, "extra": "ignore"}


class PublicModelStatus(BaseModel):
    code: str
    note: str

    model_config = {"extra": "ignore"}


class PublicScheduleSlot(BaseModel):
    slot_start: datetime = Field(alias="slotStart")
    slot_end: datetime = Field(alias="slotEnd")
    openings: dict[str, int]

    model_config = {"populate_by_name": True, "extra": "ignore"}


class PublicCorridorResponse(BaseModel):
    """Explicit allowlist projection for anonymous QR/public corridor viewers.

    Never includes operator contacts, drafts, raw notes, user IDs, or sensitive coordinates.
    """

    schema_version: str = Field(default="0.3.0", alias="schemaVersion")
    corridor: PublicCorridorInfo
    publication_state: PublicPublicationState = Field(alias="publicationState")
    version_number: int | None = Field(default=None, alias="versionNumber")
    effective_from: datetime | None = Field(default=None, alias="effectiveFrom")
    published_at: datetime | None = Field(default=None, alias="publishedAt")
    source: str
    execution_kind: str = Field(alias="executionKind")
    freshness: WeatherFreshness
    model_status: PublicModelStatus = Field(alias="modelStatus")
    geometry_mode: str = Field(alias="geometryMode")
    schedule: list[PublicScheduleSlot] | None = None
    curated_summary: str | None = Field(default=None, alias="curatedSummary")
    usage_notice: str = Field(alias="usageNotice")

    model_config = {"populate_by_name": True, "extra": "ignore"}
