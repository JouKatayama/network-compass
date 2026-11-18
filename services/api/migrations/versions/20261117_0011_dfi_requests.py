"""DFI: judgment requests, state history and access audit (ADR-018 S1)

Revision ID: 20261117_0011
Revises: 20261116_0010
Create Date: 2026-11-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261117_0011"
down_revision: str | Sequence[str] | None = "20261116_0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "dfi_requests",
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("requester_ref", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("request_id", name=op.f("pk_dfi_requests")),
    )
    op.create_index(op.f("ix_dfi_requests_requester_ref"), "dfi_requests", ["requester_ref"])
    op.create_index(op.f("ix_dfi_requests_status"), "dfi_requests", ["status"])
    op.create_table(
        "dfi_events",
        sa.Column("event_id", sa.String(80), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_dfi_events")),
    )
    op.create_index(op.f("ix_dfi_events_request_id"), "dfi_events", ["request_id"])
    op.create_table(
        "dfi_audit_events",
        sa.Column("event_id", sa.String(80), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_dfi_audit_events")),
    )
    op.create_index(op.f("ix_dfi_audit_events_occurred_at"), "dfi_audit_events", ["occurred_at"])
    op.create_index(op.f("ix_dfi_audit_events_actor_id"), "dfi_audit_events", ["actor_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_dfi_audit_events_actor_id"), table_name="dfi_audit_events")
    op.drop_index(op.f("ix_dfi_audit_events_occurred_at"), table_name="dfi_audit_events")
    op.drop_table("dfi_audit_events")
    op.drop_index(op.f("ix_dfi_events_request_id"), table_name="dfi_events")
    op.drop_table("dfi_events")
    op.drop_index(op.f("ix_dfi_requests_status"), table_name="dfi_requests")
    op.drop_index(op.f("ix_dfi_requests_requester_ref"), table_name="dfi_requests")
    op.drop_table("dfi_requests")
