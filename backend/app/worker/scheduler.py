from __future__ import annotations

from datetime import UTC, datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.application.notifications.service import NotificationService
from app.core.config import Settings
from app.infrastructure.db.models import Appointment, Business, Notification, User

logger = structlog.get_logger(__name__)


class ReminderScheduler:
    """Idempotent reminder planner backed by PostgreSQL."""

    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings

    async def run_once(self, now: datetime | None = None) -> int:
        current = now or datetime.now(UTC)
        await self.cancel_stale(current)
        created = 0
        async with self._session_factory() as session:
            appointments = list(
                (
                    await session.scalars(
                        select(Appointment)
                        .where(
                            Appointment.status == "CONFIRMED",
                            Appointment.start_at > current,
                        )
                        .order_by(Appointment.start_at)
                        .limit(self._settings.notification_batch_size)
                    )
                ).all()
            )
            for appointment in appointments:
                business = await session.get(Business, appointment.business_id)
                client = await session.get(User, appointment.client_user_id)
                if business is None or client is None:
                    continue
                service = NotificationService(session, self._settings)
                before = await session.scalar(
                    select(Notification.id).where(
                        Notification.appointment_id == appointment.id,
                        Notification.type.in_(["reminder_24h_client", "reminder_2h_client"]),
                        Notification.status == "PENDING",
                    )
                )
                await service.ensure_reminders(appointment, business, client, now=current)
                after = await session.scalar(
                    select(Notification.id).where(
                        Notification.appointment_id == appointment.id,
                        Notification.type.in_(["reminder_24h_client", "reminder_2h_client"]),
                        Notification.status == "PENDING",
                    )
                )
                if before is None and after is not None:
                    created += 1
            await session.commit()
        if created:
            logger.info("notification_reminders_ensured", appointments=created)
        return created

    async def cancel_stale(self, now: datetime | None = None) -> int:
        current = now or datetime.now(UTC)
        async with self._session_factory() as session:
            rows = list(
                (
                    await session.scalars(
                        select(Notification).where(
                            Notification.status == "PENDING",
                            Notification.type.in_(["reminder_24h_client", "reminder_2h_client"]),
                        )
                    )
                ).all()
            )
            cancelled = 0
            for notification in rows:
                appointment = (
                    await session.get(Appointment, notification.appointment_id)
                    if notification.appointment_id
                    else None
                )
                if (
                    appointment is None
                    or appointment.status != "CONFIRMED"
                    or appointment.start_at <= current
                ):
                    notification.status = "CANCELLED"
                    notification.updated_at = current
                    cancelled += 1
            if cancelled:
                await session.commit()
        if cancelled:
            logger.info("notification_stale_reminders_cancelled", count=cancelled)
        return cancelled
