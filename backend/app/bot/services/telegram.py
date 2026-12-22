from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.types import InlineKeyboardMarkup

from app.bot.services.users import user_ref

logger = structlog.get_logger(__name__)
MAX_MESSAGE_LENGTH = 4096


class DeliveryStatus(StrEnum):
    sent = "sent"
    blocked = "blocked"
    retry_later = "retry_later"
    failed = "failed"


@dataclass(frozen=True)
class DeliveryResult:
    status: DeliveryStatus
    message_id: int | None = None
    retry_after: int | None = None


class TelegramGateway:
    """Safe outbound Telegram gateway with explicit failure handling.

    Callers get a stable result instead of Telegram exceptions. Message text and
    chat ids are never written to logs in clear form.
    """

    def __init__(
        self,
        bot: Bot,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        max_attempts: int = 2,
    ) -> None:
        self._bot = bot
        self._sleep = sleep
        self._max_attempts = max(1, max_attempts)

    async def send_client(
        self,
        telegram_id: int,
        text: str,
        *,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> DeliveryResult:
        return await self._send(telegram_id, text, reply_markup=reply_markup, kind="client")

    async def send_owner(
        self,
        telegram_id: int,
        text: str,
        *,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> DeliveryResult:
        return await self._send(telegram_id, text, reply_markup=reply_markup, kind="owner")

    async def _send(
        self,
        telegram_id: int,
        text: str,
        *,
        reply_markup: InlineKeyboardMarkup | None,
        kind: str,
    ) -> DeliveryResult:
        normalized = self._normalize(text)
        if not normalized:
            logger.warning("telegram_send_empty", recipient=user_ref(telegram_id), kind=kind)
            return DeliveryResult(status=DeliveryStatus.failed)

        for attempt in range(1, self._max_attempts + 1):
            try:
                message = await self._bot.send_message(
                    chat_id=telegram_id,
                    text=normalized,
                    reply_markup=reply_markup,
                )
            except TelegramForbiddenError:
                logger.warning("telegram_send_blocked", recipient=user_ref(telegram_id), kind=kind)
                return DeliveryResult(status=DeliveryStatus.blocked)
            except TelegramRetryAfter as exc:
                if attempt < self._max_attempts:
                    delay = min(max(exc.retry_after, 1), 30)
                    logger.warning(
                        "telegram_send_retry_after",
                        recipient=user_ref(telegram_id),
                        kind=kind,
                        retry_after=exc.retry_after,
                    )
                    await self._sleep(delay)
                    continue
                logger.warning(
                    "telegram_send_rate_limited",
                    recipient=user_ref(telegram_id),
                    kind=kind,
                    retry_after=exc.retry_after,
                )
                return DeliveryResult(
                    status=DeliveryStatus.retry_later,
                    retry_after=exc.retry_after,
                )
            except TelegramNetworkError:
                logger.warning(
                    "telegram_send_network_error",
                    recipient=user_ref(telegram_id),
                    kind=kind,
                )
                return DeliveryResult(status=DeliveryStatus.failed)
            except TelegramAPIError:
                logger.warning(
                    "telegram_send_api_error",
                    recipient=user_ref(telegram_id),
                    kind=kind,
                )
                return DeliveryResult(status=DeliveryStatus.failed)
            else:
                logger.info(
                    "telegram_message_sent",
                    recipient=user_ref(telegram_id),
                    kind=kind,
                    message_id=message.message_id,
                )
                return DeliveryResult(status=DeliveryStatus.sent, message_id=message.message_id)

        return DeliveryResult(status=DeliveryStatus.failed)

    @staticmethod
    def _normalize(text: str) -> str:
        normalized = text.strip()
        if len(normalized) <= MAX_MESSAGE_LENGTH:
            return normalized
        return normalized[: MAX_MESSAGE_LENGTH - 1] + "…"
