from __future__ import annotations

import asyncio
from dataclasses import dataclass

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.infrastructure.db.models import Business, BusinessMembership, BusinessSettings, User
from app.infrastructure.db.session import Database

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class SeedResult:
    business_created: bool
    settings_created: bool
    owners_created: int
    owners_existing: int
    owner_ids_missing: bool


async def seed(session: AsyncSession, settings: Settings) -> SeedResult:
    """Create the first tenant and its owner idempotently.

    Owner Telegram IDs are trusted only from configuration. No owner is created
    when the list is empty. Repeated runs must not duplicate rows.
    """
    business = await session.scalar(
        select(Business).where(Business.slug == settings.default_business_slug)
    )
    business_created = False
    if business is None:
        business = Business(
            slug=settings.default_business_slug,
            name=settings.default_business_name,
            status="active",
        )
        session.add(business)
        await session.flush()
        business_created = True

    business_settings = await session.get(BusinessSettings, business.id)
    settings_created = False
    if business_settings is None:
        session.add(BusinessSettings(business_id=business.id))
        settings_created = True

    owner_ids = sorted({int(value) for value in settings.owner_telegram_ids if int(value) > 0})
    created = 0
    existing = 0
    for telegram_id in owner_ids:
        user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
        if user is None:
            user = User(
                telegram_id=telegram_id,
                first_name="Владелец",
            )
            session.add(user)
            await session.flush()
            created += 1
        else:
            existing += 1

        membership = await session.scalar(
            select(BusinessMembership).where(
                BusinessMembership.business_id == business.id,
                BusinessMembership.user_id == user.id,
                BusinessMembership.role == "OWNER",
            )
        )
        if membership is None:
            session.add(
                BusinessMembership(
                    business_id=business.id,
                    user_id=user.id,
                    role="OWNER",
                    is_active=True,
                )
            )
        elif not membership.is_active:
            membership.is_active = True

    await session.commit()
    return SeedResult(
        business_created=business_created,
        settings_created=settings_created,
        owners_created=created,
        owners_existing=existing,
        owner_ids_missing=not bool(owner_ids),
    )


async def main() -> int:
    settings = get_settings()
    database = Database(settings.database_url, echo=settings.database_echo)
    try:
        await database.check()
        async with database.session() as session:
            result = await seed(session, settings)
        logger.info(
            "seed_completed",
            business_created=result.business_created,
            settings_created=result.settings_created,
            owners_created=result.owners_created,
            owners_existing=result.owners_existing,
            owner_ids_missing=result.owner_ids_missing,
        )
        if result.owner_ids_missing:
            logger.warning("seed_owner_ids_missing")
        return 0
    finally:
        await database.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
