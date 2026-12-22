from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.infrastructure.db.models import (
    Appointment,
    Business,
    BusinessMembership,
    BusinessSettings,
    Notification,
    User,
)


def _price(price_minor: int, currency: str) -> str:
    if currency == "RUB":
        return f"{price_minor // 100} ₽"
    return f"{price_minor / 100:.2f} {currency}"


def _client_name(client: User) -> str:
    return " ".join(part for part in (client.first_name, client.last_name) if part)


def _date_parts(value: datetime, timezone: str) -> tuple[str, str]:
    local = value.astimezone(ZoneInfo(timezone))
    return local.strftime("%d.%m.%Y"), local.strftime("%H:%M")


def _payload(
    appointment: Appointment,
    business: Business,
    address: str | None,
    *,
    client_name: str,
    old_start_at: datetime | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    date, time = _date_parts(appointment.start_at, business.timezone)
    old_date, old_time = (
        _date_parts(old_start_at, business.timezone) if old_start_at else (None, None)
    )
    return {
        "appointment_id": str(appointment.id),
        "business_name": business.name,
        "service_name": appointment.service_name_snapshot,
        "master_name": appointment.master_name_snapshot,
        "date": date,
        "time": time,
        "old_date": old_date,
        "old_time": old_time,
        "price": _price(appointment.price_minor, appointment.currency),
        "client_name": client_name,
        "recipient_name": client_name,
        "address_line": address or "",
        "reason_line": f"\n\nПричина: {reason}" if reason else "",
        "notification_type": "",
    }


class NotificationService:
    """Transactional notification outbox writer.

    Rows are written in the caller's transaction; delivery is done by
    ``app.worker``. No Telegram call happens here.
    """

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    async def enqueue(
        self,
        *,
        business_id: UUID,
        user_id: UUID,
        notification_type: str,
        dedupe_key: str,
        payload: dict[str, Any],
        scheduled_at: datetime,
        appointment_id: UUID | None = None,
    ) -> None:
        timestamp = scheduled_at.astimezone(UTC)
        await self._session.execute(
            pg_insert(Notification)
            .values(
                business_id=business_id,
                user_id=user_id,
                appointment_id=appointment_id,
                type=notification_type,
                channel="TELEGRAM",
                status="PENDING",
                scheduled_at=timestamp,
                next_attempt_at=timestamp,
                max_attempts=self._settings.notification_max_attempts,
                dedupe_key=dedupe_key,
                payload={**payload, "notification_type": notification_type},
            )
            .on_conflict_do_nothing(index_elements=[Notification.dedupe_key])
        )

    async def enqueue_booking_created(
        self,
        appointment: Appointment,
        business: Business,
        client: User,
        *,
        is_new_client: bool,
        now: datetime | None = None,
    ) -> None:
        current = now or datetime.now(UTC)
        address = await self._address(business.id)
        payload = _payload(
            appointment,
            business,
            address,
            client_name=_client_name(client),
        )
        await self.enqueue(
            business_id=business.id,
            user_id=client.id,
            notification_type="booking_confirmed_client",
            dedupe_key=f"appointment:{appointment.id}:confirmed_client",
            payload=payload,
            scheduled_at=current,
            appointment_id=appointment.id,
        )
        # Every new booking uses the same owner-facing message. ``is_new_client``
        # is kept for compatibility with existing callers but does not change it.
        _ = is_new_client
        owner_type = "booking_created_owner"
        for owner in await self._owners(business.id):
            owner_payload = {**payload, "recipient_name": _client_name(owner)}
            await self.enqueue(
                business_id=business.id,
                user_id=owner.id,
                notification_type=owner_type,
                dedupe_key=f"appointment:{appointment.id}:{owner_type}:{owner.id}",
                payload=owner_payload,
                scheduled_at=current,
                appointment_id=appointment.id,
            )
        await self.ensure_reminders(appointment, business, client, now=current)

    async def enqueue_booking_cancelled(
        self,
        appointment: Appointment,
        business: Business,
        client: User,
        *,
        reason: str | None,
        now: datetime | None = None,
    ) -> None:
        current = now or datetime.now(UTC)
        await self.cancel_pending(appointment.id)
        address = await self._address(business.id)
        payload = _payload(
            appointment,
            business,
            address,
            client_name=_client_name(client),
            reason=reason,
        )
        await self.enqueue(
            business_id=business.id,
            user_id=client.id,
            notification_type="booking_cancelled_client",
            dedupe_key=f"appointment:{appointment.id}:cancelled_client",
            payload=payload,
            scheduled_at=current,
            appointment_id=appointment.id,
        )
        for owner in await self._owners(business.id):
            await self.enqueue(
                business_id=business.id,
                user_id=owner.id,
                notification_type="booking_cancelled_owner",
                dedupe_key=f"appointment:{appointment.id}:cancelled_owner:{owner.id}",
                payload={**payload, "recipient_name": _client_name(owner)},
                scheduled_at=current,
                appointment_id=appointment.id,
            )

    async def enqueue_booking_rescheduled(
        self,
        old: Appointment,
        new: Appointment,
        business: Business,
        client: User,
        *,
        now: datetime | None = None,
    ) -> None:
        current = now or datetime.now(UTC)
        await self.cancel_pending(old.id)
        address = await self._address(business.id)
        payload = _payload(
            new,
            business,
            address,
            client_name=_client_name(client),
            old_start_at=old.start_at,
        )
        await self.enqueue(
            business_id=business.id,
            user_id=client.id,
            notification_type="booking_rescheduled_client",
            dedupe_key=f"appointment:{new.id}:rescheduled_client",
            payload=payload,
            scheduled_at=current,
            appointment_id=new.id,
        )
        for owner in await self._owners(business.id):
            await self.enqueue(
                business_id=business.id,
                user_id=owner.id,
                notification_type="booking_rescheduled_owner",
                dedupe_key=f"appointment:{new.id}:rescheduled_owner:{owner.id}",
                payload={**payload, "recipient_name": _client_name(owner)},
                scheduled_at=current,
                appointment_id=new.id,
            )
        await self.ensure_reminders(new, business, client, now=current)

    async def ensure_reminders(
        self,
        appointment: Appointment,
        business: Business,
        client: User,
        *,
        now: datetime | None = None,
    ) -> None:
        if appointment.status != "CONFIRMED" or appointment.start_at <= (now or datetime.now(UTC)):
            return
        current = now or datetime.now(UTC)
        payload = _payload(
            appointment,
            business,
            await self._address(business.id),
            client_name=_client_name(client),
        )
        for hours, notification_type in (
            (24, "reminder_24h_client"),
            (2, "reminder_2h_client"),
        ):
            scheduled_at = appointment.start_at - timedelta(hours=hours)
            if scheduled_at <= current:
                continue
            await self.enqueue(
                business_id=business.id,
                user_id=client.id,
                notification_type=notification_type,
                dedupe_key=f"appointment:{appointment.id}:reminder_{hours}h",
                payload=payload,
                scheduled_at=scheduled_at,
                appointment_id=appointment.id,
            )

    async def cancel_pending(self, appointment_id: UUID) -> None:
        await self._session.execute(
            update(Notification)
            .where(
                Notification.appointment_id == appointment_id,
                Notification.status.in_(["PENDING", "SENDING", "PROCESSING"]),
            )
            .values(status="CANCELLED", updated_at=datetime.now(UTC))
        )

    async def _address(self, business_id: UUID) -> str | None:
        settings = await self._session.get(BusinessSettings, business_id)
        return settings.address if settings else None

    async def _owners(self, business_id: UUID) -> list[User]:
        return list(
            (
                await self._session.scalars(
                    select(User)
                    .join(BusinessMembership, BusinessMembership.user_id == User.id)
                    .where(
                        BusinessMembership.business_id == business_id,
                        BusinessMembership.role == "OWNER",
                        BusinessMembership.is_active.is_(True),
                        User.deleted_at.is_(None),
                        User.anonymized_at.is_(None),
                    )
                )
            ).all()
        )
