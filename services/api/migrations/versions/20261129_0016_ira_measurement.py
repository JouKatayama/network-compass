"""IRA: the recommendation-effect measurement (ADR-019, option B)

ira_participants holds who agreed (a pseudonym and a cohort). ira_windows holds, for one window, two
yes/no facts per participant and is emptied as windows close. ira_counters is what stays: counts per
arm, cohort and month, with no person in it. Nothing here records who was recommended, who was
contacted, or how any one person behaved after the window.

Revision ID: 20261129_0016
Revises: 20261128_0015
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261129_0016"
down_revision: str | Sequence[str] | None = "20261128_0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ira_participants",
        sa.Column("pseudonym", sa.String(length=32), nullable=False),
        sa.Column("cohort", sa.String(length=16), nullable=False),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("pseudonym", name=op.f("pk_ira_participants")),
    )
    op.create_table(
        "ira_windows",
        sa.Column("pseudonym", sa.String(length=32), nullable=False),
        sa.Column("arm", sa.String(length=16), nullable=False),
        sa.Column("cohort", sa.String(length=16), nullable=False),
        sa.Column("opened_on", sa.Date(), nullable=False),
        sa.Column("recommended", sa.Boolean(), nullable=False),
        sa.Column("contacted", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("pseudonym", name=op.f("pk_ira_windows")),
    )
    op.create_table(
        "ira_counters",
        sa.Column("arm", sa.String(length=16), nullable=False),
        sa.Column("cohort", sa.String(length=16), nullable=False),
        sa.Column("period", sa.String(length=7), nullable=False),
        sa.Column("persons", sa.Integer(), nullable=False),
        sa.Column("contacted", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("arm", "cohort", "period", name=op.f("pk_ira_counters")),
    )


def downgrade() -> None:
    op.drop_table("ira_counters")
    op.drop_table("ira_windows")
    op.drop_table("ira_participants")
