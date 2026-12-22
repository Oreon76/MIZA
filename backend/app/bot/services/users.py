from __future__ import annotations

import hashlib
from datetime import UTC, datetime

import structlog
from aiogram.types import User as TelegramUser
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import User

logger = structlog.get_logger(__name__)


def user_ref(telegram_id: int) -> str:
    """Stable non-reversible identifier safe for logs."""
    return hashlib.sha256(str(telegram_id).encode("utf-8")).hexdigest()[:12]


async def touch_bot_user(
    session: AsyncSession,
    telegram_user: TelegramUser,
    *,
    now: datetime | None = None,
) -> User | None:
    """Create or update the global user row for a bot interaction.

    This does not grant any business role. Roles and tenant access stay in the
    Auth Foundation and are resolved from ``business_memberships``.
    """
    timestamp = now or datetime.now(UTC)
    user = await session.scalar(select(User).where(User.telegram_id == telegram_user.id))

    if user is not None and (user.deleted_at is not None or user.anonymized_at is not None):
        logger.warning("bot_user_unavailable", user_ref=user_ref(telegram_user.id))
        return None

    if user is None:
        user = User(
            telegram_id=telegram_user.id,
            first_name=telegram_user.first_name or "Пользователь",
            last_name=telegram_user.last_name,
            username=telegram_user.username,
            language_code=telegram_user.language_code,
            photo_url=None,
            bot_started_at=timestamp,
            last_seen_at=timestamp,
        )
        session.add(user)
        try:
            await session.commit()
        except IntegrityError:
            # A concurrent update created the same telegram_id first.
            await session.rollback()
            user = await session.scalar(select(User).where(User.telegram_id == telegram_user.id))
            if user is None:
                raise
        else:
            return user

    user.first_name = telegram_user.first_name or user.first_name
    user.last_name = telegram_user.last_name
    user.username = telegram_user.username
    user.language_code = telegram_user.language_code
    user.bot_started_at = user.bot_started_at or timestamp
    user.last_seen_at = timestamp
    user.is_blocked_bot = False
    await session.commit()
    return user
