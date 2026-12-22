"""master rating aggregates

Revision ID: 0004_master_ratings
Revises: 0003_notification_foundation
Create Date: 2026-12-02

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_master_ratings"
down_revision: str | None = "0003_notification_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("masters", sa.Column("rating_average", sa.Float(), nullable=True))
    op.add_column(
        "masters",
        sa.Column(
            "reviews_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        op.f("ck_masters_rating_average_range"),
        "masters",
        "rating_average IS NULL OR (rating_average >= 0 AND rating_average <= 5)",
    )
    op.create_check_constraint(
        op.f("ck_masters_reviews_count_non_negative"),
        "masters",
        "reviews_count >= 0",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_masters_reviews_count_non_negative"), "masters", type_="check")
    op.drop_constraint(op.f("ck_masters_rating_average_range"), "masters", type_="check")
    op.drop_column("masters", "reviews_count")
    op.drop_column("masters", "rating_average")
