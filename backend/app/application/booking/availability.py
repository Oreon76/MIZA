from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.infrastructure.db.models import (
    Appointment,
    Business,
    BusinessHours,
    BusinessSettings,
    Master,
    MasterService,
    MasterWorkingHours,
    ScheduleException,
    Service,
)


@dataclass(frozen=True)
class BookingConfig:
    lead_minutes: int = 60
    horizon_days: int = 60
    slot_step_minutes: int = 15
    cancellation_cutoff_minutes: int = 120
    reschedule_cutoff_minutes: int = 120


@dataclass(frozen=True)
class Slot:
    start_at: datetime
    end_at: datetime


@dataclass(frozen=True)
class DayAvailability:
    date: date
    is_available: bool
    slots: list[Slot]
    reason: str | None = None


@dataclass(frozen=True)
class Availability:
    timezone: str
    service_id: UUID
    master_id: UUID
    days: list[DayAvailability]


@dataclass(frozen=True)
class Interval:
    start: datetime
    end: datetime
    break_start: datetime | None = None
    break_end: datetime | None = None


def business_timezone(business: Business) -> ZoneInfo:
    try:
        return ZoneInfo(business.timezone)
    except ZoneInfoNotFoundError as exc:
        raise AppError(
            code="BUSINESS_TIMEZONE_INVALID",
            title="Invalid business timezone",
            detail="Часовой пояс барбершопа настроен некорректно.",
            status_code=503,
        ) from exc


def combine_local(day: date, value: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, value, tzinfo=tz)


def to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise AppError(
            code="INVALID_START",
            title="Invalid start time",
            detail="Время записи должно содержать часовой пояс.",
            status_code=422,
        )
    return value.astimezone(UTC)


def local_date(value: datetime, tz: ZoneInfo) -> date:
    return value.astimezone(tz).date()


async def load_booking_config(session: AsyncSession, business_id: UUID) -> BookingConfig:
    settings = await session.get(BusinessSettings, business_id)
    if settings is None:
        return BookingConfig()
    return BookingConfig(
        lead_minutes=settings.booking_lead_minutes,
        horizon_days=settings.booking_horizon_days,
        slot_step_minutes=settings.slot_step_minutes,
        cancellation_cutoff_minutes=settings.cancellation_cutoff_minutes,
        reschedule_cutoff_minutes=settings.reschedule_cutoff_minutes,
    )


async def load_service_and_master(
    session: AsyncSession,
    business_id: UUID,
    service_id: UUID,
    master_id: UUID,
) -> tuple[Service, Master]:
    service = await session.scalar(
        select(Service).where(
            Service.id == service_id,
            Service.business_id == business_id,
            Service.is_active.is_(True),
            Service.deleted_at.is_(None),
        )
    )
    if service is None:
        raise AppError(
            code="SERVICE_UNAVAILABLE",
            title="Service unavailable",
            detail="Услуга недоступна для записи.",
            status_code=409,
        )

    master = await session.scalar(
        select(Master).where(
            Master.id == master_id,
            Master.business_id == business_id,
            Master.is_active.is_(True),
            Master.deleted_at.is_(None),
        )
    )
    if master is None:
        raise AppError(
            code="MASTER_UNAVAILABLE",
            title="Master unavailable",
            detail="Мастер недоступен для записи.",
            status_code=409,
        )

    link = await session.scalar(
        select(MasterService).where(
            MasterService.business_id == business_id,
            MasterService.master_id == master_id,
            MasterService.service_id == service_id,
        )
    )
    if link is None:
        raise AppError(
            code="MASTER_UNAVAILABLE",
            title="Master unavailable",
            detail="Этот мастер не выполняет выбранную услугу.",
            status_code=409,
        )
    return service, master


