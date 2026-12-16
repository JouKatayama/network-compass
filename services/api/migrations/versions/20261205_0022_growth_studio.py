"""Growth Studio: a member's own profile, and the trail of who did what (ADR-022 P-1)

Two tables. A profile is keyed by the member and is read for that member alone.

Revision ID: 20261205_0022
Revises: 20261204_0021
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261205_0022"
down_revision: str | Sequence[str] | None = "20261204_0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "growth_profiles",
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("support_mode", sa.String(length=32), nullable=True),
        sa.Column("focus", sa.Text(), nullable=False),
        sa.Column("experiences", sa.Text(), nullable=False),
        sa.Column("chosen_opportunities", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("actor_id", name=op.f("pk_growth_profiles")),
    )
    op.create_index(op.f("ix_growth_profiles_updated_at"), "growth_profiles", ["updated_at"])
    op.create_table(
        "growth_audit_events",
        sa.Column("event_id", sa.String(length=80), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_growth_audit_events")),
    )
    op.create_index(
        op.f("ix_growth_audit_events_occurred_at"), "growth_audit_events", ["occurred_at"]
    )
    op.create_index(op.f("ix_growth_audit_events_actor_id"), "growth_audit_events", ["actor_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_growth_audit_events_actor_id"), table_name="growth_audit_events")
    op.drop_index(op.f("ix_growth_audit_events_occurred_at"), table_name="growth_audit_events")
    op.drop_table("growth_audit_events")
    op.drop_index(op.f("ix_growth_profiles_updated_at"), table_name="growth_profiles")
    op.drop_table("growth_profiles")
