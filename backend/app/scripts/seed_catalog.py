from __future__ import annotations

import asyncio
from dataclasses import dataclass

import structlog
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.infrastructure.db.models import (
    Business,
    Master,
    MasterService,
    Service,
    ServiceCategory,
)
from app.infrastructure.db.session import Database

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class CategorySpec:
    key: str
    name: str
    slug: str


@dataclass(frozen=True)
class ServiceSpec:
    slug: str
    name: str
    category: str
    price_minor: int
    duration_minutes: int
    price_from: bool = False


CATEGORIES: tuple[CategorySpec, ...] = (
    CategorySpec("haircuts", "Стрижки", "haircuts"),
    CategorySpec("top-barber", "Топ-Барбер", "top-barber"),
    CategorySpec("senior-master", "Старший мастер", "senior-master"),
    CategorySpec("additional", "Дополнительные услуги", "additional-services"),
)

def allowed_categories(specialization: str | None) -> set[str]:
    value = (specialization or "").lower()
    if "топ" in value:
        return {"top-barber", "additional"}
    if "старш" in value:
        return {"senior-master", "additional"}
    return {"haircuts", "additional"}


SERVICES: tuple[ServiceSpec, ...] = (
    ServiceSpec("men-haircut", "Стрижка мужская", "haircuts", 130_000, 60),
    ServiceSpec("kids-haircut", "Стрижка детская (до 12 лет)", "haircuts", 110_000, 60),
    ServiceSpec("fade-haircut", "Стрижка машинкой (Fade)", "haircuts", 110_000, 40),
    ServiceSpec("beard-modeling", "Моделирование бороды", "haircuts", 90_000, 45),
    ServiceSpec("beard-correction", "Коррекция бороды", "haircuts", 80_000, 30),
    ServiceSpec("one-guard-haircut", "Стрижка одной насадкой", "haircuts", 60_000, 25),
    ServiceSpec("long-scissor-haircut", "Удлиненная стрижка ножницами", "haircuts", 150_000, 90),
    ServiceSpec("father-son-haircut", "Стрижка Отец+Сын", "haircuts", 220_000, 90),
    ServiceSpec("senior-men-haircut", "Пожилым мужчинам", "haircuts", 90_000, 30),
    ServiceSpec("chemical-perm", "Химическая Завивка", "haircuts", 500_000, 150, True),
    ServiceSpec("top-haircut", "Стрижка (Топ-Барбер)", "top-barber", 150_000, 50),
    ServiceSpec(
        "top-machine-haircut", "Стрижка машинкой (Топ-Барбер)", "top-barber", 130_000, 45
    ),
    ServiceSpec(
        "top-keratin",
        "Кератиновое выпрямление волос (топ зона)",
        "top-barber",
        200_000,
        90,
    ),
    ServiceSpec(
        "top-long-haircut", "Удлиненная стрижка (Топ-Барбер)", "top-barber", 170_000, 90
    ),
    ServiceSpec(
        "top-beard-modeling",
        "Моделирование бороды (Топ-Барбер)",
        "top-barber",
        110_000,
        45,
    ),
    ServiceSpec(
        "top-beard-correction",
        "Коррекция бороды (Топ-Барбер)",
        "top-barber",
        100_000,
        45,
    ),
    ServiceSpec("top-wax", "Воск", "top-barber", 40_000, 20),
    ServiceSpec("top-kids-haircut", "Детская стрижка до 12 лет", "top-barber", 130_000, 45),
    ServiceSpec("top-gray-camouflage", "Камуфляж Седины", "top-barber", 100_000, 40),
    ServiceSpec("top-royal-shave", "Королевское Бритье", "top-barber", 130_000, 60),
    ServiceSpec("top-father-son", "Отец+Сын", "top-barber", 240_000, 90),
    ServiceSpec("top-black-mask", "Черная маска", "top-barber", 70_000, 30),
    ServiceSpec("top-one-guard", "Одной Насадкой", "top-barber", 80_000, 30),
    ServiceSpec("senior-pensioner-haircut", "Стрижка Пенсионера", "senior-master", 90_000, 40),
    ServiceSpec("senior-wash-style", "Мытье и укладка", "senior-master", 50_000, 30),
    ServiceSpec("add-wax-correction", "Коррекция Воском", "additional", 40_000, 10),
    ServiceSpec("add-gray-camouflage", "Камуфляж седины", "additional", 100_000, 30),
    ServiceSpec(
        "add-volcano-face-care",
        "Очищающий уход для лица от VOLCANO",
        "additional",
        110_000,
        35,
    ),
    ServiceSpec("add-head-scrub", "Скрабирующий уход для головы", "additional", 40_000, 15),
    ServiceSpec("add-eye-patches", "Патчи для глаз", "additional", 20_000, 10),
    ServiceSpec("add-royal-shave", "Королевское Бритье", "additional", 100_000, 60),
    ServiceSpec("add-black-mask", "Черная маска", "additional", 70_000, 10),
)


