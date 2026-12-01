"""Profile views are kept only for people who both agreed; drop what was collected without asking

Adds profile_view_consents (a row means the person agreed) and deletes every existing row of
profile_views: those were recorded and shown without anyone's consent. The downgrade cannot bring
them back.

Revision ID: 20261201_0018
Revises: 20261201_0017
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261201_0018"
down_revision: str | Sequence[str] | None = "20261201_0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "profile_view_consents",
        sa.Column("person_id", sa.Uuid(), nullable=False),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["person_id"],
            ["people.id"],
            name=op.f("fk_profile_view_consents_person_id_people"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("person_id", name=op.f("pk_profile_view_consents")),
    )
    op.execute(sa.text("DELETE FROM profile_views"))


def downgrade() -> None:
    op.drop_table("profile_view_consents")
