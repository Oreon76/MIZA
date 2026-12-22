from __future__ import annotations

import structlog
from aiogram.filters import CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import main_menu_keyboard
from app.bot.services.business import resolve_business
from app.bot.services.users import touch_bot_user, user_ref
from app.bot.texts import account_unavailable_text, start_greeting
from app.core.config import Settings

logger = structlog.get_logger(__name__)


async def start_handler(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    if message.from_user is None:
        return

    await state.clear()
    business = await resolve_business(session, settings, command.args)
    user = await touch_bot_user(session, message.from_user)

    if user is None:
        await message.answer(
            account_unavailable_text(),
            reply_markup=main_menu_keyboard(settings.mini_app_url, command.args),
        )
        return

    if business is not None:
        await state.update_data(business_slug=business.slug)

    await message.answer(
        start_greeting(),
        reply_markup=main_menu_keyboard(settings.mini_app_url, command.args),
    )
    logger.info(
        "bot_started",
        user_ref=user_ref(user.telegram_id),
        business_slug=business.slug if business is not None else None,
    )
