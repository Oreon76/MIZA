from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, Subquery, case, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.errors import AppError
from app.infrastructure.db.models import (
    Appointment,
    Business,
    BusinessClient,
    BusinessMembership,
    Master,
    Service,
    User,
)

CANCELLED_STATUSES = ("CANCELLED_BY_CLIENT", "CANCELLED_BY_OWNER")
RESCHEDULED_STATUS = "RESCHEDULED"
REVENUE_STATUSES = ("CONFIRMED", "COMPLETED")
PLATFORM_CURRENCY = "RUB"


@dataclass(frozen=True)
class PlatformOverview:
    businesses: int
    users: int
    appointments: int
    active_appointments: int
    cancelled_appointments: int
    completed_appointments: int
    revenue_minor: int


@dataclass(frozen=True)
class BusinessCounts:
    users: int
    clients: int
    members: int
    appointments: int
    active_appointments: int
    cancelled_appointments: int
    completed_appointments: int
    revenue_minor: int
    services: int
    masters: int


def _business_in_period_clause(since: datetime) -> ColumnElement[bool]:
    """New businesses plus existing businesses that got a new booking."""
    return or_(
        Business.created_at >= since,
        exists().where(
            Appointment.business_id == Business.id,
            Appointment.created_at >= since,
        ),
    )


def _users_union() -> Subquery:
    client_users = select(
        BusinessClient.business_id.label("business_id"),
        BusinessClient.user_id.label("user_id"),
    )
    member_users = select(
        BusinessMembership.business_id.label("business_id"),
        BusinessMembership.user_id.label("user_id"),
    ).where(BusinessMembership.is_active.is_(True))
    return client_users.union(member_users).subquery()


def _appointment_counts_query(
    *,
    since: datetime | None = None,
    currency: str = PLATFORM_CURRENCY,
) -> Select:
    revenue = func.coalesce(
        func.sum(
            case(
                (
                    Appointment.status.in_(REVENUE_STATUSES)
                    & (Appointment.currency == currency),
                    Appointment.price_minor,
                ),
                else_=0,
            )
        ),
        0,
    )
    query = select(
        func.count().label("total"),
        func.count(case((Appointment.status == "CONFIRMED", 1))).label("active"),
        func.count(case((Appointment.status.in_(CANCELLED_STATUSES), 1))).label("cancelled"),
        func.count(case((Appointment.status == "COMPLETED", 1))).label("completed"),
        revenue.label("revenue_minor"),
    ).where(Appointment.status != RESCHEDULED_STATUS)
    if since is not None:
        query = query.where(Appointment.created_at >= since)
    return query


async def load_platform_overview(
    session: AsyncSession,
    *,
    since: datetime | None = None,
) -> PlatformOverview:
    business_query = select(func.count()).select_from(Business).where(
        Business.deleted_at.is_(None)
    )
    user_query = select(func.count()).select_from(User).where(
        User.deleted_at.is_(None), User.anonymized_at.is_(None)
    )
    if since is not None:
        business_query = business_query.where(_business_in_period_clause(since))
        user_query = user_query.where(User.created_at >= since)
    businesses = await session.scalar(business_query)
    users = await session.scalar(user_query)
    appointments = (await session.execute(_appointment_counts_query(since=since))).one()
    return PlatformOverview(
        businesses=int(businesses or 0),
        users=int(users or 0),
        appointments=int(appointments.total or 0),
        active_appointments=int(appointments.active or 0),
        cancelled_appointments=int(appointments.cancelled or 0),
        completed_appointments=int(appointments.completed or 0),
        revenue_minor=int(appointments.revenue_minor or 0),
    )


