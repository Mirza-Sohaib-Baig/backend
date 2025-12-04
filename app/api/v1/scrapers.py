"""
Scraper management endpoints
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.database import get_db
from app.core.dependencies import get_current_active_user
from app.core.config import settings
from app.models.user import User
from app.models.scraping_job import ScrapingJob, JobStatus, ScheduleType, ScraperType
from app.models.scraping_task_run import ScrapingTaskRun
from app.schemas.scraping_job import (
    ScrapingJobCreate,
    ScrapingJobUpdate,
    ScrapingJobResponse,
    ScrapingJobList,
)
from app.schemas.scraping_task_run import ScrapingTaskRunResponse, ScrapingTaskRunList
from app.services.scraper_service import ScraperService
from app.scheduler.scheduler import execute_job_immediately, schedule_job, enqueue_scraping_job
from app.rq_config import get_queue_map
from app.tasks.scraping_tasks import run_scraping_job
from rq import Retry
from datetime import datetime

router = APIRouter()


@router.post("/run-now")
def run_scraper_now(
    job_data: ScrapingJobCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Run a scraper immediately by enqueuing to RQ"""
    # Set schedule_type: MANUAL for one-time runs (prevents APScheduler scheduling)
    schedule_type = ScheduleType.MANUAL
    schedule_config = {}
    
    # Create temporary job
    job = ScrapingJob(
        name=job_data.name,
        description=job_data.description,
        scraper_type=job_data.scraper_type,
        schedule_type=schedule_type,
        schedule_config=schedule_config,
        config=job_data.config,
        user_id=current_user.id,
        status=JobStatus.PENDING,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    
    # Register with scheduler if scheduled (not manual)
    if job.schedule_type != ScheduleType.MANUAL:
        schedule_job(job)

    # Enqueue job to RQ
    try:
        # Get queue map (will initialize if needed)
        queue_map = get_queue_map()
        
        queue = queue_map.get(job.scraper_type.value)
        if not queue:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"No queue found for scraper type: {job.scraper_type.value}. Available queues: {list(queue_map.keys())}",
            )
        
        rq_job = queue.enqueue(
            run_scraping_job,
            job.id,
            current_user.id,
            retry=Retry(max=3, interval=[10, 30, 60]),
            result_ttl=settings.RQ_RESULT_TTL  # Keep results for configured duration
        )
        
        return {
            "job_id": job.id,
            "rq_job_id": rq_job.id,
            "status": "queued",
            "message": f"Job enqueued to {job.scraper_type.value} queue"
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.post("/schedule", response_model=ScrapingJobResponse, status_code=status.HTTP_201_CREATED)
def schedule_scraper(
    job_data: ScrapingJobCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Schedule a scraper job"""
    job = ScrapingJob(
        name=job_data.name,
        description=job_data.description,
        scraper_type=job_data.scraper_type,
        schedule_type=job_data.schedule_type,
        schedule_config=job_data.schedule_config,
        config=job_data.config,
        user_id=current_user.id,
        status=JobStatus.PENDING,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    
    # Schedule the job if it's not manual
    if job.schedule_type != ScheduleType.MANUAL:
        schedule_job(job)
    
    return job


@router.get("/jobs", response_model=ScrapingJobList)
def get_jobs(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get all scraping jobs for current user"""
    query = db.query(ScrapingJob).filter(ScrapingJob.user_id == current_user.id)
    total = query.count()
    jobs = query.order_by(desc(ScrapingJob.created_at)).offset((page - 1) * size).limit(size).all()
    pages = (total + size - 1) // size

    return {
        "items": jobs,
        "total": total,
        "page": page,
        "size": size,
        "pages": pages,
    }


@router.get("/jobs/{job_id}", response_model=ScrapingJobResponse)
def get_job(
    job_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get a specific scraping job"""
    job = db.query(ScrapingJob).filter(
        ScrapingJob.id == job_id,
        ScrapingJob.user_id == current_user.id,
    ).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return job


@router.patch("/jobs/{job_id}/pause", response_model=ScrapingJobResponse)
def pause_job(
    job_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Pause a scraping job"""
    try:
        job = ScraperService.pause_job(db, job_id, current_user.id)
        return job
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except PermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )


@router.patch("/jobs/{job_id}/resume", response_model=ScrapingJobResponse)
def resume_job(
    job_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Resume a paused scraping job"""
    try:
        job = ScraperService.resume_job(db, job_id, current_user.id)
        return job
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except PermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )


@router.get("/logs", response_model=ScrapingTaskRunList)
def get_logs(
    job_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get scraping task run logs"""
    query = db.query(ScrapingTaskRun).join(ScrapingJob).filter(
        ScrapingJob.user_id == current_user.id
    )
    if job_id:
        query = query.filter(ScrapingTaskRun.job_id == job_id)

    total = query.count()
    logs = query.order_by(desc(ScrapingTaskRun.started_at)).offset((page - 1) * size).limit(size).all()
    pages = (total + size - 1) // size

    return {
        "items": logs,
        "total": total,
        "page": page,
        "size": size,
        "pages": pages,
    }

