"""TCI: a member's own 30-day plan on a project (ticks, and items they added)

Two tables, both keyed by the member first. Nothing in them is read for anyone but that member.

Revision ID: 20261202_0019
Revises: 20261201_0018
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261202_0019"
down_revision: str | Sequence[str] | None = "20261201_0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tci_onboarding_own_items",
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("project_id", sa.String(length=64), nullable=False),
        sa.Column("item_id", sa.String(length=80), nullable=False),
        sa.Column("phase", sa.String(length=16), nullable=False),
        sa.Column("text", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint(
            "actor_id", "project_id", "item_id", name=op.f("pk_tci_onboarding_own_items")
        ),
    )
    op.create_table(
        "tci_onboarding_checks",
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("project_id", sa.String(length=64), nullable=False),
        sa.Column("item_id", sa.String(length=80), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint(
            "actor_id", "project_id", "item_id", name=op.f("pk_tci_onboarding_checks")
        ),
    )


def downgrade() -> None:
    op.drop_table("tci_onboarding_checks")
    op.drop_table("tci_onboarding_own_items")
