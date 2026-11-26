"""TSTE: one login per person in tste_identity_links (ADR-016, DR-06c)

The command that fills the table already refuses a second login for a person; this makes the
database refuse it too, so that a direct write cannot let two logins act as one person.

Revision ID: 20261125_0013
Revises: 20261118_0012
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261125_0013"
down_revision: str | Sequence[str] | None = "20261118_0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX = "ix_tste_identity_links_person_id"
TABLE = "tste_identity_links"


def upgrade() -> None:
    # Stop before touching anything if two logins already share a person: which of them should
    # keep the link is a decision for the data owner, never for a migration.
    shared = (
        op.get_bind()
        .execute(
            sa.text(
                f"SELECT COUNT(*) FROM (SELECT person_id FROM {TABLE} "  # noqa: S608
                "GROUP BY person_id HAVING COUNT(*) > 1) AS shared"
            )
        )
        .scalar_one()
    )
    if shared:
        raise RuntimeError(
            f"{shared} person(s) in {TABLE} have more than one login; revoke the extra links "
            "(python -m app.commands.tste_identity_links revoke) and run the migration again"
        )
    op.drop_index(op.f(INDEX), table_name=TABLE)
    op.create_index(op.f(INDEX), TABLE, ["person_id"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f(INDEX), table_name=TABLE)
    op.create_index(op.f(INDEX), TABLE, ["person_id"])