async def seed_catalog(session: AsyncSession, settings: Settings) -> tuple[int, int]:
    business = await session.scalar(
        select(Business).where(Business.slug == settings.default_business_slug)
    )
    if business is None:
        raise RuntimeError(
            f"Business '{settings.default_business_slug}' not found. Run seed first."
        )

    categories: dict[str, ServiceCategory] = {}
    for position, category_spec in enumerate(CATEGORIES):
        category = await session.scalar(
            select(ServiceCategory).where(
                ServiceCategory.business_id == business.id,
                or_(
                    ServiceCategory.slug == category_spec.slug,
                    ServiceCategory.name == category_spec.name,
                ),
            )
        )
        if category is None:
            category = ServiceCategory(
                business_id=business.id,
                name=category_spec.name,
                slug=category_spec.slug,
                sort_order=position,
            )
            session.add(category)
            await session.flush()
        else:
            category.name = category_spec.name
            category.sort_order = position
        categories[category_spec.key] = category

    created = 0
    updated = 0
    for position, service_spec in enumerate(SERVICES):
        service = await session.scalar(
            select(Service).where(
                Service.business_id == business.id,
                Service.slug == service_spec.slug,
            )
        )
        if service is None:
            service = Service(
                business_id=business.id,
                category_id=categories[service_spec.category].id,
                name=service_spec.name,
                slug=service_spec.slug,
                price_minor=service_spec.price_minor,
                price_from=service_spec.price_from,
                currency="RUB",
                duration_minutes=service_spec.duration_minutes,
                sort_order=position,
                is_active=True,
            )
            session.add(service)
            await session.flush()
            created += 1
        else:
            service.category_id = categories[service_spec.category].id
            service.name = service_spec.name
            service.price_minor = service_spec.price_minor
            service.price_from = service_spec.price_from
            service.currency = "RUB"
            service.duration_minutes = service_spec.duration_minutes
            service.sort_order = position
            service.is_active = True
            service.deleted_at = None
            updated += 1

    services = list(
        (
            await session.scalars(
                select(Service).where(
                    Service.business_id == business.id,
                    Service.is_active.is_(True),
                    Service.deleted_at.is_(None),
                )
            )
        ).all()
    )
    masters = list(
        (
            await session.scalars(
                select(Master).where(
                    Master.business_id == business.id,
                    Master.is_active.is_(True),
                    Master.deleted_at.is_(None),
                )
            )
        ).all()
    )
    category_key_by_id = {category.id: key for key, category in categories.items()}
    service_category = {
        service.id: category_key_by_id[service.category_id] for service in services
    }
    existing_links = list(
        (
            await session.scalars(
                select(MasterService).where(MasterService.business_id == business.id)
            )
        ).all()
    )
    existing_pairs = {(link.master_id, link.service_id) for link in existing_links}
    master_by_id = {master.id: master for master in masters}
    for link in existing_links:
        master = master_by_id.get(link.master_id)
        if master is None:
            continue
        if service_category.get(link.service_id) not in allowed_categories(
            master.specialization
        ):
            await session.delete(link)

    for master in masters:
        allowed = allowed_categories(master.specialization)
        for service in services:
            if service_category[service.id] not in allowed:
                continue
            if (master.id, service.id) in existing_pairs:
                continue
            session.add(
                MasterService(
                    business_id=business.id,
                    master_id=master.id,
                    service_id=service.id,
                )
            )

    await session.commit()
    logger.info(
        "catalog_seeded",
        categories=len(CATEGORIES),
        services_created=created,
        services_updated=updated,
        services_total=len(SERVICES),
        masters_linked=len(masters),
    )
    return created, updated


async def main() -> int:
    settings = get_settings()
    database = Database(settings.database_url, echo=settings.database_echo)
    try:
        await database.check()
        async with database.session() as session:
            created, updated = await seed_catalog(session, settings)
        logger.info("catalog_completed", created=created, updated=updated)
        return 0
    finally:
        await database.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
