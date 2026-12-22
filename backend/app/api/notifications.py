from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_auth, get_session
from app.application.auth.service import AuthContext
from app.infrastructure.db.models import Notification, NotificationPreference
from app.schemas.notifications import (
    NotificationHistoryItemOut,
    NotificationHistoryOut,
    NotificationPreferencesOut,
    NotificationPreferencesPatch,
)

router = APIRouter(tags=["notifications"])


async def _preferences(
    session: AsyncSession,
    auth: AuthContext,
) -> NotificationPreference:
    row = await session.get(
        NotificationPreference,
        (auth.business.id, auth.user.id),
    )
    if row is None:
        await session.execute(
            pg_insert(NotificationPreference)
            .values(business_id=auth.business.id, user_id=auth.user.id)
            .on_conflict_do_nothing(
                index_elements=[
                    NotificationPreference.business_id,
                    NotificationPreference.user_id,
                ]
            )
        )
        await session.commit()
        row = await session.get(
            NotificationPreference,
            (auth.business.id, auth.user.id),
        )
    if row is None:
        raise RuntimeError("notification preferences could not be created")
    return row


@router.get("/me/notification-preferences", response_model=NotificationPreferencesOut)
async def get_notification_preferences(
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> NotificationPreferencesOut:
    row = await _preferences(session, auth)
    return NotificationPreferencesOut(
        reminders_enabled=row.reminders_enabled,
        reminder_24h_enabled=row.reminder_24h_enabled,
        reminder_2h_enabled=row.reminder_2h_enabled,
        service_enabled=row.service_enabled,
        promos_enabled=row.promos_enabled,
    )


@router.patch("/me/notification-preferences", response_model=NotificationPreferencesOut)
async def patch_notification_preferences(
    payload: NotificationPreferencesPatch,
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> NotificationPreferencesOut:
    changes = {
        key: value
        for key, value in payload.model_dump(exclude_unset=True).items()
        if value is not None
    }
    values: dict[str, object] = {
        "business_id": auth.business.id,
        "user_id": auth.user.id,
        "updated_at": datetime.now(UTC),
    }
    if changes:
        await session.execute(
            pg_insert(NotificationPreference)
            .values(**values)
            .on_conflict_do_update(
                index_elements=[
                    NotificationPreference.business_id,
                    NotificationPreference.user_id,
                ],
                set_={**changes, "updated_at": datetime.now(UTC)},
            )
        )
        await session.commit()
    row = await _preferences(session, auth)
    return NotificationPreferencesOut(
        reminders_enabled=row.reminders_enabled,
        reminder_24h_enabled=row.reminder_24h_enabled,
        reminder_2h_enabled=row.reminder_2h_enabled,
        service_enabled=row.service_enabled,
        promos_enabled=row.promos_enabled,
    )


@router.get("/me/notifications", response_model=NotificationHistoryOut)
async def notification_history(
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> NotificationHistoryOut:
    rows = list(
        (
            await session.scalars(
                select(Notification)
                .where(
                    Notification.business_id == auth.business.id,
                    Notification.user_id == auth.user.id,
                )
                .order_by(Notification.created_at.desc())
                .limit(limit)
            )
        ).all()
    )
    return NotificationHistoryOut(
        items=[
            NotificationHistoryItemOut(
                id=row.id,
                type=row.type,
                channel=row.channel,
                status=row.status,
                timezone=auth.business.timezone,
                appointment_id=row.appointment_id,
                scheduled_at=row.scheduled_at,
                sent_at=row.sent_at,
                attempts=row.attempts,
                last_error=row.last_error,
                created_at=row.created_at,
            )
            for row in rows
        ]
    )
