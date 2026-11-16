"""TSTE-006: decisions, confirmations and audit events

Revision ID: 20261109_0008
Revises: 20261109_0007
Create Date: 2026-11-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261109_0008"
down_revision: str | Sequence[str] | None = "20261109_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tste_decisions",
        sa.Column("decision_id", sa.String(80), nullable=False),
        sa.Column("run_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("decision_id", name=op.f("pk_tste_decisions")),
    )
    op.create_index(op.f("ix_tste_decisions_run_id"), "tste_decisions", ["run_id"])
    op.create_table(
        "tste_decision_confirmations",
        sa.Column("confirmation_id", sa.String(80), nullable=False),
        sa.Column("decision_id", sa.String(80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("confirmation_id", name=op.f("pk_tste_decision_confirmations")),
    )
    op.create_index(
        op.f("ix_tste_decision_confirmations_decision_id"),
        "tste_decision_confirmations",
        ["decision_id"],
    )
    op.create_table(
        "tste_audit_events",
        sa.Column("event_id", sa.String(80), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_tste_audit_events")),
    )
    op.create_index(op.f("ix_tste_audit_events_occurred_at"), "tste_audit_events", ["occurred_at"])


def downgrade() -> None:
    op.drop_index(op.f("ix_tste_audit_events_occurred_at"), table_name="tste_audit_events")
    op.drop_table("tste_audit_events")
    op.drop_index(
        op.f("ix_tste_decision_confirmations_decision_id"), table_name="tste_decision_confirmations"
    )
    op.drop_table("tste_decision_confirmations")
    op.drop_index(op.f("ix_tste_decisions_run_id"), table_name="tste_decisions")
    op.drop_table("tste_decisions")
