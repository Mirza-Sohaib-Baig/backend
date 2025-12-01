"""
Script to convert manual HousingWire jobs to scheduled jobs
Usage: python scripts/convert_jobs_to_scheduled.py [--schedule-type hourly|daily|interval] [--interval-minutes 60]
"""

import sys
import os
import argparse

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.scraping_job import ScrapingJob, ScraperType, ScheduleType
from app.scheduler.scheduler import schedule_job
from app.core.logging_config import get_logger

logger = get_logger(__name__)


def convert_jobs_to_scheduled(
    scraper_type: ScraperType = ScraperType.HOUSINGWIRE,
    schedule_type: ScheduleType = ScheduleType.HOURLY,
    interval_minutes: int = 60,
    hour: int = 0,
    minute: int = 0,
):
    """Convert manual jobs to scheduled jobs"""
    db: Session = SessionLocal()
    
    try:
        print("=" * 60)
        print(f"Converting {scraper_type.value} jobs to {schedule_type.value} schedule")
        print("=" * 60)
        print()
        
        # Find all manual jobs for this scraper type
        jobs = db.query(ScrapingJob).filter(
            ScrapingJob.scraper_type == scraper_type,
            ScrapingJob.schedule_type == ScheduleType.MANUAL,
            ScrapingJob.is_active == True,
        ).all()
        
        if not jobs:
            print(f"❌ No active manual {scraper_type.value} jobs found")
            return
        
        print(f"Found {len(jobs)} manual job(s) to convert:")
        for job in jobs:
            print(f"  - Job ID: {job.id}, Name: {job.name}")
        print()
        
        # Ask for confirmation
        response = input(f"Convert these {len(jobs)} jobs to {schedule_type.value} schedule? (y/n): ")
        if response.lower() != 'y':
            print("Cancelled.")
            return
        
        # Convert each job
        converted = 0
        for job in jobs:
            try:
                # Update schedule type
                job.schedule_type = schedule_type
                
                # Set schedule config based on type
                if schedule_type == ScheduleType.INTERVAL:
                    job.schedule_config = {"minutes": interval_minutes}
                elif schedule_type == ScheduleType.DAILY:
                    job.schedule_config = {"hour": hour, "minute": minute}
                elif schedule_type == ScheduleType.HOURLY:
                    job.schedule_config = {}
                # HOURLY and WEEKLY don't need config
                
                db.commit()
                
                # Schedule the job
                schedule_job(job)
                
                print(f"✅ Converted job {job.id} ({job.name}) to {schedule_type.value} schedule")
                converted += 1
                
            except Exception as e:
                logger.error(f"Error converting job {job.id}: {e}")
                db.rollback()
                print(f"❌ Failed to convert job {job.id}: {e}")
        
        print()
        print("=" * 60)
        print(f"Summary: {converted}/{len(jobs)} jobs converted successfully")
        print("=" * 60)
        
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convert manual jobs to scheduled jobs")
    parser.add_argument(
        "--schedule-type",
        type=str,
        choices=["hourly", "daily", "interval"],
        default="hourly",
        help="Schedule type (default: hourly)"
    )
    parser.add_argument(
        "--interval-minutes",
        type=int,
        default=60,
        help="Interval in minutes (for interval schedule, default: 60)"
    )
    parser.add_argument(
        "--hour",
        type=int,
        default=0,
        help="Hour for daily schedule (0-23, default: 0)"
    )
    parser.add_argument(
        "--minute",
        type=int,
        default=0,
        help="Minute for daily schedule (0-59, default: 0)"
    )
    parser.add_argument(
        "--scraper-type",
        type=str,
        choices=["housingwire", "reggora", "fannie_mae"],
        default="housingwire",
        help="Scraper type (default: housingwire)"
    )
    
    args = parser.parse_args()
    
    # Map string to enum
    schedule_type_map = {
        "hourly": ScheduleType.HOURLY,
        "daily": ScheduleType.DAILY,
        "interval": ScheduleType.INTERVAL,
    }
    
    scraper_type_map = {
        "housingwire": ScraperType.HOUSINGWIRE,
        "reggora": ScraperType.REGGORA,
        "fannie_mae": ScraperType.FANNIE_MAE,
    }
    
    convert_jobs_to_scheduled(
        scraper_type=scraper_type_map[args.scraper_type],
        schedule_type=schedule_type_map[args.schedule_type],
        interval_minutes=args.interval_minutes,
        hour=args.hour,
        minute=args.minute,
    )

