from __future__ import annotations

from aiogram import Router

from app.bot.filters.private_chat import PrivateChatFilter
from app.bot.handlers.errors import error_handler, unknown_handler


def get_router() -> Router:
    router = Router(name="errors")
    router.message.filter(PrivateChatFilter())
    router.callback_query.filter(PrivateChatFilter())
    router.message.register(unknown_handler)
    router.errors.register(error_handler)
    return router
