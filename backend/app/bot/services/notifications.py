from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.services.telegram import DeliveryResult, DeliveryStatus, TelegramGateway
from app.infrastructure.db.models import User


class TelegramNotificationService:
    """Foundation for bot notifications.

    Scheduling, reminders and campaigns are intentionally not implemented yet.
    """

    def __init__(self, session: AsyncSession, gateway: TelegramGateway) -> None:
        self._session = session
        self._gateway = gateway

    async def send_client(
        self,
        telegram_id: int,
        text: str,
        *,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> DeliveryResult:
        result = await self._gateway.send_client(telegram_id, text, reply_markup=reply_markup)
        await self._mark_blocked_if_needed(telegram_id, result)
        return result

    async def send_owner(
        self,
        telegram_id: int,
        text: str,
        *,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> DeliveryResult:
        result = await self._gateway.send_owner(telegram_id, text, reply_markup=reply_markup)
        await self._mark_blocked_if_needed(telegram_id, result)
        return result

    async def _mark_blocked_if_needed(self, telegram_id: int, result: DeliveryResult) -> None:
        if result.status is not DeliveryStatus.blocked:
            return
        await self._session.execute(
            update(User).where(User.telegram_id == telegram_id).values(is_blocked_bot=True)
        )
        await self._session.commit()
