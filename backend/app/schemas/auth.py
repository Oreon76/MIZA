from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field


class TelegramAuthRequest(BaseModel):
    init_data: str = Field(min_length=1, max_length=16_384)
    business_slug: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[a-z0-9][a-z0-9-]{0,63}$",
    )


class DevAuthRequest(BaseModel):
    business_slug: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[a-z0-9][a-z0-9-]{0,63}$",
    )


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=4096)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=4096)


class UserOut(BaseModel):
    id: UUID
    telegram_id: int
    first_name: str
    last_name: str | None
    username: str | None
    photo_url: str | None
    language_code: str | None


class BusinessOut(BaseModel):
    id: UUID
    slug: str
    name: str
    timezone: str
    currency: str


class MembershipOut(BaseModel):
    business_id: UUID
    slug: str
    name: str
    role: str


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_expires_in: int
    user: UserOut
    business: BusinessOut
    role: str
    business_role: str
    is_main_developer: bool
    memberships: list[MembershipOut]


class MeResponse(BaseModel):
    user: UserOut
    business: BusinessOut
    role: str
    business_role: str
    is_main_developer: bool
    memberships: list[MembershipOut]
