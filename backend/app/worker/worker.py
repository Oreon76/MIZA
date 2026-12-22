from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.application.notifications.templates import render_notification
from app.bot.services.telegram import DeliveryResult, DeliveryStatus, TelegramGateway
from app.core.config import Settings
from app.infrastructure.db.models import (
    Appointment,
    Notification,
    NotificationPreference,
    User,
)

logger = structlog.get_logger(__name__)
RETRY_DELAYS = (60, 300, 900, 3600, 21600)


def _delivery_error(result: DeliveryResult) -> str | None:
    if result.status is DeliveryStatus.blocked:
        return "telegram_forbidden"
    if result.status is DeliveryStatus.retry_later:
        return f"telegram_retry_after:{result.retry_after}"
    if result.status is DeliveryStatus.failed:
        return "telegram_delivery_failed"
    return None


class NotificationWorker:
    """PostgreSQL-backed outbox worker.

    Runs independently from FastAPI. A row is claimed with ``FOR UPDATE SKIP
    LOCKED``; Telegram is never called inside the claim transaction.
    """

    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        gateway: TelegramGateway,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._gateway = gateway

    async def recover_stale(self, now: datetime | None = None) -> int:
        current = now or datetime.now(UTC)
        threshold = current - timedelta(seconds=self._settings.notification_stale_seconds)
        async with self._session_factory() as session:
            result = await session.execute(
                update(Notification)
                .where(
                    Notification.status.in_(["PROCESSING", "SENDING"]),
                    Notification.locked_at.is_not(None),
                    Notification.locked_at < threshold,
                )
                .values(
                    status="PENDING",
                    locked_at=None,
                    next_attempt_at=current,
                    updated_at=current,
                )
            )
            await session.commit()
        recovered = getattr(result, "rowcount", 0) or 0
        if recovered:
            logger.warning("notification_stale_recovered", count=recovered)
        return recovered

    async def claim_batch(self, now: datetime | None = None) -> list[UUID]:
        current = now or datetime.now(UTC)
        async with self._session_factory() as session, session.begin():
            rows = list(
                (
                    await session.scalars(
                        select(Notification)
                        .where(
                            Notification.status == "PENDING",
                            Notification.next_attempt_at <= current,
                        )
                        .order_by(Notification.next_attempt_at, Notification.created_at)
                        .limit(self._settings.notification_batch_size)
                        .with_for_update(skip_locked=True)
                    )
                ).all()
            )
            for row in rows:
                row.status = "PROCESSING"
                row.locked_at = current
                row.attempts += 1
                row.updated_at = current
            return [row.id for row in rows]

    async def run_once(self, now: datetime | None = None) -> int:
        current = now or datetime.now(UTC)
        await self.recover_stale(current)
        ids = await self.claim_batch(current)
        for notification_id in ids:
            try:
                await self.process(notification_id, now=current)
            except Exception as exc:
                logger.error(
                    "notification_process_failed",
                    notification_id=str(notification_id),
                    error_type=type(exc).__name__,
                )
        return len(ids)

    async def process(self, notification_id: UUID, *, now: datetime | None = None) -> None:
        current = now or datetime.now(UTC)
        async with self._session_factory() as session:
            notification = await session.get(Notification, notification_id)
            if notification is None or notification.status != "PROCESSING":
                return

            owner_notification = notification.type.endswith("_owner")
            owner = (
                await session.get(User, notification.user_id)
                if owner_notification
                else None
            )
            if owner_notification and (
                owner is None or owner.bot_started_at is None or owner.is_blocked_bot
            ):
                # Telegram cannot message a user who has not pressed Start.
                # Keep the row visible in history instead of silently dropping it.
                skip_error = (
                    "owner_has_not_started_bot"
                    if owner is None or owner.bot_started_at is None
                    else "owner_blocked_bot"
                )
                await self._finish(
                    session,
                    notification,
                    "SKIPPED",
                    current,
                    error=skip_error,
                )
                return

            if not await self._is_allowed(session, notification, current):
                await self._finish(session, notification, "CANCELLED", current)
                return

            try:
                text = await render_notification(
                    session,
                    business_id=notification.business_id,
                    notification_type=notification.type,
                    payload=notification.payload,
                )
            except Exception as exc:
                await self._finish(
                    session,
                    notification,
                    "DEAD",
                    current,
                    error=f"template_error:{type(exc).__name__}",
                )
                return

            user = await session.get(User, notification.user_id)
            if user is None:
                await self._finish(session, notification, "CANCELLED", current)
                return

            if notification.type.endswith("_owner"):
                result = await self._gateway.send_owner(user.telegram_id, text)
            else:
                result = await self._gateway.send_client(user.telegram_id, text)

            if result.status is DeliveryStatus.sent:
                notification.status = "SENT"
                notification.sent_at = current
                notification.telegram_message_id = result.message_id
                notification.rendered_text = text
                notification.locked_at = None
                notification.last_error = None
                notification.updated_at = current
                await session.commit()
                return

            error = _delivery_error(result)
            if result.status is DeliveryStatus.blocked:
                user.is_blocked_bot = True
                await self._finish(session, notification, "DEAD", current, error=error)
                return

            if result.status is DeliveryStatus.retry_later:
                if notification.attempts >= notification.max_attempts:
                    await self._finish(session, notification, "DEAD", current, error=error)
                    return
                delay = max(result.retry_after or 60, 1)
                notification.status = "PENDING"
                notification.next_attempt_at = current + timedelta(seconds=delay)
                notification.locked_at = None
                notification.last_error = error
                notification.updated_at = current
                await session.commit()
                return

            if notification.attempts >= notification.max_attempts:
                await self._finish(session, notification, "DEAD", current, error=error)
                return
            delay = RETRY_DELAYS[min(notification.attempts - 1, len(RETRY_DELAYS) - 1)]
            notification.status = "PENDING"
            notification.next_attempt_at = current + timedelta(seconds=delay)
            notification.locked_at = None
            notification.last_error = error
            notification.updated_at = current
            await session.commit()

    async def _is_allowed(
        self,
        session: AsyncSession,
        notification: Notification,
        now: datetime,
    ) -> bool:
        user = await session.get(User, notification.user_id)
        if (
            user is None
            or user.deleted_at is not None
            or user.anonymized_at is not None
            or user.bot_started_at is None
            or user.is_blocked_bot
        ):
            return False

        preference = None
        if not notification.type.endswith("_owner"):
            preference = await session.get(
                NotificationPreference,
                (notification.business_id, notification.user_id),
            )
        if preference is not None:
            if notification.type.startswith("reminder_") and not preference.reminders_enabled:
                return False
            if notification.type == "reminder_24h_client" and not preference.reminder_24h_enabled:
                return False
            if notification.type == "reminder_2h_client" and not preference.reminder_2h_enabled:
                return False
            if not notification.type.startswith("reminder_") and not preference.service_enabled:
                return False

        if notification.type.startswith(
            ("reminder_", "booking_confirmed", "booking_created", "new_client")
        ):
            appointment = (
                await session.get(Appointment, notification.appointment_id)
                if notification.appointment_id
                else None
            )
            if (
                appointment is None
                or appointment.status != "CONFIRMED"
                or appointment.start_at <= now
            ):
                return False
        return True

    async def _finish(
        self,
        session: AsyncSession,
        notification: Notification,
        status: str,
        now: datetime,
        *,
        error: str | None = None,
    ) -> None:
        notification.status = status
        notification.locked_at = None
        notification.last_error = error
        notification.updated_at = now
        await session.commit()
        logger.info(
            "notification_finished",
            notification_id=str(notification.id),
            status=status,
            notification_type=notification.type,
            attempts=notification.attempts,
        )
