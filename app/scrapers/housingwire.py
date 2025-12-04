"""
Native HousingWire scraper implementation
Uses unified database connection and saves to scraper-specific tables
"""

import json
import re
import time
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Tag
from dateutil import parser as date_parser
from sqlalchemy import desc

from app.scrapers.base import BaseScraper, ScraperResult
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging_config import get_logger
from app.models.scraper_specific import HousingWireSitemapUrl, HousingWireArticle
from app.scrapers.housingwire_auth import setup_authentication

# Use scraper-specific logger for better debugging
logger = get_logger("app.scrapers.housingwire")


class HousingWireScraper(BaseScraper):
    """Native HousingWire scraper using unified database"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = self.config.get("base_url", "https://www.housingwire.com")
        self.sitemap_index_url = f"{self.base_url}/sitemap_index.xml"
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/91.0.4472.124 Safari/537.36"
                ),
                "Accept": (
                    "text/html,application/xhtml+xml,application/xml;q=0.9,"
                    "image/webp,*/*;q=0.8"
                ),
                "Accept-Language": "en-US,en;q=0.5",
            }
        )
        self._urls_cache: Optional[List[str]] = None
        self._auth: Optional[Any] = None  # Store auth object for session saving

        # Set up authentication if credentials are provided
        self._setup_authentication()

    def _setup_authentication(self):
        """Set up authentication for HousingWire - follows independent scraper pattern"""
        session_file = settings.HOUSINGWIRE_SESSION_FILE
        token_url = settings.HOUSINGWIRE_TOKEN_URL
        email = settings.HOUSINGWIRE_EMAIL
        token = settings.HOUSINGWIRE_TOKEN

        # Determine authentication method (priority-based like independent scraper)
        auth_method = self._get_auth_method(session_file, token_url, email, token)

        if auth_method == "none":
            logger.debug(
                "No HousingWire authentication credentials found - proceeding without login"
            )
            return

        logger.info(
            "Setting up HousingWire authentication using method: %s", auth_method
        )

        # Set up authentication
        self._auth = setup_authentication(
            session=self.session,
            session_file=session_file,
            token_url=token_url,
            email=email,
            token=token,
        )

        if self._auth.is_authenticated:
            logger.info("HousingWire authentication successful")
            # Don't refresh session at initialization - cookies from session file are already valid
            # Refresh will happen after scraping completes to update cookies for next job
            # This avoids unnecessary network requests and rate limiting
        else:
            logger.warning(
                "HousingWire authentication failed, proceeding without authentication"
            )

    def _get_auth_method(
        self,
        session_file: Optional[str],
        token_url: Optional[str],
        email: Optional[str],
        token: Optional[str],
    ) -> str:
        """
        Determine which authentication method to use (matches independent scraper logic)
        Priority: session_file > token_url > email_token > none
        """
        import os

        # First check if we have a valid session file
        if session_file and os.path.exists(session_file):
            return "session_file"
        # Then check other authentication methods
        elif token_url:
            return "token_url"
        elif email and token:
            return "email_token"
        else:
            return "none"

    def save_session(self, refresh_before_save: bool = True):
        """
        Save authentication session at end of scraping (matches independent scraper pattern)
        Refreshes cookies before saving so other jobs get updated cookies

        Args:
            refresh_before_save: If True, refresh cookies by visiting homepage before saving
                                This ensures other jobs get the latest cookies
        """
        if self._auth and self._auth.is_authenticated:
            session_file = settings.HOUSINGWIRE_SESSION_FILE or "session.txt"
            if self._auth.save_session(
                session_file, refresh_before_save=refresh_before_save
            ):
                logger.info(
                    "Updated HousingWire session saved to %s (cookies refreshed: %s)",
                    session_file,
                    refresh_before_save,
                )
            else:
                logger.warning("Failed to save updated HousingWire session")

    def refresh_session(self):
        """Refresh authentication session to update cookies for other jobs"""
        if self._auth and self._auth.is_authenticated:
            logger.info("Refreshing HousingWire session to update cookies...")
            if self._auth.refresh_session():
                # Save refreshed session immediately
                session_file = settings.HOUSINGWIRE_SESSION_FILE or "session.txt"
                if self._auth.save_session(session_file, refresh_before_save=False):
                    logger.info(
                        "Refreshed HousingWire session saved to %s", session_file
                    )
                else:
                    logger.warning("Failed to save refreshed HousingWire session")
            else:
                logger.warning("Failed to refresh HousingWire session")

    def get_name(self) -> str:
        """Get scraper name"""
        return "housingwire"

    def get_initial_urls(self) -> List[str]:
        """Get initial URLs from sitemap, filtered to exclude already-scraped URLs"""
        if self._urls_cache:
            logger.info("Using cached URLs: %d URLs", len(self._urls_cache))
            return self._filter_already_scraped(self._urls_cache)

        logger.info("Fetching URLs from HousingWire sitemap...")
        try:
            urls = self._fetch_urls_from_sitemap()
            logger.info(
                "✓ Successfully fetched %d URLs from sitemap/database", len(urls)
            )
        except Exception as e:
            logger.error("✗ Error fetching URLs from sitemap: %s", e, exc_info=True)
            # Return empty list to prevent job from hanging
            return []
        self._urls_cache = urls

        if not urls:
            logger.warning(
                "No URLs found from sitemap! This may indicate a problem with sitemap fetching."
            )
            return []

        # Filter out already-scraped URLs
        new_urls = self._filter_already_scraped(urls)
        filtered_count = len(urls) - len(new_urls)
        logger.info(
            "Found %d URLs from sitemap, %d new URLs to scrape "
            "(filtered out %d already-scraped URLs)",
            len(urls),
            len(new_urls),
            filtered_count,
        )

        if not new_urls:
            logger.warning(
                "All URLs have already been scraped! No new URLs to process."
            )

        return new_urls

    def _fetch_urls_from_sitemap(self) -> List[str]:
        """Fetch URLs from HousingWire sitemap and store in database"""
        db = SessionLocal()
        try:
            # FIRST: Check if we have cached URLs - prefer using cache to avoid rate limiting
            # Order by last_modified from sitemap (descending) - this puts 2025 articles first, then 2024, etc.
            # The sitemap's last_modified date is the best indicator of article recency
            cached_urls = (
                db.query(HousingWireSitemapUrl.page_url)
                .order_by(desc(HousingWireSitemapUrl.last_modified).nulls_last())
                .all()
            )
            if cached_urls:
                logger.info(
                    "Found %d cached URLs in database, using cache to avoid rate limiting (ordered by sitemap last_modified, newest first: 2025 -> 2024 -> ...)",
                    len(cached_urls),
                )
                # Return cached URLs immediately - don't try to fetch sitemap if we have cache
                # This prevents rate limiting issues
                return [url[0] for url in cached_urls]

            # Only fetch sitemap if we have NO cached URLs
            logger.warning(
                "No cached URLs found in database, attempting to fetch sitemap (this may hit rate limits)..."
            )

            all_urls_data = []

            # Use Redis lock to ensure only one HousingWire job fetches sitemap at a time
            # This prevents multiple jobs from hitting rate limits simultaneously
            from app.rq_config import get_redis_connection
            import random
            from datetime import datetime, timezone

            redis_conn = get_redis_connection()
            lock_key = "housingwire:sitemap_fetch_lock"
            lock_timeout = 300  # 5 minutes max lock time

            # Check if another job recently fetched (within last 10 minutes)
            # If so, wait a bit and use their cache
            last_fetch_key = "housingwire:sitemap_last_fetch"
            last_fetch_time_raw = redis_conn.get(last_fetch_key)
            if last_fetch_time_raw:
                try:
                    # Handle bytes or string
                    if isinstance(last_fetch_time_raw, bytes):
                        last_fetch_time_str = last_fetch_time_raw.decode("utf-8")
                    else:
                        last_fetch_time_str = str(last_fetch_time_raw)
                    last_fetch = datetime.fromtimestamp(
                        float(last_fetch_time_str), tz=timezone.utc
                    )
                    time_since_fetch = (
                        datetime.now(timezone.utc) - last_fetch
                    ).total_seconds()
                    if time_since_fetch < 600:  # Less than 10 minutes ago
                        logger.info(
                            "Another job fetched sitemap %d seconds ago, waiting and using cache...",
                            int(time_since_fetch),
                        )
                        # Wait a bit for cache to be populated
                        time.sleep(30)
                        # Try cache again
                        cached_urls = (
                            db.query(HousingWireSitemapUrl.page_url)
                            .order_by(
                                desc(HousingWireSitemapUrl.last_modified).nulls_last()
                            )
                            .all()
                        )
                        if cached_urls:
                            logger.info(
                                "Using %d cached URLs from database (populated by another job, ordered by sitemap last_modified)",
                                len(cached_urls),
                            )
                            return [url[0] for url in cached_urls]
                except (ValueError, TypeError, AttributeError):
                    pass  # Invalid timestamp, continue with fetch

            # Try to acquire lock with random jitter to spread out requests
            max_wait = 60  # Maximum wait time in seconds (1 minute)
            wait_interval = 10  # Check every 10 seconds
            waited = 0
            lock_acquired = False

            while waited < max_wait:
                # Try to acquire lock (set if not exists)
                # set() with nx=True returns True if key was set, False if key already exists
                lock_acquired = bool(
                    redis_conn.set(lock_key, "locked", nx=True, ex=lock_timeout)
                )
                if lock_acquired:
                    logger.info(
                        "Acquired sitemap fetch lock, proceeding with sitemap fetch..."
                    )
                    # Add random jitter (30-60 seconds) to spread out requests even with lock
                    jitter = random.randint(30, 60)
                    logger.info(
                        f"Waiting {jitter} seconds (random jitter) before fetching sitemap..."
                    )
                    time.sleep(jitter)
                    break
                else:
                    # Lock is held by another job, wait and retry
                    logger.info(
                        f"Sitemap fetch lock is held by another job, waiting {wait_interval}s... (waited {waited}s/{max_wait}s)"
                    )
                    time.sleep(wait_interval)
                    waited += wait_interval
                    # Check cache again - another job might have populated it
                    cached_urls = (
                        db.query(HousingWireSitemapUrl.page_url)
                        .order_by(
                            desc(HousingWireSitemapUrl.last_modified).nulls_last()
                        )
                        .all()
                    )
                    if cached_urls:
                        logger.info(
                            "Found %d cached URLs while waiting for lock, using cache instead (ordered by sitemap last_modified)",
                            len(cached_urls),
                        )
                        return [url[0] for url in cached_urls]

            if not lock_acquired:
                logger.warning(
                    "Could not acquire sitemap fetch lock after %d seconds, using cached URLs from database",
                    max_wait,
                )
                # Fall back to cached URLs
                cached_urls = (
                    db.query(HousingWireSitemapUrl.page_url)
                    .order_by(desc(HousingWireSitemapUrl.last_modified).nulls_last())
                    .all()
                )
                if cached_urls:
                    logger.info(
                        "Using %d cached URLs from database (ordered by sitemap last_modified)",
                        len(cached_urls),
                    )
                    return [url[0] for url in cached_urls]
                else:
                    logger.error(
                        "No cached URLs available in database and could not fetch sitemap"
                    )
                    return []

            try:
                # Get sitemap URLs from index
                logger.info("Fetching sitemap index from %s...", self.sitemap_index_url)
                sitemap_urls = self._get_sitemap_urls(self.sitemap_index_url)
                logger.info(
                    "✓ Retrieved %d sitemap URLs from index",
                    len(sitemap_urls) if sitemap_urls else 0,
                )

                if not sitemap_urls:
                    logger.warning(
                        "No sitemaps found in index, using cached URLs from database"
                    )
                    # Try to get URLs from database cache
                    cached_urls = (
                        db.query(HousingWireSitemapUrl.page_url)
                        .order_by(
                            desc(HousingWireSitemapUrl.last_modified).nulls_last()
                        )
                        .all()
                    )
                    if cached_urls:
                        logger.info(
                            "Using %d cached URLs from database (ordered by sitemap last_modified)",
                            len(cached_urls),
                        )
                        return [url[0] for url in cached_urls]
                    else:
                        logger.error("No sitemaps found and no cached URLs available")
                        return []

                # Filter for post sitemaps
                post_sitemaps = [url for url in sitemap_urls if "post-sitemap" in url]
                logger.info(
                    "Found %d post sitemaps (out of %d total sitemaps)",
                    len(post_sitemaps),
                    len(sitemap_urls),
                )

                # Fetch URLs from each post sitemap
                logger.info(
                    "Starting to fetch URLs from %d post sitemaps...",
                    len(post_sitemaps),
                )
                for idx, sitemap_url in enumerate(post_sitemaps):
                    try:
                        logger.debug(
                            "Fetching sitemap %d/%d: %s",
                            idx + 1,
                            len(post_sitemaps),
                            sitemap_url,
                        )
                        urls_data = self._get_urls_from_sitemap(sitemap_url)
                        if urls_data:
                            for url_data in urls_data:
                                if url_data.get("url"):
                                    all_urls_data.append(
                                        (
                                            url_data["url"],
                                            sitemap_url,
                                            url_data.get("lastmod"),
                                        )
                                    )
                            logger.info(
                                "✓ Fetched %d URLs from sitemap %d/%d (%s)",
                                len(urls_data),
                                idx + 1,
                                len(post_sitemaps),
                                sitemap_url,
                            )
                        else:
                            logger.warning(
                                "✗ No URLs fetched from sitemap %d/%d: %s (may have been rate limited)",
                                idx + 1,
                                len(post_sitemaps),
                                sitemap_url,
                            )

                        # Increased delay between sitemaps to avoid rate limiting
                        # Longer delay every 10 sitemaps to give server a break
                        if (idx + 1) % 10 == 0:
                            logger.info(
                                "Processed %d/%d sitemaps, taking longer break...",
                                idx + 1,
                                len(post_sitemaps),
                            )
                            time.sleep(10)  # Longer break every 10 sitemaps
                        else:
                            time.sleep(3)  # Increased from 1s to 3s between sitemaps
                    except requests.RequestException as e:
                        logger.error(
                            "✗ Error fetching sitemap %d/%d (%s): %s",
                            idx + 1,
                            len(post_sitemaps),
                            sitemap_url,
                            e,
                        )
                        # Continue with next sitemap instead of failing completely
                        time.sleep(5)  # Wait before trying next sitemap

                logger.info(
                    "✓ Completed fetching URLs from all %d post sitemaps. Total URLs collected: %d",
                    len(post_sitemaps),
                    len(all_urls_data),
                )

            except requests.RequestException as e:
                logger.error("Error fetching sitemap index: %s", e)
                # Try to get URLs from database cache
                logger.info("Falling back to cached URLs from database...")
                cached_urls = (
                    db.query(HousingWireSitemapUrl.page_url)
                    .order_by(desc(HousingWireSitemapUrl.last_modified).nulls_last())
                    .all()
                )
                if cached_urls:
                    logger.info(
                        "Using %d cached URLs from database after sitemap fetch error (ordered by sitemap last_modified)",
                        len(cached_urls),
                    )
                    return [url[0] for url in cached_urls]
                else:
                    logger.error("No cached URLs available in database")
                    return []

            # Store URLs in database
            logger.info("Storing %d URLs in database...", len(all_urls_data))
            # First, get all existing URLs in a single query for efficiency
            existing_urls = set(
                url[0] for url in db.query(HousingWireSitemapUrl.page_url).all()
            )

            stored_count = 0
            from sqlalchemy.exc import IntegrityError

            # Process in chunks to avoid memory issues and provide progress updates
            chunk_size = 1000
            for chunk_start in range(0, len(all_urls_data), chunk_size):
                chunk_end = min(chunk_start + chunk_size, len(all_urls_data))
                chunk = all_urls_data[chunk_start:chunk_end]
                logger.info(
                    "Processing URL chunk %d-%d of %d...",
                    chunk_start + 1,
                    chunk_end,
                    len(all_urls_data),
                )

                for page_url, sitemap_url, lastmod in chunk:
                    # Skip if already exists (check in-memory set first for speed)
                    if page_url in existing_urls:
                        continue

                    try:
                        lastmod_dt = None
                        if lastmod:
                            try:
                                lastmod_dt = date_parser.parse(lastmod)
                            except (ValueError, TypeError):
                                pass

                        sitemap_entry = HousingWireSitemapUrl(
                            sitemap_url=sitemap_url,
                            page_url=page_url,
                            last_modified=lastmod_dt,
                        )
                        db.add(sitemap_entry)
                        stored_count += 1
                        # Add to set to avoid duplicates in same batch
                        existing_urls.add(page_url)
                    except IntegrityError:
                        # Handle race condition: another process inserted this URL
                        db.rollback()
                        # Re-query to get updated set
                        existing_urls = set(
                            url[0]
                            for url in db.query(HousingWireSitemapUrl.page_url).all()
                        )
                        logger.debug(
                            "Duplicate URL detected (race condition): %s", page_url
                        )
                        continue
                    except Exception as e:
                        logger.error("Error storing sitemap URL %s: %s", page_url, e)
                        db.rollback()
                        # Continue with next URL instead of failing completely
                        continue

            try:
                db.commit()
                logger.info("Stored %d new sitemap URLs in database", stored_count)
            except IntegrityError as e:
                # Final safety check - if commit fails due to duplicates, rollback and continue
                db.rollback()
                logger.warning(
                    "Commit failed due to duplicate URLs (race condition), continuing with existing data: %s",
                    str(e),
                )

            # Get all URLs from database (including previously stored ones)
            # Order by last_modified from sitemap (descending) - this puts 2025 articles first, then 2024, etc.
            # The sitemap's last_modified date is the best indicator of article recency
            all_stored_urls = (
                db.query(HousingWireSitemapUrl.page_url)
                .order_by(desc(HousingWireSitemapUrl.last_modified).nulls_last())
                .all()
            )
            unique_urls = [url[0] for url in all_stored_urls]
            logger.info(
                "Retrieved %d URLs from database cache (ordered by sitemap last_modified, newest first: 2025 -> 2024 -> ...)",
                len(unique_urls),
            )

            # Mark that we successfully fetched sitemap (for other jobs to know)
            try:
                from app.rq_config import get_redis_connection

                redis_conn = get_redis_connection()
                redis_conn.set(
                    "housingwire:sitemap_last_fetch",
                    datetime.now(timezone.utc).timestamp(),
                    ex=3600,
                )  # Expire after 1 hour
            except Exception as e:
                logger.warning("Failed to update last fetch timestamp: %s", e)

            logger.info("Total URLs in database: %d", len(unique_urls))
            return unique_urls
        finally:
            # Release the lock when done
            try:
                from app.rq_config import get_redis_connection

                redis_conn = get_redis_connection()
                redis_conn.delete("housingwire:sitemap_fetch_lock")
                logger.debug("Released sitemap fetch lock")
            except Exception as e:
                logger.warning("Failed to release sitemap fetch lock: %s", e)
            db.close()

    def _filter_already_scraped(self, urls: List[str]) -> List[str]:
        """Filter out URLs that have already been scraped"""
        db = SessionLocal()
        try:
            # Get all already-scraped URLs
            scraped_urls = set(url[0] for url in db.query(HousingWireArticle.url).all())

            # Filter out already-scraped URLs
            new_urls = [url for url in urls if url not in scraped_urls]
            logger.info(
                "Filtered %d URLs: %d new, %d already scraped",
                len(urls),
                len(new_urls),
                len(scraped_urls),
            )
            return new_urls
        finally:
            db.close()

    def _get_sitemap_urls(
        self, sitemap_index_url: str, max_retries: int = 5
    ) -> List[str]:
        """Get sitemap URLs from sitemap index with improved rate limiting"""
        for attempt in range(max_retries):
            try:
                response = self.session.get(sitemap_index_url, timeout=self.timeout)
                response.raise_for_status()

                root = ET.fromstring(response.content)
                sitemap_urls = []
                sitemap_ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
                for sitemap in root.findall(f".//{sitemap_ns}sitemap"):
                    loc = sitemap.find(f"{sitemap_ns}loc")
                    if loc is not None and loc.text:
                        sitemap_urls.append(loc.text)

                return sitemap_urls
            except requests.exceptions.HTTPError as e:
                # Special handling for 429 (Too Many Requests)
                if e.response and e.response.status_code == 429:
                    retry_after = e.response.headers.get("Retry-After")
                    if retry_after:
                        try:
                            wait_time = int(retry_after)
                            logger.warning(
                                "Rate limited (429) for sitemap index. Retry-After: %d seconds. "
                                "Attempt %d/%d",
                                wait_time,
                                attempt + 1,
                                max_retries,
                            )
                        except ValueError:
                            wait_time = min(60 * (2**attempt), 300)  # Cap at 5 minutes
                            logger.warning(
                                "Rate limited (429) for sitemap index. Waiting %d seconds. "
                                "Attempt %d/%d",
                                wait_time,
                                attempt + 1,
                                max_retries,
                            )
                    else:
                        # Exponential backoff for 429: 60s, 120s, 240s, 300s, 300s
                        wait_time = min(60 * (2**attempt), 300)  # Cap at 5 minutes
                        logger.warning(
                            "Rate limited (429) for sitemap index. Waiting %d seconds. "
                            "Attempt %d/%d",
                            wait_time,
                            attempt + 1,
                            max_retries,
                        )

                    if attempt < max_retries - 1:
                        time.sleep(wait_time)
                        continue
                    else:
                        logger.error(
                            "Failed to fetch sitemap index after %d attempts due to rate limiting",
                            max_retries,
                        )
                        return []
                else:
                    logger.warning(
                        "Attempt %d failed for sitemap index: %s", attempt + 1, e
                    )
                    if attempt < max_retries - 1:
                        wait_time = (attempt + 1) * 5
                        time.sleep(wait_time)
                    else:
                        logger.error(
                            "Failed to fetch sitemap index after %d attempts",
                            max_retries,
                        )
                        return []
            except requests.RequestException as e:
                logger.warning(
                    "Attempt %d failed for sitemap index: %s", attempt + 1, e
                )
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 5
                    time.sleep(wait_time)
                else:
                    logger.error(
                        "Failed to fetch sitemap index after %d attempts", max_retries
                    )
                    return []
        return []  # Fallback if loop completes without return

    def _get_urls_from_sitemap(
        self, sitemap_url: str, max_retries: int = 3
    ) -> List[Dict[str, Any]]:
        """Get URLs from a single sitemap with improved rate limiting"""
        for attempt in range(max_retries):
            try:
                response = self.session.get(sitemap_url, timeout=self.timeout)
                response.raise_for_status()

                root = ET.fromstring(response.content)
                urls = []
                sitemap_ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

                for url in root.findall(f".//{sitemap_ns}url"):
                    url_data = {}
                    loc = url.find(f"{sitemap_ns}loc")
                    if loc is not None and loc.text:
                        url_data["url"] = loc.text

                    lastmod = url.find(f"{sitemap_ns}lastmod")
                    if lastmod is not None and lastmod.text:
                        url_data["lastmod"] = lastmod.text

                    urls.append(url_data)

                return urls
            except requests.exceptions.HTTPError as e:
                # Special handling for 429 (Too Many Requests)
                if e.response and e.response.status_code == 429:
                    # Check for Retry-After header
                    retry_after = e.response.headers.get("Retry-After")
                    if retry_after:
                        try:
                            wait_time = int(retry_after)
                            logger.warning(
                                "Rate limited (429) for sitemap %s. Retry-After: %d seconds. "
                                "Attempt %d/%d",
                                sitemap_url,
                                wait_time,
                                attempt + 1,
                                max_retries,
                            )
                        except ValueError:
                            # If Retry-After is not a number, use exponential backoff
                            wait_time = min(60 * (2**attempt), 300)  # Cap at 5 minutes
                            logger.warning(
                                "Rate limited (429) for sitemap %s. Waiting %d seconds. "
                                "Attempt %d/%d",
                                sitemap_url,
                                wait_time,
                                attempt + 1,
                                max_retries,
                            )
                    else:
                        # Exponential backoff for 429: 30s, 60s, 120s
                        wait_time = min(30 * (2**attempt), 300)  # Cap at 5 minutes
                        logger.warning(
                            "Rate limited (429) for sitemap %s. Waiting %d seconds. "
                            "Attempt %d/%d",
                            sitemap_url,
                            wait_time,
                            attempt + 1,
                            max_retries,
                        )

                    if attempt < max_retries - 1:
                        time.sleep(wait_time)
                        continue
                    else:
                        logger.error(
                            "Failed to fetch sitemap %s after %d attempts due to rate limiting. "
                            "Skipping this sitemap.",
                            sitemap_url,
                            max_retries,
                        )
                        return []  # Return empty list instead of failing
                else:
                    # Other HTTP errors
                    logger.warning(
                        "Attempt %d failed for sitemap %s: %s",
                        attempt + 1,
                        sitemap_url,
                        e,
                    )
                    if attempt < max_retries - 1:
                        wait_time = (attempt + 1) * 5
                        time.sleep(wait_time)
                    else:
                        logger.error(
                            "Failed to fetch sitemap %s after %d attempts",
                            sitemap_url,
                            max_retries,
                        )
                        return []
            except requests.RequestException as e:
                logger.warning(
                    "Attempt %d failed for sitemap %s: %s", attempt + 1, sitemap_url, e
                )
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 5
                    time.sleep(wait_time)
                else:
                    logger.error(
                        "Failed to fetch sitemap %s after %d attempts",
                        sitemap_url,
                        max_retries,
                    )
                    return []
        return []  # Fallback if loop completes without return

    def scrape_url(self, url: str) -> ScraperResult:
        """Scrape a single URL"""
        max_retries = self.config.get("max_retries", 3)

        for attempt in range(max_retries):
            try:
                response = self.session.get(url, timeout=self.timeout)
                response.raise_for_status()

                soup = BeautifulSoup(response.content, "html.parser")
                result = self._extract_article_data(url, soup)
                return result

            except requests.RequestException as e:
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 2
                    time.sleep(wait_time)
                    continue
                logger.error("Error fetching %s: %s", url, str(e))
                return ScraperResult(
                    url=url,
                    success=False,
                    error=str(e),
                )
            except (ValueError, AttributeError, KeyError, TypeError) as e:
                logger.error(
                    "Error parsing/scraping %s: %s", url, str(e), exc_info=True
                )
                return ScraperResult(
                    url=url,
                    success=False,
                    error=f"Parsing error: {str(e)}",
                )
            except Exception as e:  # pylint: disable=broad-exception-caught
                # Catch-all for unexpected errors
                # (e.g., BeautifulSoup parsing issues, memory errors)
                logger.error(
                    "Unexpected error scraping %s: %s", url, str(e), exc_info=True
                )
                return ScraperResult(
                    url=url,
                    success=False,
                    error=str(e),
                )

        return ScraperResult(url=url, success=False, error="Max retries exceeded")

    def _extract_article_data(self, url: str, soup: BeautifulSoup) -> ScraperResult:
        """Extract article data from page with robust selectors and fallbacks"""
        try:
            # ===== TITLE EXTRACTION =====
            # Primary: h1 in header section
            # Fallback: meta title, JSON-LD, og:title
            title = ""
            title_elem = (
                soup.select_one("header h1")
                or soup.find("h1", class_="entry-title")
                or soup.find("h1")
            )
            if title_elem and isinstance(title_elem, Tag):
                title = title_elem.get_text(strip=True)

            if not title:
                # Try meta tags
                meta_title = soup.find("meta", property="og:title")
                if meta_title and isinstance(meta_title, Tag):
                    content = meta_title.get("content", "")
                    if isinstance(content, str):
                        title = content.strip()

                if not title:
                    # Try JSON-LD
                    json_ld = soup.find(
                        "script",
                        type="application/ld+json",
                        class_="yoast-schema-graph",
                    )
                    if json_ld and isinstance(json_ld, Tag) and json_ld.string:
                        try:
                            json_str = (
                                json_ld.string
                                if isinstance(json_ld.string, str)
                                else str(json_ld.string)
                            )
                            data = json.loads(json_str)
                            if isinstance(data, dict) and "@graph" in data:
                                for item in data["@graph"]:
                                    if (
                                        item.get("@type") == "Article"
                                        and "headline" in item
                                    ):
                                        headline = item["headline"]
                                        if isinstance(headline, str):
                                            title = headline
                                        break
                        except (
                            json.JSONDecodeError,
                            KeyError,
                            TypeError,
                            AttributeError,
                        ):
                            pass

            # ===== DATE EXTRACTION =====
            # Priority: JSON-LD datePublished > meta article:published_time > visible date text
            publication_date = None

            # Try JSON-LD first (most reliable)
            json_ld = soup.find(
                "script", type="application/ld+json", class_="yoast-schema-graph"
            )
            if json_ld and isinstance(json_ld, Tag) and json_ld.string:
                try:
                    json_str = (
                        json_ld.string
                        if isinstance(json_ld.string, str)
                        else str(json_ld.string)
                    )
                    data = json.loads(json_str)
                    if isinstance(data, dict) and "@graph" in data:
                        for item in data["@graph"]:
                            if (
                                item.get("@type") == "Article"
                                and "datePublished" in item
                            ):
                                date_val = item["datePublished"]
                                if isinstance(date_val, str):
                                    try:
                                        publication_date = date_parser.parse(date_val)
                                        break
                                    except (ValueError, TypeError):
                                        pass
                except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
                    pass

            # Fallback to meta tags
            if not publication_date:
                meta_date = (
                    soup.find("meta", property="article:published_time")
                    or soup.find("meta", property="article:modified_time")
                    or soup.find("meta", attrs={"name": "cXenseParse:publishtime"})
                )
                if meta_date and isinstance(meta_date, Tag):
                    date_str = meta_date.get("content", "")
                    if isinstance(date_str, str) and date_str:
                        try:
                            publication_date = date_parser.parse(date_str)
                        except (ValueError, TypeError):
                            pass

            # Fallback to visible date text in header
            if not publication_date:
                # Look for date pattern in header: "November 24, 2025, 10:43am"
                header = soup.select_one("header.bg-taupe")
                if header:
                    date_text = header.get_text()
                    # Try to extract date pattern
                    date_match = re.search(
                        r"([A-Z][a-z]+\s+\d{1,2},\s+\d{4}(?:,\s+\d{1,2}:\d{2}(?:am|pm))?)",
                        date_text,
                    )
                    if date_match:
                        try:
                            publication_date = date_parser.parse(date_match.group(1))
                        except (ValueError, TypeError):
                            pass

            # ===== AUTHOR EXTRACTION =====
            # Extract comprehensive author information
            author = None
            author_name = None
            author_link = None
            author_bio = None
            author_role = None

            # Primary: author link in header
            author_elem = (
                soup.select_one("header .author a")
                or soup.find("a", class_="author")
                or soup.find("span", class_="author")
            )

            if author_elem and isinstance(author_elem, Tag):
                author_name = author_elem.get_text(strip=True)
                if author_elem.name == "a":
                    href = author_elem.get("href", "")
                    if isinstance(href, str) and href:
                        author_link = href
                        if not author_link.startswith("http"):
                            author_link = f"{self.base_url}{author_link}"

            # Fallback to JSON-LD
            if not author_name:
                json_ld = soup.find(
                    "script", type="application/ld+json", class_="yoast-schema-graph"
                )
                if json_ld and isinstance(json_ld, Tag) and json_ld.string:
                    try:
                        json_str = (
                            json_ld.string
                            if isinstance(json_ld.string, str)
                            else str(json_ld.string)
                        )
                        data = json.loads(json_str)
                        if isinstance(data, dict) and "@graph" in data:
                            for item in data["@graph"]:
                                if item.get("@type") == "Person" and "name" in item:
                                    name_val = item["name"]
                                    if isinstance(name_val, str):
                                        author_name = name_val
                                    if "url" in item:
                                        url_val = item["url"]
                                        if isinstance(url_val, str):
                                            author_link = url_val
                                    if "description" in item:
                                        desc_val = item["description"]
                                        if isinstance(desc_val, str):
                                            author_bio = desc_val
                                    break
                    except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
                        pass

            # Extract author bio from sidebar/about section
            if not author_bio:
                # Method 1: Look for bio in the "About [Author]" section
                # Structure: <div class="flex-col ..."><span class="mr-2">Bio text</span><a>see full bio</a></div>
                about_section = (
                    soup.select_one(".flex-col.flex.mb-4 span.mr-2")
                    or soup.select_one(".flex-col.tw-hidden.md\\:flex span.mr-2")
                    or soup.select_one("div.flex-col span.mr-2")
                )
                if about_section and isinstance(about_section, Tag):
                    author_bio = about_section.get_text(strip=True)

                # Method 2: Look for bio in sidebar/about section (alternative structure)
                if not author_bio:
                    bio_section = (
                        soup.select_one(".md\\:w-\\[300px\\] .flex-col span")
                        or soup.select_one("aside .flex-col span")
                        or soup.find("div", string=re.compile("is HousingWire"))
                    )
                    if bio_section and isinstance(bio_section, Tag):
                        # Get parent container and extract bio text
                        parent = bio_section.find_parent()
                        if parent:
                            bio_text = parent.get_text(strip=True)
                            # Extract bio (text before "see full bio" link)
                            bio_match = re.search(
                                r"(.+?)(?:see full bio|$)", bio_text, re.DOTALL
                            )
                            if bio_match:
                                author_bio = bio_match.group(1).strip()

                # Method 3: Look for bio in mobile view
                if not author_bio:
                    mobile_bio = soup.select_one(
                        ".flex.md\\:hidden .flex-col span.mr-2"
                    )
                    if mobile_bio and isinstance(mobile_bio, Tag):
                        author_bio = mobile_bio.get_text(strip=True)

            # Extract author image
            author_image_url = None
            # Look for author image in sidebar/about section
            author_img = (
                soup.select_one(".md\\:w-\\[300px\\] .w-10.h-10.rounded-full img")
                or soup.select_one("aside .w-10.h-10.rounded-full img")
                or soup.select_one(
                    ".flex.items-center.mb-4 .w-10.h-10.rounded-full img"
                )
                or soup.select_one("header .w-10.h-10.rounded-full img")
            )
            if author_img and isinstance(author_img, Tag):
                img_src = author_img.get("src", "")
                if isinstance(img_src, str) and img_src:
                    author_image_url = img_src
                    if not author_image_url.startswith("http"):
                        author_image_url = f"{self.base_url}{author_image_url}"

            # Fallback: Look for author image in JSON-LD
            if not author_image_url:
                json_ld = soup.find(
                    "script", type="application/ld+json", class_="yoast-schema-graph"
                )
                if json_ld and isinstance(json_ld, Tag) and json_ld.string:
                    try:
                        json_str = (
                            json_ld.string
                            if isinstance(json_ld.string, str)
                            else str(json_ld.string)
                        )
                        data = json.loads(json_str)
                        if isinstance(data, dict) and "@graph" in data:
                            for item in data["@graph"]:
                                if item.get("@type") == "Person" and "image" in item:
                                    img_data = item["image"]
                                    if isinstance(img_data, dict) and "url" in img_data:
                                        author_image_url = img_data["url"]
                                    elif isinstance(img_data, str):
                                        author_image_url = img_data
                                    break
                    except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
                        pass

            # Use author_name as the main author field
            author = author_name

            # ===== CATEGORIES EXTRACTION =====
            # Extract primary and secondary categories from multiple sources
            # Priority: JSON-LD > Meta tags > Breadcrumbs > (fallbacks only if above not available)
            # Note: Skip "Uncategorized", "News", "Home" as these are generic placeholders
            categories = []
            primary_category = None
            secondary_categories = []

            # Generic categories to skip (not real categories)
            skip_categories = {"Uncategorized", "News", "Home", "Articles", "Article"}

            # Method 1: JSON-LD articleSection (MOST RELIABLE - check first)
            # If found, use it and skip all other methods
            json_ld = soup.find(
                "script", type="application/ld+json", class_="yoast-schema-graph"
            )
            if json_ld and isinstance(json_ld, Tag) and json_ld.string:
                try:
                    json_str = (
                        json_ld.string
                        if isinstance(json_ld.string, str)
                        else str(json_ld.string)
                    )
                    data = json.loads(json_str)
                    if isinstance(data, dict) and "@graph" in data:
                        for item in data["@graph"]:
                            if (
                                item.get("@type") == "Article"
                                and "articleSection" in item
                            ):
                                sections = item["articleSection"]
                                if isinstance(sections, list):
                                    for section in sections:
                                        if (
                                            isinstance(section, str)
                                            and section
                                            and section not in categories
                                            and section not in skip_categories
                                        ):
                                            categories.append(section)
                                elif (
                                    isinstance(sections, str)
                                    and sections not in skip_categories
                                ):
                                    if sections not in categories:
                                        categories.append(sections)
                                break  # Found Article, no need to continue
                except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
                    pass

            # Method 2: Meta tags article:section (RELIABLE - check second)
            # If found and JSON-LD didn't find anything, use it and skip other methods
            if not categories:
                meta_section = soup.find("meta", property="article:section")
                if meta_section and isinstance(meta_section, Tag):
                    section_content = meta_section.get("content", "")
                    if isinstance(section_content, str) and section_content:
                        # Can be comma-separated: "Housing Market, Mortgage Rates, Real Estate"
                        for section in section_content.split(","):
                            section = section.strip()
                            if (
                                section
                                and section not in categories
                                and section not in skip_categories
                            ):
                                categories.append(section)

            # Method 3: Breadcrumb navigation (check third)
            # If found and JSON-LD/Meta didn't find anything, use it and skip other methods
            breadcrumb_categories = []
            if not categories:
                breadcrumb_container = soup.select_one(
                    "header .flex.flex-row.items-center.font-acumin.gap-2"
                )
                if breadcrumb_container:
                    breadcrumb_links = breadcrumb_container.find_all("a")
                    for link in breadcrumb_links:
                        if isinstance(link, Tag):
                            href = link.get("href", "")
                            text = link.get_text(strip=True)
                            if isinstance(href, str) and "/category/" in href:
                                # Extract category from URL path
                                # e.g., "/category/the-builders-daily/tbd-policy/" -> "tbd-policy"
                                path_parts = (
                                    href.split("/category/")[-1].rstrip("/").split("/")
                                )
                                if path_parts:
                                    # Last part is usually the most specific category
                                    cat_name = path_parts[-1]
                                    # Clean up category name (remove "tbd-" prefix if present)
                                    if cat_name.startswith("tbd-"):
                                        cat_name = cat_name[4:].title()
                                    elif cat_name:
                                        # Capitalize first letter
                                        cat_name = cat_name.replace("-", " ").title()
                                    if (
                                        cat_name
                                        and cat_name not in breadcrumb_categories
                                        and cat_name not in skip_categories
                                    ):
                                        breadcrumb_categories.append(cat_name)
                            elif (
                                isinstance(text, str)
                                and text
                                and text not in skip_categories
                            ):
                                # Direct category text in breadcrumb
                                if text not in breadcrumb_categories:
                                    breadcrumb_categories.append(text)

                # Use breadcrumb categories if found
                if breadcrumb_categories:
                    categories = breadcrumb_categories

            # FALLBACKS: Only use these if JSON-LD, Meta tags, and Breadcrumbs didn't find anything
            if not categories:
                # Method 4: Header category links (fallback)
                # Look for category links in header: "Housing Market | Mortgage Rates | Real Estate"
                header_links = soup.select("header .text-14.font-acumin a")
                header_categories = []
                for link in header_links:
                    if isinstance(link, Tag):
                        href = link.get("href", "")
                        text = link.get_text(strip=True)
                        header_cat_name: Optional[str] = None

                        # Prefer text over URL extraction (text is the actual display name)
                        if (
                            isinstance(text, str)
                            and text
                            and text not in skip_categories
                        ):
                            header_cat_name = text
                        elif isinstance(href, str) and "/category/" in href:
                            # Fallback to URL extraction if no text
                            path_parts = (
                                href.split("/category/")[-1].rstrip("/").split("/")
                            )
                            if path_parts:
                                header_cat_name = path_parts[-1]
                                if header_cat_name and header_cat_name.startswith(
                                    "tbd-"
                                ):
                                    header_cat_name = header_cat_name[4:].title()
                                elif header_cat_name:
                                    header_cat_name = header_cat_name.replace(
                                        "-", " "
                                    ).title()

                        if (
                            header_cat_name
                            and header_cat_name not in header_categories
                            and header_cat_name not in skip_categories
                        ):
                            header_categories.append(header_cat_name)

                if header_categories:
                    categories = header_categories

            if not categories:
                # Method 5: Extract from body/article class attributes (fallback for old articles)
                # Look for classes like "category-contributors", "category-mortgage", etc.
                body_categories = []
                body_elem = (
                    soup.find("body")
                    or soup.find("article")
                    or soup.find("div", class_=re.compile("post-"))
                )
                if body_elem and isinstance(body_elem, Tag):
                    # Get all classes from body/article element
                    all_classes = body_elem.get("class", [])
                    if not isinstance(all_classes, list):
                        all_classes = [all_classes] if all_classes else []

                    for class_name in all_classes:
                        if isinstance(class_name, str) and class_name.startswith(
                            "category-"
                        ):
                            # Extract category name from class (e.g., "category-mortgage" -> "Mortgage")
                            cat_name = (
                                class_name.replace("category-", "")
                                .replace("-", " ")
                                .title()
                            )
                            # Handle special prefixes
                            if cat_name.startswith("Tbd "):
                                cat_name = cat_name[4:]  # Remove "Tbd " prefix
                            if (
                                cat_name
                                and cat_name not in body_categories
                                and cat_name not in skip_categories
                            ):
                                body_categories.append(cat_name)

                if body_categories:
                    categories = body_categories

            if not categories:
                # Method 6: URL path (last resort fallback)
                parsed_url = urlparse(url)
                path_parts = parsed_url.path.split("/")
                if "category" in path_parts:
                    cat_index = path_parts.index("category")
                    if cat_index + 1 < len(path_parts):
                        cat_name = path_parts[cat_index + 1]
                        if (
                            cat_name
                            and cat_name not in categories
                            and cat_name not in skip_categories
                        ):
                            # Format category name
                            cat_name = cat_name.replace("-", " ").title()
                            categories.append(cat_name)

            # Determine primary and secondary categories
            if categories:
                # First category is primary, rest are secondary
                primary_category = categories[0]
                secondary_categories = categories[1:] if len(categories) > 1 else []

            # Legacy category field (for backward compatibility)
            category = primary_category

            # ===== ARTICLE SUMMARY EXTRACTION =====
            article_summary = None
            # Look for article summary section
            summary_section = (
                soup.select_one(".pb-6.mb-10.border-b p")
                or soup.select_one("div.article-body .pb-6 p")
                or soup.find("h2", string=re.compile("Article Summary", re.I))
            )
            if summary_section and isinstance(summary_section, Tag):
                # If we found the h2, get the next p tag
                if summary_section.name == "h2":
                    next_p = summary_section.find_next_sibling("p")
                    if next_p and isinstance(next_p, Tag):
                        summary_text = next_p.get_text(strip=True)
                        # Remove "AI Summary" suffix if present
                        summary_text = re.sub(
                            r"\s*AI Summary\s*$", "", summary_text, flags=re.I
                        )
                        if summary_text:
                            article_summary = summary_text
                else:
                    # Direct p tag found
                    summary_text = summary_section.get_text(strip=True)
                    # Remove "AI Summary" suffix if present
                    summary_text = re.sub(
                        r"\s*AI Summary\s*$", "", summary_text, flags=re.I
                    )
                    if summary_text:
                        article_summary = summary_text

            # Fallback: Try meta description
            if not article_summary:
                meta_desc = soup.find("meta", attrs={"name": "description"})
                if meta_desc and isinstance(meta_desc, Tag):
                    desc_content = meta_desc.get("content", "")
                    if isinstance(desc_content, str) and desc_content:
                        article_summary = desc_content.strip()

            # ===== CONTENT EXTRACTION =====
            # Extract full article content including membership-gated content
            content = ""
            content_paragraphs = []

            # Primary: entry-content div
            content_elem = (
                soup.select_one("div.entry-content")
                or soup.select_one("article .entry-content")
                or soup.select_one("div.article-body .entry-content")
                or soup.find("article")
            )

            if content_elem and isinstance(content_elem, Tag):
                # Remove unwanted elements
                for unwanted in content_elem.find_all(
                    [
                        "script",
                        "style",
                        "nav",
                        "aside",
                        "div.jp-relatedposts",
                        "div.post-tag-list",
                        "div#comments",
                        "div.comments-area",
                        "div.how-share",
                        "div.sharedaddy",
                    ]
                ):
                    if isinstance(unwanted, Tag):
                        unwanted.decompose()

                # Extract all paragraphs, preserving structure
                paragraphs = content_elem.find_all("p")
                for p in paragraphs:
                    if isinstance(p, Tag):
                        # Skip empty paragraphs
                        text = p.get_text(strip=True)
                        if text and len(text) > 10:  # Minimum length threshold
                            content_paragraphs.append(text)

                # Also check for membership-gated content
                membership_content = content_elem.select_one("div#membership-content")
                if membership_content and isinstance(membership_content, Tag):
                    membership_paragraphs = membership_content.find_all("p")
                    for p in membership_paragraphs:
                        if isinstance(p, Tag):
                            text = p.get_text(strip=True)
                            if text and len(text) > 10:
                                # Avoid duplicates
                                if text not in content_paragraphs:
                                    content_paragraphs.append(text)

                # If no paragraphs found, try getting all text
                if not content_paragraphs:
                    full_text = content_elem.get_text(separator="\n\n", strip=True)
                    if full_text:
                        # Split by double newlines to create paragraphs
                        content_paragraphs = [
                            p.strip()
                            for p in full_text.split("\n\n")
                            if p.strip() and len(p.strip()) > 10
                        ]

                # Join paragraphs
                content = "\n\n".join(content_paragraphs)

            if not content or len(content.strip()) < 50:
                logger.warning("No content extracted for URL: %s", url)
            else:
                logger.debug(
                    "Extracted content for URL: %s (length: %d, paragraphs: %d)",
                    url,
                    len(content),
                    len(content_paragraphs),
                )

            # ===== SUMMARY/EXCERPT EXTRACTION =====
            # Use the article_summary we extracted earlier, or fallback to other sources
            summary: Optional[str] = article_summary

            # Fallback to meta description if article_summary not found
            if not summary:
                summary_elem = soup.find("meta", attrs={"name": "description"})
                if summary_elem and isinstance(summary_elem, Tag):
                    content_val = summary_elem.get("content", "")
                    if isinstance(content_val, str):
                        summary = content_val.strip()

            # Fallback to og:description
            if not summary:
                og_desc = soup.find("meta", property="og:description")
                if og_desc and isinstance(og_desc, Tag):
                    content_val = og_desc.get("content", "")
                    if isinstance(content_val, str):
                        summary = content_val.strip()

            # Fallback to first paragraph of content
            if not summary and content_paragraphs:
                summary = content_paragraphs[0][:500]  # Limit length

            # ===== TAGS EXTRACTION =====
            tags = []

            # Method 1: Post tag list section
            tag_list = soup.select_one("div.post-tag-list ul")
            if tag_list:
                tag_links = tag_list.find_all("a")
                for link in tag_links:
                    if isinstance(link, Tag):
                        tag_text = link.get_text(strip=True)
                        if tag_text and tag_text not in tags:
                            tags.append(tag_text)

            # Method 2: JSON-LD keywords
            if not tags:
                json_ld = soup.find(
                    "script", type="application/ld+json", class_="yoast-schema-graph"
                )
                if json_ld and isinstance(json_ld, Tag) and json_ld.string:
                    try:
                        json_str = (
                            json_ld.string
                            if isinstance(json_ld.string, str)
                            else str(json_ld.string)
                        )
                        data = json.loads(json_str)
                        if isinstance(data, dict) and "@graph" in data:
                            for item in data["@graph"]:
                                if (
                                    item.get("@type") == "Article"
                                    and "keywords" in item
                                ):
                                    keywords = item["keywords"]
                                    if isinstance(keywords, list):
                                        tags.extend(
                                            [
                                                k
                                                for k in keywords
                                                if isinstance(k, str)
                                                and k
                                                and k not in tags
                                            ]
                                        )
                                    elif isinstance(keywords, str):
                                        # Comma-separated keywords
                                        for keyword in keywords.split(","):
                                            keyword = keyword.strip()
                                            if keyword and keyword not in tags:
                                                tags.append(keyword)
                                    break
                    except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
                        pass

            # Method 3: Meta keywords
            if not tags:
                meta_keywords = soup.find("meta", attrs={"name": "keywords"})
                if meta_keywords and isinstance(meta_keywords, Tag):
                    keywords_str = meta_keywords.get("content", "")
                    if isinstance(keywords_str, str) and keywords_str:
                        for keyword in keywords_str.split(","):
                            keyword = keyword.strip()
                            if keyword and keyword not in tags:
                                tags.append(keyword)

            # Method 4: Links with /tag/ in href
            if not tags:
                tag_links = soup.find_all("a", href=re.compile(r"/tag/"))
                for link in tag_links:
                    if isinstance(link, Tag):
                        tag_text = link.get_text(strip=True)
                        if tag_text and tag_text not in tags:
                            tags.append(tag_text)

            # ===== BUILD METADATA =====
            metadata = {
                "author_name": author_name,
                "author_link": author_link,
                "author_bio": author_bio,
                "author_role": author_role,
                "author_image_url": author_image_url,
                "primary_category": primary_category,
                "secondary_categories": secondary_categories,
                "all_categories": categories,
                "content_paragraph_count": len(content_paragraphs),
                "article_summary": article_summary,
            }

            return ScraperResult(
                url=url,
                title=title,
                content=content,
                excerpt=summary,
                author=author,
                publication_date=publication_date,
                category=category,
                tags=tags,
                metadata=metadata,
                success=True,
            )
        except (ValueError, AttributeError, KeyError, TypeError) as e:
            logger.error(
                "Error extracting data from %s: %s", url, str(e), exc_info=True
            )
            return ScraperResult(
                url=url,
                success=False,
                error=f"Extraction error: {str(e)}",
            )
        except Exception as e:  # pylint: disable=broad-exception-caught
            # Catch-all for unexpected errors during extraction
            # (e.g., memory errors, system errors)
            logger.error(
                "Unexpected error extracting data from %s: %s",
                url,
                str(e),
                exc_info=True,
            )
            return ScraperResult(
                url=url,
                success=False,
                error=f"Extraction error: {str(e)}",
            )

    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        """Scrape multiple URLs"""
        delay = settings.get_scraper_delay("housingwire")
        results = []
        total = len(urls)

        logger.info(
            f"Starting to scrape batch of {total} URLs (delay: {delay}s between requests)"
        )

        for idx, url in enumerate(urls, 1):
            logger.debug(f"Scraping URL {idx}/{total}: {url[:80]}...")
            try:
                result = self.scrape_url(url)
                results.append(result)
                if result.success:
                    logger.debug(f"✓ Successfully scraped URL {idx}/{total}")
                else:
                    logger.warning(
                        f"✗ Failed to scrape URL {idx}/{total}: {result.error}"
                    )
            except Exception as e:
                logger.error(
                    f"✗ Exception scraping URL {idx}/{total}: {e}", exc_info=True
                )
                results.append(ScraperResult(url=url, success=False, error=str(e)))

            # Sleep between requests (except for last one)
            if idx < total:
                time.sleep(delay)

        success_count = len([r for r in results if r.success])
        failed_count = len([r for r in results if not r.success])
        logger.info(
            f"Batch scraping completed: {success_count} succeeded, {failed_count} failed out of {total}"
        )
        return results
