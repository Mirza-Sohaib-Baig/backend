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
    ReggoraResource,
    ReggoraImage,
    ReggoraLink,
    FannieMaePage,
    FannieMaePageLink,
    FannieMaePageImage,
    HousingWireArticle,
    HousingWireTag,
)
from app.scrapers.factory import ScraperFactory
from app.scrapers.base import ScraperResult
import uuid

logger = get_logger(__name__)


class ScraperService:
    """Service for managing scraping operations"""

    @staticmethod
    def _save_reggora_data(
        db: Session, result: ScraperResult, job_id: int
    ) -> int:  # pyright: ignore[reportUnusedParameter]
        """Save Reggora scraper data to scraper-specific tables"""
        # Validate content - prevent saving empty or minimal content
        content = result.content if result.content else ""
        if not content or len(content.strip()) == 0:
            logger.warning(
                "Skipping save for Reggora resource with empty content: %s", result.url
            )
            raise ValueError(f"Cannot save resource with empty content: {result.url}")
        elif len(content.strip()) < 50:
            logger.warning(
                "Skipping save for Reggora resource with content too short (length: %d): %s",
                len(content),
                result.url,
            )
            raise ValueError(
                f"Cannot save resource with content too short ({len(content)} chars): {result.url}"
            )

        # Check if resource already exists
        existing = (
            db.query(ReggoraResource).filter(ReggoraResource.url == result.url).first()
        )
        if existing:
            # Update existing resource - don't overwrite with empty content
            if result.title:
                existing.title = result.title  # type: ignore[assignment]
            if content and len(content.strip()) > 0:
                existing.content = content  # type: ignore[assignment]
            if result.excerpt:
                existing.excerpt = result.excerpt  # type: ignore[assignment]
            if result.author:
                existing.author = result.author  # type: ignore[assignment]
            if result.publication_date is not None:
                existing.publication_date = result.publication_date  # type: ignore[assignment]
            if result.category:
                existing.category = result.category  # type: ignore[assignment]
            if result.tags is not None:
                existing.tags = result.tags  # type: ignore[assignment]
            if result.excerpt:
                existing.meta_description = result.excerpt  # type: ignore[assignment]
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
    def _save_fannie_mae_data(
        db: Session, result: ScraperResult, job_id: int
    ) -> str:  # pyright: ignore[reportUnusedParameter]
        """Save Fannie Mae scraper data to scraper-specific tables"""
        from sqlalchemy.exc import IntegrityError

        # Extract metadata
        metadata = result.metadata or {}
        local_file_path = metadata.get("local_file_path")
        file_type = metadata.get("file_type")
        is_binary = metadata.get("is_binary", False)

        # Validate content - prevent saving empty or minimal content (unless it's a binary file)
        content = result.content if result.content else ""
        if not is_binary:
            if not content or len(content.strip()) == 0:
                logger.warning(
                    "Skipping save for Fannie Mae page with empty content: %s",
                    result.url,
                )
                raise ValueError(f"Cannot save page with empty content: {result.url}")
            elif len(content.strip()) < 50:
                logger.warning(
                    "Skipping save for Fannie Mae page with content too short (length: %d): %s",
                    len(content),
                    result.url,
                )
                raise ValueError(
                    f"Cannot save page with content too short ({len(content)} chars): {result.url}"
                )

        # Check if page already exists
        existing = (
            db.query(FannieMaePage).filter(FannieMaePage.url == result.url).first()
        )
        if existing:
            # Update existing page - don't overwrite with empty content
            if result.title:
                existing.title = result.title  # type: ignore[assignment]
            if content and len(content.strip()) > 0:
                existing.content = content  # type: ignore[assignment]
                existing.useful_content = content  # type: ignore[assignment]
            if result.author:
                existing.author = result.author  # type: ignore[assignment]
            if result.publication_date is not None:
                existing.publish_date = result.publication_date  # type: ignore[assignment]
            if result.category:
                existing.category = result.category  # type: ignore[assignment]
            if result.tags is not None:
                existing.tags = result.tags  # type: ignore[assignment]
            # Update file path if this is a binary file
            if is_binary and local_file_path:
                existing.local_file_path = local_file_path  # type: ignore[assignment]
                existing.file_type = file_type  # type: ignore[assignment]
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
                existing = (
                    db.query(FannieMaePage)
                    .filter(FannieMaePage.url == result.url)
                    .first()
                )
                if existing:
                    # Update existing page - don't overwrite with empty content
                    if result.title:
                        existing.title = result.title  # type: ignore[assignment]
                    if content and len(content.strip()) > 0:
                        existing.content = content  # type: ignore[assignment]
                        existing.useful_content = content  # type: ignore[assignment]
                    if result.author:
                        existing.author = result.author  # type: ignore[assignment]
                    if result.publication_date is not None:
                        existing.publish_date = result.publication_date  # type: ignore[assignment]
                    if result.category:
                        existing.category = result.category  # type: ignore[assignment]
                    if result.tags is not None:
                        existing.tags = result.tags  # type: ignore[assignment]
                    # Update file path if this is a binary file
                    if is_binary and local_file_path:
                        existing.local_file_path = local_file_path  # type: ignore[assignment]
                        existing.file_type = file_type  # type: ignore[assignment]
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

        # Validate content - prevent saving empty or minimal content
        content = result.content if result.content else ""
        if not content or len(content.strip()) == 0:
            logger.warning(
                "Skipping save for HousingWire article with empty content: %s",
                result.url,
            )
            raise ValueError(f"Cannot save article with empty content: {result.url}")
        elif len(content.strip()) < 50:
            logger.warning(
                "Skipping save for HousingWire article with content too short (length: %d): %s",
                len(content),
                result.url,
            )
            raise ValueError(
                f"Cannot save article with content too short ({len(content)} chars): {result.url}"
            )

        # Check if article already exists
        existing = (
            db.query(HousingWireArticle)
            .filter(HousingWireArticle.url == result.url)
            .first()
        )
        # Extract metadata fields
        metadata = result.metadata or {}
        author_link = metadata.get("author_link")
        author_bio = metadata.get("author_bio")
        author_image_url = metadata.get("author_image_url")
        primary_category = metadata.get("primary_category")
        secondary_categories = metadata.get("secondary_categories")

        if existing:
            # Update existing article - don't overwrite with empty content
            if result.title:
                existing.title = result.title  # type: ignore[assignment]
            if content and len(content.strip()) > 0:
                existing.content = content  # type: ignore[assignment]
            if result.excerpt:
                existing.summary = result.excerpt  # type: ignore[assignment]
            if result.author:
                existing.author = result.author  # type: ignore[assignment]
            if result.publication_date:
                if isinstance(result.publication_date, date_type):
                    existing.published_date = result.publication_date  # type: ignore[assignment]
                else:
                    existing.published_date = result.publication_date.date()  # type: ignore[assignment]
            if result.category:
                existing.category = result.category  # type: ignore[assignment]
            # Update enhanced metadata fields
            if author_link:
                existing.author_link = author_link  # type: ignore[assignment]
            if author_bio:
                existing.author_bio = author_bio  # type: ignore[assignment]
            if author_image_url:
                existing.author_image_url = author_image_url  # type: ignore[assignment]
            if primary_category:
                existing.primary_category = primary_category  # type: ignore[assignment]
            if secondary_categories:
                existing.secondary_categories = secondary_categories  # type: ignore[assignment]
            if metadata:
                existing.article_metadata = metadata  # type: ignore[assignment]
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
                author_link=author_link,
                author_bio=author_bio,
                author_image_url=author_image_url,
                primary_category=primary_category,
                secondary_categories=secondary_categories,
                article_metadata=metadata,
            )
            db.add(article)
            db.flush()

        # Save tags
        if result.tags:
            for tag_name in result.tags:
                if not tag_name:
                    continue
                # Get or create tag
                tag = (
                    db.query(HousingWireTag)
                    .filter(HousingWireTag.name == tag_name)
                    .first()
                )
                if not tag:
                    tag = HousingWireTag(name=tag_name)
                    db.add(tag)
                    db.flush()

                # Associate tag with article (many-to-many)
                if tag not in article.tags:
                    article.tags.append(tag)

        return article.id

    @staticmethod
    def _save_scraper_data(
        db: Session, result: ScraperResult, scraper_type: ScraperType, job_id: int
    ):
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
    def run_scraping_job(db: Session, job_id: int, user_id: int) -> ScrapingTaskRun:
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

        # Get scraper-specific logger for better debugging
        scraper_logger = get_logger(f"app.scrapers.{job.scraper_type.value}")

        try:
            # Get scraper instance
            scraper = ScraperFactory.create_scraper(job.scraper_type, job.config)
            scraper_logger.info(f"Scraper instance created for job {job_id}")

            # Get URLs to scrape
            # Use get_or_create pattern to avoid duplicate key errors
            cursor_state = (
                db.query(ScraperCursorState)
                .filter(ScraperCursorState.job_id == job_id)
                .first()
            )

            # Check if we should resume from previous job or start fresh
            # Resume only if cursor exists AND we have a last_url (meaning previous job didn't complete)
            should_resume = (
                cursor_state
                and cursor_state.last_url
                and cursor_state.last_position is not None
                and cursor_state.last_position > 0
            )

            if should_resume:
                # Resume from where previous job left off
                scraper_logger.info(
                    f"Resuming job {job_id} from previous position: URL {cursor_state.last_position + 1} "
                    f"(last URL: {cursor_state.last_url[:80]}...)"
                )
                logger.info(
                    f"[{job.scraper_type.value}] Resuming job {job_id} from position {cursor_state.last_position + 1}"
                )
                urls = scraper.resume_from_cursor(
                    {
                        "last_url": cursor_state.last_url,
                        "last_position": cursor_state.last_position,
                        "progress_data": cursor_state.progress_data or {},
                    }
                )
                scraper_logger.info(
                    f"Resumed with {len(urls)} URLs remaining to scrape"
                )
            else:
                # Start fresh - get URLs dynamically (filters out already-scraped URLs)
                scraper_logger.info(
                    f"Starting fresh job {job_id} - fetching URLs dynamically (will skip already-scraped URLs)"
                )
                logger.info(
                    f"[{job.scraper_type.value}] Starting fresh job {job_id} - fetching URLs from sitemap"
                )
                scraper_logger.info(
                    "Calling scraper.get_initial_urls() to fetch URLs..."
                )
                try:
                    urls = scraper.get_initial_urls()
                    scraper_logger.info(
                        f"✓ Successfully fetched {len(urls)} URLs to scrape (already-scraped URLs filtered out)"
                    )
                    logger.info(
                        f"[{job.scraper_type.value}] Fetched {len(urls)} URLs for job {job_id}"
                    )
                except Exception as e:
                    scraper_logger.error(f"✗ Error fetching URLs: {e}", exc_info=True)
                    logger.error(
                        f"[{job.scraper_type.value}] Error fetching URLs for job {job_id}: {e}",
                        exc_info=True,
                    )
                    raise

                if not urls:
                    scraper_logger.warning(
                        f"No URLs to scrape - all URLs may have already been scraped"
                    )
                    logger.warning(
                        f"[{job.scraper_type.value}] No URLs to scrape for job {job_id}"
                    )
                    # Mark job as completed if no URLs to scrape
                    task_run.status = TaskRunStatus.COMPLETED
                    task_run.completed_at = datetime.utcnow()
                    task_run.items_scraped = 0
                    task_run.items_failed = 0
                    task_run.logs = [
                        {
                            "message": "No URLs to scrape - all URLs already scraped",
                            "timestamp": datetime.utcnow().isoformat(),
                        }
                    ]
                    job.status = JobStatus.COMPLETED
                    db.commit()
                    scraper_logger.info("Job marked as completed - no URLs to scrape")
                    return task_run

                # Create or update cursor state
                if cursor_state:
                    # Update existing cursor state
                    cursor_state.total_items = len(urls)
                    cursor_state.last_url = None
                    cursor_state.last_position = 0
                    cursor_state.completed_items = 0
                    cursor_state.failed_items = 0
                    cursor_state.progress_data = None
                elif not should_resume:
                    # Try to create new cursor state with proper error handling (only if not resuming)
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
                        if (
                            "duplicate key" in str(e).lower()
                            or "unique constraint" in str(e).lower()
                        ):
                            # Another process created it, fetch it
                            cursor_state = (
                                db.query(ScraperCursorState)
                                .filter(ScraperCursorState.job_id == job_id)
                                .first()
                            )
                            if cursor_state and not should_resume:
                                # Update existing one (only if not resuming)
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

            # Ensure we have URLs before proceeding to batch processing
            if not urls or len(urls) == 0:
                scraper_logger.warning(
                    "No URLs to scrape after fetching - job will complete with no items"
                )
                logger.warning(
                    f"[{job.scraper_type.value}] No URLs to scrape for job {job_id} after fetch"
                )
                task_run.status = TaskRunStatus.COMPLETED
                task_run.completed_at = datetime.utcnow()
                task_run.items_scraped = 0
                task_run.items_failed = 0
                task_run.logs = [
                    {
                        "message": "No URLs to scrape",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                ]
                job.status = JobStatus.COMPLETED
                db.commit()
                scraper_logger.info("Job completed - no URLs to scrape")
                return task_run

            # Scrape URLs in batches to handle large websites
            # Use config from job, or scraper-specific config, or default
            if job.config and "batch_size" in job.config:
                batch_size = job.config["batch_size"]
            else:
                batch_size = settings.get_scraper_batch_size(job.scraper_type.value)

            total_urls = len(urls)
            scraper_logger.info(
                f"═══════════════════════════════════════════════════════════════"
            )
            scraper_logger.info(
                f"Job {job_id} ({job.name}) - Starting to scrape {total_urls} URLs in batches of {batch_size}"
            )
            scraper_logger.info(
                f"Scraper: {job.scraper_type.value} | Job ID: {job_id} | Task Run ID: {task_run.id}"
            )
            scraper_logger.info(
                f"═══════════════════════════════════════════════════════════════"
            )
            logger.info(
                f"[{job.scraper_type.value}] Starting to scrape {total_urls} URLs in batches of {batch_size}"
            )

            items_scraped = 0
            items_failed = 0
            logs = []

            # Process URLs in batches
            scraper_logger.info(
                f"Starting batch processing: {total_urls} URLs in {((total_urls + batch_size - 1) // batch_size)} batches"
            )
            for batch_start in range(0, total_urls, batch_size):
                batch_end = min(batch_start + batch_size, total_urls)
                batch_urls = urls[batch_start:batch_end]

                batch_num = batch_start // batch_size + 1
                total_batches = (total_urls + batch_size - 1) // batch_size
                progress_pct = (batch_start / total_urls * 100) if total_urls > 0 else 0
                scraper_logger.info(
                    f"Processing batch {batch_num}/{total_batches}: URLs {batch_start+1}-{batch_end} of {total_urls} "
                    f"({progress_pct:.1f}% complete)"
                )
                logger.info(
                    f"[{job.scraper_type.value}] Batch {batch_num}/{total_batches}: URLs {batch_start+1}-{batch_end} of {total_urls}"
                )

                # Scrape batch with error handling
                scraper_logger.info(
                    f"Calling scraper.scrape_batch() for batch {batch_num}..."
                )
                try:
                    batch_results = scraper.scrape_batch(batch_urls)
                    scraper_logger.info(
                        f"✓ Batch {batch_num} scraping completed: {len(batch_results)} results"
                    )
                except Exception as e:
                    scraper_logger.error(
                        f"✗ Error in batch {batch_num}: {e}", exc_info=True
                    )
                    logger.error(
                        f"[{job.scraper_type.value}] Error scraping batch {batch_num}: {e}",
                        exc_info=True,
                    )
                    # Create failed results for this batch
                    batch_results = [
                        ScraperResult(
                            url=url,
                            success=False,
                            error=f"Batch processing error: {str(e)}",
                        )
                        for url in batch_urls
                    ]
                    items_failed += len(batch_results)

                # Save results
                for i, result in enumerate(batch_results):
                    global_index = batch_start + i

                    if result.success:
                        # Pre-save validation: check content before attempting to save
                        content = result.content if result.content else ""
                        metadata = result.metadata or {}
                        is_binary = metadata.get("is_binary", False)

                        # Skip saving if content is empty or too short (unless it's a binary file)
                        if not is_binary:
                            if not content or len(content.strip()) == 0:
                                logger.warning(
                                    "Skipping save for %s - empty content: %s",
                                    job.scraper_type.value,
                                    result.url,
                                )
                                items_failed += 1
                                logs.append(
                                    {
                                        "url": result.url,
                                        "error": "Empty content - skipped",
                                        "timestamp": datetime.utcnow().isoformat(),
                                    }
                                )
                                continue
                            elif len(content.strip()) < 50:
                                logger.warning(
                                    "Skipping save for %s - content too short (%d chars): %s",
                                    job.scraper_type.value,
                                    len(content),
                                    result.url,
                                )
                                items_failed += 1
                                logs.append(
                                    {
                                        "url": result.url,
                                        "error": f"Content too short ({len(content)} chars) - skipped",
                                        "timestamp": datetime.utcnow().isoformat(),
                                    }
                                )
                                continue

                        # Save scraped data to scraper-specific tables
                        try:
                            ScraperService._save_scraper_data(
                                db, result, job.scraper_type, job_id
                            )
                            items_scraped += 1
                        except ValueError as e:
                            # Content validation error - already logged, just skip
                            logger.debug(
                                f"Content validation failed for {result.url}: {str(e)}"
                            )
                            items_failed += 1
                            logs.append(
                                {
                                    "url": result.url,
                                    "error": str(e),
                                    "timestamp": datetime.utcnow().isoformat(),
                                }
                            )
                            # Rollback on error to prevent session state issues
                            try:
                                db.rollback()
                            except Exception:
                                pass
                        except Exception as e:
                            logger.error(
                                f"Failed to save data for {result.url}: {str(e)}",
                                exc_info=True,
                            )
                            items_failed += 1
                            logs.append(
                                {
                                    "url": result.url,
                                    "error": f"Database save error: {str(e)}",
                                    "timestamp": datetime.utcnow().isoformat(),
                                }
                            )
                            # Rollback on error to prevent session state issues
                            try:
                                db.rollback()
                            except Exception:
                                pass
                    else:
                        items_failed += 1
                        logs.append(
                            {
                                "url": result.url,
                                "error": result.error,
                                "timestamp": datetime.utcnow().isoformat(),
                            }
                        )

                    # Update cursor state after each item
                    cursor_state.last_url = result.url
                    cursor_state.last_position = global_index
                    cursor_state.completed_items = items_scraped
                    cursor_state.failed_items = items_failed
                    cursor_state.progress_data = {
                        "total_urls": total_urls,
                        "processed": global_index + 1,
                        "percentage": (
                            round((global_index + 1) / total_urls * 100, 2)
                            if total_urls > 0
                            else 0
                        ),
                    }
                    try:
                        db.commit()
                    except Exception as e:
                        logger.error(f"Error committing cursor state: {str(e)}")
                        db.rollback()

                # Log batch progress
                batch_num = batch_start // batch_size + 1
                total_batches = (total_urls + batch_size - 1) // batch_size
                scraper_logger.info(
                    f"Batch {batch_num}/{total_batches} completed: {items_scraped} scraped, {items_failed} failed so far"
                )
                logger.info(
                    f"[{job.scraper_type.value}] Batch {batch_num}/{total_batches} completed: {items_scraped} scraped, {items_failed} failed"
                )

            # Update task run
            task_run.status = TaskRunStatus.COMPLETED
            task_run.completed_at = datetime.utcnow()
            task_run.items_scraped = items_scraped
            task_run.items_failed = items_failed
            task_run.logs = logs

            # Update cursor state to mark completion (reset for next job to start fresh)
            if cursor_state:
                cursor_state.completed_items = items_scraped
                cursor_state.failed_items = items_failed
                cursor_state.last_url = None  # Reset to allow next job to start fresh
                cursor_state.last_position = 0
                db.commit()

            db.commit()

            # Update job status
            job.status = JobStatus.COMPLETED
            db.commit()

            # Save authentication session if scraper supports it (e.g., HousingWire)
            if hasattr(scraper, "save_session"):
                try:
                    scraper.save_session()
                    scraper_logger.info("Authentication session saved for scraper")
                    logger.info(
                        f"[{job.scraper_type.value}] Authentication session saved"
                    )
                except Exception as e:
                    scraper_logger.warning(
                        f"Failed to save authentication session: {e}"
                    )
                    logger.warning(
                        f"[{job.scraper_type.value}] Failed to save authentication session: {e}"
                    )

            # Log completion summary
            success_rate = (items_scraped / total_urls * 100) if total_urls > 0 else 0
            scraper_logger.info(
                f"═══════════════════════════════════════════════════════════════"
            )
            scraper_logger.info(f"Job {job_id} ({job.name}) - COMPLETED")
            scraper_logger.info(
                f"Total URLs: {total_urls} | Scraped: {items_scraped} | Failed: {items_failed} | Success Rate: {success_rate:.1f}%"
            )
            scraper_logger.info(
                f"═══════════════════════════════════════════════════════════════"
            )
            logger.info(
                f"[{job.scraper_type.value}] Job {job_id} completed: {items_scraped} scraped, {items_failed} failed out of {total_urls} URLs ({success_rate:.1f}% success rate)"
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
        finally:
            # Cleanup scraper resources (especially important for async scrapers like FannieMae)
            try:
                if "scraper" in locals() and hasattr(scraper, "cleanup"):
                    scraper.cleanup()
            except Exception as cleanup_error:
                logger.warning(f"Error during scraper cleanup: {cleanup_error}")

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
