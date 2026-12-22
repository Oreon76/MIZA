from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.infrastructure.db.models import Business, BusinessHours, BusinessSettings


@dataclass(frozen=True)
class PublicBusiness:
    business: Business
    settings: BusinessSettings | None
    hours: list[BusinessHours]


async def get_public_business(session: AsyncSession, slug: str) -> PublicBusiness:
    business = await session.scalar(
        select(Business).where(
            Business.slug == slug,
            Business.deleted_at.is_(None),
        )
    )
    if business is None:
        raise AppError(
            code="BUSINESS_NOT_FOUND",
            title="Business not found",
            detail="Барбершоп не найден.",
            status_code=404,
        )
    if business.status != "active":
        raise AppError(
            code="BUSINESS_SUSPENDED",
            title="Business suspended",
            detail="Барбершоп временно недоступен.",
            status_code=403,
        )

    settings = await session.get(BusinessSettings, business.id)
    hours = list(
        (
            await session.scalars(
                select(BusinessHours)
                .where(BusinessHours.business_id == business.id)
                .order_by(BusinessHours.weekday, BusinessHours.starts_at)
            )
        ).all()
    )
    return PublicBusiness(business=business, settings=settings, hours=hours)