async def get_availability(
    session: AsyncSession,
    *,
    business: Business,
    service_id: UUID,
    master_id: UUID,
    date_from: date,
    date_to: date,
    now: datetime | None = None,
) -> Availability:
    if date_to < date_from:
        raise AppError(
            code="INVALID_DATE_RANGE",
            title="Invalid date range",
            detail="Дата окончания раньше даты начала.",
            status_code=422,
        )
    if (date_to - date_from).days > 31:
        raise AppError(
            code="INVALID_DATE_RANGE",
            title="Invalid date range",
            detail="Максимальный период доступности — 31 день.",
            status_code=422,
        )

    service, master = await load_service_and_master(session, business.id, service_id, master_id)
    config = await load_booking_config(session, business.id)
    tz = business_timezone(business)
    current = (now or datetime.now(UTC)).astimezone(UTC)
    today = current.astimezone(tz).date()

    # date.isoweekday(): Monday=1..Sunday=7; business/master hours use Sunday=0.
    weekdays = {
        (date_from + timedelta(days=offset)).isoweekday() % 7
        for offset in range((date_to - date_from).days + 1)
    }

    business_hours = list(
        (
            await session.scalars(
                select(BusinessHours).where(
                    BusinessHours.business_id == business.id,
                    BusinessHours.weekday.in_(weekdays),
                )
            )
        ).all()
    )
    master_hours = list(
        (
            await session.scalars(
                select(MasterWorkingHours).where(
                    MasterWorkingHours.master_id == master_id,
                    MasterWorkingHours.weekday.in_(weekdays),
                )
            )
        ).all()
    )
    exceptions = {
        item.date: item
        for item in (
            await session.scalars(
                select(ScheduleException).where(
                    ScheduleException.master_id == master_id,
                    ScheduleException.date.between(date_from, date_to),
                )
            )
        ).all()
    }

    range_start = datetime.combine(date_from, time.min, tzinfo=tz).astimezone(UTC)
    range_end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)
    conflict_rows = list(
        (
            await session.scalars(
                select(Appointment).where(
                    Appointment.master_id == master_id,
                    Appointment.status == "CONFIRMED",
                    Appointment.blocked_from < range_end,
                    Appointment.blocked_to > range_start,
                )
            )
        ).all()
    )

    days: list[DayAvailability] = []
    for offset in range((date_to - date_from).days + 1):
        day = date_from + timedelta(days=offset)
        if day < today:
            days.append(DayAvailability(day, False, [], "PAST"))
            continue
        if day > today + timedelta(days=config.horizon_days):
            days.append(DayAvailability(day, False, [], "HORIZON"))
            continue

        business_intervals = [
            Interval(
                start=combine_local(day, item.starts_at, tz),
                end=combine_local(day, item.ends_at, tz),
            )
            for item in business_hours
            if item.weekday == day.isoweekday() % 7 and not item.is_closed
        ]
        if not business_intervals:
            days.append(DayAvailability(day, False, [], "CLOSED"))
            continue

        exception = exceptions.get(day)
        if exception is not None and exception.is_day_off:
            days.append(DayAvailability(day, False, [], "DAY_OFF"))
            continue

        if exception is not None and exception.starts_at and exception.ends_at:
            master_intervals = [
                Interval(
                    start=combine_local(day, exception.starts_at, tz),
                    end=combine_local(day, exception.ends_at, tz),
                )
            ]
        else:
            master_intervals = [
                Interval(
                    start=combine_local(day, item.starts_at, tz),
                    end=combine_local(day, item.ends_at, tz),
                    break_start=(
                        combine_local(day, item.break_starts_at, tz)
                        if item.break_starts_at
                        else None
                    ),
                    break_end=(
                        combine_local(day, item.break_ends_at, tz) if item.break_ends_at else None
                    ),
                )
                for item in master_hours
                if item.weekday == day.isoweekday() % 7
            ]
        if not master_intervals:
            days.append(DayAvailability(day, False, [], "MASTER_OFF"))
            continue

        slot_starts: dict[datetime, Slot] = {}
        for business_interval in business_intervals:
            for master_interval in master_intervals:
                start = max(business_interval.start, master_interval.start)
                end = min(business_interval.end, master_interval.end)
                if end <= start:
                    continue

                cursor = start
                step = timedelta(minutes=config.slot_step_minutes)
                duration = timedelta(minutes=service.duration_minutes)
                buffer_before = timedelta(minutes=service.buffer_before_minutes)
                buffer_after = timedelta(minutes=service.buffer_after_minutes)
                while cursor + duration + buffer_after <= end:
                    blocked_start = cursor - buffer_before
                    blocked_end = cursor + duration + buffer_after
                    if blocked_start < start:
                        cursor += step
                        continue
                    if (
                        master_interval.break_start
                        and master_interval.break_end
                        and blocked_start < master_interval.break_end
                        and blocked_end > master_interval.break_start
                    ):
                        cursor += step
                        continue
                    if cursor < current + timedelta(minutes=config.lead_minutes):
                        cursor += step
                        continue

                    cursor_utc = cursor.astimezone(UTC)
                    blocked_start_utc = blocked_start.astimezone(UTC)
                    blocked_end_utc = blocked_end.astimezone(UTC)
                    if any(
                        row.blocked_from < blocked_end_utc and row.blocked_to > blocked_start_utc
                        for row in conflict_rows
                    ):
                        cursor += step
                        continue

                    slot = Slot(start_at=cursor, end_at=cursor + duration)
                    slot_starts[cursor_utc] = slot
                    cursor += step

        slots = [slot_starts[key] for key in sorted(slot_starts)]
        days.append(
            DayAvailability(
                date=day,
                is_available=bool(slots),
                slots=slots,
                reason=None if slots else "FULLY_BOOKED",
            )
        )

    return Availability(
        timezone=business.timezone,
        service_id=service.id,
        master_id=master.id,
        days=days,
    )
