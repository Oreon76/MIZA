from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import Appointment

# A reschedule writes a new CONFIRMED row and keeps the old one as RESCHEDULED,
# and a cancelled booking should no longer be counted. NO_SHOW and COMPLETED
# records still represent a registered booking.
COUNTED_APPOINTMENT_STATUSES = ("CONFIRMED", "COMPLETED", "NO_SHOW")


async def client_appointment_stats(
    session: AsyncSession,
    *,
    business_id: UUID,
    client_user_id: UUID,
) -> tuple[int, int]:
    """Return (registered appointments, completed visits) for one client in one tenant."""
    appointments = await session.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(
            Appointment.business_id == business_id,
            Appointment.client_user_id == client_user_id,
            Appointment.status.in_(COUNTED_APPOINTMENT_STATUSES),
        )
    )
    visits = await session.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(
            Appointment.business_id == business_id,
            Appointment.client_user_id == client_user_id,
            Appointment.status == "COMPLETED",
        )
    )
    return int(appointments or 0), int(visits or 0)