async def list_platform_businesses(
    session: AsyncSession,
    *,
    since: datetime | None = None,
) -> list[tuple[Business, BusinessCounts]]:
    users_union = _users_union()
    users_count = (
        select(func.count(func.distinct(users_union.c.user_id)))
        .where(users_union.c.business_id == Business.id)
        .scalar_subquery()
    )
    clients_count = (
        select(func.count())
        .select_from(BusinessClient)
        .where(BusinessClient.business_id == Business.id)
        .scalar_subquery()
    )
    members_count = (
        select(func.count())
        .select_from(BusinessMembership)
        .where(
            BusinessMembership.business_id == Business.id,
            BusinessMembership.is_active.is_(True),
        )
        .scalar_subquery()
    )
    appointment_filters = [
        Appointment.business_id == Business.id,
        Appointment.status != RESCHEDULED_STATUS,
    ]
    if since is not None:
        appointment_filters.append(Appointment.created_at >= since)

    appointments_count = (
        select(func.count())
        .select_from(Appointment)
        .where(*appointment_filters)
        .scalar_subquery()
    )
    revenue_filters = [
        Appointment.business_id == Business.id,
        Appointment.status.in_(REVENUE_STATUSES),
        Appointment.currency == Business.currency,
    ]
    if since is not None:
        revenue_filters.append(Appointment.created_at >= since)
    revenue_minor = (
        select(func.coalesce(func.sum(Appointment.price_minor), 0))
        .where(*revenue_filters)
        .scalar_subquery()
    )
    query = (
        select(
            Business,
            users_count.label("users_count"),
            clients_count.label("clients_count"),
            members_count.label("members_count"),
            appointments_count.label("appointments_count"),
            revenue_minor.label("revenue_minor"),
        )
        .where(Business.deleted_at.is_(None))
        .order_by(Business.created_at.desc())
    )
    if since is not None:
        query = query.where(_business_in_period_clause(since))
    rows = (await session.execute(query)).all()
    return [
        (
            business,
            BusinessCounts(
                users=int(users or 0),
                clients=int(clients or 0),
                members=int(members or 0),
                appointments=int(appointments or 0),
                active_appointments=0,
                cancelled_appointments=0,
                completed_appointments=0,
                revenue_minor=int(revenue or 0),
                services=0,
                masters=0,
            ),
        )
        for business, users, clients, members, appointments, revenue in rows
    ]


async def get_platform_business(
    session: AsyncSession,
    business_id: UUID,
    *,
    since: datetime | None = None,
) -> tuple[Business, BusinessCounts]:
    business = await session.scalar(
        select(Business).where(
            Business.id == business_id,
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

    users_union = _users_union()
    users = await session.scalar(
        select(func.count(func.distinct(users_union.c.user_id))).where(
            users_union.c.business_id == business_id
        )
    )
    clients = await session.scalar(
        select(func.count())
        .select_from(BusinessClient)
        .where(BusinessClient.business_id == business_id)
    )
    members = await session.scalar(
        select(func.count())
        .select_from(BusinessMembership)
        .where(
            BusinessMembership.business_id == business_id,
            BusinessMembership.is_active.is_(True),
        )
    )
    services = await session.scalar(
        select(func.count())
        .select_from(Service)
        .where(
            Service.business_id == business_id,
            Service.is_active.is_(True),
            Service.deleted_at.is_(None),
        )
    )
    masters = await session.scalar(
        select(func.count())
        .select_from(Master)
        .where(
            Master.business_id == business_id,
            Master.is_active.is_(True),
            Master.deleted_at.is_(None),
        )
    )
    appointments = (
        await session.execute(
            _appointment_counts_query(
                since=since,
                currency=business.currency,
            ).where(Appointment.business_id == business_id)
        )
    ).one()
    return (
        business,
        BusinessCounts(
            users=int(users or 0),
            clients=int(clients or 0),
            members=int(members or 0),
            appointments=int(appointments.total or 0),
            active_appointments=int(appointments.active or 0),
            cancelled_appointments=int(appointments.cancelled or 0),
            completed_appointments=int(appointments.completed or 0),
            revenue_minor=int(appointments.revenue_minor or 0),
            services=int(services or 0),
            masters=int(masters or 0),
        ),
    )
