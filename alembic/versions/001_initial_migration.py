"""Initial migration

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create users table
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("username", sa.String(length=100), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=True),
        sa.Column("is_superuser", sa.Boolean(), nullable=True),
        sa.Column("role", sa.Enum("ADMIN", "USER", name="userrole"), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)
    op.create_index(op.f("ix_users_id"), "users", ["id"], unique=False)
    op.create_index(op.f("ix_users_username"), "users", ["username"], unique=True)

    # Create scraping_jobs table
    op.create_table(
        "scraping_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "scraper_type",
            sa.Enum("REGGORA", "FANNIE_MAE", "HOUSINGWIRE", name="scrapertype"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "RUNNING",
                "PAUSED",
                "COMPLETED",
                "FAILED",
                "CANCELLED",
                name="jobstatus",
            ),
            nullable=True,
        ),
        sa.Column(
            "schedule_type",
            sa.Enum("MANUAL", "INTERVAL", "DAILY", "HOURLY", "WEEKLY", name="scheduletype"),
            nullable=True,
        ),
        sa.Column("schedule_config", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("config", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_scraping_jobs_id"), "scraping_jobs", ["id"], unique=False)
    op.create_index(op.f("ix_scraping_jobs_status"), "scraping_jobs", ["status"], unique=False)

    # Create scraping_task_runs table
    op.create_table(
        "scraping_task_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "RUNNING",
                "COMPLETED",
                "FAILED",
                "CANCELLED",
                name="taskrunstatus",
            ),
            nullable=True,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("items_scraped", sa.Integer(), nullable=True),
        sa.Column("items_failed", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("logs", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("run_metadata", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["scraping_jobs.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_scraping_task_runs_id"), "scraping_task_runs", ["id"], unique=False)
    op.create_index(
        op.f("ix_scraping_task_runs_job_id"),
        "scraping_task_runs",
        ["job_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scraping_task_runs_status"),
        "scraping_task_runs",
        ["status"],
        unique=False,
    )

    # Create scraped_data table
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
        sa.Column("tags", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("item_metadata", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("scraper_type", sa.String(length=50), nullable=False),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["scraping_jobs.id"],
        ),
        sa.ForeignKeyConstraint(
            ["task_run_id"],
            ["scraping_task_runs.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_scraped_data_category"), "scraped_data", ["category"], unique=False)
    op.create_index(op.f("ix_scraped_data_id"), "scraped_data", ["id"], unique=False)
    op.create_index(op.f("ix_scraped_data_job_id"), "scraped_data", ["job_id"], unique=False)
    op.create_index(op.f("ix_scraped_data_scraped_at"), "scraped_data", ["scraped_at"], unique=False)
    op.create_index(
        op.f("ix_scraped_data_scraper_type"),
        "scraped_data",
        ["scraper_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scraped_data_task_run_id"),
        "scraped_data",
        ["task_run_id"],
        unique=False,
    )
    op.create_index(op.f("ix_scraped_data_url"), "scraped_data", ["url"], unique=False)
    op.create_index("idx_scraped_data_scraped_at", "scraped_data", ["scraped_at"], unique=False)
    op.create_index("idx_scraped_data_url_job", "scraped_data", ["url", "job_id"], unique=False)

    # Create scraper_cursor_state table
    op.create_table(
        "scraper_cursor_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("last_url", sa.String(length=1000), nullable=True),
        sa.Column("last_position", sa.Integer(), nullable=True),
        sa.Column("progress_data", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("total_items", sa.Integer(), nullable=True),
        sa.Column("completed_items", sa.Integer(), nullable=True),
        sa.Column("failed_items", sa.Integer(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["scraping_jobs.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id"),
    )
    op.create_index(op.f("ix_scraper_cursor_state_id"), "scraper_cursor_state", ["id"], unique=False)
    op.create_index(
        op.f("ix_scraper_cursor_state_job_id"),
        "scraper_cursor_state",
        ["job_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_scraper_cursor_state_job_id"), table_name="scraper_cursor_state")
    op.drop_index(op.f("ix_scraper_cursor_state_id"), table_name="scraper_cursor_state")
    op.drop_table("scraper_cursor_state")
    op.drop_index("idx_scraped_data_url_job", table_name="scraped_data")
    op.drop_index("idx_scraped_data_scraped_at", table_name="scraped_data")
    op.drop_index(op.f("ix_scraped_data_url"), table_name="scraped_data")
    op.drop_index(op.f("ix_scraped_data_task_run_id"), table_name="scraped_data")
    op.drop_index(op.f("ix_scraped_data_scraper_type"), table_name="scraped_data")
    op.drop_index(op.f("ix_scraped_data_scraped_at"), table_name="scraped_data")
    op.drop_index(op.f("ix_scraped_data_job_id"), table_name="scraped_data")
    op.drop_index(op.f("ix_scraped_data_id"), table_name="scraped_data")
    op.drop_index(op.f("ix_scraped_data_category"), table_name="scraped_data")
    op.drop_table("scraped_data")
    op.drop_index(op.f("ix_scraping_task_runs_status"), table_name="scraping_task_runs")
    op.drop_index(op.f("ix_scraping_task_runs_job_id"), table_name="scraping_task_runs")
    op.drop_index(op.f("ix_scraping_task_runs_id"), table_name="scraping_task_runs")
    op.drop_table("scraping_task_runs")
    op.drop_index(op.f("ix_scraping_jobs_status"), table_name="scraping_jobs")
    op.drop_index(op.f("ix_scraping_jobs_id"), table_name="scraping_jobs")
    op.drop_table("scraping_jobs")
    op.drop_index(op.f("ix_users_username"), table_name="users")
    op.drop_index(op.f("ix_users_id"), table_name="users")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
