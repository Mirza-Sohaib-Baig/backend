"""Add user permission exceptions (grants and denials)

Revision ID: 003_add_user_permission_exceptions
Revises: a1b2c3d4e5f6
Create Date: 2025-01-15 00:00:00.000000

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision = "003_user_permission_exceptions"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def table_exists(table_name: str) -> bool:
    """Check if a table exists in the database"""
    bind = op.get_bind()
    inspector = inspect(bind)
    return table_name in inspector.get_table_names()


def index_exists(table_name: str, index_name: str) -> bool:
    """Check if an index exists on a table"""
    bind = op.get_bind()
    inspector = inspect(bind)
    try:
        indexes = [idx["name"] for idx in inspector.get_indexes(table_name)]
        return index_name in indexes
    except Exception:
        # Table doesn't exist, so index can't exist
        return False


def upgrade() -> None:
    # Create user_permission_grant table (additive permissions)
    if not table_exists("user_permission_grant"):
        op.create_table(
            "user_permission_grant",
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("permission_id", sa.Integer(), nullable=False),
            sa.Column(
                "granted_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=True,
            ),
            sa.ForeignKeyConstraint(
                ["permission_id"], ["permissions.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("user_id", "permission_id"),
        )

    # Create indexes for user_permission_grant if they don't exist
    if table_exists("user_permission_grant"):
        if not index_exists(
            "user_permission_grant", "ix_user_permission_grant_user_id"
        ):
            op.create_index(
                op.f("ix_user_permission_grant_user_id"),
                "user_permission_grant",
                ["user_id"],
                unique=False,
            )
        if not index_exists(
            "user_permission_grant", "ix_user_permission_grant_permission_id"
        ):
            op.create_index(
                op.f("ix_user_permission_grant_permission_id"),
                "user_permission_grant",
                ["permission_id"],
                unique=False,
            )

    # Create user_permission_denial table (subtractive permissions)
    if not table_exists("user_permission_denial"):
        op.create_table(
            "user_permission_denial",
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("permission_id", sa.Integer(), nullable=False),
            sa.Column(
                "denied_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=True,
            ),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.ForeignKeyConstraint(
                ["permission_id"], ["permissions.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("user_id", "permission_id"),
        )

    # Create indexes for user_permission_denial if they don't exist
    if table_exists("user_permission_denial"):
        if not index_exists(
            "user_permission_denial", "ix_user_permission_denial_user_id"
        ):
            op.create_index(
                op.f("ix_user_permission_denial_user_id"),
                "user_permission_denial",
                ["user_id"],
                unique=False,
            )
        if not index_exists(
            "user_permission_denial", "ix_user_permission_denial_permission_id"
        ):
            op.create_index(
                op.f("ix_user_permission_denial_permission_id"),
                "user_permission_denial",
                ["permission_id"],
                unique=False,
            )


def downgrade() -> None:
    # Drop indexes and tables only if they exist
    if table_exists("user_permission_denial"):
        if index_exists(
            "user_permission_denial", "ix_user_permission_denial_permission_id"
        ):
            op.drop_index(
                op.f("ix_user_permission_denial_permission_id"),
                table_name="user_permission_denial",
            )
        if index_exists("user_permission_denial", "ix_user_permission_denial_user_id"):
            op.drop_index(
                op.f("ix_user_permission_denial_user_id"),
                table_name="user_permission_denial",
            )
        op.drop_table("user_permission_denial")

    if table_exists("user_permission_grant"):
        if index_exists(
            "user_permission_grant", "ix_user_permission_grant_permission_id"
        ):
            op.drop_index(
                op.f("ix_user_permission_grant_permission_id"),
                table_name="user_permission_grant",
            )
        if index_exists("user_permission_grant", "ix_user_permission_grant_user_id"):
            op.drop_index(
                op.f("ix_user_permission_grant_user_id"),
                table_name="user_permission_grant",
            )
        op.drop_table("user_permission_grant")