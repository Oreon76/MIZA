from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message


class HasStartParamFilter(BaseFilter):
    """Match /start (or another command) with a non-empty argument."""

    async def __call__(self, message: Message) -> bool:
        if not message.text:
            return False
        parts = message.text.split(maxsplit=1)
        return len(parts) == 2 and bool(parts[1].strip())
