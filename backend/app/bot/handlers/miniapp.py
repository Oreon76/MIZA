from __future__ import annotations

from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import help_keyboard, main_menu_keyboard
from app.bot.services.business import resolve_business
from app.bot.texts import help_text, menu_text, mini_app_unavailable_text
from app.core.config import Settings


async def unavailable_handler(callback: CallbackQuery) -> None:
    await callback.answer(mini_app_unavailable_text(), show_alert=True)


async def _replace_message(callback: CallbackQuery, text: str, reply_markup: object) -> None:
    if isinstance(callback.message, Message):
        await callback.message.edit_text(text, reply_markup=reply_markup)  # type: ignore[arg-type]
    elif callback.from_user is not None and callback.bot is not None:
        await callback.bot.send_message(
            chat_id=callback.from_user.id,
            text=text,
            reply_markup=reply_markup,  # type: ignore[arg-type]
        )


async def help_callback(
    callback: CallbackQuery,
    state: FSMContext,
    settings: Settings,
) -> None:
    data = await state.get_data()
    slug = data.get("business_slug")
    start_param = f"b_{slug}" if isinstance(slug, str) and slug else None
    await _replace_message(callback, help_text(), help_keyboard(settings.mini_app_url, start_param))
    await callback.answer()


async def menu_callback(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    data = await state.get_data()
    slug = data.get("business_slug")
    start_param = f"b_{slug}" if isinstance(slug, str) and slug else None
    business = await resolve_business(session, settings, start_param)
    await _replace_message(
        callback,
        menu_text(business),
        main_menu_keyboard(settings.mini_app_url, start_param),
    )
    await callback.answer()
