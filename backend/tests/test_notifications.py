from __future__ import annotations

import asyncio
from datetime import UTC, datetime, time, timedelta
from uuid import uuid4

import asyncpg
import uuid6
from sqlalchemy import select, update

from app.application.booking.service import BookingService
from app.bot.services.telegram import DeliveryResult, DeliveryStatus
from app.infrastructure.db.models import Appointment, Notification, NotificationPreference, User
from app.infrastructure.db.session import Database
from app.worker.scheduler import ReminderScheduler
from app.worker.worker import NotificationWorker
from tests.auth_utils import create_business, unique_slug, unique_telegram_id
from tests.booking_utils import (
    app_settings,
    create_booking_setup,
    create_client_user,
    load_auth,
    next_weekday,
)

DAY = next_weekday(datetime.now(UTC).date(), 1) + timedelta(days=2)
NOW = datetime.combine(next_weekday(datetime.now(UTC).date(), 1), time(8), tzinfo=UTC)


class FakeGateway:
    def __init__(self, result: DeliveryResult | None = None) -> None:
        self.result = result or DeliveryResult(status=DeliveryStatus.sent, message_id=42)
        self.client_messages: list[tuple[int, str]] = []
        self.owner_messages: list[tuple[int, str]] = []

    async def send_client(self, telegram_id: int, text: str, **_: object) -> DeliveryResult:
        self.client_messages.append((telegram_id, text))
        return self.result

    async def send_owner(self, telegram_id: int, text: str, **_: object) -> DeliveryResult:
        self.owner_messages.append((telegram_id, text))
        return self.result


async def _owner(database_url: str, business_id: object) -> tuple[object, int]:
    telegram_id = unique_telegram_id()
    user_id = uuid6.uuid7()
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "INSERT INTO users (id, telegram_id, first_name, bot_started_at) "
            "VALUES ($1, $2, 'Владелец', now())",
            user_id,
            telegram_id,
        )
        await conn.execute(
            "INSERT INTO business_memberships (id, business_id, user_id, role, is_active) "
            "VALUES ($1, $2, $3, 'OWNER', true)",
            uuid6.uuid7(),
            business_id,
            user_id,
        )
    finally:
        await conn.close()
    return user_id, telegram_id


async def _client_with_bot(database_url: str, business_id: object) -> object:
    user_id = await create_client_user(database_url, business_id, unique_telegram_id())
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "UPDATE users SET bot_started_at = now() WHERE id = $1",
            user_id,
        )
    finally:
        await conn.close()
    return user_id


async def _create(
    database_url: str,
    setup: dict[str, object],
    *,
    start_at: datetime,
    key: str,
) -> Appointment:
    auth = await load_auth(database_url, setup["business_id"], setup["user_id"])
    database = Database(database_url)
    try:
        async with database.session() as session:
            return await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).create(
                auth,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                start_at=start_at,
                client_comment=None,
                idempotency_key=key,
                now=NOW,
            )
    finally:
        await database.dispose()


