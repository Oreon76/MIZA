from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, time, timedelta

import asyncpg
import pytest
import uuid6
from sqlalchemy import func, select

from app.application.booking.availability import get_availability
from app.application.booking.service import BookingService
from app.core.errors import AppError
from app.infrastructure.db.models import Appointment
from app.infrastructure.db.session import Database
from tests.auth_utils import unique_telegram_id
from tests.booking_utils import (
    app_settings,
    create_booking_setup,
    create_client_user,
    load_auth,
    next_weekday,
)

TEST_NOW = datetime(2026, 12, 7, 8, 0, tzinfo=UTC)
TEST_DAY = next_weekday(date(2026, 12, 7), 1)


async def _make_booking(
    database_url: str,
    setup: dict[str, object],
    *,
    start_at: datetime,
    key: str,
) -> Appointment:
    auth = await load_auth(
        database_url,
        setup["business_id"],  # type: ignore[arg-type]
        setup["user_id"],  # type: ignore[arg-type]
    )
    database = Database(database_url)
    try:
        async with database.session() as session:
            return await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).create(
                auth,
                service_id=setup["service_id"],  # type: ignore[arg-type]
                master_id=setup["master_id"],  # type: ignore[arg-type]
                start_at=start_at,
                client_comment=None,
                idempotency_key=key,
                now=TEST_NOW,
            )
    finally:
        await database.dispose()


async def test_availability_and_booking_snapshot(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    user_id = await create_client_user(database_url, setup["business_id"], unique_telegram_id())
    setup["user_id"] = user_id
    auth = await load_auth(database_url, setup["business_id"], user_id)

    database = Database(database_url)
    try:
        async with database.session() as session:
            result = await get_availability(
                session,
                business=auth.business,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                date_from=TEST_DAY,
                date_to=TEST_DAY,
                now=TEST_NOW,
            )
            assert result.days[0].is_available
            assert result.days[0].slots[0].start_at.strftime("%H:%M") == "10:00"

        async with database.session() as session:
            appointment = await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).create(
                auth,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                start_at=datetime.combine(TEST_DAY, time(10), tzinfo=UTC),
                client_comment="Коротко",
                idempotency_key="booking-key-1",
                now=TEST_NOW,
            )
            assert appointment.status == "CONFIRMED"
            assert appointment.price_minor == 300000
            assert appointment.duration_minutes == 60
            assert appointment.blocked_from == appointment.start_at
            assert appointment.blocked_to == appointment.end_at
    finally:
        await database.dispose()

    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        service = await conn.fetchrow(
            "SELECT price_minor FROM services WHERE id = $1", setup["service_id"]
        )
        assert service["price_minor"] == 300000
        await conn.execute(
            "UPDATE services SET price_minor = 999900 WHERE id = $1",
            setup["service_id"],
        )
    finally:
        await conn.close()

    database = Database(database_url)
    try:
        async with database.session() as session:
            stored = await session.scalar(
                select(Appointment).where(Appointment.idempotency_key == "booking-key-1")
            )
            assert stored is not None
            assert stored.price_minor == 300000
            availability = await get_availability(
                session,
                business=auth.business,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                date_from=TEST_DAY,
                date_to=TEST_DAY,
                now=TEST_NOW,
            )
            assert all(slot.start_at.hour != 10 for slot in availability.days[0].slots)
    finally:
        await database.dispose()


