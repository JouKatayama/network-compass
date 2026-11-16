"""Add NC-018 recommendation feedback events table.

Revision ID: 20260812_0003
Revises: 20260809_0002
Create Date: 2026-08-12 00:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260812_0003"
down_revision: str | Sequence[str] | None = "20260809_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "recommendation_feedback_events",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("current_person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("subject_person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("feedback_type", sa.String(32), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("client_request_id", sa.String(128), nullable=False),
        sa.ForeignKeyConstraint(
            ["current_person_id"],
            ["people.id"],
            name=op.f("fk_recommendation_feedback_events_current_person_id_people"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["subject_person_id"],
            ["people.id"],
            name=op.f("fk_recommendation_feedback_events_subject_person_id_people"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendation_feedback_events")),
        sa.UniqueConstraint(
            "current_person_id",
            "client_request_id",
            name=op.f("uq_recommendation_feedback_events_current_person_id"),
        ),
    )
    op.create_index(
        op.f("ix_recommendation_feedback_events_current_person_id"),
        "recommendation_feedback_events",
        ["current_person_id", "occurred_at"],
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_recommendation_feedback_events_current_person_id"),
        table_name="recommendation_feedback_events",
    )
    op.drop_table("recommendation_feedback_events")
