from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, get_settings, require_main_developer
from app.application.auth.service import AuthContext
from app.application.developer.service import (
    PLATFORM_CURRENCY,
    get_platform_business,
    list_platform_businesses,
    load_platform_overview,
)
from app.core.config import Settings
from app.schemas.developer import (
    DeveloperBusinessDetailOut,
    DeveloperBusinessOut,
    DeveloperOverviewOut,
)

router = APIRouter(prefix="/developer", tags=["developer"])


@router.get("/overview", response_model=DeveloperOverviewOut)
async def developer_overview(
    _auth: Annotated[AuthContext, Depends(require_main_developer)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeveloperOverviewOut:
    overview = await load_platform_overview(
        session,
        since=settings.developer_stats_since,
    )
    return DeveloperOverviewOut(
        businesses=overview.businesses,
        users=overview.users,
        appointments=overview.appointments,
        active_appointments=overview.active_appointments,
        cancelled_appointments=overview.cancelled_appointments,
        completed_appointments=overview.completed_appointments,
        revenue_minor=overview.revenue_minor,
        currency=PLATFORM_CURRENCY,
        stats_since=settings.developer_stats_since,
    )


@router.get("/businesses", response_model=list[DeveloperBusinessOut])
async def developer_businesses(
    _auth: Annotated[AuthContext, Depends(require_main_developer)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[DeveloperBusinessOut]:
    rows = await list_platform_businesses(
        session,
        since=settings.developer_stats_since,
    )
    return [
        DeveloperBusinessOut(
            id=business.id,
            slug=business.slug,
            name=business.name,
            status=business.status,
            created_at=business.created_at,
            currency=business.currency,
            users_count=counts.users,
            clients_count=counts.clients,
            members_count=counts.members,
            appointments_count=counts.appointments,
            revenue_minor=counts.revenue_minor,
        )
        for business, counts in rows
    ]


@router.get("/businesses/{business_id}", response_model=DeveloperBusinessDetailOut)
async def developer_business(
    business_id: UUID,
    _auth: Annotated[AuthContext, Depends(require_main_developer)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeveloperBusinessDetailOut:
    business, counts = await get_platform_business(
        session,
        business_id,
        since=settings.developer_stats_since,
    )
    return DeveloperBusinessDetailOut(
        id=business.id,
        slug=business.slug,
        name=business.name,
        status=business.status,
        created_at=business.created_at,
        timezone=business.timezone,
        currency=business.currency,
        users_count=counts.users,
        clients_count=counts.clients,
        members_count=counts.members,
        appointments_count=counts.appointments,
        active_appointments=counts.active_appointments,
        cancelled_appointments=counts.cancelled_appointments,
        completed_appointments=counts.completed_appointments,
        revenue_minor=counts.revenue_minor,
        services_count=counts.services,
        masters_count=counts.masters,
    )
