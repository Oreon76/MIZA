from __future__ import annotations

from aiogram import F, Router

from app.bot.filters.private_chat import PrivateChatFilter
from app.bot.handlers.miniapp import help_callback, menu_callback, unavailable_handler


def get_router() -> Router:
    router = Router(name="miniapp")
    router.callback_query.filter(PrivateChatFilter())
    router.callback_query.register(unavailable_handler, F.data == "miniapp:unavailable")
    router.callback_query.register(help_callback, F.data == "menu:help")
    router.callback_query.register(menu_callback, F.data == "menu:main")
    return router
