"""drop_scraped_data_table

Revision ID: drop_scraped_data
Revises: remove_legacy_role
Create Date: 2025-12-09 02:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "drop_scraped_data"
down_revision: Union[str, None] = "remove_legacy_role"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop the scraped_data table
    # Use raw SQL with CASCADE to ensure it drops even with foreign key constraints
    op.execute("DROP TABLE IF EXISTS scraped_data CASCADE")


def downgrade() -> None:
    # Recreate the scraped_data table
    op.create_table(
        "scraped_data",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("task_run_id", sa.Integer(), nullable=True),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("excerpt", sa.Text(), nullable=True),
        sa.Column("author", sa.String(length=255), nullable=True),
        sa.Column("publication_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=True),
        sa.Column("item_metadata", sa.JSON(), nullable=True),
        sa.Column("scraper_type", sa.String(length=50), nullable=False),
        sa.Column("scraped_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["job_id"], ["scraping_jobs.id"]),
        sa.ForeignKeyConstraint(["task_run_id"], ["scraping_task_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # Recreate indexes
    op.create_index(op.f("ix_scraped_data_category"), "scraped_data", ["category"], unique=False)
    op.create_index(op.f("ix_scraped_data_id"), "scraped_data", ["id"], unique=False)
    op.create_index(op.f("ix_scraped_data_job_id"), "scraped_data", ["job_id"], unique=False)
    op.create_index(op.f("ix_scraped_data_scraped_at"), "scraped_data", ["scraped_at"], unique=False)
    op.create_index(op.f("ix_scraped_data_scraper_type"), "scraped_data", ["scraper_type"], unique=False)
    op.create_index(op.f("ix_scraped_data_task_run_id"), "scraped_data", ["task_run_id"], unique=False)
    op.create_index(op.f("ix_scraped_data_url"), "scraped_data", ["url"], unique=False)
    op.create_index("idx_scraped_data_scraped_at", "scraped_data", ["scraped_at"], unique=False)
    op.create_index("idx_scraped_data_url_job", "scraped_data", ["url", "job_id"], unique=False)
