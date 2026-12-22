from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.application.booking.availability import business_timezone, get_availability
from app.application.businesses.public import get_public_business
from app.application.catalog.photos import master_photo_url, service_photo_url
from app.application.catalog.public import (
    list_public_master_services,
    list_public_masters,
    list_public_services,
)
from app.schemas.booking import (
    AvailabilityDayOut,
    AvailabilityOut,
    PublicCategoryOut,
    PublicMasterOut,
    PublicServiceOut,
    SlotOut,
)
from app.schemas.business import BusinessHoursOut, BusinessPublicOut

router = APIRouter(prefix="/b", tags=["businesses"])


@router.get("/{slug}", response_model=BusinessPublicOut)
async def public_business(
    slug: Annotated[
        str,
        Path(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]{0,63}$"),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BusinessPublicOut:
    result = await get_public_business(session, slug)
    settings = result.settings
    latitude = float(settings.latitude) if settings and settings.latitude is not None else None
    longitude = float(settings.longitude) if settings and settings.longitude is not None else None
    return BusinessPublicOut(
        id=result.business.id,
        slug=result.business.slug,
        name=result.business.name,
        timezone=result.business.timezone,
        currency=result.business.currency,
        description=settings.description if settings else None,
        address=settings.address if settings else None,
        phone=settings.phone if settings else None,
        telegram_username=settings.telegram_username if settings else None,
        instagram_url=settings.instagram_url if settings else None,
        map_url=settings.map_url if settings else None,
        latitude=latitude,
        longitude=longitude,
        hours=[
            BusinessHoursOut(
                weekday=item.weekday,
                starts_at=item.starts_at,
                ends_at=item.ends_at,
                is_closed=item.is_closed,
            )
            for item in result.hours
        ],
    )


@router.get("/{slug}/services", response_model=list[PublicServiceOut])
async def public_services(
    slug: Annotated[
        str,
        Path(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]{0,63}$"),
    ],
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[PublicServiceOut]:
    business = (await get_public_business(session, slug)).business
    rows = await list_public_services(session, business.id)
    return [
        PublicServiceOut(
            id=service.id,
            slug=service.slug,
            name=service.name,
            description=service.description,
            price_minor=service.price_minor,
            price_from=service.price_from,
            currency=service.currency,
            duration_minutes=service.duration_minutes,
            image_url=(
                service_photo_url(request.app.state.settings, service.slug)
                or service.image_url
            ),
            category=(
                PublicCategoryOut(
                    id=category.id,
                    slug=category.slug,
                    name=category.name,
                )
                if category is not None
                else None
            ),
        )
        for service, category in rows
    ]


@router.get("/{slug}/masters", response_model=list[PublicMasterOut])
async def public_masters(
    slug: Annotated[
        str,
        Path(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]{0,63}$"),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    request: Request,
    service_id: Annotated[UUID | None, Query()] = None,
) -> list[PublicMasterOut]:
    business = (await get_public_business(session, slug)).business
    masters = await list_public_masters(session, business.id, service_id=service_id)
    services = await list_public_master_services(
        session,
        business.id,
        [master.id for master in masters],
    )
    return [
        PublicMasterOut(
            id=master.id,
            slug=master.slug,
            name=master.name,
            photo_url=(
                master_photo_url(request.app.state.settings, master.slug)
                or master.photo_url
            ),
            specialization=master.specialization,
            bio=master.bio,
            rating_average=(
                float(master.rating_average) if master.rating_average is not None else None
            ),
            reviews_count=master.reviews_count,
            service_ids=[
                service_id for service_id, _ in services.get(master.id, [])
            ],
            services=[name for _, name in services.get(master.id, [])],
        )
        for master in masters
    ]


@router.get("/{slug}/availability", response_model=AvailabilityOut)
async def public_availability(
    slug: Annotated[
        str,
        Path(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]{0,63}$"),
    ],
    service_id: Annotated[UUID, Query()],
    master_id: Annotated[UUID, Query()],
    session: Annotated[AsyncSession, Depends(get_session)],
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
) -> AvailabilityOut:
    business = (await get_public_business(session, slug)).business
    tz = business_timezone(business)
    today = datetime.now(UTC).astimezone(tz).date()
    start = date_from or today
    finish = date_to or (start + timedelta(days=13))
    availability = await get_availability(
        session,
        business=business,
        service_id=service_id,
        master_id=master_id,
        date_from=start,
        date_to=finish,
    )
    return AvailabilityOut(
        timezone=availability.timezone,
        service_id=availability.service_id,
        master_id=availability.master_id,
        days=[
            AvailabilityDayOut(
                date=day.date,
                is_available=day.is_available,
                slots=[SlotOut(start_at=slot.start_at, end_at=slot.end_at) for slot in day.slots],
                reason=day.reason,
            )
            for day in availability.days
        ],
    )
