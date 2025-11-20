"""
Scraped data model for storing scraped content
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class ScrapedData(Base):
    """Scraped data model"""

    __tablename__ = "scraped_data"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("scraping_jobs.id"), nullable=False, index=True)
    task_run_id = Column(Integer, ForeignKey("scraping_task_runs.id"), nullable=True, index=True)
    url = Column(String(1000), nullable=False, index=True)
    title = Column(String(500), nullable=True)
    content = Column(Text, nullable=True)
    excerpt = Column(Text, nullable=True)
    author = Column(String(255), nullable=True)
    publication_date = Column(DateTime(timezone=True), nullable=True)
    category = Column(String(100), nullable=True, index=True)
    tags = Column(JSON, nullable=True)  # Array of tags
    item_metadata = Column(JSON, nullable=True)  # Additional metadata (images, links, etc.)
    scraper_type = Column(String(50), nullable=False, index=True)
    scraped_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    job = relationship("ScrapingJob", backref="scraped_data_items")

    # Indexes
    __table_args__ = (
        Index("idx_scraped_data_url_job", "url", "job_id"),
        Index("idx_scraped_data_scraped_at", "scraped_at"),
    )

