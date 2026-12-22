from __future__ import annotations

from aiogram import Router
from aiogram.filters import CommandStart

from app.bot.filters.private_chat import PrivateChatFilter
from app.bot.handlers.start import start_handler


def get_router() -> Router:
    router = Router(name="start")
    router.message.filter(PrivateChatFilter())
    router.message.register(start_handler, CommandStart())
    return router
