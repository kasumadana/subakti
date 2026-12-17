"""Pydantic schemas for F01 authentication, demo login, and session metadata."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class UserRole(StrEnum):
    COORDINATOR = "COORDINATOR"
    GATEKEEPER = "GATEKEEPER"


class SessionMode(StrEnum):
    OPERATIONAL = "OPERATIONAL"
    DEMO = "DEMO"
    SANDBOX = "SANDBOX"


class DemoPersona(StrEnum):
    COORD_1 = "coord_1"
    COORD_2 = "coord_2"
    GATE_T01 = "gate_t01"
    GATE_T04 = "gate_t04"


class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class DemoLoginRequest(BaseModel):
    persona: DemoPersona = DemoPersona.COORD_1


class SessionUserInfo(BaseModel):
    user_id: str = Field(alias="userId")
    username: str | None = None
    display_name: str = Field(alias="displayName")
    role: UserRole
    allowed_corridor_ids: list[str] = Field(alias="allowedCorridorIds")
    assigned_gate_id: str | None = Field(default=None, alias="assignedGateId")
    is_demo: bool = Field(alias="isDemo")

    model_config = {"populate_by_name": True}


class SessionInfoResponse(BaseModel):
    session_id: str = Field(alias="sessionId")
    mode: SessionMode
    isolation_session_id: str = Field(alias="isolationSessionId")
    expires_at: datetime = Field(alias="expiresAt")
    user: SessionUserInfo
    logout_endpoint: str = Field(default="/api/v1/auth/logout", alias="logoutEndpoint")

    model_config = {"populate_by_name": True}


class AuthLoginResponse(SessionInfoResponse):
    access_token: str = Field(alias="accessToken")
    token_type: Literal["Bearer"] = Field(default="Bearer", alias="tokenType")

    model_config = {"populate_by_name": True}


class LogoutResponse(BaseModel):
    session_id: str = Field(alias="sessionId")
    revoked: bool = True

    model_config = {"populate_by_name": True}
