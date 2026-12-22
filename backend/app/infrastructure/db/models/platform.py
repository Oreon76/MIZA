from datetime import datetime, time
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Business(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "businesses"

    slug: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=text("'Europe/Moscow'")
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default=text("'RUB'"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("status IN ('draft', 'active', 'suspended')", name="status"),
        Index("ix_businesses_status", "status"),
    )


class BusinessSettings(Base):
    __tablename__ = "business_settings"

    business_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        primary_key=True,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    telegram_username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    instagram_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    map_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    logo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    cover_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    booking_lead_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("60")
    )
    booking_horizon_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("60")
    )
    slot_step_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("15")
    )
    cancellation_cutoff_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("120")
    )
    reschedule_cutoff_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("120")
    )
    default_locale: Mapped[str] = mapped_column(
        String(5), nullable=False, server_default=text("'ru'")
    )
    quiet_hours_start: Mapped[time] = mapped_column(
        Time, nullable=False, server_default=text("'10:00'")
    )
    quiet_hours_end: Mapped[time] = mapped_column(
        Time, nullable=False, server_default=text("'20:00'")
    )
    metadata_: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        CheckConstraint("booking_lead_minutes >= 0", name="lead_non_negative"),
        CheckConstraint("booking_horizon_days BETWEEN 1 AND 365", name="horizon_range"),
        CheckConstraint("slot_step_minutes IN (5, 10, 15, 20, 30, 60)", name="slot_step"),
        CheckConstraint("cancellation_cutoff_minutes >= 0", name="cancel_cutoff_non_negative"),
        CheckConstraint("reschedule_cutoff_minutes >= 0", name="reschedule_cutoff_non_negative"),
        CheckConstraint("quiet_hours_start < quiet_hours_end", name="quiet_hours"),
    )


class BusinessHours(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "business_hours"

    business_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
    )
    weekday: Mapped[int] = mapped_column(Integer, nullable=False)
    starts_at: Mapped[time] = mapped_column(Time, nullable=False)
    ends_at: Mapped[time] = mapped_column(Time, nullable=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    __table_args__ = (
        UniqueConstraint("business_id", "weekday", "starts_at", name="uq_business_hours_slot"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("is_closed OR ends_at > starts_at", name="time_range"),
        Index("ix_business_hours_business", "business_id", "weekday"),
    )
