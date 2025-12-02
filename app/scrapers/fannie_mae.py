"""
Native Fannie Mae scraper implementation
Uses unified database connection and saves to scraper-specific tables
Converts async operations to work with SQLAlchemy
"""

import asyncio
import aiohttp
import aiofiles
import time
import xml.etree.ElementTree as ET
import re
from typing import List, Dict, Any, Optional
from datetime import datetime
from urllib.parse import urljoin, urlparse
import os
import logging
from email.utils import parsedate_to_datetime
import dateutil.parser
from decimal import Decimal

from bs4 import BeautifulSoup

from app.scrapers.base import BaseScraper, ScraperResult
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging_config import get_logger
from app.core.error_handling import (
    HTTP403Error,  # pyright: ignore[reportUnusedImport]
    DNSError,
    exponential_backoff,
    handle_403_with_backoff,
    handle_dns_error,
)
from app.models.scraper_specific import (
    FannieMaeSitemapUrl,
    FannieMaePage,
    FannieMaeDownloadedFile,
)
import uuid

# Use scraper-specific logger for better debugging
logger = get_logger("app.scrapers.fannie_mae")

# On Windows, use SelectorEventLoop instead of ProactorEventLoop to avoid socket cleanup issues
# when mixing async and sync code (e.g., in RQ workers)
import sys
if sys.platform == 'win32':
    try:
        # Set event loop policy to use SelectorEventLoop on Windows
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except AttributeError:
        # WindowsSelectorEventLoopPolicy may not be available in older Python versions
        # In that case, we'll handle it in _get_event_loop()
        pass


