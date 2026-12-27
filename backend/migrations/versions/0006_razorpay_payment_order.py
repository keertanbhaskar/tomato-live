"""Store the provider-side Razorpay order for checkout retries.

Revision ID: 0006_razorpay_payment_order
Revises: 0005_assignment_eta
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_razorpay_payment_order"
down_revision: Union[str, None] = "0005_assignment_eta"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("razorpay_order_id", sa.String(length=64), nullable=True))
    op.create_unique_constraint(
        op.f("uq_payments_razorpay_order_id"),
        "payments",
        ["razorpay_order_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("uq_payments_razorpay_order_id"),
        "payments",
        type_="unique",
    )
    op.drop_column("payments", "razorpay_order_id")