async def test_outbox_rows_and_reminder_schedule(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    owner_id, _ = await _owner(database_url, setup["business_id"])
    start = datetime.combine(DAY, time(10), tzinfo=UTC)
    appointment = await _create(database_url, setup, start_at=start, key="outbox-key-1")

    database = Database(database_url)
    try:
        async with database.session() as session:
            rows = list(
                (
                    await session.scalars(
                        select(Notification).where(Notification.appointment_id == appointment.id)
                    )
                ).all()
            )
        types = {row.type for row in rows}
        assert "booking_confirmed_client" in types
        assert "booking_created_owner" in types
        assert "reminder_24h_client" in types
        assert "reminder_2h_client" in types
        assert len(rows) == 4
        reminders = {row.type: row for row in rows if row.type.startswith("reminder_")}
        assert reminders["reminder_24h_client"].scheduled_at == start - timedelta(hours=24)
        assert reminders["reminder_2h_client"].scheduled_at == start - timedelta(hours=2)
        assert all(row.status == "PENDING" for row in rows)
        assert owner_id is not None
    finally:
        await database.dispose()

    # Idempotent retry must not add duplicate outbox rows.
    await _create(database_url, setup, start_at=start, key="outbox-key-1")
    database = Database(database_url)
    try:
        async with database.session() as session:
            count = await session.scalar(
                select(Notification.id).where(Notification.appointment_id == appointment.id)
            )
            all_rows = list(
                (
                    await session.scalars(
                        select(Notification).where(Notification.appointment_id == appointment.id)
                    )
                ).all()
            )
        assert count is not None
        assert len(all_rows) == 4
    finally:
        await database.dispose()


async def test_owner_messages_for_create_reschedule_and_cancel(database_url: str) -> None:
    setup = await create_booking_setup(
        database_url,
        cancellation_cutoff_minutes=0,
        reschedule_cutoff_minutes=0,
    )
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    _, owner_telegram_id = await _owner(database_url, setup["business_id"])
    start = datetime.combine(DAY, time(10), tzinfo=UTC)
    appointment = await _create(database_url, setup, start_at=start, key="owner-message-key")
    auth = await load_auth(database_url, setup["business_id"], setup["user_id"])
    database = Database(database_url)
    gateway = FakeGateway()
    try:
        worker = NotificationWorker(
            session_factory=database.session_factory,
            settings=app_settings(database_url),
            gateway=gateway,  # type: ignore[arg-type]
        )
        await worker.run_once(now=NOW)
        async with database.session() as session:
            created = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "booking_created_owner",
                )
            )
        assert created is not None and created.status == "SENT"
        assert created.rendered_text is not None
        assert created.rendered_text.startswith("🆕 Новая запись в MIZA!")
        assert "👤 Клиент:" in created.rendered_text
        assert "💈 Мастер:" in created.rendered_text
        assert "✂️ Услуга:" in created.rendered_text
        assert f"📅 Дата: {DAY.strftime('%d.%m.%Y')}" in created.rendered_text
        assert "🕒 Время: 10:00" in created.rendered_text
        assert "💰 Стоимость: 3000 ₽" in created.rendered_text
        assert (owner_telegram_id, created.rendered_text) in gateway.owner_messages

        async with database.session() as session:
            moved = await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).reschedule(
                auth,
                appointment.id,
                start_at=datetime.combine(DAY, time(12), tzinfo=UTC),
                now=NOW,
            )
        await worker.run_once(now=NOW)
        async with database.session() as session:
            rescheduled = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == moved.id,
                    Notification.type == "booking_rescheduled_owner",
                )
            )
        assert rescheduled is not None and rescheduled.status == "SENT"
        assert rescheduled.rendered_text is not None
        assert rescheduled.rendered_text.startswith("🔄 Запись перенесена")
        assert "Было:" in rescheduled.rendered_text
        assert "🕒 10:00" in rescheduled.rendered_text
        assert "Стало:" in rescheduled.rendered_text
        assert "🕒 12:00" in rescheduled.rendered_text

        async with database.session() as session:
            await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).cancel(auth, moved.id, reason="Не смогу", now=NOW)
        await worker.run_once(now=NOW)
        async with database.session() as session:
            cancelled = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == moved.id,
                    Notification.type == "booking_cancelled_owner",
                )
            )
        assert cancelled is not None and cancelled.status == "SENT"
        assert cancelled.rendered_text is not None
        assert cancelled.rendered_text.startswith("❌ Запись отменена")
        assert "Причина: Не смогу" in cancelled.rendered_text
    finally:
        await database.dispose()