async def test_idempotency_returns_same_booking(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    user_id = await create_client_user(database_url, setup["business_id"], unique_telegram_id())
    setup["user_id"] = user_id
    start = datetime.combine(TEST_DAY, time(10), tzinfo=UTC)

    first = await _make_booking(database_url, setup, start_at=start, key="same-key-1")
    second = await _make_booking(database_url, setup, start_at=start, key="same-key-1")
    assert first.id == second.id

    with pytest.raises(AppError) as conflict:
        await _make_booking(
            database_url,
            setup,
            start_at=datetime.combine(TEST_DAY, time(11), tzinfo=UTC),
            key="same-key-1",
        )
    assert conflict.value.code == "IDEMPOTENCY_CONFLICT"


async def test_concurrent_booking_only_one_wins(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    user_id = await create_client_user(database_url, setup["business_id"], unique_telegram_id())
    setup["user_id"] = user_id
    start = datetime.combine(TEST_DAY, time(11), tzinfo=UTC)
    auth_a = await load_auth(database_url, setup["business_id"], user_id)
    auth_b = await load_auth(database_url, setup["business_id"], user_id)
    database_a = Database(database_url)
    database_b = Database(database_url)

    async def attempt(auth, key: str):
        database = database_a if key.endswith("a") else database_b
        async with database.session() as session:
            return await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).create(
                auth,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                start_at=start,
                client_comment=None,
                idempotency_key=key,
                now=TEST_NOW,
            )

    try:
        results = await asyncio.gather(
            attempt(auth_a, "parallel-a"),
            attempt(auth_b, "parallel-b"),
            return_exceptions=True,
        )
    finally:
        await database_a.dispose()
        await database_b.dispose()

    successes = [item for item in results if isinstance(item, Appointment)]
    failures = [item for item in results if isinstance(item, AppError)]
    assert len(successes) == 1
    assert len(failures) == 1
    assert failures[0].code in {"SLOT_TAKEN", "SLOT_UNAVAILABLE"}

    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        count = await conn.fetchval(
            "SELECT count(*) FROM appointments WHERE master_id = $1 AND status = 'CONFIRMED'",
            setup["master_id"],
        )
        assert count == 1
    finally:
        await conn.close()


async def test_cancel_and_reschedule(database_url: str) -> None:
    setup = await create_booking_setup(
        database_url,
        cancellation_cutoff_minutes=0,
        reschedule_cutoff_minutes=0,
    )
    user_id = await create_client_user(database_url, setup["business_id"], unique_telegram_id())
    setup["user_id"] = user_id
    auth = await load_auth(database_url, setup["business_id"], user_id)
    database = Database(database_url)
    try:
        async with database.session() as session:
            booking = await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).create(
                auth,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                start_at=datetime.combine(TEST_DAY, time(10), tzinfo=UTC),
                client_comment=None,
                idempotency_key="cancel-key-1",
                now=TEST_NOW,
            )

        async with database.session() as session:
            cancelled = await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).cancel(auth, booking.id, reason="Не смогу", now=TEST_NOW)
            assert cancelled.status == "CANCELLED_BY_CLIENT"
            assert cancelled.cancellation_reason == "Не смогу"

        async with database.session() as session:
            availability = await get_availability(
                session,
                business=auth.business,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                date_from=TEST_DAY,
                date_to=TEST_DAY,
                now=TEST_NOW,
            )
            assert any(slot.start_at.hour == 10 for slot in availability.days[0].slots)

        # A cancelled record cannot be rescheduled.
        async with database.session() as session:
            with pytest.raises(AppError) as inactive:
                await BookingService(
                    session=session,
                    settings=app_settings(database_url),
                ).reschedule(
                    auth,
                    booking.id,
                    start_at=datetime.combine(TEST_DAY, time(12), tzinfo=UTC),
                    now=TEST_NOW,
                )
            assert inactive.value.code == "APPOINTMENT_NOT_ACTIVE"
    finally:
        await database.dispose()


async def test_reschedule_creates_new_and_keeps_old_history(database_url: str) -> None:
    setup = await create_booking_setup(
        database_url,
        cancellation_cutoff_minutes=0,
        reschedule_cutoff_minutes=0,
    )
    user_id = await create_client_user(database_url, setup["business_id"], unique_telegram_id())
    setup["user_id"] = user_id
    auth = await load_auth(database_url, setup["business_id"], user_id)
    database = Database(database_url)
    try:
        async with database.session() as session:
            old = await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).create(
                auth,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                start_at=datetime.combine(TEST_DAY, time(10), tzinfo=UTC),
                client_comment=None,
                idempotency_key="reschedule-key-1",
                now=TEST_NOW,
            )

        async with database.session() as session:
            new = await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).reschedule(
                auth,
                old.id,
                start_at=datetime.combine(TEST_DAY, time(12), tzinfo=UTC),
                now=TEST_NOW,
            )
            assert new.id != old.id
            assert new.status == "CONFIRMED"
            assert new.rescheduled_from_id == old.id

        async with database.session() as session:
            old_after = await session.get(Appointment, old.id)
            assert old_after is not None
            assert old_after.status == "RESCHEDULED"
            assert old_after.rescheduled_to_id == new.id
            count = await session.scalar(
                select(func.count())
                .select_from(Appointment)
                .where(
                    Appointment.master_id == setup["master_id"],
                    Appointment.status == "CONFIRMED",
                )
            )
            assert count == 1
    finally:
        await database.dispose()


