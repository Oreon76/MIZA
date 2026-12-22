from __future__ import annotations

import asyncio
from dataclasses import dataclass

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import AppEnv, Settings, get_settings
from app.infrastructure.db.models import (
    Business,
    BusinessHours,
    Master,
    MasterWorkingHours,
)
from app.infrastructure.db.session import Database

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class DemoMaster:
    slug: str
    name: str
    specialization: str
    reviews_count: int
    rating_average: float | None


DEMO_MASTERS: tuple[DemoMaster, ...] = (
    DemoMaster("alexander", "Александр", "Топ-Барбер", 26, 5.0),
    DemoMaster("vitaliy", "Виталий", "Барбер", 7, 5.0),
    DemoMaster("vladislav", "Владислав", "Топ-Барбер", 42, 5.0),
    DemoMaster("sofia", "София", "Барбер", 9, 5.0),
    DemoMaster("alexandra", "Александра", "Барбер", 0, None),
    DemoMaster("dmitry", "Дмитрий", "Барбер", 9, 5.0),
)


async def seed_demo_masters(session: AsyncSession, settings: Settings) -> int:
    """Create the demo barber catalog for development/test only.

    Ratings are aggregate demo values on ``masters``; no fake review rows are
    created. Do not run this against production data.
    """
    business = await session.scalar(
        select(Business).where(Business.slug == settings.default_business_slug)
    )
    if business is None:
        raise RuntimeError(
            f"Business '{settings.default_business_slug}' not found. Run seed first."
        )

    business_hours = list(
        (
            await session.scalars(
                select(BusinessHours).where(
                    BusinessHours.business_id == business.id,
                    BusinessHours.is_closed.is_(False),
                )
            )
        ).all()
    )

    created = 0
    updated = 0
    for position, demo in enumerate(DEMO_MASTERS):
        master = await session.scalar(
            select(Master).where(
                Master.business_id == business.id,
                Master.slug == demo.slug,
            )
        )
        if master is None:
            master = Master(
                business_id=business.id,
                name=demo.name,
                slug=demo.slug,
                specialization=demo.specialization,
                rating_average=demo.rating_average,
                reviews_count=demo.reviews_count,
                sort_order=position,
                is_active=True,
            )
            session.add(master)
            await session.flush()
            created += 1
        else:
            master.name = demo.name
            master.specialization = demo.specialization
            master.rating_average = demo.rating_average
            master.reviews_count = demo.reviews_count
            master.sort_order = position
            master.is_active = True
            master.deleted_at = None
            updated += 1

        existing_weekdays = set(
            (
                await session.scalars(
                    select(MasterWorkingHours.weekday).where(
                        MasterWorkingHours.master_id == master.id,
                    )
                )
            ).all()
        )
        for hours in business_hours:
            if hours.weekday in existing_weekdays:
                continue
            session.add(
                MasterWorkingHours(
                    master_id=master.id,
                    weekday=hours.weekday,
                    starts_at=hours.starts_at,
                    ends_at=hours.ends_at,
                )
            )

    await session.commit()
    logger.info(
        "demo_masters_seeded",
        created=created,
        updated=updated,
        total=len(DEMO_MASTERS),
    )
    return created + updated


async def main() -> int:
    settings = get_settings()
    if settings.app_env not in {AppEnv.development, AppEnv.test}:
        logger.error("demo_masters_refused", environment=settings.app_env.value)
        return 2

    database = Database(settings.database_url, echo=settings.database_echo)
    try:
        await database.check()
        async with database.session() as session:
            count = await seed_demo_masters(session, settings)
        logger.info("demo_masters_completed", count=count)
        return 0
    finally:
        await database.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
