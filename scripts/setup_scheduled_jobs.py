"""
Script to set up default scheduled scraping jobs
Creates scheduled jobs for all available scrapers with sensible defaults
"""

import os
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

# Add parent directory to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.core.logging_config import setup_logging, get_logger
from app.models.user import User
from app.models.scraping_job import ScrapingJob, JobStatus, ScheduleType, ScraperType
from app.scheduler.scheduler import schedule_job

setup_logging()
logger = get_logger(__name__)


def get_or_create_admin_user(db: Session) -> User:
    """Get or create an admin user"""
    # Try to find existing superuser
    admin = db.query(User).filter(User.is_superuser.is_(True)).first()
    if admin:
        logger.info(f"Using existing admin user: {admin.username}")
        return admin
    
    # Try to find user with username 'admin'
    admin = db.query(User).filter(User.username == "admin").first()
    if admin:
        logger.info(f"Using existing user: {admin.username}")
        return admin
    
    # Create a default admin user if none exists
    logger.warning("No admin user found. Creating default admin user...")
    from app.core.security import get_password_hash
    
    admin = User(
        username="admin",
        email="admin@example.com",
        hashed_password=get_password_hash("admin123"),  # Change this password!
        full_name="Administrator",
        is_active=True,
        is_superuser=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    logger.info(f"Created default admin user: {admin.username} (password: admin123 - PLEASE CHANGE!)")
    return admin


def create_scheduled_job(
    db: Session,
    user: User,
    name: str,
    description: str,
    scraper_type: ScraperType,
    schedule_type: ScheduleType,
    schedule_config: dict = None,
    config: dict = None,
) -> ScrapingJob:
    """Create a scheduled job if it doesn't already exist, or update existing job with same scraper type"""
    # Check if job with same name and scraper type already exists
    existing = db.query(ScrapingJob).filter(
        ScrapingJob.name == name,
        ScrapingJob.scraper_type == scraper_type,
        ScrapingJob.user_id == user.id,
    ).first()
    
    # Also check for any existing job with same scraper type (to update old jobs)
    if not existing:
        existing = db.query(ScrapingJob).filter(
            ScrapingJob.scraper_type == scraper_type,
            ScrapingJob.user_id == user.id,
        ).first()
    
    if existing:
        logger.info(f"Job '{existing.name}' already exists (ID: {existing.id}), updating...")
        # Update all fields
        existing.name = name
        existing.description = description
        existing.schedule_type = schedule_type
        existing.schedule_config = schedule_config or {}
        existing.config = config or {}
        existing.is_active = True
        
        # Recalculate next_run_at
        now = datetime.now(timezone.utc)
        # If run_immediately flag is set, run in 10 seconds (allows scheduler to pick it up)
        if hasattr(create_scheduled_job, '_run_immediately') and create_scheduled_job._run_immediately:
            existing.next_run_at = now + timedelta(seconds=10)
            logger.info(f"  → Set to run immediately (in 10 seconds)")
        elif schedule_type == ScheduleType.HOURLY:
            existing.next_run_at = now + timedelta(hours=1)
        elif schedule_type == ScheduleType.DAILY:
            hour = schedule_config.get("hour", 2) if schedule_config else 2
            minute = schedule_config.get("minute", 0) if schedule_config else 0
            next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if next_run <= now:
                next_run += timedelta(days=1)
            existing.next_run_at = next_run
        elif schedule_type == ScheduleType.INTERVAL:
            minutes = schedule_config.get("minutes", 60) if schedule_config else 60
            existing.next_run_at = now + timedelta(minutes=minutes)
        
        db.commit()
        db.refresh(existing)
        schedule_job(existing)
        logger.info(f"✓ Updated job '{name}' (ID: {existing.id})")
        return existing
    
    # Calculate next_run_at based on schedule type
    now = datetime.now(timezone.utc)
    next_run_at = None
    
    # Check if run_immediately flag is set (passed via function attribute)
    run_immediately = getattr(create_scheduled_job, '_run_immediately', False)
    if run_immediately:
        next_run_at = now + timedelta(seconds=10)
        logger.info(f"  → Set to run immediately (in 10 seconds)")
    elif schedule_type == ScheduleType.HOURLY:
        next_run_at = now + timedelta(hours=1)
    elif schedule_type == ScheduleType.DAILY:
        hour = schedule_config.get("hour", 2) if schedule_config else 2
        minute = schedule_config.get("minute", 0) if schedule_config else 0
        next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if next_run <= now:
            next_run += timedelta(days=1)
        next_run_at = next_run
    elif schedule_type == ScheduleType.INTERVAL:
        minutes = schedule_config.get("minutes", 60) if schedule_config else 60
        next_run_at = now + timedelta(minutes=minutes)
    
    job = ScrapingJob(
        name=name,
        description=description,
        scraper_type=scraper_type,
        schedule_type=schedule_type,
        schedule_config=schedule_config or {},
        config=config or {},
        user_id=user.id,
        status=JobStatus.PENDING,
        is_active=True,
        next_run_at=next_run_at,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    
    # Register with scheduler
    schedule_job(job)
    logger.info(f"✓ Created scheduled job: {name} ({scraper_type.value}) - {schedule_type.value}")
    
    return job


def setup_default_jobs(run_immediately: bool = False):
    """Set up default scheduled jobs for all scrapers
    
    Args:
        run_immediately: If True, set next_run_at to current time so jobs run immediately
    """
    db: Session = SessionLocal()
    try:
        logger.info("=" * 80)
        logger.info("SETTING UP DEFAULT SCHEDULED JOBS")
        if run_immediately:
            logger.info("MODE: Jobs will run immediately for testing")
        logger.info("=" * 80)
        logger.info("")
        
        # Get or create admin user
        admin_user = get_or_create_admin_user(db)
        logger.info("")
        
        # Define default jobs
        # All jobs run hourly and process sitemap URLs in batches
        default_jobs = [
            {
                "name": "HousingWire Hourly Scrape",
                "description": "Automatically scrape HousingWire articles every hour, processing sitemap URLs in batches",
                "scraper_type": ScraperType.HOUSINGWIRE,
                "schedule_type": ScheduleType.HOURLY,
                "schedule_config": {},
                "config": {
                    # Batch processing is handled by the scraper's internal logic
                    # The scraper fetches URLs from sitemap and processes them in batches
                    # Batch size is controlled by HOUSINGWIRE_SCRAPER_BATCH_SIZE in settings
                },
            },
            {
                "name": "Reggora Hourly Scrape",
                "description": "Automatically scrape Reggora resources every hour",
                "scraper_type": ScraperType.REGGORA,
                "schedule_type": ScheduleType.HOURLY,
                "schedule_config": {},
                "config": {},
            },
            {
                "name": "Fannie Mae Hourly Scrape",
                "description": "Automatically scrape Fannie Mae pages every hour, processing sitemap URLs in batches",
                "scraper_type": ScraperType.FANNIE_MAE,
                "schedule_type": ScheduleType.HOURLY,
                "schedule_config": {},
                "config": {
                    # Batch processing is handled by the scraper's internal logic
                    # The scraper fetches URLs from sitemap and processes them in batches
                    # Batch size is controlled by FANNIE_MAE_SCRAPER_BATCH_SIZE in settings
                },
            },
        ]
        
        created_count = 0
        updated_count = 0
        
        # Set flag for immediate execution if requested
        if run_immediately:
            create_scheduled_job._run_immediately = True
        
        for job_config in default_jobs:
            existing = db.query(ScrapingJob).filter(
                ScrapingJob.name == job_config["name"],
                ScrapingJob.scraper_type == job_config["scraper_type"],
                ScrapingJob.user_id == admin_user.id,
            ).first()
            
            if existing:
                updated_count += 1
            else:
                created_count += 1
            
            create_scheduled_job(
                db=db,
                user=admin_user,
                **job_config
            )
        
        # Clear flag after use
        if hasattr(create_scheduled_job, '_run_immediately'):
            delattr(create_scheduled_job, '_run_immediately')
        
        logger.info("")
        logger.info("=" * 80)
        logger.info("SCHEDULED JOBS SETUP COMPLETE!")
        logger.info("=" * 80)
        logger.info(f"Created: {created_count} new jobs")
        logger.info(f"Updated: {updated_count} existing jobs")
        logger.info("")
        if run_immediately:
            logger.info("⚠️  JOBS SET TO RUN IMMEDIATELY (in ~10 seconds)")
            logger.info("   Make sure the scheduler and workers are running!")
            logger.info("   - Scheduler: Started automatically with FastAPI app")
            logger.info("   - Workers: Run 'rq worker <queue_name>' for each scraper")
        else:
            logger.info("Jobs will run automatically according to their schedules.")
        logger.info("The scheduler is started automatically when the application starts.")
        logger.info("")
        
    except Exception as e:
        logger.error(f"Error setting up scheduled jobs: {e}", exc_info=True)
        db.rollback()
        return False
    finally:
        db.close()
    
    return True


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Set up default scheduled scraping jobs")
    parser.add_argument(
        "--custom",
        action="store_true",
        help="Create custom jobs interactively"
    )
    parser.add_argument(
        "--run-immediately",
        action="store_true",
        help="Set jobs to run immediately (in ~10 seconds) for testing"
    )
    
    args = parser.parse_args()
    
    if args.custom:
        # TODO: Implement interactive job creation
        logger.info("Interactive mode not yet implemented. Use the API or modify this script.")
    else:
        success = setup_default_jobs(run_immediately=args.run_immediately)
        sys.exit(0 if success else 1)

