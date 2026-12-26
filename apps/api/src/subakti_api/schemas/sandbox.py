"""Pydantic v2 schemas for isolated sandbox sessions and reset (F11 / Q11)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _CamelModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class CreateSandboxSessionRequest(_CamelModel):
    corridor_id: str = Field(alias="corridorId")
    scenario_key: str | None = Field(default=None, alias="scenarioKey")


class SandboxSessionResponse(_CamelModel):
    sandbox_session_id: str = Field(alias="sandboxSessionId")
    corridor_id: str = Field(alias="corridorId")
    mode: Literal["SANDBOX"] = "SANDBOX"
    scenario_key: str | None = Field(default=None, alias="scenarioKey")
    status: str
    reset_count: int = Field(alias="resetCount")
    created_at: datetime = Field(alias="createdAt")
    last_reset_at: datetime | None = Field(default=None, alias="lastResetAt")
    expires_at: datetime = Field(alias="expiresAt")
    access_token: str | None = Field(default=None, alias="accessToken")
    token_type: Literal["Bearer"] | None = Field(default=None, alias="tokenType")


class SandboxResetRequest(_CamelModel):
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")


class SandboxResetResponse(_CamelModel):
    sandbox_session_id: str = Field(alias="sandboxSessionId")
    status: str
    reset_count: int = Field(alias="resetCount")
    last_reset_at: datetime = Field(alias="lastResetAt")
    deleted_counts: dict[str, int] = Field(alias="deletedCounts")
    deduplicated: bool = False
