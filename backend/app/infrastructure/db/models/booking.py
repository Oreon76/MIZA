from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.db.base import Base, UUIDPrimaryKeyMixin


class Appointment(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "appointments"

    business_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    client_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    master_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    service_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)

    status: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=text("'CONFIRMED'")
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    blocked_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    blocked_to: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default=text("'RUB'"))
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    buffer_before_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    buffer_after_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )

    service_name_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    master_name_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'MINI_APP'")
    )

    client_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancelled_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    no_show_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    client_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    rescheduled_from_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("appointments.id", ondelete="SET NULL"),
        nullable=True,
    )
    rescheduled_to_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("appointments.id", ondelete="SET NULL"),
        nullable=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["business_id", "client_user_id"],
            ["business_clients.business_id", "business_clients.user_id"],
            name="fk_appointments_tenant_client",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["business_id", "master_id"],
            ["masters.business_id", "masters.id"],
            name="fk_appointments_tenant_master",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["business_id", "service_id"],
            ["services.business_id", "services.id"],
            name="fk_appointments_tenant_service",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("business_id", "id", name="uq_appointments_business_id"),
        CheckConstraint(
            "status IN ('CONFIRMED', 'COMPLETED', 'CANCELLED_BY_CLIENT', "
            "'CANCELLED_BY_OWNER', 'NO_SHOW', 'RESCHEDULED')",
            name="status",
        ),
        CheckConstraint("source IN ('MINI_APP', 'BOT', 'OWNER')", name="source"),
        CheckConstraint("end_at > start_at", name="time_range"),
        CheckConstraint("blocked_from <= start_at AND blocked_to >= end_at", name="blocked_bounds"),
        CheckConstraint("price_minor >= 0", name="price_non_negative"),
        CheckConstraint("duration_minutes > 0", name="duration_positive"),
        CheckConstraint("version >= 1", name="version_positive"),
        ExcludeConstraint(
            ("master_id", "="),
            (
                func.tstzrange(Column("blocked_from"), Column("blocked_to"), "[)"),
                "&&",
            ),
            name="appointments_no_overlap",
            using="gist",
            where=Column("status") == "CONFIRMED",
        ),
        Index("ix_appointments_business_start", "business_id", "start_at"),
        Index("ix_appointments_master_start", "master_id", "start_at"),
        Index("ix_appointments_client_start", "client_user_id", "start_at"),
        Index("ix_appointments_business_status_start", "business_id", "status", "start_at"),
        Index("ix_appointments_master_blocked", "master_id", "blocked_from", "blocked_to"),
        Index(
            "uq_appointments_idempotency",
            "business_id",
            "client_user_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )


class AppointmentStatusHistory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "appointment_status_history"

    appointment_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("appointments.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        Index(
            "ix_appointment_status_history_appointment",
            "appointment_id",
            "created_at",
        ),
    )
