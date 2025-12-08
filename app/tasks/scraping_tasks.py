"""
RQ job functions for scraping tasks
"""

from typing import Dict, Any, Optional
from rq import Retry
from rq.job import Job
from functools import wraps
import time
import logging

from app.services.scraper_service import ScraperService
from app.core.database import SessionLocal
from app.core.logging_config import get_logger

logger = get_logger(__name__)


def monitor_job(func):
    """Decorator to monitor job execution"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            logger.info(f"Job {func.__name__} completed in {duration:.2f}s")
            return result
        except Exception as e:
            logger.error(f"Job {func.__name__} failed: {e}")
            raise
    return wrapper


@monitor_job
def run_scraping_job(job_id: int, user_id: int) -> Dict[str, Any]:
    """
    Run a scraping job as an RQ job
    
    Args:
        job_id: The scraping job ID
        user_id: The user ID who owns the job
    
    Returns:
        Dictionary with task run information
    """
    db = SessionLocal()
    try:
        task_run = ScraperService.run_scraping_job(db, job_id, user_id)
        return {
            "task_run_id": task_run.id,
            "status": task_run.status.value,
            "items_scraped": task_run.items_scraped,
            "items_failed": task_run.items_failed,
        }
    except Exception as e:
        logger.error(f"Error running scraping job {job_id}: {e}")
        raise
    finally:
        db.close()


def scrape_fannie_mae(job_id: int, user_id: int) -> Dict[str, Any]:
    """Scrape Fannie Mae as an RQ job"""
    return run_scraping_job(job_id, user_id)


def scrape_housingwire(job_id: int, user_id: int) -> Dict[str, Any]:
    """Scrape HousingWire as an RQ job"""
    return run_scraping_job(job_id, user_id)


def scrape_reggora(job_id: int, user_id: int) -> Dict[str, Any]:
    """Scrape Reggora as an RQ job"""
    return run_scraping_job(job_id, user_id)













