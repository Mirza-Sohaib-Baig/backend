"""
Task scheduler using APScheduler
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from rq import Retry
from sqlalchemy import String, cast
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging_config import get_logger
from app.models.scraping_job import JobStatus, ScheduleType, ScrapingJob
from app.rq_config import get_queue, get_queue_map
from app.services.scraper_service import ScraperService
from app.tasks.scraping_tasks import run_scraping_job

logger = get_logger(__name__)

scheduler = BackgroundScheduler()


def enqueue_scraping_job(job_id: int):
    """Enqueue a scheduled scraping job to RQ"""
    db: Session = SessionLocal()
    try:
        job = db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
        if not job or not job.is_active:
            return

        if job.status == JobStatus.PAUSED:
            logger.info(f"Job {job_id} is paused, skipping")
            return

        # Check if there's already a running job for this scraper type
        # This prevents multiple concurrent jobs for the same scraper
        running_job = (
            db.query(ScrapingJob)
            .filter(
                ScrapingJob.scraper_type == job.scraper_type,
                ScrapingJob.status == JobStatus.RUNNING,
                ScrapingJob.id != job_id,  # Exclude current job
                ScrapingJob.is_active == True,
            )
            .first()
        )

        if running_job:
            logger.info(
                f"Job {job_id} ({job.name}) skipped - another job ({running_job.id}: {running_job.name}) "
                f"is already running for scraper type {job.scraper_type.value}. "
                f"Only one job per scraper type runs at a time."
            )
            # Update next_run_at to retry later (in 5 minutes)
            job.next_run_at = datetime.utcnow() + timedelta(minutes=5)
            db.commit()
            return

        logger.info(f"Enqueuing scheduled job {job_id}: {job.name} (scraper: {job.scraper_type.value})")

        # Get queue map (will initialize if needed)
        queue_map = get_queue_map()

        # Get the appropriate queue for this scraper
        queue = queue_map.get(job.scraper_type.value)
        if not queue:
            logger.error(
                f"No queue found for scraper type: {job.scraper_type.value}. "
                f"Available queues: {list(queue_map.keys())}"
            )
            return

        # Check if there are already jobs in the queue for this scraper type
        queue_jobs = queue.jobs
        if queue_jobs:
            logger.info(
                f"Queue {job.scraper_type.value} has {len(queue_jobs)} job(s) waiting. "
                f"New job will be processed after existing jobs complete."
            )

        # Enqueue job to RQ with retry support
        rq_job = queue.enqueue(
            run_scraping_job,
            job_id,
            job.user_id,
            retry=Retry(max=3, interval=[10, 30, 60]),  # Exponential backoff: 10s, 30s, 60s
            result_ttl=settings.RQ_RESULT_TTL,  # Keep results for configured duration
        )

        logger.info(f"Job {job_id} enqueued to RQ with job ID: {rq_job.id}")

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
        logger.error(f"Error enqueuing scheduled job {job_id}: {str(e)}", exc_info=True)
    finally:
        db.close()


def run_scheduled_job(job_id: int):
    """Run a scheduled scraping job (legacy - now enqueues to RQ)"""
    enqueue_scraping_job(job_id)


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
    """Execute a job immediately by enqueuing to RQ"""
    db: Session = SessionLocal()
    try:
        job = db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
        if not job:
            logger.error(f"Job {job_id} not found")
            return None

        # Get queue map (will initialize if needed)
        queue_map = get_queue_map()

        # Get the appropriate queue for this scraper
        queue = queue_map.get(job.scraper_type.value)
        if not queue:
            logger.error(
                f"No queue found for scraper type: {job.scraper_type.value}. "
                f"Available queues: {list(queue_map.keys())}"
            )
            return None

        # Enqueue job to RQ
        rq_job = queue.enqueue(
            run_scraping_job,
            job_id,
            job.user_id,
            retry=Retry(max=3, interval=[10, 30, 60]),
            result_ttl=settings.RQ_RESULT_TTL,  # Keep results for configured duration
        )

        logger.info(f"Job {job_id} enqueued for immediate execution with RQ job ID: {rq_job.id}")
        return rq_job.id
    except Exception as e:
        logger.error(
            f"Error enqueuing job {job_id} for immediate execution: {str(e)}",
            exc_info=True,
        )
        return None
    finally:
        db.close()


def load_scheduled_jobs():
    """Load all active scheduled jobs from database"""
    db: Session = SessionLocal()
    try:
        # Cast enum to string to compare with lowercase value
        # This avoids SQLAlchemy using enum name instead of value
        jobs = (
            db.query(ScrapingJob)
            .filter(
                ScrapingJob.is_active == True,
                cast(ScrapingJob.schedule_type, String) != "manual",
            )
            .all()
        )

        now = datetime.now(timezone.utc)

        # Group jobs by scraper type to stagger same-type jobs
        jobs_to_enqueue = {}
        for job in jobs:
            schedule_job(job)
            scraper_type = job.scraper_type.value
            if scraper_type not in jobs_to_enqueue:
                jobs_to_enqueue[scraper_type] = []

            # If job's next_run_at is in the past, mark it for immediate enqueuing
            if job.next_run_at:
                # Ensure both datetimes are timezone-aware for comparison
                next_run = job.next_run_at
                if next_run.tzinfo is None:
                    # If naive, assume UTC
                    next_run = next_run.replace(tzinfo=timezone.utc)
                elif next_run.tzinfo != timezone.utc:
                    # Convert to UTC if different timezone
                    next_run = next_run.astimezone(timezone.utc)

                if next_run <= now:
                    jobs_to_enqueue[scraper_type].append(job)

        # Stagger job enqueuing to avoid thundering herd problem
        # Add delays between jobs of the same type, especially for HousingWire
        import time as time_module

        for scraper_type, jobs_to_enq in jobs_to_enqueue.items():
            for idx, job in enumerate(jobs_to_enq):
                logger.info(
                    f"Job {job.id} ({job.name}) next_run_at is in the past "
                    f"({job.next_run_at}), enqueuing immediately"
                )
                enqueue_scraping_job(job.id)

                # Add delay between jobs of the same type to avoid rate limiting
                # HousingWire needs longer delays due to aggressive rate limiting
                if idx < len(jobs_to_enq) - 1:  # Don't delay after last job
                    if scraper_type == "housingwire":
                        delay = settings.HOUSINGWIRE_JOB_ENQUEUE_DELAY
                        logger.info(
                            f"Waiting {delay} seconds before enqueuing next HousingWire job to avoid rate limiting..."
                        )
                    else:
                        delay = settings.DEFAULT_JOB_ENQUEUE_DELAY
                    time_module.sleep(delay)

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
