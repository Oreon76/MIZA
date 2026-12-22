from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command

from app.bot.filters.private_chat import PrivateChatFilter
from app.bot.handlers.commands import cancel_handler, help_handler, menu_handler


def get_router() -> Router:
    router = Router(name="commands")
    router.message.filter(PrivateChatFilter())
    router.message.register(help_handler, Command("help"))
    router.message.register(menu_handler, Command("menu"))
    router.message.register(cancel_handler, Command("cancel"))
    return router
