"""TCI: access audit (ADR-017 Slice 1)

Only structured codes are kept: who asked, what, whether it was allowed, and which target. What a
person was shown is never stored.

Revision ID: 20261127_0014
Revises: 20261125_0013
Create Date: 2026-11-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261127_0014"
down_revision: str | Sequence[str] | None = "20261125_0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tci_audit_events",
        sa.Column("event_id", sa.String(length=80), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_tci_audit_events")),
    )
    op.create_index(op.f("ix_tci_audit_events_occurred_at"), "tci_audit_events", ["occurred_at"])
    op.create_index(op.f("ix_tci_audit_events_actor_id"), "tci_audit_events", ["actor_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_tci_audit_events_actor_id"), table_name="tci_audit_events")
    op.drop_index(op.f("ix_tci_audit_events_occurred_at"), table_name="tci_audit_events")
    op.drop_table("tci_audit_events")
