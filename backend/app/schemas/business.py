from __future__ import annotations

from datetime import time
from uuid import UUID

from pydantic import BaseModel


class BusinessHoursOut(BaseModel):
    weekday: int
    starts_at: time
    ends_at: time
    is_closed: bool


class BusinessPublicOut(BaseModel):
    id: UUID
    slug: str
    name: str
    timezone: str
    currency: str
    description: str | None = None
    address: str | None = None
    phone: str | None = None
    telegram_username: str | None = None
    instagram_url: str | None = None
    map_url: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    hours: list[BusinessHoursOut]
