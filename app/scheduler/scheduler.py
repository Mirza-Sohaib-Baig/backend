"""
Task scheduler using APScheduler
"""

import logging
from datetime import datetime, timedelta
from typing import Optional
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from sqlalchemy.orm import Session
from sqlalchemy import cast, String

from app.core.database import SessionLocal
from app.core.logging_config import get_logger
from app.models.scraping_job import ScrapingJob, JobStatus, ScheduleType
from app.services.scraper_service import ScraperService

logger = get_logger(__name__)

scheduler = BackgroundScheduler()


def run_scheduled_job(job_id: int):
    """Run a scheduled scraping job"""
    db: Session = SessionLocal()
    try:
        job = db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
        if not job or not job.is_active:
            return

        if job.status == JobStatus.PAUSED:
            logger.info(f"Job {job_id} is paused, skipping")
            return

        logger.info(f"Running scheduled job {job_id}: {job.name}")
        ScraperService.run_scraping_job(db, job_id, job.user_id)

        # Update next run time based on schedule
        if job.schedule_type == ScheduleType.INTERVAL:
            interval_minutes = job.schedule_config.get("minutes", 60) if job.schedule_config else 60
            job.next_run_at = datetime.utcnow() + timedelta(minutes=interval_minutes)
        elif job.schedule_type == ScheduleType.DAILY:
            job.next_run_at = datetime.utcnow() + timedelta(days=1)
        elif job.schedule_type == ScheduleType.HOURLY:
            job.next_run_at = datetime.utcnow() + timedelta(hours=1)

        db.commit()
    except Exception as e:
        logger.error(f"Error running scheduled job {job_id}: {str(e)}", exc_info=True)
    finally:
        db.close()


def schedule_job(job: ScrapingJob):
    """Schedule a job"""
    if not job.is_active or job.schedule_type == ScheduleType.MANUAL:
        return

    job_id = job.id
    job_name = f"scraping_job_{job_id}"

    # Remove existing job if any
    try:
        scheduler.remove_job(job_name)
    except Exception:
        pass

    # Schedule based on type
    if job.schedule_type == ScheduleType.INTERVAL:
        interval_minutes = job.schedule_config.get("minutes", 60) if job.schedule_config else 60
        trigger = IntervalTrigger(minutes=interval_minutes)
        scheduler.add_job(
            run_scheduled_job,
            trigger=trigger,
            id=job_name,
            args=[job_id],
            replace_existing=True,
        )
        logger.info(f"Scheduled job {job_id} to run every {interval_minutes} minutes")

    elif job.schedule_type == ScheduleType.HOURLY:
        trigger = IntervalTrigger(hours=1)
        scheduler.add_job(
            run_scheduled_job,
            trigger=trigger,
            id=job_name,
            args=[job_id],
            replace_existing=True,
        )
        logger.info(f"Scheduled job {job_id} to run hourly")

    elif job.schedule_type == ScheduleType.DAILY:
        hour = job.schedule_config.get("hour", 0) if job.schedule_config else 0
        minute = job.schedule_config.get("minute", 0) if job.schedule_config else 0
        trigger = CronTrigger(hour=hour, minute=minute)
        scheduler.add_job(
            run_scheduled_job,
            trigger=trigger,
            id=job_name,
            args=[job_id],
            replace_existing=True,
        )
        logger.info(f"Scheduled job {job_id} to run daily at {hour:02d}:{minute:02d}")


def execute_job_immediately(job_id: int):
    """Execute a job immediately (queue-like behavior)"""
    if not scheduler.running:
        logger.warning("Scheduler not running, starting it...")
        start_scheduler()
    
    # Add job to run immediately
    job_name = f"immediate_job_{job_id}_{int(datetime.utcnow().timestamp())}"
    scheduler.add_job(
        run_scheduled_job,
        trigger=DateTrigger(run_date=datetime.utcnow()),
        id=job_name,
        args=[job_id],
        replace_existing=False,
    )
    logger.info(f"Queued job {job_id} for immediate execution")


def load_scheduled_jobs():
    """Load all active scheduled jobs from database"""
    db: Session = SessionLocal()
    try:
        # Cast enum to string to compare with lowercase value
        # This avoids SQLAlchemy using enum name instead of value
        jobs = db.query(ScrapingJob).filter(
            ScrapingJob.is_active == True,
            cast(ScrapingJob.schedule_type, String) != "manual",
        ).all()

        for job in jobs:
            schedule_job(job)

        logger.info(f"Loaded {len(jobs)} scheduled jobs")
    except Exception as e:
        logger.error(f"Error loading scheduled jobs: {str(e)}", exc_info=True)
    finally:
        db.close()


def start_scheduler():
    """Start the scheduler"""
    if not scheduler.running:
        scheduler.start()
        logger.info("Scheduler started")
        load_scheduled_jobs()


def shutdown_scheduler():
    """Shutdown the scheduler"""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler shut down")