class FannieMaeScraper(BaseScraper):
    """Native Fannie Mae scraper using unified database"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = self.config.get("base_url", "https://www.fanniemae.com")
        self.downloads_dir = settings.FANNIE_MAE_DOWNLOADS_DIR
        self.download_files = self.config.get("download_files", True)
        self.session: Optional[aiohttp.ClientSession] = None
        self._urls_cache = None
        self._loop = None
        self._semaphore = None

        # Ensure downloads directory exists
        if self.download_files:
            os.makedirs(self.downloads_dir, exist_ok=True)

        # URL filtering configuration
        self.problematic_url_patterns = self.config.get(
            "problematic_url_patterns",
            [
                "/media/document/pdf/safety-and-emergency-preparedness",
                "/media/document/pdf/horizon-daas/",
                "/media/document/pdf/optimal-internet-speed",
                "/media/document/pdf/connect-desk-monitors",
                "/media/document/pdf/common-daas-performance-issues",
                "/media/document/pdf/daas-new-hire-guide",
                "/welcome-rtc",
                "/media/document/pdf/freespace-teams-app-guide-desktop",
                "/media/document/pdf/welcome-office-network",
                "/media/document/pdf/new-phone-same-number-different-carrier",
                "/media/document/pdf/hardware-and-os",
                "/media/document/pdf/ricoh-print-driver-and-plotter-printing",
                "/media/document/pdf/new-phone-different-number-same-carrier",
                "/media/document/pdf/new-phone-same-number-same-carrier",
                "/media/document/pdf/welcome-office-personal-devices",
                "/horizon-daas",
                "/media/document/pdf/welcome-office-conference-rooms",
                "/media/document/pdf/additional-set",
                "/media/document/pdf/mail-services-and-multifunction-devices",
                "/media/document/pdf/day-one-certainity-faqspdf",
            ],
        )

        # External domains that are known to have connectivity issues
        self.problematic_external_domains = self.config.get(
            "problematic_external_domains",
            [
                "www.duvalidationcenter.com",
                "duvalidationcenter.com",
            ],
        )

        # Filter external domains (only scrape same domain)
        self.filter_external_domains = self.config.get("filter_external_domains", True)

    def get_name(self) -> str:
        """Get scraper name"""
        return "fannie_mae"

    def _get_event_loop(self):
        """Get or create event loop - use SelectorEventLoop on Windows to avoid socket issues"""
        import sys
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                raise RuntimeError("Loop is closed")
        except RuntimeError:
            # On Windows, use SelectorEventLoop instead of ProactorEventLoop
            # to avoid socket cleanup issues when mixing async/sync code
            if sys.platform == 'win32':
                loop = asyncio.SelectorEventLoop()
            else:
                loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop

    async def _initialize_session(self):
        """Initialize aiohttp session"""
        if not self.session:
            connector = aiohttp.TCPConnector(limit=100, limit_per_host=30)
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            }
            self.session = aiohttp.ClientSession(
                connector=connector,
                timeout=timeout,
                headers=headers,
            )
            # Create semaphore for rate limiting
            max_concurrent = self.config.get("max_concurrent_requests", 5)
            self._semaphore = asyncio.Semaphore(max_concurrent)

    async def _close_session(self):
        """Close aiohttp session"""
        if self.session:
            await self.session.close()
            self.session = None

    def cleanup(self):
        """Synchronously cleanup resources - should be called when done with scraper"""
        if self.session and not self.session.closed:
            try:
                loop = self._get_event_loop()
                if loop and not loop.is_closed():
                    if loop.is_running():
                        # If loop is running, we can't use run_until_complete
                        # Try to close connector directly instead
                        if hasattr(self.session, 'connector') and self.session.connector:
                            if not self.session.connector.closed:
                                self.session.connector.close()
                        self.session = None
                    else:
                        # If loop is not running, we can use run_until_complete
                        # Suppress Windows-specific asyncio warnings and socket errors
                        import warnings
                        import sys
                        with warnings.catch_warnings():
                            warnings.filterwarnings("ignore", category=RuntimeWarning)
                            try:
                                # Close session properly
                                loop.run_until_complete(self._close_session())
                                # Give the loop a moment to clean up
                                if sys.platform == 'win32':
                                    # On Windows, wait a bit for cleanup to complete
                                    import time
                                    time.sleep(0.1)
                            except (RuntimeError, OSError) as e:
                                # Windows-specific: suppress socket errors during cleanup
                                if "WinError 10038" not in str(e) and "not a socket" not in str(e):
                                    logger.debug(f"Cleanup warning: {e}")
                                # Try to close connector directly as fallback
                                if self.session and hasattr(self.session, 'connector') and self.session.connector:
                                    try:
                                        if not self.session.connector.closed:
                                            self.session.connector.close()
                                    except Exception:
                                        pass
                                self.session = None
                else:
                    # No valid loop, try to close connector directly
                    if hasattr(self.session, 'connector') and self.session.connector:
                        if not self.session.connector.closed:
                            self.session.connector.close()
                    self.session = None
            except (RuntimeError, AttributeError, OSError, Exception) as e:
                # If async cleanup fails, try to close connector directly
                # Suppress Windows-specific socket errors
                if "WinError 10038" not in str(e) and "not a socket" not in str(e):
                    logger.debug(f"Cleanup warning: {e}")
                try:
                    if self.session and hasattr(self.session, 'connector') and self.session.connector:
                        if not self.session.connector.closed:
                            self.session.connector.close()
                except Exception:
                    pass
                self.session = None

    def get_initial_urls(self) -> List[str]:
        """Get initial URLs from sitemap, filtered to exclude already-scraped URLs"""
        if self._urls_cache:
            return self._filter_already_scraped(self._urls_cache)

        logger.info("Fetching URLs from Fannie Mae sitemap...")
        loop = self._get_event_loop()
        try:
            urls = loop.run_until_complete(self._fetch_urls_from_sitemap())
            self._urls_cache = urls

            # Filter out already-scraped URLs
            new_urls = self._filter_already_scraped(urls)
            logger.info(
                f"Found {len(urls)} URLs from sitemap, {len(new_urls)} new URLs to scrape"
            )
            return new_urls
        except Exception as e:
            logger.error(f"Error fetching URLs from sitemap: {e}")
            raise
        finally:
            # On Windows, ensure proper cleanup of event loop
            import sys
            if sys.platform == 'win32' and loop and not loop.is_closed():
                try:
                    # Cancel any pending tasks
                    pending = asyncio.all_tasks(loop)
                    for task in pending:
                        task.cancel()
                    # Give tasks a moment to cancel
                    if pending:
                        loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                except Exception:
                    pass

    async def _fetch_urls_from_sitemap(self) -> List[str]:
        """Fetch URLs from Fannie Mae sitemap and store in database"""
        await self._initialize_session()
        all_urls_data = []
        sitemap_files = []
        sitemap_index_url = f"{self.base_url}/sitemap.xml"

        try:
            # Fetch main sitemap index
            logger.info(f"Fetching sitemap index: {sitemap_index_url}")

            async with self.session.get(sitemap_index_url) as response:
                if response.status == 200:
                    # Handle encoding - read bytes first, then decode with error handling
                    # Read as bytes first
                    content_bytes = await response.read()
                    # Try to detect encoding from response headers
                    encoding = response.charset or 'utf-8'
                    try:
                        content = content_bytes.decode(encoding, errors='strict')
                    except (UnicodeDecodeError, UnicodeError):
                        # If detected encoding fails, try UTF-8 with error replacement
                        try:
                            content = content_bytes.decode('utf-8', errors='replace')
                        except Exception:
                            # Final fallback to latin-1 which can decode any byte
                            content = content_bytes.decode('latin-1', errors='replace')
                    root = ET.fromstring(content)

                    # Handle sitemap index - collect sitemap files
                    for sitemap in root.findall(
                        ".//{http://www.sitemaps.org/schemas/sitemap/0.9}sitemap"
                    ):
                        loc = sitemap.find(
                            "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
                        )
                        if loc is not None and loc.text:
                            sitemap_files.append(loc.text)

                    # Handle individual URLs in main sitemap
                    for url in root.findall(
                        ".//{http://www.sitemaps.org/schemas/sitemap/0.9}url"
                    ):
                        loc = url.find(
                            "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
                        )
                        lastmod = url.find(
                            "{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod"
                        )
                        changefreq = url.find(
                            "{http://www.sitemaps.org/schemas/sitemap/0.9}changefreq"
                        )
                        priority = url.find(
                            "{http://www.sitemaps.org/schemas/sitemap/0.9}priority"
                        )

                        if loc is not None and loc.text:
                            lastmod_text = (
                                lastmod.text
                                if lastmod is not None and lastmod.text
                                else None
                            )
                            changefreq_text = (
                                changefreq.text
                                if changefreq is not None and changefreq.text
                                else None
                            )
                            priority_val = (
                                float(priority.text)
                                if priority is not None and priority.text
                                else None
                            )
                            all_urls_data.append(
                                (
                                    loc.text,
                                    sitemap_index_url,
                                    lastmod_text,
                                    changefreq_text,
                                    priority_val,
                                )
                            )

                    logger.info(
                        f"Found {len(sitemap_files)} sitemap files and {len(all_urls_data)} URLs in main sitemap"
                    )
        except Exception as e:
            logger.warning(f"Error fetching sitemap index: {e}")

        # Fetch URLs from each sitemap file
        for sitemap_url in sitemap_files:
            try:
                logger.info(f"Fetching sitemap: {sitemap_url}")
                async with self.session.get(sitemap_url) as response:
                    if response.status == 200:
                        # Handle encoding - read bytes first, then decode with error handling
                        # Read as bytes first
                        content_bytes = await response.read()
                        # Try to detect encoding from response headers
                        encoding = response.charset or 'utf-8'
                        try:
                            content = content_bytes.decode(encoding, errors='strict')
                        except (UnicodeDecodeError, UnicodeError):
                            # If detected encoding fails, try UTF-8 with error replacement
                            try:
                                content = content_bytes.decode('utf-8', errors='replace')
                            except Exception:
                                # Final fallback to latin-1 which can decode any byte
                                content = content_bytes.decode('latin-1', errors='replace')
                        root = ET.fromstring(content)
                        for url in root.findall(
                            ".//{http://www.sitemaps.org/schemas/sitemap/0.9}url"
                        ):
                            loc = url.find(
                                "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
                            )
                            lastmod = url.find(
                                "{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod"
                            )
                            changefreq = url.find(
                                "{http://www.sitemaps.org/schemas/sitemap/0.9}changefreq"
                            )
                            priority = url.find(
                                "{http://www.sitemaps.org/schemas/sitemap/0.9}priority"
                            )

                            if loc is not None and loc.text:
                                lastmod_text = (
                                    lastmod.text
                                    if lastmod is not None and lastmod.text
                                    else None
                                )
                                changefreq_text = (
                                    changefreq.text
                                    if changefreq is not None and changefreq.text
                                    else None
                                )
                                priority_val = (
                                    float(priority.text)
                                    if priority is not None and priority.text
                                    else None
                                )
                                all_urls_data.append(
                                    (
                                        loc.text,
                                        sitemap_url,
                                        lastmod_text,
                                        changefreq_text,
                                        priority_val,
                                    )
                                )
                        logger.info(f"Fetched URLs from {sitemap_url}")
            except Exception as e:
                logger.error(f"Error fetching sitemap {sitemap_url}: {e}")

        # Store URLs in database
        db = SessionLocal()
        try:
            stored_count = 0
            for (
                page_url,
                sitemap_url,
                lastmod,
                changefreq,
                priority_val,
            ) in all_urls_data:
                try:
                    # Check if already exists
                    existing = (
                        db.query(FannieMaeSitemapUrl)
                        .filter(FannieMaeSitemapUrl.page_url == page_url)
                        .first()
                    )

                    if not existing:
                        lastmod_dt = None
                        if lastmod:
                            try:
                                lastmod_dt = dateutil.parser.parse(lastmod)
                            except:
                                pass

                        priority_decimal = None
                        if priority_val is not None:
                            try:
                                priority_decimal = Decimal(str(priority_val))
                            except (ValueError, TypeError):
                                priority_decimal = None

                        sitemap_entry = FannieMaeSitemapUrl(
                            id=str(uuid.uuid4()),
                            sitemap_url=sitemap_url,
                            page_url=page_url,
                            last_modified=lastmod_dt,
                            change_frequency=changefreq,
                            priority=priority_decimal,
                        )
                        db.add(sitemap_entry)
                        stored_count += 1
                except Exception as e:
                    logger.warning(f"Error storing sitemap URL {page_url}: {e}")
                    db.rollback()
                    continue

            db.commit()
            logger.info(f"Stored {stored_count} new sitemap URLs in database")

            # Get all URLs from database (including previously stored ones)
            all_stored_urls = db.query(FannieMaeSitemapUrl.page_url).all()
            unique_urls = [url[0] for url in all_stored_urls]

            logger.info(f"Total URLs in database: {len(unique_urls)}")
            return unique_urls
        finally:
            db.close()

    def _should_skip_url(self, url: str) -> bool:
        """Check if URL should be skipped based on known problematic patterns"""
        # Check problematic URL patterns
        for pattern in self.problematic_url_patterns:
            if pattern in url:
                logger.debug(
                    f"Skipping known problematic URL pattern: {url} (matches: {pattern})"
                )
                return True

        # Check if URL points to a problematic external domain
        parsed_url = urlparse(url)
        if parsed_url.netloc in self.problematic_external_domains:
            logger.debug(f"Skipping URL with problematic external domain: {url}")
            return True

        # Filter external domains if enabled
        if self.filter_external_domains:
            base_domain = urlparse(self.base_url).netloc
            if parsed_url.netloc and parsed_url.netloc != base_domain:
                logger.debug(
                    f"Skipping external domain URL: {url} (base: {base_domain})"
                )
                return True

        return False

    def _filter_already_scraped(self, urls: List[str]) -> List[str]:
        """Filter out URLs that have already been scraped and problematic URLs"""
        db = SessionLocal()
        try:
            # Get all already-scraped URLs
            scraped_urls = set(url[0] for url in db.query(FannieMaePage.url).all())

            # Filter out already-scraped URLs and problematic URLs
            new_urls = []
            skipped_count = 0
            for url in urls:
                if url in scraped_urls:
                    continue
                if self._should_skip_url(url):
                    skipped_count += 1
                    continue
                new_urls.append(url)

            logger.info(
                f"Filtered {len(urls)} URLs: {len(new_urls)} new, "
                f"{len(scraped_urls)} already scraped, {skipped_count} skipped (problematic)"
            )
            return new_urls
        finally:
            db.close()

    def scrape_url(self, url: str) -> ScraperResult:
        """Scrape a single URL"""
        loop = self._get_event_loop()
        try:
            return loop.run_until_complete(self._scrape_url_async(url))
        except Exception as e:
            logger.error(f"Error scraping URL {url}: {e}")
            raise

    async def _scrape_url_async(self, url: str) -> ScraperResult:
        """Async scrape a single URL"""
        await self._initialize_session()

        if not self._semaphore:
            max_concurrent = self.config.get("max_concurrent_requests", 5)
            self._semaphore = asyncio.Semaphore(max_concurrent)

        async with self._semaphore:
            max_retries = self.config.get("max_retries", 3)
            last_403_url = None

            for attempt in range(max_retries):
                try:
                    async with self.session.get(url, allow_redirects=True) as response:
                        if response.status == 200:
                            # Reset 403 tracking on success
                            last_403_url = None
                            # Check if binary file BEFORE attempting HTML parsing
                            is_binary = self._is_downloadable_file(url)

                            if is_binary:
                                # Handle binary files - download if enabled
                                file_type = self._get_file_type(url)

                                # Download file if enabled
                                local_file_path = None
                                if self.download_files:
                                    local_file_path = await self._download_file(url)

                                content_text = f"[Binary file - {file_type.upper()}]"
                                if local_file_path:
                                    content_text += (
                                        f" - Downloaded to: {local_file_path}"
                                    )

                                # Extract basic info from URL
                                url_path = urlparse(url).path
                                filename = url_path.split("/")[-1] if url_path else url
                                # Clean up filename for title
                                title = (
                                    filename.replace(".pdf", "")
                                    .replace("-", " ")
                                    .replace("_", " ")
                                    .title()
                                )

                                logger.debug(
                                    "Handling binary file: %s (type: %s, downloaded: %s)",
                                    url,
                                    file_type,
                                    local_file_path is not None,
                                )

                                return ScraperResult(
                                    url=url,
                                    title=title,
                                    content=content_text,
                                    excerpt=None,
                                    author=None,
                                    publication_date=None,
                                    category=None,
                                    tags=[],
                                    metadata={
                                        "page_type": "data",
                                        "section": "general",
                                        "file_type": file_type,
                                        "is_binary": True,
                                        "local_file_path": local_file_path,
                                        "status_code": response.status,
                                        "images": [],
                                        "links": [],
                                        "documents": [],
                                    },
                                    success=True,
                                )
                            else:
                                # Handle HTML pages - extract content normally
                                # Read bytes first, then decode with robust error handling
                                # This approach allows us to handle encoding issues gracefully
                                try:
                                    content_bytes = await response.read()
                                    
                                    # Try to use response.text() encoding detection if available
                                    # Otherwise, try multiple encoding strategies
                                    encoding = response.charset or 'utf-8'
                                    
                                    # Try decoding with detected encoding first
                                    try:
                                        content = content_bytes.decode(encoding, errors='strict')
                                    except (UnicodeDecodeError, UnicodeError, LookupError):
                                        # If detected encoding fails, try UTF-8 with error replacement
                                        try:
                                            content = content_bytes.decode('utf-8', errors='replace')
                                            logger.debug(f"Used UTF-8 with error replacement for {url}")
                                        except Exception:
                                            # Final fallback to latin-1 which can decode any byte
                                            content = content_bytes.decode('latin-1', errors='replace')
                                            logger.debug(f"Used latin-1 fallback for {url}")
                                except Exception as e:
                                    logger.error(f"Failed to read/decode content for {url}: {e}")
                                    return ScraperResult(
                                        url=url,
                                        success=False,
                                        error=f"Encoding error: {str(e)}",
                                    )

                                # Extract page data with error handling
                                try:
                                    page_data = self._extract_page_info(url, content)
                                    useful_content = (
                                        page_data.get("useful_content")
                                        or page_data.get("content")
                                        or ""
                                    )

                                    # Log content extraction results
                                    if (
                                        not useful_content
                                        or len(useful_content.strip()) == 0
                                    ):
                                        logger.warning(
                                            "No content extracted for URL: %s", url
                                        )
                                    elif len(useful_content.strip()) < 50:
                                        logger.warning(
                                            "Content too short for URL: %s (length: %d)",
                                            url,
                                            len(useful_content),
                                        )
                                    else:
                                        logger.debug(
                                            "Extracted content for URL: %s (length: %d)",
                                            url,
                                            len(useful_content),
                                        )

                                    return ScraperResult(
                                        url=url,
                                        title=page_data.get("title"),
                                        content=useful_content,
                                        excerpt=page_data.get("meta_description"),
                                        author=page_data.get("author"),
                                        publication_date=page_data.get("publish_date"),
                                        category=page_data.get("category"),
                                        tags=page_data.get("tags", []),
                                        metadata={
                                            "page_type": page_data.get("page_type"),
                                            "section": page_data.get("section"),
                                            "images": page_data.get("images", []),
                                            "links": page_data.get("links", []),
                                            "documents": page_data.get("documents", []),
                                            "status_code": response.status,
                                        },
                                        success=True,
                                    )
                                except (UnicodeDecodeError, UnicodeError, LookupError) as e:
                                    logger.error(f"Encoding error during content extraction for {url}: {e}")
                                    return ScraperResult(
                                        url=url,
                                        success=False,
                                        error=f"Encoding error during content extraction: {str(e)}",
                                    )
                        elif response.status == 403:
                            # Special handling for 403 errors with exponential backoff
                            last_403_url = url
                            if attempt < max_retries - 1:
                                # Exponential backoff: 2, 4, 8 seconds (capped at 600s)
                                wait_time = min(2**attempt, 600)
                                logger.warning(
                                    f"HTTP 403 error for {url} (attempt {attempt + 1}/{max_retries}). "
                                    f"Retrying in {wait_time}s with exponential backoff..."
                                )
                                await asyncio.sleep(wait_time)
                                continue
                            else:
                                logger.error(
                                    f"HTTP 403 - Access forbidden after {max_retries} attempts for {url}"
                                )
                                return ScraperResult(
                                    url=url,
                                    success=False,
                                    error=f"HTTP 403 - Access forbidden after {max_retries} attempts",
                                )
                        else:
                            return ScraperResult(
                                url=url,
                                success=False,
                                error=f"HTTP {response.status}",
                            )

                except (aiohttp.ClientConnectorError, aiohttp.ClientOSError) as e:
                    # DNS or connection errors
                    if "Name or service not known" in str(
                        e
                    ) or "nodename nor servname" in str(e):
                        # DNS error - use longer delay
                        if attempt < max_retries - 1:
                            wait_time = min(
                                10 * (2**attempt), 600
                            )  # 10, 20, 40 seconds
                            logger.warning(
                                f"DNS error for {url} (attempt {attempt + 1}/{max_retries}). "
                                f"Retrying in {wait_time}s..."
                            )
                            await asyncio.sleep(wait_time)
                            continue
                        else:
                            logger.error(
                                f"DNS error after {max_retries} attempts for {url}"
                            )
                            return ScraperResult(
                                url=url,
                                success=False,
                                error=f"DNS resolution failed: {str(e)}",
                            )
                    else:
                        # Other connection errors
                        if attempt < max_retries - 1:
                            wait_time = self.config.get("request_delay", 2.0)
                            await asyncio.sleep(wait_time)
                            continue
                        else:
                            return ScraperResult(
                                url=url,
                                success=False,
                                error=f"Connection error: {str(e)}",
                            )
                except asyncio.TimeoutError as e:
                    # Timeout errors
                    if attempt < max_retries - 1:
                        wait_time = self.config.get("request_delay", 2.0)
                        logger.warning(
                            f"Timeout error for {url} (attempt {attempt + 1}/{max_retries}). "
                            f"Retrying in {wait_time}s..."
                        )
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        logger.error(
                            f"Timeout error after {max_retries} attempts for {url}"
                        )
                        return ScraperResult(
                            url=url,
                            success=False,
                            error=f"Request timeout: {str(e)}",
                        )
                except aiohttp.ClientError as e:
                    # Other HTTP client errors
                    if attempt < max_retries - 1:
                        wait_time = self.config.get("request_delay", 2.0)
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        return ScraperResult(
                            url=url,
                            success=False,
                            error=f"HTTP client error: {str(e)}",
                        )
                except Exception as e:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2)
                        continue
                    logger.error(f"Error scraping {url}: {str(e)}")
                    return ScraperResult(url=url, success=False, error=str(e))

        return ScraperResult(url=url, success=False, error="Max retries exceeded")

    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        """Scrape multiple URLs"""
        loop = self._get_event_loop()
        try:
            return loop.run_until_complete(self._scrape_batch_async(urls))
        except Exception as e:
            logger.error(f"Error scraping batch of {len(urls)} URLs: {e}")
            raise

    async def _scrape_batch_async(self, urls: List[str]) -> List[ScraperResult]:
        """Async scrape multiple URLs"""
        await self._initialize_session()
        delay = settings.get_scraper_delay("fannie_mae")

        results = []
        for url in urls:
            result = await self._scrape_url_async(url)
            results.append(result)
            await asyncio.sleep(delay)

        return results

    def _is_downloadable_file(self, url: str) -> bool:
        """Check if URL points to a downloadable file"""
        file_extensions = [
            ".pdf",
            ".doc",
            ".docx",
            ".xls",
            ".xlsx",
            ".ppt",
            ".pptx",
            ".txt",
            ".csv",
        ]
        file_indicators = ["/pdf/", "/document/", "/media/document/"]
        url_lower = url.lower()
        
        # Check if URL ends with file extension
        if any(url_lower.endswith(ext) for ext in file_extensions):
            return True
        
        # Check if URL contains file indicators (like /media/document/pdf/)
        if any(indicator in url_lower for indicator in file_indicators):
            return True
        
        # Check if URL path ends with a filename that looks like a file (has extension-like pattern)
        # This handles cases like: /media/document/pdf/singlefamilytrustagreement2007pdf
        parsed = urlparse(url)
        path = parsed.path.lower()
        # Check if path ends with common file name patterns (even without dot)
        if any(path.endswith(pattern) for pattern in ["pdf", "doc", "xls", "ppt", "txt", "csv"]):
            # Make sure it's not just a word in the middle of the path
            if "/" in path and len(path.split("/")[-1]) > 3:  # Has a filename-like segment
                return True
        
        return False

    def _get_file_type(self, url: str) -> str:
        """Get file type from URL"""
        url_lower = url.lower()
        parsed = urlparse(url)
        path = url_lower
        
        # Check explicit extensions first
        if url_lower.endswith(".pdf"):
            return "pdf"
        elif url_lower.endswith((".doc", ".docx")):
            return "document"
        elif url_lower.endswith((".xls", ".xlsx")):
            return "excel"
        elif url_lower.endswith((".ppt", ".pptx")):
            return "presentation"
        elif url_lower.endswith(".txt"):
            return "text"
        elif url_lower.endswith(".csv"):
            return "csv"
        
        # Check path patterns
        if "/pdf/" in url_lower or path.endswith("pdf"):
            return "pdf"
        elif "/document/" in url_lower or "/media/document/" in url_lower:
            # Try to infer from path - if it contains "pdf" assume PDF
            if "pdf" in path:
                return "pdf"
            return "document"
        
        return "other"

    def _get_download_path(self, url: str, file_type: str) -> str:
        """Generate local download path for file"""
        parsed = urlparse(url)
        filename = os.path.basename(parsed.path)
        
        # Clean up filename - remove query params, handle missing extensions
        if "?" in filename:
            filename = filename.split("?")[0]
        
        # If filename doesn't have an extension, try to add one based on file_type
        if not filename or "." not in filename:
            # Try to extract a meaningful name from the path
            path_parts = [p for p in parsed.path.split("/") if p]
            if path_parts:
                # Use the last part of the path as base name
                base_name = path_parts[-1]
                # Remove any query params
                if "?" in base_name:
                    base_name = base_name.split("?")[0]
                # Clean up the name (remove special chars, limit length)
                base_name = re.sub(r'[^\w\-_\.]', '_', base_name)
                base_name = base_name[:100]  # Limit length
                if base_name:
                    filename = f"{base_name}.{file_type}"
                else:
                    # Generate filename from URL hash
                    filename = f"file_{abs(hash(url)) % 100000}.{file_type}"
            else:
                # Generate filename from URL hash
                filename = f"file_{abs(hash(url)) % 100000}.{file_type}"
        elif not filename.lower().endswith(f".{file_type}"):
            # If filename has extension but it's not the right type, add correct extension
            base_name = os.path.splitext(filename)[0]
            filename = f"{base_name}.{file_type}"

        # Create subdirectory by file type
        type_dir = os.path.join(self.downloads_dir, file_type)
        os.makedirs(type_dir, exist_ok=True)

        # Ensure unique filename
        base_name, ext = os.path.splitext(filename)
        if not ext:
            ext = f".{file_type}"
        counter = 1
        full_path = os.path.join(type_dir, filename)
        while os.path.exists(full_path):
            filename = f"{base_name}_{counter}{ext}"
            full_path = os.path.join(type_dir, filename)
            counter += 1

        return full_path

    async def _is_file_already_downloaded(self, url: str) -> Optional[str]:
        """Check if a file has already been downloaded and return local path if exists"""
        db = SessionLocal()
        try:
            downloaded_file = (
                db.query(FannieMaeDownloadedFile)
                .filter(
                    FannieMaeDownloadedFile.original_url == url,
                    FannieMaeDownloadedFile.download_successful == True,
                )
                .first()
            )

            if downloaded_file:
                # Check if file still exists on disk
                if os.path.exists(downloaded_file.local_file_path):
                    # Update last accessed time
                    downloaded_file.last_accessed = datetime.utcnow()
                    db.commit()
                    logger.debug(
                        f"File already downloaded: {url} -> {downloaded_file.local_file_path}"
                    )
                    return downloaded_file.local_file_path
                else:
                    # File was deleted, mark as unsuccessful
                    downloaded_file.download_successful = False
                    db.commit()
                    logger.warning(
                        f"Downloaded file missing from disk: {downloaded_file.local_file_path}"
                    )

            return None
        finally:
            db.close()

    async def _record_downloaded_file(
        self, url: str, local_path: str, file_type: str, file_size: Optional[int] = None
    ):
        """Record a successfully downloaded file"""
        db = SessionLocal()
        try:
            # Check if record exists
            existing = (
                db.query(FannieMaeDownloadedFile)
                .filter(FannieMaeDownloadedFile.original_url == url)
                .first()
            )

            if existing:
                # Update existing record
                existing.local_file_path = local_path
                existing.file_type = file_type
                existing.file_size = file_size
                existing.download_successful = True
                existing.download_date = datetime.utcnow()
                existing.last_accessed = datetime.utcnow()
            else:
                # Create new record
                downloaded_file = FannieMaeDownloadedFile(
                    id=str(uuid.uuid4()),
                    original_url=url,
                    local_file_path=local_path,
                    file_type=file_type,
                    file_size=file_size,
                    download_successful=True,
                    download_date=datetime.utcnow(),
                    last_accessed=datetime.utcnow(),
                )
                db.add(downloaded_file)

            db.commit()
            logger.info(f"Recorded downloaded file: {url} -> {local_path}")
        except Exception as e:
            logger.error(f"Error recording downloaded file: {e}")
            db.rollback()
        finally:
            db.close()

    async def _download_file(self, url: str) -> Optional[str]:
        """Download file and return local path"""
        if not self.download_files or not self._is_downloadable_file(url):
            return None

        # Check if already downloaded
        existing_path = await self._is_file_already_downloaded(url)
        if existing_path:
            return existing_path

        file_type = self._get_file_type(url)
        local_path = self._get_download_path(url, file_type)

        try:
            if not self.session:
                await self._initialize_session()

            async with self.session.get(url) as response:
                if response.status == 200:
                    # Get file size from content-length header if available
                    file_size = None
                    if "content-length" in response.headers:
                        try:
                            file_size = int(response.headers["content-length"])
                        except ValueError:
                            pass

                    # Download file
                    async with aiofiles.open(local_path, "wb") as f:
                        async for chunk in response.content.iter_chunked(8192):
                            await f.write(chunk)

                    # Get actual file size if not from header
                    if file_size is None:
                        file_size = os.path.getsize(local_path)

                    # Record download
                    await self._record_downloaded_file(
                        url, local_path, file_type, file_size
                    )

                    logger.info(
                        f"Downloaded file: {url} -> {local_path} ({file_size} bytes)"
                    )
                    return local_path
                else:
                    logger.warning(f"Failed to download {url}: HTTP {response.status}")
                    return None
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as e:
            logger.error(f"Error downloading {url}: {e}", exc_info=True)
            # Record failed download attempt
            try:
                db = SessionLocal()
                try:
                    existing = (
                        db.query(FannieMaeDownloadedFile)
                        .filter(FannieMaeDownloadedFile.original_url == url)
                        .first()
                    )
                    if existing:
                        existing.download_successful = False
                    else:
                        failed_file = FannieMaeDownloadedFile(
                            id=str(uuid.uuid4()),
                            original_url=url,
                            local_file_path="",
                            file_type=file_type,
                            download_successful=False,
                            download_date=datetime.utcnow(),
                        )
                        db.add(failed_file)
                    db.commit()
                finally:
                    db.close()
            except Exception as db_error:
                logger.warning(f"Failed to record download error in database: {db_error}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error downloading {url}: {e}", exc_info=True)
            return None

    def _is_xml_content(self, content: str, url: str) -> bool:
        """Check if content is XML based on URL and content analysis"""
        # Check URL patterns that typically contain XML
        xml_url_patterns = [
            "sitemap.xml",
            ".xml",
            "/sitemap/",
            "/feed/",
            "/rss/",
            "/atom/",
        ]

        # Check if URL contains XML indicators
        if any(pattern in url.lower() for pattern in xml_url_patterns):
            return True

        # Check content for XML declaration or root elements
        content_start = content.strip()[:500].lower()
        xml_indicators = [
            "<?xml",
            "<sitemap",
            "<rss",
            "<feed",
            "<urlset",
            "<sitemapindex",
        ]

        return any(indicator in content_start for indicator in xml_indicators)

    def _calculate_content_metrics(self, useful_content: str) -> Dict:
        """Calculate word count and reading time"""
        if not useful_content:
            return {"word_count": 0, "reading_time": 0}

        # Count words (simple whitespace split)
        words = useful_content.split()
        word_count = len(words)

        # Estimate reading time (average 200 words per minute)
        reading_time = max(1, round(word_count / 200))

        return {"word_count": word_count, "reading_time": reading_time}

    def _extract_page_info(self, url: str, content: str) -> Dict[str, Any]:
        """Extract structured information from page content"""
        # Detect if content is XML (sitemap, etc.) and use appropriate parser
        if self._is_xml_content(content, url):
            # For XML content, use lxml parser if available, otherwise suppress warning
            try:
                soup = BeautifulSoup(content, "xml")
            except (ValueError, TypeError):
                # Fallback to html parser with warning suppression
                from bs4 import XMLParsedAsHTMLWarning
                import warnings

                warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
                soup = BeautifulSoup(content, "html.parser")
        else:
            soup = BeautifulSoup(content, "html.parser")

        # Basic page information
        title = soup.find("title")
        title_text = title.get_text().strip() if title else ""

        meta_desc = soup.find("meta", attrs={"name": "description"})
        meta_description = meta_desc.get("content", "") if meta_desc else ""

        meta_keywords = soup.find("meta", attrs={"name": "keywords"})
        meta_keywords_text = meta_keywords.get("content", "") if meta_keywords else ""

        canonical = soup.find("link", attrs={"rel": "canonical"})
        canonical_url = canonical.get("href", "") if canonical else ""

        robots = soup.find("meta", attrs={"name": "robots"})
        robots_meta = robots.get("content", "") if robots else ""

        # Determine page type and section
        page_type = self._determine_page_type(url, title_text, content)
        section = self._determine_section(url)

        # Extract links
        links = self._extract_links(soup, url)

        # Extract images
        images = self._extract_images(soup, url)

        # Extract documents
        documents = self._extract_documents(soup, url)

        # Extract contact information
        contact_info = self._extract_contact_info(soup)

        # Extract forms
        forms = self._extract_forms(soup)

        # Extract news articles
        news_articles = self._extract_news_articles(soup, url)

        # Extract financial data
        financial_data = self._extract_financial_data(soup, url)

        # Extract products/services
        products_services = self._extract_products_services(soup, url)

        # Extract useful content (not full HTML)
        useful_content = ""
        if not self._is_xml_content(content, url):
            useful_content = self._extract_useful_content(soup, url)

        # Extract comprehensive metadata
        metadata = {}
        if not self._is_xml_content(content, url):
            metadata = self._extract_comprehensive_metadata(soup, url, title_text)

        # Calculate content metrics
        content_metrics = self._calculate_content_metrics(useful_content)
        metadata.update(content_metrics)

        # Check if this is a downloadable file
        local_file_path = None
        file_type = None
        if self._is_downloadable_file(url):
            file_type = self._get_file_type(url)

        return {
            "url": url,
            "title": title_text,
            "content": content,
            "useful_content": useful_content,
            "page_type": page_type,
            "section": section,
            "meta_description": meta_description,
            "meta_keywords": meta_keywords_text,
            "canonical_url": canonical_url,
            "robots_meta": robots_meta,
            "content_length": len(content),
            "local_file_path": local_file_path,
            "file_type": file_type,
            "links": links,
            "images": images,
            "documents": documents,
            "contact_info": contact_info,
            "forms": forms,
            "news_articles": news_articles,
            "financial_data": financial_data,
            "products_services": products_services,
            # Comprehensive metadata
            "author": metadata.get("author"),
            "publish_date": metadata.get("publish_date"),
            "modified_date": metadata.get("modified_date"),
            "category": metadata.get("category"),
            "tags": metadata.get("tags", []),
            "language": metadata.get("language", "en"),
            "word_count": metadata.get("word_count", 0),
            "reading_time": metadata.get("reading_time", 0),
            "social_media_links": metadata.get("social_media_links", {}),
            "related_articles": metadata.get("related_articles", []),
            "content_rating": metadata.get("content_rating"),
            "content_source": metadata.get("content_source"),
            "content_license": metadata.get("content_license"),
            "geographic_scope": metadata.get("geographic_scope"),
            "target_audience": metadata.get("target_audience"),
            "content_format": metadata.get("content_format"),
        }

    def _extract_useful_content(self, soup: BeautifulSoup, url: str = None) -> str:
        """Extract useful content from HTML page, focusing on main content"""
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "header", "footer", "aside"]):
            script.decompose()

        # Try to find main content areas
        content_selectors = [
            "main",
            ".main-content",
            ".content",
            ".article-content",
            ".post-content",
            ".entry-content",
            ".news-content",
            ".press-release",
            "article",
            ".article",
        ]

        main_content = None
        for selector in content_selectors:
            main_content = soup.select_one(selector)
            if main_content:
                break

        # If no main content found, use body
        if not main_content:
            main_content = soup.find("body")

        if not main_content:
            return ""

        # Extract text content
        text_content = main_content.get_text(separator="\n", strip=True)

        # Clean up the text
        lines = text_content.split("\n")
        cleaned_lines = []

        for line in lines:
            line = line.strip()
            # Skip empty lines, navigation items, and common non-content elements
            if (
                line
                and len(line) > 10  # Skip very short lines
                and not line.lower().startswith(
                    ("home", "about", "contact", "privacy", "terms")
                )
                and not line.lower().endswith(("cookie", "policy", "sitemap"))
                and "©" not in line
                and "all rights reserved" not in line.lower()
            ):
                cleaned_lines.append(line)

        return "\n".join(cleaned_lines)

    def _extract_comprehensive_metadata(
        self, soup: BeautifulSoup, url: str, title: str
    ) -> Dict[str, Any]:
        """Extract comprehensive metadata from the page"""
        metadata: Dict[str, Any] = {
            "author": None,
            "publish_date": None,
            "modified_date": None,
            "category": None,
            "tags": [],
            "language": "en",
            "word_count": 0,
            "reading_time": 0,
            "social_media_links": {},
            "related_articles": [],
            "content_rating": None,
            "content_source": None,
            "content_license": None,
            "geographic_scope": None,
            "target_audience": None,
            "content_format": None,
        }

        # Extract author information
        author_selectors = [
            'meta[name="author"]',
            'meta[property="article:author"]',
            ".author",
            ".byline",
            ".post-author",
            '[rel="author"]',
            ".article-author",
        ]

        for selector in author_selectors:
            author_elem = soup.select_one(selector)
            if author_elem:
                if author_elem.name == "meta":
                    content = author_elem.get("content", "")
                    metadata["author"] = str(content).strip() if content else ""
                else:
                    metadata["author"] = author_elem.get_text().strip()
                if metadata["author"]:
                    break

        # Extract publication date
        date_selectors = [
            'meta[property="article:published_time"]',
            'meta[name="date"]',
            'meta[name="pubdate"]',
            'meta[property="article:modified_time"]',
            ".publish-date",
            ".post-date",
            ".article-date",
            "time[datetime]",
            ".date",
            # Fannie Mae specific selectors (using deprecated but working selector)
            'div:-soup-contains("September")',
            'div:-soup-contains("January")',
            'div:-soup-contains("February")',
            'div:-soup-contains("March")',
            'div:-soup-contains("April")',
            'div:-soup-contains("May")',
            'div:-soup-contains("June")',
            'div:-soup-contains("July")',
            'div:-soup-contains("August")',
            'div:-soup-contains("October")',
            'div:-soup-contains("November")',
            'div:-soup-contains("December")',
        ]

        for selector in date_selectors:
            date_elem = soup.select_one(selector)
            if date_elem:
                date_value = None
                if date_elem.name == "meta":
                    content = date_elem.get("content", "")
                    date_value = str(content).strip() if content else ""
                elif date_elem.get("datetime"):
                    datetime_attr = date_elem.get("datetime")
                    date_value = str(datetime_attr).strip() if datetime_attr else ""
                else:
                    date_value = date_elem.get_text().strip()

                if date_value:
                    try:
                        # Try to parse the date
                        parsed_date = dateutil.parser.parse(date_value)
                        if "published" in selector or "pubdate" in selector:
                            metadata["publish_date"] = parsed_date
                        else:
                            metadata["modified_date"] = parsed_date
                    except (ValueError, TypeError):
                        pass
                break

        # If no date found with selectors, try to find date patterns in text
        if not metadata["publish_date"] and not metadata["modified_date"]:
            # Look for date patterns in the page text
            date_patterns = [
                r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}",
                r"\d{1,2}/\d{1,2}/\d{4}",
                r"\d{4}-\d{2}-\d{2}",
            ]

            page_text = soup.get_text()
            for pattern in date_patterns:
                matches = re.findall(pattern, page_text)
                if matches:
                    try:
                        parsed_date = dateutil.parser.parse(matches[0])
                        metadata["publish_date"] = parsed_date
                        break
                    except (ValueError, TypeError):
                        pass

        # Extract category
        category_selectors = [
            'meta[property="article:section"]',
            ".category",
            ".post-category",
            ".article-category",
            ".breadcrumb a:last-child",
            ".section",
        ]

        for selector in category_selectors:
            cat_elem = soup.select_one(selector)
            if cat_elem:
                if cat_elem.name == "meta":
                    content = cat_elem.get("content", "")
                    metadata["category"] = str(content).strip() if content else ""
                else:
                    metadata["category"] = cat_elem.get_text().strip()
                if metadata["category"]:
                    break

        # Extract tags
        tag_selectors = [
            'meta[name="keywords"]',
            'meta[property="article:tag"]',
            ".tags a",
            ".post-tags a",
            ".article-tags a",
            ".tag",
        ]

        for selector in tag_selectors:
            tag_elems = soup.select(selector)
            if tag_elems:
                for tag_elem in tag_elems:
                    if tag_elem.name == "meta":
                        content = tag_elem.get("content", "")
                        tag_text = str(content).strip() if content else ""
                        if tag_text:
                            # Split comma-separated keywords
                            tags = [
                                tag.strip()
                                for tag in tag_text.split(",")
                                if tag.strip()
                            ]
                            if isinstance(metadata["tags"], list):
                                metadata["tags"].extend(tags)
                    else:
                        tag_text = tag_elem.get_text().strip()
                        if tag_text and isinstance(metadata["tags"], list):
                            metadata["tags"].append(tag_text)
                break

        # Remove duplicates from tags
        if isinstance(metadata["tags"], list):
            metadata["tags"] = list(set(metadata["tags"]))

        # Extract language
        lang_elem = soup.find("html")
        if lang_elem and lang_elem.get("lang"):
            lang_attr = lang_elem.get("lang")
            if lang_attr:
                metadata["language"] = str(lang_attr)[
                    :2
                ]  # Get first 2 chars (e.g., 'en' from 'en-US')

        # Extract social media links
        social_links = {}
        social_selectors = {
            "twitter": 'a[href*="twitter.com"]',
            "facebook": 'a[href*="facebook.com"]',
            "linkedin": 'a[href*="linkedin.com"]',
            "instagram": 'a[href*="instagram.com"]',
        }

        for platform, selector in social_selectors.items():
            social_elem = soup.select_one(selector)
            if social_elem:
                social_links[platform] = social_elem.get("href", "")

        metadata["social_media_links"] = social_links

        # Extract related articles
        related_selectors = [
            ".related-articles a",
            ".related-posts a",
            ".similar-articles a",
            ".recommended a",
        ]

        for selector in related_selectors:
            related_elems = soup.select(selector)
            for elem in related_elems:
                href = elem.get("href", "")
                if href and isinstance(metadata["related_articles"], list):
                    full_url = urljoin(url, str(href))
                    metadata["related_articles"].append(full_url)

        # Determine content format based on URL and content
        url_lower = url.lower()
        if "newsroom" in url_lower or "news" in url_lower:
            metadata["content_format"] = "press-release"
        elif "research" in url_lower or "insights" in url_lower:
            metadata["content_format"] = "research"
        elif "media/document" in url_lower:
            metadata["content_format"] = "document"
        elif "about" in url_lower:
            metadata["content_format"] = "about"
        else:
            metadata["content_format"] = "article"

        # Determine target audience based on content
        content_text = soup.get_text().lower()
        if any(word in content_text for word in ["lender", "lending", "mortgage"]):
            metadata["target_audience"] = "lenders"
        elif any(
            word in content_text for word in ["investor", "investment", "securities"]
        ):
            metadata["target_audience"] = "investors"
        elif any(
            word in content_text for word in ["borrower", "homebuyer", "consumer"]
        ):
            metadata["target_audience"] = "consumers"
        else:
            metadata["target_audience"] = "general"

        # Set content source
        metadata["content_source"] = "Fannie Mae"

        return metadata

    def _determine_page_type(self, url: str, title: str, content: str) -> str:
        """Determine the type of page based on URL, title, and content"""
        url_lower = url.lower()
        # Use title and content for future enhancements
        _ = title.lower()
        _ = content.lower()

        if "news" in url_lower or "press" in url_lower or "announcement" in url_lower:
            return "news"
        elif "data" in url_lower or "report" in url_lower or "performance" in url_lower:
            return "data"
        elif "about" in url_lower or "company" in url_lower:
            return "about"
        elif "product" in url_lower or "service" in url_lower:
            return "products"
        elif "contact" in url_lower:
            return "contact"
        elif "career" in url_lower or "job" in url_lower:
            return "careers"
        elif "investor" in url_lower:
            return "investor"
        elif url_lower.endswith("/") or url_lower == self.base_url:
            return "home"
        else:
            return "general"

    def _determine_section(self, url: str) -> str:
        """Determine the section of the website based on URL"""
        url_lower = url.lower()

        if "singlefamily" in url_lower:
            return "single-family"
        elif "multifamily" in url_lower:
            return "multifamily"
        elif "capitalmarkets" in url_lower:
            return "capital-markets"
        elif "corporate" in url_lower:
            return "corporate"
        else:
            return "main"

    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
        """Extract all links from the page"""
        links = []

        for link in soup.find_all("a", href=True):
            href = str(link["href"])
            full_url = urljoin(base_url, href)
            link_text = link.get_text().strip()

            # Determine link type
            if href.startswith("mailto:"):
                link_type = "email"
            elif href.startswith("tel:"):
                link_type = "phone"
            elif urlparse(full_url).netloc == urlparse(base_url).netloc:
                link_type = "internal"
            else:
                link_type = "external"

            links.append(
                {
                    "url": full_url,
                    "text": link_text,
                    "type": link_type,
                    "rel": [],
                }
            )

        return links

    def _extract_images(
        self, soup: BeautifulSoup, base_url: str
    ) -> List[Dict[str, Any]]:
        """Extract all images from the page"""
        images = []

        for img in soup.find_all("img"):
            src = img.get("src")
            if src:
                full_url = urljoin(base_url, str(src))
                # Convert width and height to integers, defaulting to None if not numeric
                width_attr = img.get("width")
                height_attr = img.get("height")
                try:
                    width = (
                        int(str(width_attr))
                        if width_attr and str(width_attr).isdigit()
                        else None
                    )
                except (ValueError, TypeError):
                    width = None
                try:
                    height = (
                        int(str(height_attr))
                        if height_attr and str(height_attr).isdigit()
                        else None
                    )
                except (ValueError, TypeError):
                    height = None

                images.append(
                    {
                        "url": full_url,
                        "alt": img.get("alt", ""),
                        "title": img.get("title", ""),
                        "width": width,
                        "height": height,
                    }
                )

        return images

    def _extract_documents(
        self, soup: BeautifulSoup, base_url: str
    ) -> List[Dict[str, Any]]:
        """Extract downloadable documents from the page"""
        documents = []

        # Look for PDF links
        for link in soup.find_all("a", href=True):
            href = str(link["href"])
            if href.lower().endswith(
                (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx")
            ):
                full_url = urljoin(base_url, href)
                documents.append(
                    {
                        "url": full_url,
                        "name": link.get_text().strip(),
                        "type": href.split(".")[-1].lower(),
                    }
                )

        return documents

    def _extract_contact_info(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract contact information from the page"""
        contact_info = []

        # Extract phone numbers
        phone_pattern = r"\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}"
        phone_matches = re.findall(phone_pattern, soup.get_text())
        for phone in phone_matches:
            contact_info.append(
                {"type": "phone", "value": phone, "department": "general"}
            )

        # Extract email addresses
        email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
        email_matches = re.findall(email_pattern, soup.get_text())
        for email in email_matches:
            contact_info.append(
                {"type": "email", "value": email, "department": "general"}
            )

        return contact_info

    def _extract_forms(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract form information from the page"""
        forms = []

        for form in soup.find_all("form"):
            form_data: Dict[str, Any] = {
                "name": form.get("name", ""),
                "action": form.get("action", ""),
                "method": str(form.get("method", "get")).lower(),
                "fields": [],
            }

            for field in form.find_all(["input", "textarea", "select"]):
                field_data: Dict[str, Any] = {
                    "type": field.get("type", field.name),
                    "name": field.get("name", ""),
                    "id": field.get("id", ""),
                    "required": field.has_attr("required"),
                }
                form_data["fields"].append(field_data)

            forms.append(form_data)

        return forms

    def _extract_news_articles(
        self, soup: BeautifulSoup, _url: str
    ) -> List[Dict[str, Any]]:
        """Extract news articles from the page"""
        articles = []

        # Look for common news article patterns
        article_selectors = [
            "article",
            ".news-item",
            ".press-release",
            ".announcement",
            '[class*="news"]',
            '[class*="article"]',
        ]

        for selector in article_selectors:
            for article in soup.select(selector):
                headline = article.find(["h1", "h2", "h3", ".headline", ".title"])
                if headline:
                    articles.append(
                        {
                            "headline": headline.get_text().strip(),
                            "summary": "",
                            "author": "",
                            "publish_date": None,
                            "type": "news",
                        }
                    )

        return articles

    def _extract_financial_data(
        self, soup: BeautifulSoup, _url: str
    ) -> List[Dict[str, Any]]:
        """Extract financial data from the page"""
        financial_data = []

        # Look for data tables and financial information
        tables = soup.find_all("table")
        for table in tables:
            # Check if table contains financial data
            table_text = table.get_text().lower()
            if any(
                keyword in table_text
                for keyword in ["loan", "performance", "financial", "revenue", "profit"]
            ):
                financial_data.append(
                    {"type": "table_data", "data": str(table), "category": "financial"}
                )

        return financial_data

    def _extract_products_services(
        self, soup: BeautifulSoup, _url: str
    ) -> List[Dict[str, Any]]:
        """Extract products and services information"""
        products = []

        # Look for product/service sections
        product_selectors = [
            ".product",
            ".service",
            '[class*="product"]',
            '[class*="service"]',
        ]

        for selector in product_selectors:
            for product in soup.select(selector):
                name = product.find(["h1", "h2", "h3", ".name", ".title"])
                if name:
                    products.append(
                        {
                            "name": name.get_text().strip(),
                            "description": "",
                            "category": "general",
                            "features": [],
                        }
                    )

        return products

    def __del__(self):
        """Cleanup on deletion - attempts to close session if still open"""
        if self.session and not self.session.closed:
            try:
                # Try to close the connector directly (synchronous operation)
                # This is safer than trying to run async code in __del__
                if hasattr(self.session, 'connector') and self.session.connector:
                    if not self.session.connector.closed:
                        self.session.connector.close()
            except (AttributeError, RuntimeError, Exception):
                # Silently ignore errors during cleanup in __del__
                # The session will be closed when the process exits
                pass
