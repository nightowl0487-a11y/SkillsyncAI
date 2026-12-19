"""Enforce case-insensitive uniqueness for administrator emails.

Revision ID: c41e7b2a9d10
Revises: b9002ca50b7d
Create Date: 2026-12-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c41e7b2a9d10"
down_revision: Union[str, Sequence[str], None] = "b9002ca50b7d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    # Do not silently choose between existing administrator accounts. Stop
    # with the conflicting identities so an operator can resolve them safely.
    duplicates = bind.execute(
        sa.text(
            "SELECT lower(trim(email)) AS normalized_email, count(*) AS row_count "
            "FROM admin GROUP BY lower(trim(email)) HAVING count(*) > 1"
        )
    ).fetchall()
    if duplicates:
        values = ", ".join(row.normalized_email for row in duplicates)
        raise RuntimeError(
            "Cannot enforce case-insensitive admin email uniqueness; "
            f"resolve duplicate normalized emails first: {values}"
        )

    bind.execute(sa.text("UPDATE admin SET email = lower(trim(email))"))
    # IF NOT EXISTS also supports deployments where create_all has already
    # installed the model-declared index before Alembic is introduced.
    bind.execute(
        sa.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_admin_email_lower "
            "ON admin (lower(email))"
        )
    )


def downgrade() -> None:
    op.drop_index("uq_admin_email_lower", table_name="admin")
