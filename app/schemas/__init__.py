"""Pydantic schemas for API requests and responses"""

from app.schemas.user import UserCreate, UserResponse, UserLogin, Token, TokenRefresh
from app.schemas.scraping_job import (
    ScrapingJobCreate,
    ScrapingJobUpdate,
    ScrapingJobResponse,
    ScrapingJobList,
)
from app.schemas.scraping_task_run import ScrapingTaskRunResponse, ScrapingTaskRunList
from app.schemas.scraped_data import ScrapedDataResponse, ScrapedDataList

__all__ = [
    "UserCreate",
    "UserResponse",
    "UserLogin",
    "Token",
    "TokenRefresh",
    "ScrapingJobCreate",
    "ScrapingJobUpdate",
    "ScrapingJobResponse",
    "ScrapingJobList",
    "ScrapingTaskRunResponse",
    "ScrapingTaskRunList",
    "ScrapedDataResponse",
    "ScrapedDataList",
]

