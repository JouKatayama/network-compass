"""TSTE-007: person-declared preferences, support offers, support requests

Revision ID: 20261109_0009
Revises: 20261109_0008
Create Date: 2026-11-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261109_0009"
down_revision: str | Sequence[str] | None = "20261109_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _table(name: str, key: str, key_length: int) -> None:
    op.create_table(
        name,
        sa.Column(key, sa.String(key_length), nullable=False),
        sa.Column("dataset_id", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint(key, name=op.f(f"pk_{name}")),
    )
    op.create_index(op.f(f"ix_{name}_dataset_id"), name, ["dataset_id"])


def upgrade() -> None:
    _table("tste_person_preferences", "record_key", 160)
    _table("tste_support_offers", "offer_id", 80)
    _table("tste_support_requests", "request_id", 80)
    op.add_column("tste_audit_events", sa.Column("actor_id", sa.String(64), nullable=True))
    op.create_index(op.f("ix_tste_audit_events_actor_id"), "tste_audit_events", ["actor_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_tste_audit_events_actor_id"), table_name="tste_audit_events")
    op.drop_column("tste_audit_events", "actor_id")
    for name in ("tste_support_requests", "tste_support_offers", "tste_person_preferences"):
        op.drop_index(op.f(f"ix_{name}_dataset_id"), table_name=name)
        op.drop_table(name)
