"""Let a migrated database store a mentoring session (DTR-20 / FR-NET-04.7)

The model and the API accept MENTORING_SESSION, but the CHECK constraint that migration 0002 wrote
for interaction_events.type did not list it, so a migrated database refused to save one. This
rewrites that constraint with the model's full list.

Revision ID: 20261228_0023
Revises: 20261205_0022
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261228_0023"
down_revision: str | Sequence[str] | None = "20261205_0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NAME = "ck_interaction_events_interaction_type"
_BEFORE = (
    "TEAMS_CHAT",
    "EMAIL",
    "ONLINE_1ON1",
    "GROUP_MEETING",
    "OFFICE_CHAT",
    "COFFEE",
    "LUNCH",
    "DINNER",
    "COMMUNITY",
    "ACTIVITY",
    "OTHER",
)
_AFTER = (*_BEFORE, "MENTORING_SESSION")


def _rewrite(values: tuple[str, ...]) -> None:
    listed = ", ".join(f"'{v}'" for v in values)
    with op.batch_alter_table("interaction_events") as batch:
        batch.drop_constraint(op.f(_NAME), type_="check")
        batch.create_check_constraint(op.f(_NAME), sa.text(f"type IN ({listed})"))


def upgrade() -> None:
    _rewrite(_AFTER)


def downgrade() -> None:
    # Going back must not delete what people recorded; refuse while any mentoring session exists.
    count = (
        op.get_bind()
        .execute(
            sa.text("SELECT count(*) FROM interaction_events WHERE type = 'MENTORING_SESSION'")
        )
        .scalar()
    )
    if count:
        raise RuntimeError(
            f"{count} mentoring sessions are stored; downgrading 0023 would make them invalid"
        )
    _rewrite(_BEFORE)
