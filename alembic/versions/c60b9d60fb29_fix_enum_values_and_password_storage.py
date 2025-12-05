"""fix_enum_values_and_password_storage

Revision ID: c60b9d60fb29
Revises: 002
Create Date: 2025-11-25 03:33:36.438450

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "c60b9d60fb29"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Fix enum values to match models (lowercase)
    # The models use lowercase enum values, but migrations used uppercase

    # 1. Fix JobStatus enum - convert to text, rename enum, create new, convert back
    op.execute(
        "ALTER TABLE scraping_jobs ALTER COLUMN status TYPE text USING status::text"
    )
    op.execute(
        "UPDATE scraping_jobs SET status = LOWER(status) WHERE status IS NOT NULL"
    )
    op.execute("ALTER TYPE jobstatus RENAME TO jobstatus_old")
    op.execute(
        "CREATE TYPE jobstatus AS ENUM ('pending', 'running', 'paused', 'completed', 'failed', 'cancelled')"
    )
    op.execute(
        "ALTER TABLE scraping_jobs ALTER COLUMN status TYPE jobstatus USING status::jobstatus"
    )
    op.execute("DROP TYPE jobstatus_old")

    # 2. Fix TaskRunStatus enum
    op.execute(
        "ALTER TABLE scraping_task_runs ALTER COLUMN status TYPE text USING status::text"
    )
    op.execute(
        "UPDATE scraping_task_runs SET status = LOWER(status) WHERE status IS NOT NULL"
    )
    op.execute("ALTER TYPE taskrunstatus RENAME TO taskrunstatus_old")
    op.execute(
        "CREATE TYPE taskrunstatus AS ENUM ('pending', 'running', 'completed', 'failed', 'cancelled')"
    )
    op.execute(
        "ALTER TABLE scraping_task_runs ALTER COLUMN status TYPE taskrunstatus USING status::taskrunstatus"
    )
    op.execute("DROP TYPE taskrunstatus_old")

    # 3. Fix ScraperType enum
    op.execute(
        "ALTER TABLE scraping_jobs ALTER COLUMN scraper_type TYPE text USING scraper_type::text"
    )
    op.execute(
        "UPDATE scraping_jobs SET scraper_type = LOWER(scraper_type) WHERE scraper_type IS NOT NULL"
    )
    op.execute("ALTER TYPE scrapertype RENAME TO scrapertype_old")
    op.execute(
        "CREATE TYPE scrapertype AS ENUM ('reggora', 'fannie_mae', 'housingwire')"
    )
    op.execute(
        "ALTER TABLE scraping_jobs ALTER COLUMN scraper_type TYPE scrapertype USING scraper_type::scrapertype"
    )
    op.execute("DROP TYPE scrapertype_old")

    # 4. Fix ScheduleType enum
    op.execute(
        "ALTER TABLE scraping_jobs ALTER COLUMN schedule_type TYPE text USING schedule_type::text"
    )
    op.execute(
        "UPDATE scraping_jobs SET schedule_type = LOWER(schedule_type) WHERE schedule_type IS NOT NULL"
    )
    op.execute("ALTER TYPE scheduletype RENAME TO scheduletype_old")
    op.execute(
        "CREATE TYPE scheduletype AS ENUM ('manual', 'interval', 'daily', 'hourly', 'weekly')"
    )
    op.execute(
        "ALTER TABLE scraping_jobs ALTER COLUMN schedule_type TYPE scheduletype USING schedule_type::scheduletype"
    )
    op.execute("DROP TYPE scheduletype_old")

    # 5. Fix UserRole enum
    op.execute("ALTER TABLE users ALTER COLUMN role TYPE text USING role::text")
    op.execute("UPDATE users SET role = LOWER(role) WHERE role IS NOT NULL")
    op.execute("ALTER TYPE userrole RENAME TO userrole_old")
    op.execute("CREATE TYPE userrole AS ENUM ('admin', 'user')")
    op.execute("ALTER TABLE users ALTER COLUMN role TYPE userrole USING role::userrole")
    op.execute("DROP TYPE userrole_old")

    # 6. Ensure hashed_password column is large enough (already 255, but ensure it's correct)
    # Bcrypt hashes are 60 characters, but we keep 255 for future-proofing
    # No change needed, just verifying


def downgrade() -> None:
    # Revert to uppercase enum values

    # Revert UserRole
    op.execute("ALTER TYPE userrole RENAME TO userrole_old")
    op.execute("CREATE TYPE userrole AS ENUM ('ADMIN', 'USER')")
    op.execute(
        "ALTER TABLE users ALTER COLUMN role TYPE userrole USING UPPER(role::text)::userrole"
    )
    op.execute("DROP TYPE userrole_old")

    # Revert ScheduleType
    op.execute("ALTER TYPE scheduletype RENAME TO scheduletype_old")
    op.execute(
        "CREATE TYPE scheduletype AS ENUM ('MANUAL', 'INTERVAL', 'DAILY', 'HOURLY', 'WEEKLY')"
    )
    op.execute(
        "ALTER TABLE scraping_jobs ALTER COLUMN schedule_type TYPE scheduletype USING UPPER(schedule_type::text)::scheduletype"
    )
    op.execute("DROP TYPE scheduletype_old")

    # Revert ScraperType
    op.execute("ALTER TYPE scrapertype RENAME TO scrapertype_old")
    op.execute(
        "CREATE TYPE scrapertype AS ENUM ('REGGORA', 'FANNIE_MAE', 'HOUSINGWIRE')"
    )
    op.execute(
        "ALTER TABLE scraping_jobs ALTER COLUMN scraper_type TYPE scrapertype USING UPPER(REPLACE(scraper_type::text, '_', '_'))::scrapertype"
    )
    op.execute("DROP TYPE scrapertype_old")

    # Revert TaskRunStatus
    op.execute("ALTER TYPE taskrunstatus RENAME TO taskrunstatus_old")
    op.execute(
        "CREATE TYPE taskrunstatus AS ENUM ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')"
    )
    op.execute(
        "ALTER TABLE scraping_task_runs ALTER COLUMN status TYPE taskrunstatus USING UPPER(status::text)::taskrunstatus"
    )
    op.execute("DROP TYPE taskrunstatus_old")

    # Revert JobStatus
    op.execute("ALTER TYPE jobstatus RENAME TO jobstatus_old")
    op.execute(
        "CREATE TYPE jobstatus AS ENUM ('PENDING', 'RUNNING', 'PAUSED', 'COMPLETED', 'FAILED', 'CANCELLED')"
    )
    op.execute(
        "ALTER TABLE scraping_jobs ALTER COLUMN status TYPE jobstatus USING UPPER(status::text)::jobstatus"
    )
    op.execute("DROP TYPE jobstatus_old")
