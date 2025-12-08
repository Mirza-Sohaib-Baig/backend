"""merge_heads_before_remove_role

Revision ID: merge_heads_before_remove_role
Revises: a1b2c3d4e5f6, 003_user_perm_exceptions
Create Date: 2025-12-09 01:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "merge_heads_before_remove_role"
down_revision: Union[str, tuple[str, str], None] = ("a1b2c3d4e5f6", "003_user_perm_exceptions")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # This is a merge migration - no schema changes, just merges the two heads
    pass


def downgrade() -> None:
    # Merge migration - nothing to downgrade
    pass
