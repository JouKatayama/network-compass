"""TSTE: Role Cards edited by PL / Staffing

Revision ID: 20261116_0010
Revises: 20261109_0009
Create Date: 2026-11-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261116_0010"
down_revision: str | Sequence[str] | None = "20261109_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tste_role_cards",
        sa.Column("record_key", sa.String(160), nullable=False),
        sa.Column("dataset_id", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("record_key", name=op.f("pk_tste_role_cards")),
    )
    op.create_index(op.f("ix_tste_role_cards_dataset_id"), "tste_role_cards", ["dataset_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_tste_role_cards_dataset_id"), table_name="tste_role_cards")
    op.drop_table("tste_role_cards")
