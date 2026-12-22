from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class PublicCategoryOut(BaseModel):
    id: UUID
    slug: str
    name: str


class PublicServiceOut(BaseModel):
    id: UUID
    slug: str
    name: str
    description: str | None
    price_minor: int
    price_from: bool = False
    currency: str
    duration_minutes: int
    image_url: str | None
    category: PublicCategoryOut | None


class PublicMasterOut(BaseModel):
    id: UUID
    slug: str
    name: str
    photo_url: str | None
    specialization: str | None
    bio: str | None
    rating_average: float | None = None
    reviews_count: int = 0
    service_ids: list[UUID] = []
    services: list[str] = []


class SlotOut(BaseModel):
    start_at: datetime
    end_at: datetime


class AvailabilityDayOut(BaseModel):
    date: date
    is_available: bool
    slots: list[SlotOut]
    reason: str | None = None


class AvailabilityOut(BaseModel):
    timezone: str
    service_id: UUID
    master_id: UUID
    days: list[AvailabilityDayOut]


class AppointmentCreateRequest(BaseModel):
    service_id: UUID
    master_id: UUID
    start_at: datetime
    client_comment: str | None = Field(default=None, max_length=200)


class AppointmentCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class AppointmentRescheduleRequest(BaseModel):
    start_at: datetime


class AppointmentServiceOut(BaseModel):
    id: UUID
    name: str
    price_minor: int
    currency: str
    duration_minutes: int


class AppointmentMasterOut(BaseModel):
    id: UUID
    name: str


class AppointmentBusinessOut(BaseModel):
    id: UUID
    slug: str
    name: str
    timezone: str
    address: str | None


class AppointmentOut(BaseModel):
    id: UUID
    status: str
    start_at: datetime
    end_at: datetime
    duration_minutes: int
    price_minor: int
    currency: str
    client_comment: str | None
    cancellation_reason: str | None
    cancelled_at: datetime | None
    service: AppointmentServiceOut
    master: AppointmentMasterOut
    business: AppointmentBusinessOut
    can_cancel: bool
    can_reschedule: bool
    rescheduled_from_id: UUID | None
    created_at: datetime


class AppointmentListOut(BaseModel):
    items: list[AppointmentOut]


class AppointmentStatsOut(BaseModel):
    appointments: int
    visits: int
