"""TSTE review cycles, retry keys and a revision on support requests (ADR-024)

- ``tste_review_cycles``: each version of a cycle's fixed scope, appended and never changed.
- ``tste_idempotency_keys``: writes done under a retry key, kept as hashes and codes only.
- ``tste_support_requests.revision``: compared on every write, so a stale write is refused.
  Existing rows start at 1.

Revision ID: 20261228_0024
Revises: 20261228_0023
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261228_0024"
down_revision: str | Sequence[str] | None = "20261228_0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tste_review_cycles",
        sa.Column("record_key", sa.String(length=160), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("cycle_id", sa.String(length=64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("record_key", name=op.f("pk_tste_review_cycles")),
        sa.UniqueConstraint(
            "dataset_id", "cycle_id", "version", name="uq_tste_review_cycles_version"
        ),
    )
    op.create_index(op.f("ix_tste_review_cycles_dataset_id"), "tste_review_cycles", ["dataset_id"])
    op.create_index(op.f("ix_tste_review_cycles_cycle_id"), "tste_review_cycles", ["cycle_id"])
    op.create_table(
        "tste_idempotency_keys",
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("operation", sa.String(length=40), nullable=False),
        sa.Column("body_hash", sa.String(length=64), nullable=False),
        sa.Column("target_id", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key_hash", name=op.f("pk_tste_idempotency_keys")),
    )
    op.create_index(
        op.f("ix_tste_idempotency_keys_created_at"), "tste_idempotency_keys", ["created_at"]
    )
    with op.batch_alter_table("tste_support_requests") as batch:
        batch.add_column(sa.Column("revision", sa.Integer(), nullable=False, server_default="1"))


def downgrade() -> None:
    # A stored cycle would be lost without a trace. Refuse, so going back is a decision.
    kept = op.get_bind().execute(sa.text("SELECT COUNT(*) FROM tste_review_cycles")).scalar()
    if kept:
        raise RuntimeError("tste_review_cycles has rows; export or remove them before downgrading")
    with op.batch_alter_table("tste_support_requests") as batch:
        batch.drop_column("revision")
    op.drop_index(op.f("ix_tste_idempotency_keys_created_at"), table_name="tste_idempotency_keys")
    op.drop_table("tste_idempotency_keys")
    op.drop_index(op.f("ix_tste_review_cycles_cycle_id"), table_name="tste_review_cycles")
    op.drop_index(op.f("ix_tste_review_cycles_dataset_id"), table_name="tste_review_cycles")
    op.drop_table("tste_review_cycles")
