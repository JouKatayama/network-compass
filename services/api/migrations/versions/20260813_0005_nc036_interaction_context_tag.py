"""Add NC-036 context_tag column to interaction_events.

Revision ID: 20260813_0005
Revises: 20260813_0004
Create Date: 2026-08-13 00:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260813_0005"
down_revision: str | Sequence[str] | None = "20260813_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "interaction_events",
        sa.Column("context_tag", sa.String(32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("interaction_events", "context_tag")
