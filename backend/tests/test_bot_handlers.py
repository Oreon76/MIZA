from __future__ import annotations

from aiogram.filters import CommandObject
from sqlalchemy import func, select

from app.bot.handlers.commands import cancel_handler, help_handler, menu_handler
from app.bot.handlers.start import start_handler
from app.bot.texts import start_greeting
from app.core.config import Settings
from app.infrastructure.db.models import User
from app.infrastructure.db.session import Database
from tests.auth_utils import create_business, unique_slug, unique_telegram_id
from tests.bot_utils import bot_settings, fake_message, fake_state


def _settings(database_url: str, slug: str, **overrides: object) -> Settings:
    return bot_settings(
        database_url,
        default_business_slug=slug,
        default_business_name=f"Test {slug}",
        **overrides,
    )


def test_start_greeting_is_exact() -> None:
    assert start_greeting() == (
        "Добро пожаловать в MIZA ✂️\n\n"
        "Рады видеть тебя!\n\n"
        "Здесь ты можешь выбрать своего мастера, подобрать услугу и записаться на удобное "
        "время — без лишних звонков и ожидания.\n\n"
        "Чтобы начать:\n\n"
        "1. Нажми кнопку «MIZA» внизу чата.\n"
        "2. Дождись загрузки приложения.\n"
        "3. Выбери услугу и мастера.\n"
        "4. Подбери удобное время и оформи запись.\n\n"
        "Всё просто — выбирай свой стиль и приходи за свежим образом.\n\n"
        "До встречи в MIZA 🤍"
    )


async def test_start_creates_user_and_passes_tenant_hint(database_url: str) -> None:
    slug = unique_slug("bot-start")
    telegram_id = unique_telegram_id()
    await create_business(database_url, slug)
    settings = _settings(database_url, slug, mini_app_url="https://mini.example.test/app")
    message = fake_message(telegram_id, f"/start b_{slug}")
    state = fake_state(telegram_id)
    database = Database(database_url)
    try:
        async with database.session() as session:
            await start_handler(
                message,  # type: ignore[arg-type]
                CommandObject(args=f"b_{slug}"),
                state,
                session,
                settings,
            )
        assert len(message.answers) == 1
        assert message.answers[0].text == start_greeting()
        keyboard = message.answers[0].reply_markup
        button = keyboard.inline_keyboard[0][0]
        assert button.web_app is not None
        assert f"tgWebAppStartParam=b_{slug}" in button.web_app.url
        assert await state.get_data() == {"business_slug": slug}

        async with database.session() as session:
            count = await session.scalar(
                select(func.count()).select_from(User).where(User.telegram_id == telegram_id)
            )
            user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
            assert count == 1
            assert user is not None
            assert user.bot_started_at is not None
    finally:
        await database.dispose()


async def test_start_without_mini_app_url_uses_safe_stub(database_url: str) -> None:
    slug = unique_slug("bot-stub")
    telegram_id = unique_telegram_id()
    await create_business(database_url, slug)
    settings = _settings(database_url, slug)
    message = fake_message(telegram_id, "/start b_missing")
    state = fake_state(telegram_id)
    database = Database(database_url)
    try:
        async with database.session() as session:
            await start_handler(
                message,  # type: ignore[arg-type]
                CommandObject(args="b_missing"),
                state,
                session,
                settings,
            )
        assert len(message.answers) == 1
        assert message.answers[0].text == start_greeting()
        button = message.answers[0].reply_markup.inline_keyboard[0][0]
        assert button.web_app is None
        assert button.callback_data == "miniapp:unavailable"
    finally:
        await database.dispose()


async def test_help_menu_and_cancel(database_url: str) -> None:
    slug = unique_slug("bot-menu")
    telegram_id = unique_telegram_id()
    await create_business(database_url, slug)
    settings = _settings(database_url, slug, mini_app_url="https://mini.example.test/app")
    database = Database(database_url)
    try:
        help_message = fake_message(telegram_id, "/help")
        state = fake_state(telegram_id)
        await help_handler(help_message, state, settings)  # type: ignore[arg-type]
        assert "/start" in help_message.answers[0].text
        assert "/cancel" in help_message.answers[0].text

        menu_message = fake_message(telegram_id, "/menu")
        await state.update_data(business_slug=slug)
        async with database.session() as session:
            await menu_handler(menu_message, state, session, settings)  # type: ignore[arg-type]
        assert f"Test {slug}" in menu_message.answers[0].text

        cancel_message = fake_message(telegram_id, "/cancel")
        await cancel_handler(cancel_message, state, settings)  # type: ignore[arg-type]
        assert "отменено" in cancel_message.answers[0].text
        assert await state.get_data() == {}
    finally:
        await database.dispose()
