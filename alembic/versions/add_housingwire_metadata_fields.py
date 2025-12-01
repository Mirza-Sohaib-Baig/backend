"""add_housingwire_metadata_fields

Revision ID: a1b2c3d4e5f6
Revises: 1d707375b025
Create Date: 2025-11-27 15:00:00.000000

"""
# pyright: reportAttributeAccessIssue=false
# pylint: disable=no-member
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

# revision identifiers, used by Alembic.
REVISION = "a1b2c3d4e5f6"
DOWN_REVISION = "1d707375b025"
BRANCH_LABELS = None
DEPENDS_ON = None


def upgrade() -> None:
    """Add enhanced metadata fields to housingwire_articles table.
    
    Adds columns for author_link, author_bio, author_image_url, primary_category,
    secondary_categories, and article_metadata. Also creates an index on primary_category.
    """
    op.add_column(  # type: ignore[attr-defined]
        "housingwire_articles",
        sa.Column("author_link", sa.String(length=500), nullable=True),
    )
    op.add_column(  # type: ignore[attr-defined]
        "housingwire_articles", sa.Column("author_bio", sa.Text(), nullable=True)
    )
    op.add_column(  # type: ignore[attr-defined]
        "housingwire_articles",
        sa.Column("author_image_url", sa.String(length=1000), nullable=True),
    )
    op.add_column(  # type: ignore[attr-defined]
        "housingwire_articles",
        sa.Column("primary_category", sa.String(length=100), nullable=True),
    )
    op.add_column(  # type: ignore[attr-defined]
        "housingwire_articles",
        sa.Column(
            "secondary_categories",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(  # type: ignore[attr-defined]
        "housingwire_articles",
        sa.Column(
            "article_metadata", postgresql.JSON(astext_type=sa.Text()), nullable=True
        ),
    )

    # Create index on primary_category for better query performance
    op.create_index(  # type: ignore[attr-defined]
        "idx_housingwire_articles_primary_category",
        "housingwire_articles",
        ["primary_category"],
        unique=False,
    )


def downgrade() -> None:
    """Remove enhanced metadata fields from housingwire_articles table.
    
    Drops the index on primary_category and removes all added columns.
    """
    # Drop index first
    op.drop_index(  # type: ignore[attr-defined]
        "idx_housingwire_articles_primary_category", table_name="housingwire_articles"
    )

    # Drop columns
    op.drop_column("housingwire_articles", "article_metadata")  # type: ignore[attr-defined]
    op.drop_column("housingwire_articles", "secondary_categories")  # type: ignore[attr-defined]
    op.drop_column("housingwire_articles", "primary_category")  # type: ignore[attr-defined]
    op.drop_column("housingwire_articles", "author_image_url")  # type: ignore[attr-defined]
    op.drop_column("housingwire_articles", "author_bio")  # type: ignore[attr-defined]
    op.drop_column("housingwire_articles", "author_link")  # type: ignore[attr-defined]