async def test_owner_fanout_and_other_tenant_isolation(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    first_owner, _ = await _owner(database_url, setup["business_id"])
    second_owner, _ = await _owner(database_url, setup["business_id"])
    other_business = await create_business(database_url, unique_slug("other-owner"))
    other_owner, _ = await _owner(database_url, other_business)
    appointment = await _create(
        database_url,
        setup,
        start_at=datetime.combine(DAY, time(10), tzinfo=UTC),
        key="owner-fanout-key",
    )
    database = Database(database_url)
    try:
        async with database.session() as session:
            rows = list(
                (
                    await session.scalars(
                        select(Notification).where(
                            Notification.appointment_id == appointment.id,
                            Notification.type == "booking_created_owner",
                        )
                    )
                ).all()
            )
        recipients = {row.user_id for row in rows}
        assert recipients == {first_owner, second_owner}
        assert other_owner not in recipients
    finally:
        await database.dispose()


async def test_owner_without_started_bot_is_skipped_not_sent(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    owner_telegram_id = unique_telegram_id()
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "INSERT INTO users (id, telegram_id, first_name) VALUES ($1, $2, 'OwnerNoStart')",
            uuid4(),
            owner_telegram_id,
        )
        owner_id = await conn.fetchval(
            "SELECT id FROM users WHERE telegram_id = $1", owner_telegram_id
        )
        await conn.execute(
            "INSERT INTO business_memberships (id, business_id, user_id, role, is_active) "
            "VALUES ($1, $2, $3, 'OWNER', true)",
            uuid6.uuid7(),
            setup["business_id"],
            owner_id,
        )
    finally:
        await conn.close()
    appointment = await _create(
        database_url,
        setup,
        start_at=datetime.combine(DAY, time(10), tzinfo=UTC),
        key="owner-no-start-key",
    )
    database = Database(database_url)
    gateway = FakeGateway()
    try:
        worker = NotificationWorker(
            session_factory=database.session_factory,
            settings=app_settings(database_url),
            gateway=gateway,  # type: ignore[arg-type]
        )
        await worker.run_once(now=NOW)
        async with database.session() as session:
            row = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "booking_created_owner",
                    Notification.user_id == owner_id,
                )
            )
        assert row is not None
        assert row.status == "SKIPPED"
        assert row.last_error == "owner_has_not_started_bot"
        assert not any(
            telegram_id == owner_telegram_id for telegram_id, _ in gateway.owner_messages
        )
    finally:
        await database.dispose()


async def test_cancel_and_reschedule_cancel_stale_reminders(database_url: str) -> None:
    setup = await create_booking_setup(
        database_url,
        cancellation_cutoff_minutes=0,
        reschedule_cutoff_minutes=0,
    )
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    old = await _create(
        database_url,
        setup,
        start_at=datetime.combine(DAY, time(10), tzinfo=UTC),
        key="outbox-old-1",
    )
    auth = await load_auth(database_url, setup["business_id"], setup["user_id"])
    database = Database(database_url)
    try:
        async with database.session() as session:
            moved = await BookingService(
                session=session, settings=app_settings(database_url)
            ).reschedule(
                auth,
                old.id,
                start_at=datetime.combine(DAY, time(12), tzinfo=UTC),
                now=NOW,
            )
        async with database.session() as session:
            old_reminders = list(
                (
                    await session.scalars(
                        select(Notification).where(
                            Notification.appointment_id == old.id,
                            Notification.type.in_(["reminder_24h_client", "reminder_2h_client"]),
                        )
                    )
                ).all()
            )
            new_reminders = list(
                (
                    await session.scalars(
                        select(Notification).where(
                            Notification.appointment_id == moved.id,
                            Notification.type.in_(["reminder_24h_client", "reminder_2h_client"]),
                        )
                    )
                ).all()
            )
            assert old_reminders and all(row.status == "CANCELLED" for row in old_reminders)
            assert new_reminders and all(row.status == "PENDING" for row in new_reminders)
            rescheduled = await session.scalar(
                select(Notification).where(
                    Notification.type == "booking_rescheduled_client",
                    Notification.appointment_id == moved.id,
                )
            )
            assert rescheduled is not None
            assert rescheduled.payload["old_date"] is not None

        async with database.session() as session:
            await BookingService(session=session, settings=app_settings(database_url)).cancel(
                auth, moved.id, reason="Не смогу", now=NOW
            )
        async with database.session() as session:
            cancelled = list(
                (
                    await session.scalars(
                        select(Notification).where(
                            Notification.appointment_id == moved.id,
                            Notification.type.in_(["reminder_24h_client", "reminder_2h_client"]),
                        )
                    )
                ).all()
            )
            assert all(row.status == "CANCELLED" for row in cancelled)
            cancellation = await session.scalar(
                select(Notification).where(
                    Notification.type == "booking_cancelled_client",
                    Notification.appointment_id == moved.id,
                )
            )
            assert cancellation is not None
    finally:
        await database.dispose()


