from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import Master, MasterService, Service, ServiceCategory


async def list_public_services(
    session: AsyncSession,
    business_id: UUID,
) -> list[tuple[Service, ServiceCategory | None]]:
    rows = (
        await session.execute(
            select(Service, ServiceCategory)
            .outerjoin(
                ServiceCategory,
                (ServiceCategory.id == Service.category_id)
                & (ServiceCategory.business_id == Service.business_id),
            )
            .where(
                Service.business_id == business_id,
                Service.is_active.is_(True),
                Service.deleted_at.is_(None),
            )
            .order_by(ServiceCategory.sort_order, Service.sort_order, Service.name)
        )
    ).all()
    return [(service, category) for service, category in rows]


async def list_public_master_services(
    session: AsyncSession,
    business_id: UUID,
    master_ids: list[UUID],
) -> dict[UUID, list[tuple[UUID, str]]]:
    if not master_ids:
        return {}
    rows = (
        await session.execute(
            select(MasterService.master_id, Service.id, Service.name)
            .join(
                Service,
                (Service.id == MasterService.service_id)
                & (Service.business_id == MasterService.business_id),
            )
            .where(
                MasterService.business_id == business_id,
                MasterService.master_id.in_(master_ids),
                Service.is_active.is_(True),
                Service.deleted_at.is_(None),
            )
            .order_by(Service.name)
        )
    ).all()
    result: dict[UUID, list[tuple[UUID, str]]] = {
        master_id: [] for master_id in master_ids
    }
    for master_id, service_id, service_name in rows:
        result[master_id].append((service_id, service_name))
    return result


async def list_public_masters(
    session: AsyncSession,
    business_id: UUID,
    *,
    service_id: UUID | None = None,
) -> list[Master]:
    query = select(Master).where(
        Master.business_id == business_id,
        Master.is_active.is_(True),
        Master.deleted_at.is_(None),
    )
    if service_id is not None:
        query = query.join(
            MasterService,
            (MasterService.master_id == Master.id)
            & (MasterService.business_id == Master.business_id),
        ).where(MasterService.service_id == service_id)
    query = query.order_by(Master.sort_order, Master.name)
    return list((await session.scalars(query)).all())
