"""notification foundation: outbox statuses and reminder preferences

Revision ID: 0003_notification_foundation
Revises: 0002_auth_foundation
Create Date: 2026-11-27

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_notification_foundation"
down_revision: str | None = "0002_auth_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "notification_preferences",
        sa.Column(
            "service_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )
    op.add_column(
        "notification_preferences",
        sa.Column(
            "reminder_24h_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )
    op.add_column(
        "notification_preferences",
        sa.Column(
            "reminder_2h_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )

    op.drop_constraint(op.f("ck_notifications_status"), "notifications", type_="check")
    op.create_check_constraint(
        op.f("ck_notifications_status"),
        "notifications",
        "status IN ("
        "'PENDING', 'PROCESSING', 'SENDING', 'SENT', 'FAILED', "
        "'CANCELLED', 'SKIPPED', 'DEAD'"
        ")",
    )

    op.drop_index("ix_notifications_sending", table_name="notifications")
    op.create_index(
        "ix_notifications_processing",
        "notifications",
        ["locked_at"],
        unique=False,
        postgresql_where=sa.text("status IN ('PROCESSING', 'SENDING')"),
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_processing", table_name="notifications")
    op.create_index(
        "ix_notifications_sending",
        "notifications",
        ["locked_at"],
        unique=False,
        postgresql_where=sa.text("status = 'SENDING'"),
    )

    op.execute("UPDATE notifications SET status = 'SENDING' WHERE status = 'PROCESSING'")
    op.execute("UPDATE notifications SET status = 'SKIPPED' WHERE status = 'DEAD'")
    op.drop_constraint(op.f("ck_notifications_status"), "notifications", type_="check")
    op.create_check_constraint(
        op.f("ck_notifications_status"),
        "notifications",
        "status IN ('PENDING', 'SENDING', 'SENT', 'FAILED', 'CANCELLED', 'SKIPPED')",
    )

    op.drop_column("notification_preferences", "reminder_2h_enabled")
    op.drop_column("notification_preferences", "reminder_24h_enabled")
    op.drop_column("notification_preferences", "service_enabled")
