"""convert_enums_to_strings

Revision ID: adb76249e196
Revises: 023dbf99ca35
Create Date: 2025-11-25 03:51:20.119362

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'adb76249e196'
down_revision = '023dbf99ca35'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Convert all enum columns to varchar to avoid native enum conversion issues
    # This allows SQLAlchemy to use enum values directly as strings
    
    # 1. Convert scraping_jobs.scraper_type from enum to varchar
    op.execute("ALTER TABLE scraping_jobs ALTER COLUMN scraper_type TYPE varchar(50) USING scraper_type::text")
    
    # 2. Convert scraping_jobs.status from enum to varchar
    op.execute("ALTER TABLE scraping_jobs ALTER COLUMN status TYPE varchar(50) USING status::text")
    
    # 3. Convert scraping_jobs.schedule_type from enum to varchar
    op.execute("ALTER TABLE scraping_jobs ALTER COLUMN schedule_type TYPE varchar(50) USING schedule_type::text")
    
    # 4. Convert scraping_task_runs.status from enum to varchar
    op.execute("ALTER TABLE scraping_task_runs ALTER COLUMN status TYPE varchar(50) USING status::text")
    
    # Note: We keep the enum types in the database for reference, but columns are now strings
    # This allows SQLAlchemy to work with enum values as strings without conversion issues


def downgrade() -> None:
    # Revert to native enum types
    
    # 1. Revert scraping_task_runs.status
    op.execute("ALTER TABLE scraping_task_runs ALTER COLUMN status TYPE taskrunstatus USING status::taskrunstatus")
    
    # 2. Revert scraping_jobs.schedule_type
    op.execute("ALTER TABLE scraping_jobs ALTER COLUMN schedule_type TYPE scheduletype USING schedule_type::scheduletype")
    
    # 3. Revert scraping_jobs.status
    op.execute("ALTER TABLE scraping_jobs ALTER COLUMN status TYPE jobstatus USING status::jobstatus")
    
    # 4. Revert scraping_jobs.scraper_type
    op.execute("ALTER TABLE scraping_jobs ALTER COLUMN scraper_type TYPE scrapertype USING scraper_type::scrapertype")
