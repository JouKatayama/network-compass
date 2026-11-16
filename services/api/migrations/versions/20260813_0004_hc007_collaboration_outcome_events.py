"""Add HC-007 collaboration outcome events table.

Revision ID: 20260813_0004
Revises: 20260812_0003
Create Date: 2026-08-13 00:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260813_0004"
down_revision: str | Sequence[str] | None = "20260812_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "collaboration_outcome_events",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("actor_person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("team_member_ids", sa.Text, nullable=False),
        sa.Column("context_skill_ids", sa.Text, nullable=False),
        sa.Column("preferred_location", sa.String(255), nullable=True),
        sa.Column("team_id", sa.String(32), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_person_id"],
            ["people.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_collaboration_outcome_events_actor",
        "collaboration_outcome_events",
        ["actor_person_id"],
    )
    op.create_index(
        "ix_collaboration_outcome_events_type",
        "collaboration_outcome_events",
        ["event_type"],
    )


def downgrade() -> None:
    op.drop_index("ix_collaboration_outcome_events_type", "collaboration_outcome_events")
    op.drop_index("ix_collaboration_outcome_events_actor", "collaboration_outcome_events")
    op.drop_table("collaboration_outcome_events")
