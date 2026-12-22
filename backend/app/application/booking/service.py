from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth.service import AuthContext
from app.application.booking.availability import (
    business_timezone,
    get_availability,
    load_booking_config,
    load_service_and_master,
    to_utc,
)
from app.application.notifications.service import NotificationService
from app.core.config import Settings
from app.core.errors import AppError
from app.infrastructure.db.models import (
    Appointment,
    AppointmentStatusHistory,
    BusinessClient,
    Master,
    Service,
)

AppointmentScope = Literal["upcoming", "past"]


@dataclass(frozen=True)
class BookingResult:
    appointment: Appointment
    created: bool


def _slot_taken() -> AppError:
    return AppError(
        code="SLOT_TAKEN",
        title="Slot taken",
        detail="Это время только что заняли. Выберите другой слот.",
        status_code=409,
    )


def _not_found() -> AppError:
    return AppError(
        code="NOT_FOUND",
        title="Appointment not found",
        detail="Запись не найдена.",
        status_code=404,
    )


class BookingService:
    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
    ) -> None:
        self._session = session
        self._settings = settings

    async def create(
        self,
        auth: AuthContext,
        *,
        service_id: UUID,
        master_id: UUID,
        start_at: datetime,
        client_comment: str | None,
        idempotency_key: str,
        now: datetime | None = None,
    ) -> Appointment:
        result = await self.create_with_status(
            auth,
            service_id=service_id,
            master_id=master_id,
            start_at=start_at,
            client_comment=client_comment,
            idempotency_key=idempotency_key,
            now=now,
        )
        return result.appointment

    async def create_with_status(
        self,
        auth: AuthContext,
        *,
        service_id: UUID,
        master_id: UUID,
        start_at: datetime,
        client_comment: str | None,
        idempotency_key: str,
        now: datetime | None = None,
    ) -> BookingResult:
        start_utc = to_utc(start_at)
        current = now or datetime.now(UTC)
        key = idempotency_key.strip()
        if not key:
            raise AppError(
                code="IDEMPOTENCY_REQUIRED",
                title="Idempotency key required",
                detail="Для создания записи нужен Idempotency-Key.",
                status_code=422,
            )

        try:
            async with self._transaction():
                existing = await self._find_by_idempotency_key(auth.business.id, auth.user.id, key)
                if existing is not None:
                    if (
                        existing.service_id == service_id
                        and existing.master_id == master_id
                        and existing.start_at == start_utc
                    ):
                        return BookingResult(appointment=existing, created=False)
                    raise AppError(
                        code="IDEMPOTENCY_CONFLICT",
                        title="Idempotency conflict",
                        detail="Этот ключ уже использован для другой записи.",
                        status_code=409,
                    )

                service, master = await load_service_and_master(
                    self._session, auth.business.id, service_id, master_id
                )
                client, is_new_client = await self._ensure_client(auth)
                if client.is_blocked:
                    raise AppError(
                        code="CLIENT_BLOCKED",
                        title="Client blocked",
                        detail="Запись недоступна. Свяжитесь с барбершопом.",
                        status_code=403,
                    )

                config = await load_booking_config(self._session, auth.business.id)
                tz = business_timezone(auth.business)
                local_day = start_utc.astimezone(tz)
                today = current.astimezone(tz).date()
                if local_day.date() < today or start_utc < current + timedelta(
                    minutes=config.lead_minutes
                ):
                    raise AppError(
                        code="BOOKING_CUTOFF",
                        title="Booking cutoff",
                        detail="Это время уже недоступно для записи.",
                        status_code=409,
                    )
                if local_day.date() > today + timedelta(days=config.horizon_days):
                    raise AppError(
                        code="BOOKING_HORIZON",
                        title="Booking horizon",
                        detail="Эта дата находится за пределами окна записи.",
                        status_code=409,
                    )

                await self._advisory_lock(master.id, local_day.date())
                availability = await get_availability(
                    self._session,
                    business=auth.business,
                    service_id=service_id,
                    master_id=master_id,
                    date_from=local_day.date(),
                    date_to=local_day.date(),
                    now=current,
                )
                slot = next(
                    (
                        item
                        for item in availability.days[0].slots
                        if item.start_at.astimezone(UTC) == start_utc
                    ),
                    None,
                )
                if slot is None:
                    raise AppError(
                        code="SLOT_UNAVAILABLE",
                        title="Slot unavailable",
                        detail="Выбранное время больше недоступно.",
                        status_code=409,
                    )

                appointment = self._build_appointment(
                    auth=auth,
                    service=service,
                    master=master,
                    start_at=start_utc,
                    client_comment=client_comment,
                    idempotency_key=key,
                )
                self._session.add(appointment)
                await self._session.flush()
                self._add_history(
                    appointment_id=appointment.id,
                    from_status=None,
                    to_status="CONFIRMED",
                    user_id=auth.user.id,
                )
                await NotificationService(self._session, self._settings).enqueue_booking_created(
                    appointment,
                    auth.business,
                    auth.user,
                    is_new_client=is_new_client,
                    now=current,
                )
            return BookingResult(appointment=appointment, created=True)
        except IntegrityError as exc:
            if getattr(exc.orig, "pgcode", None) == "23P01":
                raise _slot_taken() from exc
            if getattr(exc.orig, "pgcode", None) == "23505":
                raise AppError(
                    code="IDEMPOTENCY_CONFLICT",
                    title="Idempotency conflict",
                    detail="Запись уже создаётся по этому ключу.",
                    status_code=409,
                ) from exc
            raise

    async def cancel(
        self,
        auth: AuthContext,
        appointment_id: UUID,
        *,
        reason: str | None,
        now: datetime | None = None,
    ) -> Appointment:
        current = now or datetime.now(UTC)
        async with self._transaction():
            appointment = await self._owned_appointment(auth, appointment_id, for_update=True)
            if appointment.status != "CONFIRMED":
                raise AppError(
                    code="APPOINTMENT_NOT_ACTIVE",
                    title="Appointment not active",
                    detail="Эту запись нельзя отменить.",
                    status_code=409,
                )
            config = await load_booking_config(self._session, auth.business.id)
            if appointment.start_at - current < timedelta(
                minutes=config.cancellation_cutoff_minutes
            ):
                raise AppError(
                    code="BOOKING_CUTOFF",
                    title="Cancellation cutoff",
                    detail="Изменить запись можно только заранее. Свяжитесь с барбершопом.",
                    status_code=409,
                )
            appointment.status = "CANCELLED_BY_CLIENT"
            appointment.cancelled_at = current
            appointment.cancelled_by_user_id = auth.user.id
            appointment.cancellation_reason = reason
            appointment.updated_at = current
            self._add_history(
                appointment_id=appointment.id,
                from_status="CONFIRMED",
                to_status="CANCELLED_BY_CLIENT",
                user_id=auth.user.id,
                reason=reason,
            )
            await NotificationService(self._session, self._settings).enqueue_booking_cancelled(
                appointment,
                auth.business,
                auth.user,
                reason=reason,
                now=current,
            )
        return appointment

    async def reschedule(
        self,
        auth: AuthContext,
        appointment_id: UUID,
        *,
        start_at: datetime,
        now: datetime | None = None,
    ) -> Appointment:
        start_utc = to_utc(start_at)
        current = now or datetime.now(UTC)
        try:
            async with self._transaction():
                old = await self._owned_appointment(auth, appointment_id, for_update=True)
                if old.status != "CONFIRMED":
                    raise AppError(
                        code="APPOINTMENT_NOT_ACTIVE",
                        title="Appointment not active",
                        detail="Эту запись нельзя перенести.",
                        status_code=409,
                    )
                config = await load_booking_config(self._session, auth.business.id)
                if old.start_at - current < timedelta(minutes=config.reschedule_cutoff_minutes):
                    raise AppError(
                        code="BOOKING_CUTOFF",
                        title="Reschedule cutoff",
                        detail="Перенести запись можно только заранее.",
                        status_code=409,
                    )

                service, master = await load_service_and_master(
                    self._session,
                    auth.business.id,
                    old.service_id,
                    old.master_id,
                )
                tz = business_timezone(auth.business)
                local_day = start_utc.astimezone(tz)
                today = current.astimezone(tz).date()
                if local_day.date() < today or start_utc < current + timedelta(
                    minutes=config.lead_minutes
                ):
                    raise AppError(
                        code="BOOKING_CUTOFF",
                        title="Booking cutoff",
                        detail="Это время уже недоступно для записи.",
                        status_code=409,
                    )
                if local_day.date() > today + timedelta(days=config.horizon_days):
                    raise AppError(
                        code="BOOKING_HORIZON",
                        title="Booking horizon",
                        detail="Эта дата находится за пределами окна записи.",
                        status_code=409,
                    )

                await self._advisory_lock(master.id, local_day.date())
                availability = await get_availability(
                    self._session,
                    business=auth.business,
                    service_id=service.id,
                    master_id=master.id,
                    date_from=local_day.date(),
                    date_to=local_day.date(),
                    now=current,
                )
                slot = next(
                    (
                        item
                        for item in availability.days[0].slots
                        if item.start_at.astimezone(UTC) == start_utc
                    ),
                    None,
                )
                if slot is None:
                    raise AppError(
                        code="SLOT_UNAVAILABLE",
                        title="Slot unavailable",
                        detail="Выбранное время больше недоступно.",
                        status_code=409,
                    )

                new = self._build_appointment(
                    auth=auth,
                    service=service,
                    master=master,
                    start_at=start_utc,
                    client_comment=old.client_comment,
                    idempotency_key=None,
                )
                new.rescheduled_from_id = old.id
                self._session.add(new)
                await self._session.flush()
                old.status = "RESCHEDULED"
                old.rescheduled_to_id = new.id
                old.updated_at = current
                self._add_history(
                    appointment_id=new.id,
                    from_status=None,
                    to_status="CONFIRMED",
                    user_id=auth.user.id,
                )
                self._add_history(
                    appointment_id=old.id,
                    from_status="CONFIRMED",
                    to_status="RESCHEDULED",
                    user_id=auth.user.id,
                )
                await NotificationService(
                    self._session, self._settings
                ).enqueue_booking_rescheduled(
                    old,
                    new,
                    auth.business,
                    auth.user,
                    now=current,
                )
            return new
        except IntegrityError as exc:
            if getattr(exc.orig, "pgcode", None) == "23P01":
                raise _slot_taken() from exc
            raise

    async def get(self, auth: AuthContext, appointment_id: UUID) -> Appointment:
        appointment = await self._owned_appointment(auth, appointment_id)
        return appointment

    async def list(
        self,
        auth: AuthContext,
        *,
        scope: AppointmentScope,
        limit: int = 50,
        now: datetime | None = None,
    ) -> list[Appointment]:
        current = now or datetime.now(UTC)
        query = select(Appointment).where(
            Appointment.business_id == auth.business.id,
            Appointment.client_user_id == auth.user.id,
        )
        if scope == "upcoming":
            query = query.where(
                Appointment.status == "CONFIRMED",
                Appointment.start_at >= current,
            ).order_by(Appointment.start_at.asc())
        else:
            query = query.where(
                (Appointment.start_at < current) | (Appointment.status != "CONFIRMED")
            ).order_by(Appointment.start_at.desc())
        query = query.limit(min(max(limit, 1), 100))
        return list((await self._session.scalars(query)).all())

    async def is_cancellable(
        self,
        appointment: Appointment,
        *,
        now: datetime | None = None,
    ) -> bool:
        if appointment.status != "CONFIRMED":
            return False
        config = await load_booking_config(self._session, appointment.business_id)
        return appointment.start_at - (now or datetime.now(UTC)) > timedelta(
            minutes=config.cancellation_cutoff_minutes
        )

    async def is_reschedulable(
        self,
        appointment: Appointment,
        *,
        now: datetime | None = None,
    ) -> bool:
        if appointment.status != "CONFIRMED":
            return False
        config = await load_booking_config(self._session, appointment.business_id)
        return appointment.start_at - (now or datetime.now(UTC)) > timedelta(
            minutes=config.reschedule_cutoff_minutes
        )

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[None]:
        """Use the request transaction when auth already opened one."""
        if self._session.in_transaction():
            try:
                yield
                await self._session.commit()
            except Exception:
                await self._session.rollback()
                raise
        else:
            async with self._session.begin():
                yield

    async def _find_by_idempotency_key(
        self,
        business_id: UUID,
        client_user_id: UUID,
        key: str,
    ) -> Appointment | None:
        return await self._session.scalar(
            select(Appointment).where(
                Appointment.business_id == business_id,
                Appointment.client_user_id == client_user_id,
                Appointment.idempotency_key == key,
            )
        )

    async def _ensure_client(self, auth: AuthContext) -> tuple[BusinessClient, bool]:
        inserted = await self._session.scalar(
            pg_insert(BusinessClient)
            .values(business_id=auth.business.id, user_id=auth.user.id)
            .on_conflict_do_nothing(
                index_elements=[BusinessClient.business_id, BusinessClient.user_id]
            )
            .returning(BusinessClient.id)
        )
        client = await self._session.scalar(
            select(BusinessClient)
            .where(
                BusinessClient.business_id == auth.business.id,
                BusinessClient.user_id == auth.user.id,
            )
            .with_for_update()
        )
        if client is None:
            raise AppError(
                code="CLIENT_UNAVAILABLE",
                title="Client unavailable",
                detail="Не удалось открыть профиль клиента.",
                status_code=403,
            )
        return client, inserted is not None

    async def _owned_appointment(
        self,
        auth: AuthContext,
        appointment_id: UUID,
        *,
        for_update: bool = False,
    ) -> Appointment:
        query = select(Appointment).where(
            Appointment.id == appointment_id,
            Appointment.business_id == auth.business.id,
            Appointment.client_user_id == auth.user.id,
        )
        if for_update:
            query = query.with_for_update()
        appointment = await self._session.scalar(query)
        if appointment is None:
            raise _not_found()
        return appointment

    async def _advisory_lock(self, master_id: UUID, day: date) -> None:
        key = f"{master_id}:{day.isoformat()}"
        await self._session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": key},
        )

    def _build_appointment(
        self,
        *,
        auth: AuthContext,
        service: Service,
        master: Master,
        start_at: datetime,
        client_comment: str | None,
        idempotency_key: str | None,
    ) -> Appointment:
        duration = timedelta(minutes=service.duration_minutes)
        end_at = start_at + duration
        return Appointment(
            business_id=auth.business.id,
            client_user_id=auth.user.id,
            master_id=master.id,
            service_id=service.id,
            status="CONFIRMED",
            start_at=start_at,
            end_at=end_at,
            blocked_from=start_at - timedelta(minutes=service.buffer_before_minutes),
            blocked_to=end_at + timedelta(minutes=service.buffer_after_minutes),
            price_minor=service.price_minor,
            currency=service.currency,
            duration_minutes=service.duration_minutes,
            buffer_before_minutes=service.buffer_before_minutes,
            buffer_after_minutes=service.buffer_after_minutes,
            service_name_snapshot=service.name,
            master_name_snapshot=master.name,
            source="MINI_APP",
            client_comment=client_comment,
            idempotency_key=idempotency_key,
            version=1,
            created_by_user_id=auth.user.id,
        )

    def _add_history(
        self,
        *,
        appointment_id: UUID,
        from_status: str | None,
        to_status: str,
        user_id: UUID,
        reason: str | None = None,
    ) -> None:
        self._session.add(
            AppointmentStatusHistory(
                appointment_id=appointment_id,
                from_status=from_status,
                to_status=to_status,
                changed_by_user_id=user_id,
                reason=reason,
            )
        )
