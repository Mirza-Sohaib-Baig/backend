"""
Scraping task run model for tracking individual job executions
"""

import enum

from sqlalchemy import JSON, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class TaskRunStatus(str, enum.Enum):
    """Task run status"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ScrapingTaskRun(Base):
    """Scraping task run model"""

    __tablename__ = "scraping_task_runs"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("scraping_jobs.id"), nullable=False, index=True)
    status = Column(
        Enum(TaskRunStatus, native_enum=False, length=50),
        default=TaskRunStatus.PENDING.value,
        index=True,
    )
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    items_scraped = Column(Integer, default=0)
    items_failed = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    logs = Column(JSON, nullable=True)  # Array of log entries
    run_metadata = Column(JSON, nullable=True)  # Additional metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    job = relationship("ScrapingJob", back_populates="task_runs")
