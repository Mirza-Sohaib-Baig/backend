"""
Scraper cursor state model for resuming scraping from last position
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class ScraperCursorState(Base):
    """Scraper cursor state model"""

    __tablename__ = "scraper_cursor_state"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("scraping_jobs.id"), unique=True, nullable=False, index=True)
    last_url = Column(String(1000), nullable=True)
    last_position = Column(Integer, default=0)
    progress_data = Column(JSON, nullable=True)  # Scraper-specific progress data
    total_items = Column(Integer, default=0)
    completed_items = Column(Integer, default=0)
    failed_items = Column(Integer, default=0)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    # Relationships
    job = relationship("ScrapingJob", back_populates="cursor_state")

