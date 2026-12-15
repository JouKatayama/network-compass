"""DFI: what a PL declared about a task (dependencies, needed level, due date) (ADR-021 S-2b)

One table, one row per task. Nothing in it is about a person.

Revision ID: 20261203_0020
Revises: 20261202_0019
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261203_0020"
down_revision: str | Sequence[str] | None = "20261202_0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "dfi_task_plans",
        sa.Column("task_id", sa.String(length=64), nullable=False),
        sa.Column("project_ref", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("task_id", name=op.f("pk_dfi_task_plans")),
    )
    op.create_index(op.f("ix_dfi_task_plans_project_ref"), "dfi_task_plans", ["project_ref"])


def downgrade() -> None:
    op.drop_index(op.f("ix_dfi_task_plans_project_ref"), table_name="dfi_task_plans")
    op.drop_table("dfi_task_plans")
