"""TSTE-004: add tste_scenario_runs

Revision ID: 20261109_0007
Revises: 20260813_0006
Create Date: 2026-11-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261109_0007"
down_revision: str | Sequence[str] | None = "20260813_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tste_scenario_runs",
        sa.Column("run_id", sa.String(64), nullable=False),
        sa.Column("dataset_id", sa.String(64), nullable=False),
        sa.Column("snapshot_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("run_id", name=op.f("pk_tste_scenario_runs")),
    )
    op.create_index(
        op.f("ix_tste_scenario_runs_snapshot_hash"),
        "tste_scenario_runs",
        ["snapshot_hash"],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_tste_scenario_runs_snapshot_hash"), table_name="tste_scenario_runs")
    op.drop_table("tste_scenario_runs")
