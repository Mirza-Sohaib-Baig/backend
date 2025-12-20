"""remove_legacy_role_field

Revision ID: remove_legacy_role
Revises: merge_heads_before_remove_role
Create Date: 2025-12-09 01:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "remove_legacy_role"
down_revision: Union[str, None] = "merge_heads_before_remove_role"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop the legacy role column from users table
    op.drop_column("users", "role")

    # Drop the userrole enum type if it exists
    op.execute("DROP TYPE IF EXISTS userrole")


def downgrade() -> None:
    # Recreate the userrole enum type
    op.execute("CREATE TYPE userrole AS ENUM ('admin', 'user')")

    # Recreate the role column with default value
    op.add_column(
        "users",
        sa.Column("role", sa.Enum("admin", "user", name="userrole"), server_default="user", nullable=True),
    )
