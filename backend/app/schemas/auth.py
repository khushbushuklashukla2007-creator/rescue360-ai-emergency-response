"""Pydantic schemas for authentication, user profiles, and health checks."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.common import AccountStatus, ResponderVerificationStatus, UserRole


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    password: str = Field(..., min_length=8, max_length=128)
    # Self-registration is restricted to victim or responder; admins are seeded securely.
    role: Literal["victim", "responder"] = "victim"
    # Optional responder metadata
    capabilities: str | None = Field(default=None, max_length=255)
    badge_or_id_ref: str | None = Field(default=None, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class VictimProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    blood_group: str | None
    location_consent: bool
    family_alert_consent: bool


class ResponderProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    verification_status: ResponderVerificationStatus
    capabilities: str | None
    badge_or_id_ref: str | None
    is_available: bool
    verified_at: datetime | None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: str
    phone: str | None
    role: UserRole
    account_status: AccountStatus
    is_active: bool
    created_at: datetime
    victim_profile: VictimProfileOut | None = None
    responder_profile: ResponderProfileOut | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    database: str
    database_dialect: str
    timestamp_utc: datetime
