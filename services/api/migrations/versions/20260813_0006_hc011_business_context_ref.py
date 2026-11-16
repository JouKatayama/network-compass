"""HC-011: add business_context_ref to interaction_events

Revision ID: 20260813_0006
Revises: 20260813_0005
Create Date: 2026-08-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260813_0006"
down_revision: str | Sequence[str] | None = "20260813_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "interaction_events",
        sa.Column("business_context_ref", sa.String(200), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("interaction_events", "business_context_ref")
