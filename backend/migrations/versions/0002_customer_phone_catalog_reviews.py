"""Add verified phones, catalog photos, and customer reviews.

Revision ID: 0002_phone_reviews
Revises: 0001_initial_domain
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_phone_reviews"
down_revision: Union[str, None] = "0001_initial_domain"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.add_column("customers", sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("restaurants", sa.Column("image_url", sa.String(length=2048), nullable=True))
    op.add_column("menu_items", sa.Column("image_url", sa.String(length=2048), nullable=True))
    op.create_table(
        "restaurant_reviews",
        sa.Column("id", UUID, nullable=False),
        sa.Column("restaurant_id", UUID, nullable=False),
        sa.Column("customer_id", UUID, nullable=False),
        sa.Column("order_id", UUID, nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name=op.f("ck_restaurant_reviews_rating_range")),
        sa.ForeignKeyConstraint(
            ["restaurant_id"], ["restaurants.id"], name=op.f("fk_restaurant_reviews_restaurant_id_restaurants"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customers.id"], name=op.f("fk_restaurant_reviews_customer_id_customers"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], name=op.f("fk_restaurant_reviews_order_id_orders"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_restaurant_reviews")),
        sa.UniqueConstraint("order_id", name=op.f("uq_restaurant_reviews_order_id")),
    )
    op.create_index(op.f("ix_restaurant_reviews_restaurant_id"), "restaurant_reviews", ["restaurant_id"], unique=False)
    op.create_index(op.f("ix_restaurant_reviews_customer_id"), "restaurant_reviews", ["customer_id"], unique=False)
    op.create_index(op.f("ix_restaurant_reviews_order_id"), "restaurant_reviews", ["order_id"], unique=True)


def downgrade() -> None:
    op.drop_table("restaurant_reviews")
    op.drop_column("menu_items", "image_url")
    op.drop_column("restaurants", "image_url")
    op.drop_column("customers", "phone_verified_at")
