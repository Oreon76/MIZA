from __future__ import annotations

from aiogram.enums import ChatType
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message


class PrivateChatFilter(BaseFilter):
    """MIZA bot works only in private chats with a user."""

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        message = event if isinstance(event, Message) else event.message
        chat = getattr(message, "chat", None)
        return bool(chat and chat.type == ChatType.PRIVATE)
