"""add_housingwire_metadata_fields

Revision ID: a1b2c3d4e5f6
Revises: 1d707375b025
Create Date: 2025-11-27 15:00:00.000000

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "a1b2c3d4e5f6"
down_revision = "1d707375b025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add enhanced metadata fields to housingwire_articles table
    op.add_column(
        "housingwire_articles",
        sa.Column("author_link", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "housingwire_articles", sa.Column("author_bio", sa.Text(), nullable=True)
    )
    op.add_column(
        "housingwire_articles",
        sa.Column("author_image_url", sa.String(length=1000), nullable=True),
    )
    op.add_column(
        "housingwire_articles",
        sa.Column("primary_category", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "housingwire_articles",
        sa.Column(
            "secondary_categories",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(
        "housingwire_articles",
        sa.Column(
            "article_metadata", postgresql.JSON(astext_type=sa.Text()), nullable=True
        ),
    )

    # Create index on primary_category for better query performance
    op.create_index(
        "idx_housingwire_articles_primary_category",
        "housingwire_articles",
        ["primary_category"],
        unique=False,
    )


def downgrade() -> None:
    # Drop index first
    op.drop_index(
        "idx_housingwire_articles_primary_category", table_name="housingwire_articles"
    )

    # Drop columns
    op.drop_column("housingwire_articles", "article_metadata")
    op.drop_column("housingwire_articles", "secondary_categories")
    op.drop_column("housingwire_articles", "primary_category")
    op.drop_column("housingwire_articles", "author_image_url")
    op.drop_column("housingwire_articles", "author_bio")
    op.drop_column("housingwire_articles", "author_link")
