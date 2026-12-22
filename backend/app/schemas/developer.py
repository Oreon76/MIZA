from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class DeveloperOverviewOut(BaseModel):
    businesses: int
    users: int
    appointments: int
    active_appointments: int
    cancelled_appointments: int
    completed_appointments: int
    revenue_minor: int
    currency: str = "RUB"
    stats_since: datetime | None = None


class DeveloperBusinessOut(BaseModel):
    id: UUID
    slug: str
    name: str
    status: str
    created_at: datetime
    currency: str
    users_count: int
    clients_count: int
    members_count: int
    appointments_count: int
    revenue_minor: int


class DeveloperBusinessDetailOut(DeveloperBusinessOut):
    timezone: str
    active_appointments: int
    cancelled_appointments: int
    completed_appointments: int
    services_count: int
    masters_count: int
