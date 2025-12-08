"""
Scraped data schemas
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ScrapedDataResponse(BaseModel):
    """Scraped data response schema"""

    id: int
    job_id: int
    task_run_id: Optional[int]
    url: str
    title: Optional[str]
    content: Optional[str]
    excerpt: Optional[str]
    author: Optional[str]
    publication_date: Optional[datetime]
    category: Optional[str]
    tags: Optional[List[str]]
    item_metadata: Optional[Dict[str, Any]]
    scraper_type: str
    scraped_at: datetime
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class ScrapedDataList(BaseModel):
    """Scraped data list response schema"""

    items: list[ScrapedDataResponse]
    total: int
    page: int
    size: int
    pages: int