async def test_worker_sends_and_marks_sent(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    appointment = await _create(
        database_url,
        setup,
        start_at=datetime.combine(DAY, time(10), tzinfo=UTC),
        key="worker-key-1",
    )
    database = Database(database_url)
    gateway = FakeGateway()
    try:
        worker = NotificationWorker(
            session_factory=database.session_factory,
            settings=app_settings(database_url),
            gateway=gateway,  # type: ignore[arg-type]
        )
        processed = await worker.run_once(now=NOW)
        assert processed >= 1
        async with database.session() as session:
            row = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "booking_confirmed_client",
                )
            )
            assert row is not None
            assert row.status == "SENT"
            assert row.sent_at is not None
            assert row.rendered_text and "Запись создана" in row.rendered_text
        assert gateway.client_messages
    finally:
        await database.dispose()


async def test_worker_403_dead_and_user_blocked(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    appointment = await _create(
        database_url,
        setup,
        start_at=datetime.combine(DAY, time(10), tzinfo=UTC),
        key="worker-blocked-key",
    )
    database = Database(database_url)
    gateway = FakeGateway(DeliveryResult(status=DeliveryStatus.blocked))
    try:
        worker = NotificationWorker(
            session_factory=database.session_factory,
            settings=app_settings(database_url),
            gateway=gateway,  # type: ignore[arg-type]
        )
        await worker.run_once(now=NOW)
        async with database.session() as session:
            row = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "booking_confirmed_client",
                )
            )
            user = await session.get(User, setup["user_id"])
            assert row is not None and row.status == "DEAD"
            assert user is not None and user.is_blocked_bot is True
    finally:
        await database.dispose()


async def test_worker_retry_backoff_and_max_attempts(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    appointment = await _create(
        database_url,
        setup,
        start_at=datetime.combine(DAY, time(10), tzinfo=UTC),
        key="worker-retry-key",
    )
    database = Database(database_url)
    gateway = FakeGateway(DeliveryResult(status=DeliveryStatus.retry_later, retry_after=90))
    try:
        async with database.session() as session:
            await session.execute(
                update(Notification)
                .where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "booking_confirmed_client",
                )
                .values(max_attempts=1)
            )
            await session.commit()
        worker = NotificationWorker(
            session_factory=database.session_factory,
            settings=app_settings(database_url, notification_max_attempts=1),
            gateway=gateway,  # type: ignore[arg-type]
        )
        await worker.run_once(now=NOW)
        async with database.session() as session:
            row = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "booking_confirmed_client",
                )
            )
            assert row is not None
            assert row.status == "DEAD"
            assert row.last_error == "telegram_retry_after:90"
    finally:
        await database.dispose()


async def test_worker_network_failure_backoff_then_dead(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    appointment = await _create(
        database_url,
        setup,
        start_at=datetime.combine(DAY, time(10), tzinfo=UTC),
        key="worker-network-key",
    )
    database = Database(database_url)
    gateway = FakeGateway(DeliveryResult(status=DeliveryStatus.failed))
    try:
        async with database.session() as session:
            await session.execute(
                update(Notification)
                .where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "booking_confirmed_client",
                )
                .values(max_attempts=2)
            )
            await session.commit()
        worker = NotificationWorker(
            session_factory=database.session_factory,
            settings=app_settings(database_url),
            gateway=gateway,  # type: ignore[arg-type]
        )
        await worker.run_once(now=NOW)
        async with database.session() as session:
            row = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "booking_confirmed_client",
                )
            )
            assert row is not None
            assert row.status == "PENDING"
            assert row.attempts == 1
            assert row.last_error == "telegram_delivery_failed"
            assert row.next_attempt_at > NOW
        await worker.run_once(now=NOW + timedelta(minutes=2))
        async with database.session() as session:
            row = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "booking_confirmed_client",
                )
            )
            assert row is not None and row.status == "DEAD"
    finally:
        await database.dispose()


