"""TSTE: links between a pseudonymous login identity and a dataset person (ADR-016)

Revision ID: 20261118_0012
Revises: 20261117_0011
Create Date: 2026-11-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261118_0012"
down_revision: str | Sequence[str] | None = "20261117_0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tste_identity_links",
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("person_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("actor_id", name=op.f("pk_tste_identity_links")),
    )
    op.create_index(op.f("ix_tste_identity_links_person_id"), "tste_identity_links", ["person_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_tste_identity_links_person_id"), table_name="tste_identity_links")
    op.drop_table("tste_identity_links")
