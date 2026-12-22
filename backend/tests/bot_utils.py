from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from aiogram.enums import ChatType
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Chat, User

from app.core.config import Settings


@dataclass
class Answer:
    text: str
    reply_markup: Any = None


@dataclass
class FakeMessage:
    from_user: User
    chat: Chat
    text: str
    answers: list[Answer] = field(default_factory=list)

    async def answer(self, text: str, reply_markup: Any = None, **_: Any) -> None:
        self.answers.append(Answer(text=text, reply_markup=reply_markup))


def fake_message(telegram_id: int, text: str = "/start") -> FakeMessage:
    user = User(id=telegram_id, is_bot=False, first_name="Иван")
    chat = Chat(id=telegram_id, type=ChatType.PRIVATE)
    return FakeMessage(from_user=user, chat=chat, text=text)


def fake_state(telegram_id: int) -> FSMContext:
    storage = MemoryStorage()
    return FSMContext(
        storage=storage,
        key=StorageKey(bot_id=1, chat_id=telegram_id, user_id=telegram_id),
    )


def bot_settings(database_url: str, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "app_env": "test",
        "database_url": database_url,
        "secret_key": "test-secret-key-for-miza-bot-foundation",
        "bot_token": "123456:TEST-BOT-TOKEN",
        "mini_app_url": None,
        "default_business_slug": "miza-test",
    }
    values.update(overrides)
    return Settings(**values)
