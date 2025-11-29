"""
Scraper service for managing scraping operations
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from datetime import datetime
import logging

from app.core.logging_config import get_logger
from app.core.config import settings
from app.models.scraping_job import ScrapingJob, JobStatus, ScraperType
from app.models.scraping_task_run import ScrapingTaskRun, TaskRunStatus
from app.models.scraper_cursor_state import ScraperCursorState
from app.models.scraper_specific import (
    ReggoraResource, ReggoraImage, ReggoraLink,
    FannieMaePage, FannieMaePageLink, FannieMaePageImage, FannieMaePageDocument,
    HousingWireArticle, HousingWireTag, HousingWireCategory, housingwire_article_tags
)
from app.scrapers.factory import ScraperFactory
from app.scrapers.base import BaseScraper, ScraperResult
import uuid

logger = get_logger(__name__)


class ScraperService:
    """Service for managing scraping operations"""

    @staticmethod
    def _save_reggora_data(db: Session, result: ScraperResult, job_id: int) -> int:
        """Save Reggora scraper data to scraper-specific tables"""
        # Validate content
        content = result.content if result.content else ""
        if not content or len(content.strip()) == 0:
            logger.warning("Attempting to save Reggora resource with empty content: %s", result.url)
        elif len(content.strip()) < 50:
            logger.warning("Reggora resource content too short (length: %d): %s", len(content), result.url)
        
        # Check if resource already exists
        existing = db.query(ReggoraResource).filter(ReggoraResource.url == result.url).first()
        if existing:
            # Update existing resource - don't overwrite with empty content
            existing.title = result.title or existing.title
            if content and len(content.strip()) > 0:
                existing.content = content
            existing.excerpt = result.excerpt or existing.excerpt
            existing.author = result.author or existing.author
            existing.publication_date = result.publication_date or existing.publication_date
            existing.category = result.category or existing.category
            existing.tags = result.tags or existing.tags
            existing.meta_description = result.excerpt or existing.meta_description
            resource = existing
        else:
            # Create new resource
            resource = ReggoraResource(
                url=result.url,
                title=result.title or "",
                content=content,
                excerpt=result.excerpt,
                author=result.author,
                publication_date=result.publication_date,
                category=result.category,
                tags=result.tags or [],
                meta_description=result.excerpt,
            )
            db.add(resource)
            db.flush()  # Flush to get the ID
        
        # Save images
        if result.metadata and "images" in result.metadata:
            for img_data in result.metadata.get("images", []):
                img = ReggoraImage(
                    resource_id=resource.id,
                    url=img_data.get("url", ""),
                    alt_text=img_data.get("alt", ""),
                    caption=img_data.get("caption"),
                    file_size=img_data.get("file_size"),
                    width=img_data.get("width"),
                    height=img_data.get("height"),
                )
                db.add(img)
        
        # Save links
        if result.metadata and "links" in result.metadata:
            for link_data in result.metadata.get("links", []):
                link = ReggoraLink(
                    resource_id=resource.id,
                    url=link_data.get("url", ""),
                    text=link_data.get("text"),
                    is_internal=link_data.get("is_internal", False),
                    is_external=link_data.get("is_external", False),
                )
                db.add(link)
        
        return resource.id

    @staticmethod
    def _save_fannie_mae_data(db: Session, result: ScraperResult, job_id: int) -> str:
        """Save Fannie Mae scraper data to scraper-specific tables"""
        from sqlalchemy.exc import IntegrityError
        
        # Validate content
        content = result.content if result.content else ""
        if not content or len(content.strip()) == 0:
            logger.warning("Attempting to save Fannie Mae page with empty content: %s", result.url)
        elif len(content.strip()) < 50:
            logger.warning("Fannie Mae page content too short (length: %d): %s", len(content), result.url)
        
        # Extract metadata
        metadata = result.metadata or {}
        local_file_path = metadata.get("local_file_path")
        file_type = metadata.get("file_type")
        is_binary = metadata.get("is_binary", False)
        
        # Check if page already exists
        existing = db.query(FannieMaePage).filter(FannieMaePage.url == result.url).first()
        if existing:
            # Update existing page - don't overwrite with empty content
            existing.title = result.title or existing.title
            if content and len(content.strip()) > 0:
                existing.content = content
                existing.useful_content = content
            existing.author = result.author or existing.author
            existing.publish_date = result.publication_date or existing.publish_date
            existing.category = result.category or existing.category
            existing.tags = result.tags or existing.tags
            # Update file path if this is a binary file
            if is_binary and local_file_path:
                existing.local_file_path = local_file_path
                existing.file_type = file_type
            page = existing
        else:
            # Create new page
            page_id = str(uuid.uuid4())
            page = FannieMaePage(
                id=page_id,
                url=result.url,
                title=result.title,
                content=content,
                useful_content=content,
                page_type=metadata.get("page_type"),
                section=metadata.get("section"),
                author=result.author,
                publish_date=result.publication_date,
                category=result.category,
                tags=result.tags or [],
                local_file_path=local_file_path if is_binary else None,
                file_type=file_type if is_binary else None,
            )
            db.add(page)
            try:
                db.flush()
            except IntegrityError:
                # URL already exists (race condition), rollback and fetch existing
                db.rollback()
                existing = db.query(FannieMaePage).filter(FannieMaePage.url == result.url).first()
                if existing:
                    # Update existing page - don't overwrite with empty content
                    existing.title = result.title or existing.title
                    if content and len(content.strip()) > 0:
                        existing.content = content
                        existing.useful_content = content
                    existing.author = result.author or existing.author
                    existing.publish_date = result.publication_date or existing.publish_date
                    existing.category = result.category or existing.category
                    existing.tags = result.tags or existing.tags
                    # Update file path if this is a binary file
                    if is_binary and local_file_path:
                        existing.local_file_path = local_file_path
                        existing.file_type = file_type
                    page = existing
                else:
                    # Re-raise if we still can't find it
                    raise
        
        # Save page links
        if result.metadata and "links" in result.metadata:
            for link_data in result.metadata.get("links", []):
                link = FannieMaePageLink(
                    id=str(uuid.uuid4()),
                    source_page_id=page.id,
                    target_url=link_data.get("url", ""),
                    link_text=link_data.get("text"),
                    link_type=link_data.get("type", "internal"),
                )
                db.add(link)
        
        # Save page images
        if result.metadata and "images" in result.metadata:
            for img_data in result.metadata.get("images", []):
                img = FannieMaePageImage(
                    id=str(uuid.uuid4()),
                    page_id=page.id,
                    image_url=img_data.get("url", ""),
                    alt_text=img_data.get("alt", ""),
                    width=img_data.get("width"),
                    height=img_data.get("height"),
                )
                db.add(img)
        
        return page.id

    @staticmethod
    def _save_housingwire_data(db: Session, result: ScraperResult, job_id: int) -> int:
        """Save HousingWire scraper data to scraper-specific tables"""
        from datetime import date as date_type
        
        # Validate content
        content = result.content if result.content else ""
        if not content or len(content.strip()) == 0:
            logger.warning("Attempting to save HousingWire article with empty content: %s", result.url)
        elif len(content.strip()) < 50:
            logger.warning("HousingWire article content too short (length: %d): %s", len(content), result.url)
        
        # Check if article already exists
        existing = db.query(HousingWireArticle).filter(HousingWireArticle.url == result.url).first()
        if existing:
            # Update existing article - don't overwrite with empty content
            existing.title = result.title or existing.title
            if content and len(content.strip()) > 0:
                existing.content = content
            existing.summary = result.excerpt or existing.summary
            existing.author = result.author or existing.author
            if result.publication_date:
                if isinstance(result.publication_date, date_type):
                    existing.published_date = result.publication_date
                else:
                    existing.published_date = result.publication_date.date()
            existing.category = result.category or existing.category
            article = existing
        else:
            # Create new article
            published_date = None
            if result.publication_date:
                if isinstance(result.publication_date, date_type):
                    published_date = result.publication_date
                else:
                    published_date = result.publication_date.date()
            
            article = HousingWireArticle(
                url=result.url,
                title=result.title or "",
                content=content,
                summary=result.excerpt,
                author=result.author,
                published_date=published_date,
                category=result.category,
            )
            db.add(article)
            db.flush()
        
        # Save tags
        if result.tags:
            for tag_name in result.tags:
                if not tag_name:
                    continue
                # Get or create tag
                tag = db.query(HousingWireTag).filter(HousingWireTag.name == tag_name).first()
                if not tag:
                    tag = HousingWireTag(name=tag_name)
                    db.add(tag)
                    db.flush()
                
                # Associate tag with article (many-to-many)
                if tag not in article.tags:
                    article.tags.append(tag)
        
        return article.id

    @staticmethod
    def _save_scraper_data(db: Session, result: ScraperResult, scraper_type: ScraperType, job_id: int):
        """Save scraper data to scraper-specific tables based on scraper type"""
        if scraper_type == ScraperType.REGGORA:
            return ScraperService._save_reggora_data(db, result, job_id)
        elif scraper_type == ScraperType.FANNIE_MAE:
            return ScraperService._save_fannie_mae_data(db, result, job_id)
        elif scraper_type == ScraperType.HOUSINGWIRE:
            return ScraperService._save_housingwire_data(db, result, job_id)
        else:
            logger.warning(f"Unknown scraper type: {scraper_type}, skipping data save")
            return None

    @staticmethod
    def run_scraping_job(
        db: Session, job_id: int, user_id: int
    ) -> ScrapingTaskRun:
        """Run a scraping job"""
        job = db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")

        if job.user_id != user_id:
            raise PermissionError("Not authorized to run this job")

        # Create task run
        task_run = ScrapingTaskRun(
            job_id=job_id,
            status=TaskRunStatus.RUNNING,
            started_at=datetime.utcnow(),
        )
        db.add(task_run)
        db.commit()
        db.refresh(task_run)

        # Update job status
        job.status = JobStatus.RUNNING
        job.last_run_at = datetime.utcnow()
        db.commit()

        try:
            # Get scraper instance
            scraper = ScraperFactory.create_scraper(job.scraper_type, job.config)

            # Get URLs to scrape
            # Use get_or_create pattern to avoid duplicate key errors
            cursor_state = db.query(ScraperCursorState).filter(
                ScraperCursorState.job_id == job_id
            ).first()

            if cursor_state and cursor_state.last_url:
                # Resume from cursor
                urls = scraper.resume_from_cursor({
                    "last_url": cursor_state.last_url,
                    "last_position": cursor_state.last_position,
                    "progress_data": cursor_state.progress_data or {},
                })
            else:
                # Start fresh - get URLs first
                urls = scraper.get_initial_urls()
                
                # Create or update cursor state
                if cursor_state:
                    # Update existing cursor state
                    cursor_state.total_items = len(urls)
                    cursor_state.last_url = None
                    cursor_state.last_position = 0
                    cursor_state.completed_items = 0
                    cursor_state.failed_items = 0
                    cursor_state.progress_data = None
                else:
                    # Try to create new cursor state with proper error handling
                    try:
                        cursor_state = ScraperCursorState(
                            job_id=job_id,
                            total_items=len(urls),
                        )
                        db.add(cursor_state)
                        db.commit()
                    except Exception as e:
                        # If duplicate key error (race condition), query for existing one
                        db.rollback()
                        if "duplicate key" in str(e).lower() or "unique constraint" in str(e).lower():
                            # Another process created it, fetch it
                            cursor_state = db.query(ScraperCursorState).filter(
                                ScraperCursorState.job_id == job_id
                            ).first()
                            if cursor_state:
                                # Update existing one
                                cursor_state.total_items = len(urls)
                                cursor_state.last_url = None
                                cursor_state.last_position = 0
                                cursor_state.completed_items = 0
                                cursor_state.failed_items = 0
                                cursor_state.progress_data = None
                                db.commit()
                            else:
                                # Still not found, re-raise
                                raise
                        else:
                            # Different error, re-raise
                            raise
                
                # Refresh to ensure we have the latest state
                if cursor_state:
                    db.refresh(cursor_state)

            # Scrape URLs in batches to handle large websites
            # Use config from job, or scraper-specific config, or default
            if job.config and "batch_size" in job.config:
                batch_size = job.config["batch_size"]
            else:
                batch_size = settings.get_scraper_batch_size(job.scraper_type.value)
            
            total_urls = len(urls)
            logger.info(f"Starting to scrape {total_urls} URLs in batches of {batch_size}")
            
            items_scraped = 0
            items_failed = 0
            logs = []

            # Process URLs in batches
            for batch_start in range(0, total_urls, batch_size):
                batch_end = min(batch_start + batch_size, total_urls)
                batch_urls = urls[batch_start:batch_end]
                
                logger.info(f"Processing batch {batch_start//batch_size + 1}: URLs {batch_start+1}-{batch_end} of {total_urls}")
                
                # Scrape batch
                batch_results = scraper.scrape_batch(batch_urls)
                
                # Save results
                for i, result in enumerate(batch_results):
                    global_index = batch_start + i
                    
                    if result.success:
                        # Save scraped data to scraper-specific tables
                        try:
                            ScraperService._save_scraper_data(db, result, job.scraper_type, job_id)
                            items_scraped += 1
                        except Exception as e:
                            logger.error(f"Failed to save data for {result.url}: {str(e)}", exc_info=True)
                            items_failed += 1
                            logs.append({
                                "url": result.url,
                                "error": f"Database save error: {str(e)}",
                                "timestamp": datetime.utcnow().isoformat(),
                            })
                            # Rollback on error to prevent session state issues
                            try:
                                db.rollback()
                            except Exception:
                                pass
                    else:
                        items_failed += 1
                        logs.append({
                            "url": result.url,
                            "error": result.error,
                            "timestamp": datetime.utcnow().isoformat(),
                        })

                    # Update cursor state after each item
                    cursor_state.last_url = result.url
                    cursor_state.last_position = global_index
                    cursor_state.completed_items = items_scraped
                    cursor_state.failed_items = items_failed
                    cursor_state.progress_data = {
                        "total_urls": total_urls,
                        "processed": global_index + 1,
                        "percentage": round((global_index + 1) / total_urls * 100, 2) if total_urls > 0 else 0
                    }
                    try:
                        db.commit()
                    except Exception as e:
                        logger.error(f"Error committing cursor state: {str(e)}")
                        db.rollback()
                
                # Log batch progress
                logger.info(f"Batch completed: {items_scraped} scraped, {items_failed} failed so far")

            # Update task run
            task_run.status = TaskRunStatus.COMPLETED
            task_run.completed_at = datetime.utcnow()
            task_run.items_scraped = items_scraped
            task_run.items_failed = items_failed
            task_run.logs = logs
            db.commit()

            # Update job status
            job.status = JobStatus.COMPLETED
            db.commit()

            logger.info(
                f"Job {job_id} completed: {items_scraped} scraped, {items_failed} failed"
            )

        except Exception as e:
            logger.error(f"Error running job {job_id}: {str(e)}", exc_info=True)
            try:
                task_run.status = TaskRunStatus.FAILED
                task_run.completed_at = datetime.utcnow()
                task_run.error_message = str(e)
                db.commit()
            except Exception:
                db.rollback()

            try:
                job.status = JobStatus.FAILED
                db.commit()
            except Exception:
                db.rollback()
            db.commit()

        return task_run

    @staticmethod
    def pause_job(db: Session, job_id: int, user_id: int) -> ScrapingJob:
        """Pause a scraping job"""
        job = db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")

        if job.user_id != user_id:
            raise PermissionError("Not authorized to pause this job")

        if job.status == JobStatus.RUNNING:
            job.status = JobStatus.PAUSED
            db.commit()

        return job

    @staticmethod
    def resume_job(db: Session, job_id: int, user_id: int) -> ScrapingJob:
        """Resume a paused scraping job"""
        job = db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")

        if job.user_id != user_id:
            raise PermissionError("Not authorized to resume this job")

        if job.status == JobStatus.PAUSED:
            job.status = JobStatus.PENDING
            db.commit()

        return job