async def test_worker_stale_recovery_and_preferences(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    appointment = await _create(
        database_url,
        setup,
        start_at=datetime.combine(DAY, time(10), tzinfo=UTC),
        key="worker-preference-key",
    )
    database = Database(database_url)
    gateway = FakeGateway()
    try:
        async with database.session() as session:
            reminder = await session.scalar(
                select(Notification).where(
                    Notification.appointment_id == appointment.id,
                    Notification.type == "reminder_24h_client",
                )
            )
            assert reminder is not None
            reminder.status = "PROCESSING"
            reminder.locked_at = NOW - timedelta(minutes=20)
            session.add(
                NotificationPreference(
                    business_id=setup["business_id"],
                    user_id=setup["user_id"],
                    reminders_enabled=True,
                    reminder_24h_enabled=False,
                    reminder_2h_enabled=True,
                    service_enabled=True,
                )
            )
            await session.commit()
            reminder_id = reminder.id

        worker = NotificationWorker(
            session_factory=database.session_factory,
            settings=app_settings(database_url),
            gateway=gateway,  # type: ignore[arg-type]
        )
        await worker.recover_stale(now=NOW)
        async with database.session() as session:
            row = await session.get(Notification, reminder_id)
            assert row is not None and row.status == "PENDING"
            row.next_attempt_at = NOW
            await session.execute(
                update(Notification)
                .where(Notification.id == reminder_id)
                .values(next_attempt_at=NOW)
            )
            await session.commit()
        await worker.run_once(now=NOW)
        async with database.session() as session:
            row = await session.get(Notification, reminder_id)
            assert row is not None and row.status == "CANCELLED"
    finally:
        await database.dispose()


async def test_concurrent_workers_claim_disjoint_rows(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    database = Database(database_url)
    notification_type = "booking_confirmed_client"
    try:
        async with database.session() as session:
            for index in range(2):
                session.add(
                    Notification(
                        business_id=setup["business_id"],
                        user_id=setup["user_id"],
                        type=notification_type,
                        status="PENDING",
                        scheduled_at=NOW,
                        next_attempt_at=NOW,
                        max_attempts=5,
                        dedupe_key=f"concurrent-{index}-{uuid4().hex}",
                        payload={"notification_type": notification_type},
                    )
                )
            await session.commit()

        first_worker = NotificationWorker(
            session_factory=database.session_factory,
            settings=app_settings(database_url, notification_batch_size=1),
            gateway=FakeGateway(),
        )
        second_worker = NotificationWorker(
            session_factory=database.session_factory,
            settings=app_settings(database_url, notification_batch_size=1),
            gateway=FakeGateway(),
        )
        first, second = await asyncio.gather(
            first_worker.claim_batch(NOW),
            second_worker.claim_batch(NOW),
        )
        assert len(first) == 1
        assert len(second) == 1
        assert set(first).isdisjoint(second)
    finally:
        await database.dispose()


async def test_scheduler_is_idempotent(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    setup["user_id"] = await _client_with_bot(database_url, setup["business_id"])
    appointment = await _create(
        database_url,
        setup,
        start_at=datetime.combine(DAY, time(10), tzinfo=UTC),
        key="scheduler-key",
    )
    database = Database(database_url)
    try:
        async with database.session() as session:
            await session.execute(
                Notification.__table__.delete().where(
                    Notification.appointment_id == appointment.id,
                    Notification.type.in_(["reminder_24h_client", "reminder_2h_client"]),
                )
            )
            await session.commit()
        scheduler = ReminderScheduler(
            session_factory=database.session_factory,
            settings=app_settings(database_url, notification_batch_size=1000),
        )
        await scheduler.run_once(now=NOW)
        await scheduler.run_once(now=NOW)
        async with database.session() as session:
            rows = list(
                (
                    await session.scalars(
                        select(Notification).where(
                            Notification.appointment_id == appointment.id,
                            Notification.type.in_(["reminder_24h_client", "reminder_2h_client"]),
                            Notification.status == "PENDING",
                        )
                    )
                ).all()
            )
        assert len(rows) == 2
    finally:
        await database.dispose()
