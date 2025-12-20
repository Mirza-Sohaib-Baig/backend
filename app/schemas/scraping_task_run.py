"""
Scraping task run schemas
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from app.models.scraping_task_run import TaskRunStatus


class ScrapingTaskRunResponse(BaseModel):
    """Scraping task run response schema"""

    id: int
    job_id: int
    status: TaskRunStatus
    started_at: datetime
    completed_at: Optional[datetime]
    items_scraped: int
    items_failed: int
    error_message: Optional[str]
    logs: Optional[List[Dict[str, Any]]]
    run_metadata: Optional[Dict[str, Any]]
    created_at: datetime

    class Config:
        from_attributes = True


class ScrapingTaskRunList(BaseModel):
    """Scraping task run list response schema"""

    items: list[ScrapingTaskRunResponse]
    total: int
    page: int
    size: int
    pages: int
