"""
Scraping job model for scheduled and manual scraping tasks
"""

import enum

from sqlalchemy import JSON, Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class JobStatus(str, enum.Enum):
    """Job status"""

    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ScraperType(str, enum.Enum):
    """Scraper types"""

    REGGORA = "reggora"
    FANNIE_MAE = "fannie_mae"
    HOUSINGWIRE = "housingwire"


class ScheduleType(str, enum.Enum):
    """Schedule types"""

    MANUAL = "manual"
    INTERVAL = "interval"
    DAILY = "daily"
    HOURLY = "hourly"
    WEEKLY = "weekly"


class ScrapingJob(Base):
    """Scraping job model"""

    __tablename__ = "scraping_jobs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    scraper_type = Column(Enum(ScraperType, native_enum=False, length=50), nullable=False)
    status = Column(
        Enum(JobStatus, native_enum=False, length=50),
        default=JobStatus.PENDING.value,
        index=True,
    )
    schedule_type = Column(
        Enum(ScheduleType, native_enum=False, length=50),
        default=ScheduleType.MANUAL.value,
    )
    schedule_config = Column(JSON, nullable=True)  # For interval/daily/hourly config
    config = Column(JSON, nullable=True)  # Scraper-specific configuration
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    next_run_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True)

    # Relationships
    user = relationship("User", back_populates="scraping_jobs")
    task_runs = relationship("ScrapingTaskRun", back_populates="job", cascade="all, delete-orphan")
    cursor_state = relationship(
        "ScraperCursorState",
        back_populates="job",
        uselist=False,
        cascade="all, delete-orphan",
    )
