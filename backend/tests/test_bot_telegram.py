from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.methods import SendMessage
from sqlalchemy import select

from app.bot.services.notifications import TelegramNotificationService
from app.bot.services.telegram import DeliveryStatus, TelegramGateway
from app.infrastructure.db.models import User
from app.infrastructure.db.session import Database
from tests.auth_utils import unique_telegram_id


def _method() -> SendMessage:
    return SendMessage(chat_id=1, text="test")


async def test_gateway_sends_and_truncates() -> None:
    bot = SimpleNamespace(send_message=AsyncMock(return_value=SimpleNamespace(message_id=10)))
    gateway = TelegramGateway(bot)  # type: ignore[arg-type]
    result = await gateway.send_client(1, "x" * 5000)
    assert result.status is DeliveryStatus.sent
    assert result.message_id == 10
    sent_text = bot.send_message.await_args.kwargs["text"]
    assert len(sent_text) == 4096
    assert sent_text.endswith("…")


async def test_gateway_blocked_is_not_retried() -> None:
    bot = SimpleNamespace(
        send_message=AsyncMock(
            side_effect=TelegramForbiddenError(_method(), "bot was blocked by the user")
        )
    )
    gateway = TelegramGateway(bot)  # type: ignore[arg-type]
    result = await gateway.send_owner(1, "hello")
    assert result.status is DeliveryStatus.blocked
    assert bot.send_message.await_count == 1


async def test_gateway_retry_after_retries_once() -> None:
    bot = SimpleNamespace(
        send_message=AsyncMock(
            side_effect=[
                TelegramRetryAfter(_method(), "Too Many Requests", 3),
                SimpleNamespace(message_id=11),
            ]
        )
    )
    delays: list[float] = []

    async def sleep(delay: float) -> None:
        delays.append(delay)

    gateway = TelegramGateway(bot, sleep=sleep)  # type: ignore[arg-type]
    result = await gateway.send_client(1, "hello")
    assert result.status is DeliveryStatus.sent
    assert delays == [3]
    assert bot.send_message.await_count == 2


async def test_gateway_returns_retry_after_after_last_attempt() -> None:
    bot = SimpleNamespace(
        send_message=AsyncMock(side_effect=TelegramRetryAfter(_method(), "Too Many Requests", 7))
    )
    gateway = TelegramGateway(bot, sleep=AsyncMock())  # type: ignore[arg-type]
    result = await gateway.send_client(1, "hello")
    assert result.status is DeliveryStatus.retry_later
    assert result.retry_after == 7


async def test_gateway_handles_network_and_api_errors() -> None:
    network_bot = SimpleNamespace(
        send_message=AsyncMock(side_effect=TelegramNetworkError(_method(), "network down"))
    )
    network = await TelegramGateway(network_bot).send_client(1, "hello")  # type: ignore[arg-type]
    assert network.status is DeliveryStatus.failed

    api_bot = SimpleNamespace(
        send_message=AsyncMock(side_effect=TelegramBadRequest(_method(), "bad request"))
    )
    api = await TelegramGateway(api_bot).send_client(1, "hello")  # type: ignore[arg-type]
    assert api.status is DeliveryStatus.failed


async def test_gateway_rejects_empty_text() -> None:
    bot = SimpleNamespace(send_message=AsyncMock())
    result = await TelegramGateway(bot).send_client(1, "   ")  # type: ignore[arg-type]
    assert result.status is DeliveryStatus.failed
    bot.send_message.assert_not_awaited()


async def test_notification_service_marks_blocked_user(database_url: str) -> None:
    telegram_id = unique_telegram_id()
    database = Database(database_url)
    try:
        async with database.session() as session:
            session.add(User(telegram_id=telegram_id, first_name="Blocked"))
            await session.commit()

            bot = SimpleNamespace(
                send_message=AsyncMock(
                    side_effect=TelegramForbiddenError(_method(), "bot was blocked")
                )
            )
            service = TelegramNotificationService(
                session,
                TelegramGateway(bot),  # type: ignore[arg-type]
            )
            result = await service.send_client(telegram_id, "hello")
            assert result.status is DeliveryStatus.blocked

            user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
            assert user is not None
            assert user.is_blocked_bot is True
    finally:
        await database.dispose()
