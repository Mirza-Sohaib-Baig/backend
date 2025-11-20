"""
Scraper service for managing scraping operations
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from datetime import datetime
import logging

from app.models.scraping_job import ScrapingJob, JobStatus, ScraperType
from app.models.scraping_task_run import ScrapingTaskRun, TaskRunStatus
from app.models.scraped_data import ScrapedData
from app.models.scraper_cursor_state import ScraperCursorState
from app.scrapers.factory import ScraperFactory
from app.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)


class ScraperService:
    """Service for managing scraping operations"""

    @staticmethod
    def run_scraping_job(
        db: Session, job_id: int, user_id: int
    ) -> ScrapingTaskRun:
        """Run a scraping job"""
        job = db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")

        if job.user_id != user_id:
            raise PermissionError("Not authorized to run this job")

        # Create task run
        task_run = ScrapingTaskRun(
            job_id=job_id,
            status=TaskRunStatus.RUNNING,
            started_at=datetime.utcnow(),
        )
        db.add(task_run)
        db.commit()
        db.refresh(task_run)

        # Update job status
        job.status = JobStatus.RUNNING
        job.last_run_at = datetime.utcnow()
        db.commit()

        try:
            # Get scraper instance
            scraper = ScraperFactory.create_scraper(job.scraper_type, job.config)

            # Get URLs to scrape
            cursor_state = db.query(ScraperCursorState).filter(
                ScraperCursorState.job_id == job_id
            ).first()

            if cursor_state and cursor_state.last_url:
                # Resume from cursor
                urls = scraper.resume_from_cursor({
                    "last_url": cursor_state.last_url,
                    "last_position": cursor_state.last_position,
                    "progress_data": cursor_state.progress_data or {},
                })
            else:
                # Start fresh
                urls = scraper.get_initial_urls()
                # Create cursor state
                cursor_state = ScraperCursorState(
                    job_id=job_id,
                    total_items=len(urls),
                )
                db.add(cursor_state)
                db.commit()

            # Scrape URLs
            results = scraper.scrape_batch(urls)

            # Save results
            items_scraped = 0
            items_failed = 0
            logs = []

            for i, result in enumerate(results):
                if result.success:
                    # Save scraped data
                    scraped_data = ScrapedData(
                        job_id=job_id,
                        task_run_id=task_run.id,
                        url=result.url,
                        title=result.title,
                        content=result.content,
                        excerpt=result.excerpt,
                        author=result.author,
                        publication_date=result.publication_date,
                        category=result.category,
                        tags=result.tags,
                        item_metadata=result.metadata,
                        scraper_type=job.scraper_type.value,
                    )
                    db.add(scraped_data)
                    items_scraped += 1
                else:
                    items_failed += 1
                    logs.append({
                        "url": result.url,
                        "error": result.error,
                        "timestamp": datetime.utcnow().isoformat(),
                    })

                # Update cursor state
                cursor_state.last_url = result.url
                cursor_state.last_position = i
                cursor_state.completed_items = items_scraped
                cursor_state.failed_items = items_failed
                db.commit()

            # Update task run
            task_run.status = TaskRunStatus.COMPLETED
            task_run.completed_at = datetime.utcnow()
            task_run.items_scraped = items_scraped
            task_run.items_failed = items_failed
            task_run.logs = logs
            db.commit()

            # Update job status
            job.status = JobStatus.COMPLETED
            db.commit()

            logger.info(
                f"Job {job_id} completed: {items_scraped} scraped, {items_failed} failed"
            )

        except Exception as e:
            logger.error(f"Error running job {job_id}: {str(e)}", exc_info=True)
            task_run.status = TaskRunStatus.FAILED
            task_run.completed_at = datetime.utcnow()
            task_run.error_message = str(e)
            db.commit()

            job.status = JobStatus.FAILED
            db.commit()

        return task_run

    @staticmethod
    def pause_job(db: Session, job_id: int, user_id: int) -> ScrapingJob:
        """Pause a scraping job"""
        job = db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")

        if job.user_id != user_id:
            raise PermissionError("Not authorized to pause this job")

        if job.status == JobStatus.RUNNING:
            job.status = JobStatus.PAUSED
            db.commit()

        return job

    @staticmethod
    def resume_job(db: Session, job_id: int, user_id: int) -> ScrapingJob:
        """Resume a paused scraping job"""
        job = db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")

        if job.user_id != user_id:
            raise PermissionError("Not authorized to resume this job")

        if job.status == JobStatus.PAUSED:
            job.status = JobStatus.PENDING
            db.commit()

        return job

