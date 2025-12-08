"""
Scraping job schemas
"""

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

from app.models.scraping_job import JobStatus, ScheduleType, ScraperType


class ScrapingJobCreate(BaseModel):
    """Scraping job creation schema"""

    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    scraper_type: ScraperType
    schedule_type: ScheduleType = ScheduleType.MANUAL
    schedule_config: Optional[Dict[str, Any]] = None
    config: Optional[Dict[str, Any]] = None


class ScrapingJobUpdate(BaseModel):
    """Scraping job update schema"""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    status: Optional[JobStatus] = None
    schedule_type: Optional[ScheduleType] = None
    schedule_config: Optional[Dict[str, Any]] = None
    config: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class ScrapingJobResponse(BaseModel):
    """Scraping job response schema"""

    id: int
    name: str
    description: Optional[str]
    scraper_type: ScraperType
    status: JobStatus
    schedule_type: ScheduleType
    schedule_config: Optional[Dict[str, Any]]
    config: Optional[Dict[str, Any]]
    user_id: int
    created_at: datetime
    updated_at: Optional[datetime]
    last_run_at: Optional[datetime]
    next_run_at: Optional[datetime]
    is_active: bool

    class Config:
        from_attributes = True


class ScrapingJobList(BaseModel):
    """Scraping job list response schema"""

    items: list[ScrapingJobResponse]
    total: int
    page: int
    size: int
    pages: int
