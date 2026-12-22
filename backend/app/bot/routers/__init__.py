"""aiogram routers."""

from collections.abc import Sequence

from aiogram import Router

from app.bot.routers.commands import get_router as get_commands_router
from app.bot.routers.errors import get_router as get_errors_router
from app.bot.routers.miniapp import get_router as get_miniapp_router
from app.bot.routers.start import get_router as get_start_router


def build_routers() -> Sequence[Router]:
    """Create fresh routers because aiogram forbids attaching one router twice."""
    return (
        get_start_router(),
        get_commands_router(),
        get_miniapp_router(),
        get_errors_router(),
    )


__all__ = ["build_routers"]
