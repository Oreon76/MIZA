from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MasterWorkingHours(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "master_working_hours"

    master_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("masters.id", ondelete="CASCADE"),
        nullable=False,
    )
    weekday: Mapped[int] = mapped_column(Integer, nullable=False)
    starts_at: Mapped[time] = mapped_column(Time, nullable=False)
    ends_at: Mapped[time] = mapped_column(Time, nullable=False)
    break_starts_at: Mapped[time | None] = mapped_column(Time, nullable=True)
    break_ends_at: Mapped[time | None] = mapped_column(Time, nullable=True)

    __table_args__ = (
        UniqueConstraint("master_id", "weekday", "starts_at", name="uq_master_working_hours"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("ends_at > starts_at", name="time_range"),
        CheckConstraint(
            "(break_starts_at IS NULL AND break_ends_at IS NULL) OR "
            "(break_starts_at IS NOT NULL AND break_ends_at IS NOT NULL "
            "AND break_starts_at >= starts_at AND break_ends_at <= ends_at "
            "AND break_ends_at > break_starts_at)",
            name="break_range",
        ),
        Index("ix_master_working_hours_master", "master_id", "weekday"),
    )


class ScheduleException(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "schedule_exceptions"

    master_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("masters.id", ondelete="CASCADE"),
        nullable=False,
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    is_day_off: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    starts_at: Mapped[time | None] = mapped_column(Time, nullable=True)
    ends_at: Mapped[time | None] = mapped_column(Time, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        UniqueConstraint("master_id", "date", name="uq_schedule_exception"),
        CheckConstraint(
            "(is_day_off AND starts_at IS NULL AND ends_at IS NULL) OR "
            "(NOT is_day_off AND starts_at IS NOT NULL AND ends_at IS NOT NULL "
            "AND ends_at > starts_at)",
            name="exception_time",
        ),
        Index("ix_schedule_exceptions_master_date", "master_id", "date"),
    )
