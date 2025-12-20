"""add_sitemap_url_tables

Revision ID: 1d707375b025
Revises: adb76249e196
Create Date: 2025-11-27 12:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "1d707375b025"
down_revision = "adb76249e196"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create reggora_sitemap_urls table
    op.create_table(
        "reggora_sitemap_urls",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sitemap_url", sa.Text(), nullable=False),
        sa.Column("page_url", sa.String(length=500), nullable=False),
        sa.Column("last_modified", sa.DateTime(timezone=True), nullable=True),
        sa.Column("change_frequency", sa.String(length=20), nullable=True),
        sa.Column("priority", sa.DECIMAL(3, 2), nullable=True),
        sa.Column(
            "discovered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_reggora_sitemap_urls_sitemap_url",
        "reggora_sitemap_urls",
        ["sitemap_url"],
        unique=False,
    )
    op.create_index(
        "ix_reggora_sitemap_urls_page_url",
        "reggora_sitemap_urls",
        ["page_url"],
        unique=True,
    )
    op.create_index(
        "idx_reggora_sitemap_urls_page_url",
        "reggora_sitemap_urls",
        ["page_url"],
        unique=False,
    )

    # Create housingwire_sitemap_urls table
    op.create_table(
        "housingwire_sitemap_urls",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sitemap_url", sa.Text(), nullable=False),
        sa.Column("page_url", sa.String(length=500), nullable=False),
        sa.Column("last_modified", sa.DateTime(timezone=True), nullable=True),
        sa.Column("change_frequency", sa.String(length=20), nullable=True),
        sa.Column("priority", sa.DECIMAL(3, 2), nullable=True),
        sa.Column(
            "discovered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_housingwire_sitemap_urls_sitemap_url",
        "housingwire_sitemap_urls",
        ["sitemap_url"],
        unique=False,
    )
    op.create_index(
        "ix_housingwire_sitemap_urls_page_url",
        "housingwire_sitemap_urls",
        ["page_url"],
        unique=True,
    )
    op.create_index(
        "idx_housingwire_sitemap_urls_page_url",
        "housingwire_sitemap_urls",
        ["page_url"],
        unique=False,
    )


def downgrade() -> None:
    # Drop indexes first
    op.drop_index("idx_housingwire_sitemap_urls_page_url", table_name="housingwire_sitemap_urls")
    op.drop_index("ix_housingwire_sitemap_urls_page_url", table_name="housingwire_sitemap_urls")
    op.drop_index("ix_housingwire_sitemap_urls_sitemap_url", table_name="housingwire_sitemap_urls")
    op.drop_table("housingwire_sitemap_urls")

    op.drop_index("idx_reggora_sitemap_urls_page_url", table_name="reggora_sitemap_urls")
    op.drop_index("ix_reggora_sitemap_urls_page_url", table_name="reggora_sitemap_urls")
    op.drop_index("ix_reggora_sitemap_urls_sitemap_url", table_name="reggora_sitemap_urls")
    op.drop_table("reggora_sitemap_urls")
