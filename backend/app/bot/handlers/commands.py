from __future__ import annotations

from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import help_keyboard, main_menu_keyboard
from app.bot.services.business import resolve_business
from app.bot.texts import cancel_text, help_text, menu_text
from app.core.config import Settings


async def _stored_business_param(state: FSMContext) -> str | None:
    data = await state.get_data()
    slug = data.get("business_slug")
    return f"b_{slug}" if isinstance(slug, str) and slug else None


async def help_handler(
    message: Message,
    state: FSMContext,
    settings: Settings,
) -> None:
    await message.answer(
        help_text(),
        reply_markup=help_keyboard(settings.mini_app_url, await _stored_business_param(state)),
    )


async def menu_handler(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    start_param = await _stored_business_param(state)
    business = await resolve_business(session, settings, start_param)
    await message.answer(
        menu_text(business),
        reply_markup=main_menu_keyboard(settings.mini_app_url, start_param),
    )


async def cancel_handler(
    message: Message,
    state: FSMContext,
    settings: Settings,
) -> None:
    await state.clear()
    await message.answer(
        cancel_text(),
        reply_markup=main_menu_keyboard(settings.mini_app_url),
    )
