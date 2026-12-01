"""Add the profile_views table and person_skills.is_public, which the models had without a migration

Databases built from the models had them; databases built by the migrations did not.

Revision ID: 20261201_0017
Revises: 20261129_0016
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261201_0017"
down_revision: str | Sequence[str] | None = "20261129_0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "person_skills",
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_table(
        "profile_views",
        sa.Column("viewer_id", sa.Uuid(), nullable=False),
        sa.Column("viewed_person_id", sa.Uuid(), nullable=False),
        sa.Column("viewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["viewer_id"],
            ["people.id"],
            name=op.f("fk_profile_views_viewer_id_people"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["viewed_person_id"],
            ["people.id"],
            name=op.f("fk_profile_views_viewed_person_id_people"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "viewer_id", "viewed_person_id", "viewed_at", name=op.f("pk_profile_views")
        ),
    )
    op.create_index("ix_profile_views_viewed_person_id", "profile_views", ["viewed_person_id"])


def downgrade() -> None:
    op.drop_index("ix_profile_views_viewed_person_id", table_name="profile_views")
    op.drop_table("profile_views")
    op.drop_column("person_skills", "is_public")
