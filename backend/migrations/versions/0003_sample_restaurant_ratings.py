"""Add development sample ratings to restaurant profiles.

Revision ID: 0003_sample_ratings
Revises: 0002_phone_reviews
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_sample_ratings"
down_revision: Union[str, None] = "0002_phone_reviews"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("restaurants", sa.Column("demo_rating", sa.Numeric(2, 1), nullable=True))
    op.create_check_constraint(
        op.f("ck_restaurants_demo_rating_range"),
        "restaurants",
        "demo_rating IS NULL OR (demo_rating >= 1 AND demo_rating <= 5)",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_restaurants_demo_rating_range"), "restaurants", type_="check")
    op.drop_column("restaurants", "demo_rating")
