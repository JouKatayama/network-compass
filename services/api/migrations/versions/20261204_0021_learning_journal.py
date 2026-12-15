"""Learning Journal: a member's own entries, and the trail of who did what (ADR-021 S-4b)

Two tables. Entries are keyed by the member first and are read for that member alone.

Revision ID: 20261204_0021
Revises: 20261203_0020
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261204_0021"
down_revision: str | Sequence[str] | None = "20261203_0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "journal_entries",
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("entry_id", sa.String(length=64), nullable=False),
        sa.Column("entry_on", sa.Date(), nullable=False),
        sa.Column("learned", sa.Text(), nullable=False),
        sa.Column("next_step", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("actor_id", "entry_id", name=op.f("pk_journal_entries")),
    )
    op.create_index(op.f("ix_journal_entries_updated_at"), "journal_entries", ["updated_at"])
    op.create_table(
        "journal_audit_events",
        sa.Column("event_id", sa.String(length=80), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_journal_audit_events")),
    )
    op.create_index(
        op.f("ix_journal_audit_events_occurred_at"), "journal_audit_events", ["occurred_at"]
    )
    op.create_index(op.f("ix_journal_audit_events_actor_id"), "journal_audit_events", ["actor_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_journal_audit_events_actor_id"), table_name="journal_audit_events")
    op.drop_index(op.f("ix_journal_audit_events_occurred_at"), table_name="journal_audit_events")
    op.drop_table("journal_audit_events")
    op.drop_index(op.f("ix_journal_entries_updated_at"), table_name="journal_entries")
    op.drop_table("journal_entries")