async def test_break_and_past_horizon(database_url: str) -> None:
    setup = await create_booking_setup(
        database_url,
        duration_minutes=60,
        break_start=time(12),
        break_end=time(13),
        horizon_days=10,
    )
    user_id = await create_client_user(database_url, setup["business_id"], unique_telegram_id())
    auth = await load_auth(database_url, setup["business_id"], user_id)
    database = Database(database_url)
    try:
        async with database.session() as session:
            result = await get_availability(
                session,
                business=auth.business,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                date_from=TEST_DAY,
                date_to=TEST_DAY,
                now=TEST_NOW,
            )
            starts = {slot.start_at.strftime("%H:%M") for slot in result.days[0].slots}
            assert "11:00" in starts
            assert "11:30" not in starts
            assert "12:00" not in starts
            assert "13:00" in starts

        async with database.session() as session:
            past = await get_availability(
                session,
                business=auth.business,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                date_from=TEST_DAY - timedelta(days=1),
                date_to=TEST_DAY - timedelta(days=1),
                now=TEST_NOW,
            )
            assert past.days[0].reason == "PAST"

            horizon = await get_availability(
                session,
                business=auth.business,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                date_from=TEST_DAY + timedelta(days=11),
                date_to=TEST_DAY + timedelta(days=11),
                now=TEST_NOW,
            )
            assert horizon.days[0].reason == "HORIZON"
    finally:
        await database.dispose()


async def test_cancellation_cutoff(database_url: str) -> None:
    setup = await create_booking_setup(
        database_url,
        cancellation_cutoff_minutes=120,
    )
    user_id = await create_client_user(database_url, setup["business_id"], unique_telegram_id())
    auth = await load_auth(database_url, setup["business_id"], user_id)
    database = Database(database_url)
    try:
        async with database.session() as session:
            booking = await BookingService(
                session=session,
                settings=app_settings(database_url),
            ).create(
                auth,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                start_at=datetime.combine(TEST_DAY, time(10), tzinfo=UTC),
                client_comment=None,
                idempotency_key="cutoff-key-1",
                now=TEST_NOW,
            )

        async with database.session() as session:
            with pytest.raises(AppError) as cutoff:
                await BookingService(
                    session=session,
                    settings=app_settings(database_url),
                ).cancel(
                    auth,
                    booking.id,
                    reason=None,
                    now=datetime(2026, 12, 7, 9, 0, tzinfo=UTC),
                )
            assert cutoff.value.code == "BOOKING_CUTOFF"
    finally:
        await database.dispose()


async def test_dst_transition_uses_iana_timezone(database_url: str) -> None:
    for day, expected_offset, now in [
        (date(2026, 3, 8), timedelta(hours=-4), datetime(2026, 3, 8, 12, tzinfo=UTC)),
        (date(2026, 11, 1), timedelta(hours=-5), datetime(2026, 11, 1, 12, tzinfo=UTC)),
    ]:
        setup = await create_booking_setup(
            database_url,
            timezone_name="America/New_York",
            weekdays=(0,),
        )
        user_id = await create_client_user(database_url, setup["business_id"], unique_telegram_id())
        auth = await load_auth(database_url, setup["business_id"], user_id)
        database = Database(database_url)
        try:
            async with database.session() as session:
                result = await get_availability(
                    session,
                    business=auth.business,
                    service_id=setup["service_id"],
                    master_id=setup["master_id"],
                    date_from=day,
                    date_to=day,
                    now=now,
                )
                slot = result.days[0].slots[0]
                assert slot.start_at.hour == 10
                assert slot.start_at.utcoffset() == expected_offset
        finally:
            await database.dispose()


async def test_closed_day_exception_and_timezone(database_url: str) -> None:
    setup = await create_booking_setup(database_url, timezone_name="Europe/Moscow")
    user_id = await create_client_user(database_url, setup["business_id"], unique_telegram_id())
    auth = await load_auth(database_url, setup["business_id"], user_id)
    database = Database(database_url)
    try:
        async with database.session() as session:
            result = await get_availability(
                session,
                business=auth.business,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                date_from=TEST_DAY,
                date_to=TEST_DAY,
                now=datetime(2026, 12, 7, 6, 0, tzinfo=UTC),
            )
            slot = result.days[0].slots[0]
            assert slot.start_at.hour == 10
            assert slot.start_at.utcoffset() == timedelta(hours=3)
    finally:
        await database.dispose()

    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "INSERT INTO schedule_exceptions "
            "(id, master_id, date, is_day_off, reason) VALUES ($1, $2, $3, true, 'Отпуск')",
            uuid6.uuid7(),
            setup["master_id"],
            TEST_DAY,
        )
    finally:
        await conn.close()

    database = Database(database_url)
    try:
        async with database.session() as session:
            result = await get_availability(
                session,
                business=auth.business,
                service_id=setup["service_id"],
                master_id=setup["master_id"],
                date_from=TEST_DAY,
                date_to=TEST_DAY,
                now=datetime(2026, 12, 7, 6, 0, tzinfo=UTC),
            )
            assert result.days[0].is_available is False
            assert result.days[0].reason == "DAY_OFF"
    finally:
        await database.dispose()
