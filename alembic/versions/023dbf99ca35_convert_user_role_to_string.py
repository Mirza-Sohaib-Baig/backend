"""convert_user_role_to_string

Revision ID: 023dbf99ca35
Revises: c60b9d60fb29
Create Date: 2025-11-25 03:47:23.971575

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "023dbf99ca35"
down_revision = "c60b9d60fb29"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Convert user role column from native enum to string
    # This allows SQLAlchemy to use enum values directly without name/value conversion issues
    op.execute("ALTER TABLE users ALTER COLUMN role TYPE varchar(50) USING role::text")
    # Drop the old enum type if it exists and is not used elsewhere
    # Note: We keep the enum type in case it's referenced elsewhere, but the column is now a string


def downgrade() -> None:
    # Revert to native enum
    op.execute("ALTER TABLE users ALTER COLUMN role TYPE userrole USING role::userrole")
