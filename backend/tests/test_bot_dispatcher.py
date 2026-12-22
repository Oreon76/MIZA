from __future__ import annotations

import time
from types import SimpleNamespace

from aiogram.types import Update

from app.bot.factory import create_bot, create_dispatcher
from app.bot.texts import start_greeting
from app.infrastructure.db.session import Database
from tests.auth_utils import create_business, unique_slug, unique_telegram_id
from tests.bot_utils import bot_settings


async def test_dispatcher_routes_start_and_injects_context(database_url: str) -> None:
    slug = unique_slug("bot-dispatch")
    telegram_id = unique_telegram_id()
    await create_business(database_url, slug)
    settings = bot_settings(
        database_url,
        default_business_slug=slug,
        default_business_name=f"Test {slug}",
        mini_app_url="https://mini.example.test/app",
    )
    database = Database(database_url)
    bot = create_bot(settings)

    class FakeSession:
        def __init__(self) -> None:
            self.calls: list[object] = []

        async def __call__(self, bot: object, method: object, timeout: int | None = None) -> object:
            self.calls.append(method)
            return SimpleNamespace(message_id=1)

        async def close(self) -> None:
            pass

    fake_session = FakeSession()
    bot.session = fake_session  # type: ignore[assignment]
    dispatcher = create_dispatcher(settings, database.session_factory)
    update = Update.model_validate(
        {
            "update_id": 100,
            "message": {
                "message_id": 1,
                "date": int(time.time()),
                "chat": {"id": telegram_id, "type": "private"},
                "from": {"id": telegram_id, "is_bot": False, "first_name": "Иван"},
                "text": f"/start b_{slug}",
            },
        }
    )
    try:
        await dispatcher.feed_update(bot, update)
        assert len(fake_session.calls) == 1
        sent = fake_session.calls[0]
        assert sent.chat_id == telegram_id  # type: ignore[attr-defined]
        assert sent.text == start_greeting()  # type: ignore[attr-defined]
        markup = sent.reply_markup  # type: ignore[attr-defined]
        assert "tgWebAppStartParam" in markup.inline_keyboard[0][0].web_app.url
    finally:
        await bot.session.close()
        await database.dispose()
