"""Add restaurant cuisine, delivery estimates, and menu categories.

Revision ID: 0004_catalog_metadata
Revises: 0003_sample_ratings
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_catalog_metadata"
down_revision: Union[str, None] = "0003_sample_ratings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("restaurants", sa.Column("cuisine", sa.String(length=80), nullable=True))
    op.add_column("restaurants", sa.Column("delivery_estimate_minutes", sa.Integer(), nullable=True))
    op.create_check_constraint(
        op.f("ck_restaurants_delivery_estimate_range"),
        "restaurants",
        "delivery_estimate_minutes IS NULL OR delivery_estimate_minutes BETWEEN 1 AND 240",
    )
    op.add_column(
        "menu_items",
        sa.Column("category", sa.String(length=80), server_default="Other", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_menu_items_category_non_empty"),
        "menu_items",
        "length(trim(category)) > 0",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_menu_items_category_non_empty"), "menu_items", type_="check")
    op.drop_column("menu_items", "category")
    op.drop_constraint(op.f("ck_restaurants_delivery_estimate_range"), "restaurants", type_="check")
    op.drop_column("restaurants", "delivery_estimate_minutes")
    op.drop_column("restaurants", "cuisine")
