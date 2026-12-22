from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_auth, get_session
from app.application.auth.guards import RateLimiter
from app.application.auth.service import AuthContext
from app.application.booking.availability import business_timezone, load_booking_config
from app.application.booking.service import BookingService
from app.application.booking.stats import client_appointment_stats
from app.infrastructure.db.models import Appointment, BusinessSettings
from app.schemas.booking import (
    AppointmentBusinessOut,
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentListOut,
    AppointmentMasterOut,
    AppointmentOut,
    AppointmentRescheduleRequest,
    AppointmentServiceOut,
    AppointmentStatsOut,
)

router = APIRouter(tags=["booking"])


async def _rate_limit(request: Request, auth: AuthContext) -> None:
    redis = getattr(request.app.state, "redis", None)
    if redis is None:
        return
    await RateLimiter(redis).check(
        scope="booking",
        identifier=str(auth.user.id),
        limit=request.app.state.settings.booking_rate_limit_per_minute,
    )


def _to_out(
    appointment: Appointment,
    *,
    business: AuthContext,
    address: str | None,
    cutoff_minutes: int,
    reschedule_cutoff_minutes: int,
    now: datetime,
) -> AppointmentOut:
    tz = business_timezone(business.business)
    can_cancel = appointment.status == "CONFIRMED" and appointment.start_at - now > timedelta(
        minutes=cutoff_minutes
    )
    can_reschedule = appointment.status == "CONFIRMED" and appointment.start_at - now > timedelta(
        minutes=reschedule_cutoff_minutes
    )
    return AppointmentOut(
        id=appointment.id,
        status=appointment.status,
        start_at=appointment.start_at.astimezone(tz),
        end_at=appointment.end_at.astimezone(tz),
        duration_minutes=appointment.duration_minutes,
        price_minor=appointment.price_minor,
        currency=appointment.currency,
        client_comment=appointment.client_comment,
        cancellation_reason=appointment.cancellation_reason,
        cancelled_at=(
            appointment.cancelled_at.astimezone(tz) if appointment.cancelled_at else None
        ),
        service=AppointmentServiceOut(
            id=appointment.service_id,
            name=appointment.service_name_snapshot,
            price_minor=appointment.price_minor,
            currency=appointment.currency,
            duration_minutes=appointment.duration_minutes,
        ),
        master=AppointmentMasterOut(
            id=appointment.master_id,
            name=appointment.master_name_snapshot,
        ),
        business=AppointmentBusinessOut(
            id=business.business.id,
            slug=business.business.slug,
            name=business.business.name,
            timezone=business.business.timezone,
            address=address,
        ),
        can_cancel=can_cancel,
        can_reschedule=can_reschedule,
        rescheduled_from_id=appointment.rescheduled_from_id,
        created_at=appointment.created_at,
    )


async def _business_address(session: AsyncSession, business_id: UUID) -> str | None:
    settings = await session.get(BusinessSettings, business_id)
    return settings.address if settings else None


@router.post(
    "/appointments",
    response_model=AppointmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_appointment(
    payload: AppointmentCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    session: Annotated[AsyncSession, Depends(get_session)],
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key", min_length=8, max_length=128),
    ],
) -> AppointmentOut:
    await _rate_limit(request, auth)
    result = await BookingService(
        session=session, settings=request.app.state.settings
    ).create_with_status(
        auth,
        service_id=payload.service_id,
        master_id=payload.master_id,
        start_at=payload.start_at,
        client_comment=payload.client_comment,
        idempotency_key=idempotency_key,
    )
    appointment = result.appointment
    config = await load_booking_config(session, auth.business.id)
    address = await _business_address(session, auth.business.id)
    return _to_out(
        appointment,
        business=auth,
        address=address,
        cutoff_minutes=config.cancellation_cutoff_minutes,
        reschedule_cutoff_minutes=config.reschedule_cutoff_minutes,
        now=datetime.now(UTC),
    )


@router.get("/me/appointments", response_model=AppointmentListOut)
async def list_appointments(
    request: Request,
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    session: Annotated[AsyncSession, Depends(get_session)],
    scope: Annotated[Literal["upcoming", "past"], Query()] = "upcoming",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> AppointmentListOut:
    now = datetime.now(UTC)
    service = BookingService(session=session, settings=request.app.state.settings)
    appointments = await service.list(auth, scope=scope, limit=limit, now=now)
    config = await load_booking_config(session, auth.business.id)
    address = await _business_address(session, auth.business.id)
    return AppointmentListOut(
        items=[
            _to_out(
                item,
                business=auth,
                address=address,
                cutoff_minutes=config.cancellation_cutoff_minutes,
                reschedule_cutoff_minutes=config.reschedule_cutoff_minutes,
                now=now,
            )
            for item in appointments
        ]
    )


@router.get("/me/appointments/stats", response_model=AppointmentStatsOut)
async def appointment_stats(
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AppointmentStatsOut:
    appointments, visits = await client_appointment_stats(
        session,
        business_id=auth.business.id,
        client_user_id=auth.user.id,
    )
    return AppointmentStatsOut(appointments=appointments, visits=visits)


@router.get("/me/appointments/{appointment_id}", response_model=AppointmentOut)
async def get_appointment(
    appointment_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AppointmentOut:
    now = datetime.now(UTC)
    service = BookingService(session=session, settings=request.app.state.settings)
    appointment = await service.get(auth, appointment_id)
    config = await load_booking_config(session, auth.business.id)
    address = await _business_address(session, auth.business.id)
    return _to_out(
        appointment,
        business=auth,
        address=address,
        cutoff_minutes=config.cancellation_cutoff_minutes,
        reschedule_cutoff_minutes=config.reschedule_cutoff_minutes,
        now=now,
    )


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
async def cancel_appointment(
    appointment_id: UUID,
    payload: AppointmentCancelRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AppointmentOut:
    await _rate_limit(request, auth)
    now = datetime.now(UTC)
    appointment = await BookingService(session=session, settings=request.app.state.settings).cancel(
        auth,
        appointment_id,
        reason=payload.reason,
        now=now,
    )
    config = await load_booking_config(session, auth.business.id)
    address = await _business_address(session, auth.business.id)
    return _to_out(
        appointment,
        business=auth,
        address=address,
        cutoff_minutes=config.cancellation_cutoff_minutes,
        reschedule_cutoff_minutes=config.reschedule_cutoff_minutes,
        now=now,
    )


@router.post("/appointments/{appointment_id}/reschedule", response_model=AppointmentOut)
async def reschedule_appointment(
    appointment_id: UUID,
    payload: AppointmentRescheduleRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AppointmentOut:
    await _rate_limit(request, auth)
    now = datetime.now(UTC)
    appointment = await BookingService(
        session=session, settings=request.app.state.settings
    ).reschedule(
        auth,
        appointment_id,
        start_at=payload.start_at,
        now=now,
    )
    config = await load_booking_config(session, auth.business.id)
    address = await _business_address(session, auth.business.id)
    return _to_out(
        appointment,
        business=auth,
        address=address,
        cutoff_minutes=config.cancellation_cutoff_minutes,
        reschedule_cutoff_minutes=config.reschedule_cutoff_minutes,
        now=now,
    )
