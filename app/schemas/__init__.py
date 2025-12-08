"""Pydantic schemas for API requests and responses"""

from app.schemas.scraped_data import ScrapedDataList, ScrapedDataResponse
from app.schemas.scraping_job import ScrapingJobCreate, ScrapingJobList, ScrapingJobResponse, ScrapingJobUpdate
from app.schemas.scraping_task_run import ScrapingTaskRunList, ScrapingTaskRunResponse
from app.schemas.user import Token, TokenRefresh, UserCreate, UserLogin, UserResponse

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
