"""Store rider-reported ETA per active order assignment.

Revision ID: 0005_assignment_eta
Revises: 0004_catalog_metadata
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_assignment_eta"
down_revision: Union[str, None] = "0004_catalog_metadata"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("dispatch_assignments", sa.Column("eta_minutes", sa.Integer(), nullable=True))
    op.create_check_constraint(
        op.f("ck_dispatch_assignments_eta_minutes_range"),
        "dispatch_assignments",
        "eta_minutes IS NULL OR eta_minutes BETWEEN 0 AND 240",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_dispatch_assignments_eta_minutes_range"),
        "dispatch_assignments",
        type_="check",
    )
    op.drop_column("dispatch_assignments", "eta_minutes")
