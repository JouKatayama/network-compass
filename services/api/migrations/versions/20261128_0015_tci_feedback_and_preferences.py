"""TCI: a member's feedback and display choice (ADR-017 Slice 2)

Both tables are keyed by the member who owns the row and are read back only for that member. They
hold a label or a choice, never a name, a score or what was shown. They are not an input to any
evaluation, placement or TSTE run.

Revision ID: 20261128_0015
Revises: 20261127_0014
Create Date: 2026-11-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261128_0015"
down_revision: str | Sequence[str] | None = "20261127_0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tci_feedback",
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("recommendation_id", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=16), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("actor_id", "recommendation_id", name=op.f("pk_tci_feedback")),
    )
    op.create_table(
        "tci_preferences",
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("shown_kinds", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("actor_id", name=op.f("pk_tci_preferences")),
    )


def downgrade() -> None:
    op.drop_table("tci_preferences")
    op.drop_table("tci_feedback")
