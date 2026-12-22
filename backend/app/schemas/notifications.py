from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class NotificationPreferencesOut(BaseModel):
    reminders_enabled: bool
    reminder_24h_enabled: bool
    reminder_2h_enabled: bool
    service_enabled: bool
    promos_enabled: bool


class NotificationPreferencesPatch(BaseModel):
    reminders_enabled: bool | None = None
    reminder_24h_enabled: bool | None = None
    reminder_2h_enabled: bool | None = None
    service_enabled: bool | None = None


class NotificationHistoryItemOut(BaseModel):
    id: UUID
    type: str
    channel: str
    status: str
    timezone: str
    appointment_id: UUID | None
    scheduled_at: datetime
    sent_at: datetime | None
    attempts: int
    last_error: str | None
    created_at: datetime


class NotificationHistoryOut(BaseModel):
    items: list[NotificationHistoryItemOut]
