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
from app.core.error_handling import HTTP403Error, DNSError, exponential_backoff, handle_403_with_backoff, handle_dns_error
from app.models.scraper_specific import (
    FannieMaeSitemapUrl, 
    FannieMaePage, 
    FannieMaeDownloadedFile
)
import uuid

logger = get_logger(__name__)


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
            ]
        )
        
        # External domains that are known to have connectivity issues
        self.problematic_external_domains = self.config.get(
            "problematic_external_domains",
            [
                "www.duvalidationcenter.com",
                "duvalidationcenter.com",
            ]
        )
        
        # Filter external domains (only scrape same domain)
        self.filter_external_domains = self.config.get("filter_external_domains", True)

    def get_name(self) -> str:
        """Get scraper name"""
        return "fannie_mae"

    def _get_event_loop(self):
        """Get or create event loop"""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                raise RuntimeError("Loop is closed")
        except RuntimeError:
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

    def get_initial_urls(self) -> List[str]:
        """Get initial URLs from sitemap, filtered to exclude already-scraped URLs"""
        if self._urls_cache:
            return self._filter_already_scraped(self._urls_cache)

        logger.info("Fetching URLs from Fannie Mae sitemap...")
        loop = self._get_event_loop()
        urls = loop.run_until_complete(self._fetch_urls_from_sitemap())
        self._urls_cache = urls
        
        # Filter out already-scraped URLs
        new_urls = self._filter_already_scraped(urls)
        logger.info(f"Found {len(urls)} URLs from sitemap, {len(new_urls)} new URLs to scrape")
        return new_urls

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
                    content = await response.text()
                    root = ET.fromstring(content)

                    # Handle sitemap index - collect sitemap files
                    for sitemap in root.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}sitemap"):
                        loc = sitemap.find("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
                        if loc is not None and loc.text:
                            sitemap_files.append(loc.text)

                    # Handle individual URLs in main sitemap
                    for url in root.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}url"):
                        loc = url.find("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
                        lastmod = url.find("{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod")
                        changefreq = url.find("{http://www.sitemaps.org/schemas/sitemap/0.9}changefreq")
                        priority = url.find("{http://www.sitemaps.org/schemas/sitemap/0.9}priority")
                        
                        if loc is not None and loc.text:
                            lastmod_text = lastmod.text if lastmod is not None and lastmod.text else None
                            changefreq_text = changefreq.text if changefreq is not None and changefreq.text else None
                            priority_val = float(priority.text) if priority is not None and priority.text else None
                            all_urls_data.append((loc.text, sitemap_index_url, lastmod_text, changefreq_text, priority_val))

                    logger.info(f"Found {len(sitemap_files)} sitemap files and {len(all_urls_data)} URLs in main sitemap")
        except Exception as e:
            logger.warning(f"Error fetching sitemap index: {e}")

        # Fetch URLs from each sitemap file
        for sitemap_url in sitemap_files:
            try:
                logger.info(f"Fetching sitemap: {sitemap_url}")
                async with self.session.get(sitemap_url) as response:
                    if response.status == 200:
                        content = await response.text()
                        root = ET.fromstring(content)
                        for url in root.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}url"):
                            loc = url.find("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
                            lastmod = url.find("{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod")
                            changefreq = url.find("{http://www.sitemaps.org/schemas/sitemap/0.9}changefreq")
                            priority = url.find("{http://www.sitemaps.org/schemas/sitemap/0.9}priority")
                            
                            if loc is not None and loc.text:
                                lastmod_text = lastmod.text if lastmod is not None and lastmod.text else None
                                changefreq_text = changefreq.text if changefreq is not None and changefreq.text else None
                                priority_val = float(priority.text) if priority is not None and priority.text else None
                                all_urls_data.append((loc.text, sitemap_url, lastmod_text, changefreq_text, priority_val))
                        logger.info(f"Fetched URLs from {sitemap_url}")
            except Exception as e:
                logger.error(f"Error fetching sitemap {sitemap_url}: {e}")

        # Store URLs in database
        db = SessionLocal()
        try:
            stored_count = 0
            for page_url, sitemap_url, lastmod, changefreq, priority_val in all_urls_data:
                try:
                    # Check if already exists
                    existing = db.query(FannieMaeSitemapUrl).filter(
                        FannieMaeSitemapUrl.page_url == page_url
                    ).first()
                    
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
                logger.debug(f"Skipping known problematic URL pattern: {url} (matches: {pattern})")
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
                logger.debug(f"Skipping external domain URL: {url} (base: {base_domain})")
                return True
        
        return False
    
    def _filter_already_scraped(self, urls: List[str]) -> List[str]:
        """Filter out URLs that have already been scraped and problematic URLs"""
        db = SessionLocal()
        try:
            # Get all already-scraped URLs
            scraped_urls = set(
                url[0] for url in db.query(FannieMaePage.url).all()
            )
            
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
        return loop.run_until_complete(self._scrape_url_async(url))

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
                                    content_text += f" - Downloaded to: {local_file_path}"
                                
                                # Extract basic info from URL
                                url_path = urlparse(url).path
                                filename = url_path.split("/")[-1] if url_path else url
                                # Clean up filename for title
                                title = filename.replace(".pdf", "").replace("-", " ").replace("_", " ").title()
                                
                                logger.debug("Handling binary file: %s (type: %s, downloaded: %s)", 
                                           url, file_type, local_file_path is not None)
                                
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
                                content = await response.text()
                                
                                # Extract page data
                                page_data = self._extract_page_info(url, content)
                                useful_content = page_data.get("useful_content") or page_data.get("content") or ""
                                
                                # Log content extraction results
                                if not useful_content or len(useful_content.strip()) == 0:
                                    logger.warning("No content extracted for URL: %s", url)
                                elif len(useful_content.strip()) < 50:
                                    logger.warning("Content too short for URL: %s (length: %d)", url, len(useful_content))
                                else:
                                    logger.debug("Extracted content for URL: %s (length: %d)", url, len(useful_content))
                                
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
                        elif response.status == 403:
                            # Special handling for 403 errors with exponential backoff
                            last_403_url = url
                            if attempt < max_retries - 1:
                                # Exponential backoff: 2, 4, 8 seconds (capped at 600s)
                                wait_time = min(2 ** attempt, 600)
                                logger.warning(
                                    f"HTTP 403 error for {url} (attempt {attempt + 1}/{max_retries}). "
                                    f"Retrying in {wait_time}s with exponential backoff..."
                                )
                                await asyncio.sleep(wait_time)
                                continue
                            else:
                                logger.error(f"HTTP 403 - Access forbidden after {max_retries} attempts for {url}")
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
                    if "Name or service not known" in str(e) or "nodename nor servname" in str(e):
                        # DNS error - use longer delay
                        if attempt < max_retries - 1:
                            wait_time = min(10 * (2 ** attempt), 600)  # 10, 20, 40 seconds
                            logger.warning(
                                f"DNS error for {url} (attempt {attempt + 1}/{max_retries}). "
                                f"Retrying in {wait_time}s..."
                            )
                            await asyncio.sleep(wait_time)
                            continue
                        else:
                            logger.error(f"DNS error after {max_retries} attempts for {url}")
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
                        logger.error(f"Timeout error after {max_retries} attempts for {url}")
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
        return loop.run_until_complete(self._scrape_batch_async(urls))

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
        file_extensions = [".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv"]
        file_indicators = ["/pdf/", "/document/", "/media/document/"]
        url_lower = url.lower()
        return any(url_lower.endswith(ext) for ext in file_extensions) or any(indicator in url_lower for indicator in file_indicators)

    def _get_file_type(self, url: str) -> str:
        """Get file type from URL"""
        url_lower = url.lower()
        if url_lower.endswith(".pdf") or "/pdf/" in url_lower:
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
        elif "/document/" in url_lower or "/media/document/" in url_lower:
            return "document"
        return "other"
    
    def _get_download_path(self, url: str, file_type: str) -> str:
        """Generate local download path for file"""
        filename = os.path.basename(urlparse(url).path)
        if not filename or "." not in filename:
            # Generate filename from URL hash
            filename = f"file_{abs(hash(url)) % 100000}.{file_type}"
        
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
            downloaded_file = db.query(FannieMaeDownloadedFile).filter(
                FannieMaeDownloadedFile.original_url == url,
                FannieMaeDownloadedFile.download_successful == True
            ).first()
            
            if downloaded_file:
                # Check if file still exists on disk
                if os.path.exists(downloaded_file.local_file_path):
                    # Update last accessed time
                    downloaded_file.last_accessed = datetime.utcnow()
                    db.commit()
                    logger.debug(f"File already downloaded: {url} -> {downloaded_file.local_file_path}")
                    return downloaded_file.local_file_path
                else:
                    # File was deleted, mark as unsuccessful
                    downloaded_file.download_successful = False
                    db.commit()
                    logger.warning(f"Downloaded file missing from disk: {downloaded_file.local_file_path}")
            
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
            existing = db.query(FannieMaeDownloadedFile).filter(
                FannieMaeDownloadedFile.original_url == url
            ).first()
            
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
                    last_accessed=datetime.utcnow()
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
                    if 'content-length' in response.headers:
                        try:
                            file_size = int(response.headers['content-length'])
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
                    await self._record_downloaded_file(url, local_path, file_type, file_size)
                    
                    logger.info(f"Downloaded file: {url} -> {local_path} ({file_size} bytes)")
                    return local_path
                else:
                    logger.warning(f"Failed to download {url}: HTTP {response.status}")
                    return None
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as e:
            logger.error(f"Error downloading {url}: {e}")
            return None

    def _extract_page_info(self, url: str, content: str) -> Dict[str, Any]:
        """Extract structured information from page content"""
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
        page_type = self._determine_page_type(url, title_text)
        section = self._determine_section(url)

        # Extract useful content
        useful_content = self._extract_useful_content(soup)

        # Extract metadata
        metadata = self._extract_metadata(soup, url, title_text)

        # Extract links
        links = self._extract_links(soup, url)

        # Extract images
        images = self._extract_images(soup, url)

        # Extract documents
        documents = self._extract_documents(soup, url)

        # Calculate content metrics
        word_count = len(useful_content.split()) if useful_content else 0
        reading_time = max(1, round(word_count / 200)) if word_count > 0 else 0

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
            "links": links,
            "images": images,
            "documents": documents,
            "author": metadata.get("author"),
            "publish_date": metadata.get("publish_date"),
            "modified_date": metadata.get("modified_date"),
            "category": metadata.get("category"),
            "tags": metadata.get("tags", []),
            "word_count": word_count,
            "reading_time": reading_time,
        }

    def _extract_useful_content(self, soup: BeautifulSoup) -> str:
        """Extract useful content from HTML page"""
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
                logger.debug("Found content using selector: %s", selector)
                break

        # If no main content found, use body
        if not main_content:
            main_content = soup.find("body")
            if main_content:
                logger.debug("Using body as fallback for content extraction")

        if not main_content:
            logger.warning("No content element found in page")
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

        result = "\n".join(cleaned_lines)
        if not result or len(result.strip()) == 0:
            logger.warning("No useful content extracted after cleaning")
        elif len(result.strip()) < 50:
            logger.warning("Content too short after cleaning (length: %d)", len(result))
        else:
            logger.debug("Extracted useful content (length: %d)", len(result))
        return result

    def _extract_metadata(self, soup: BeautifulSoup, url: str, title: str) -> Dict[str, Any]:
        """Extract comprehensive metadata from the page"""
        metadata = {
            "author": None,
            "publish_date": None,
            "modified_date": None,
            "category": None,
            "tags": [],
        }

        # Extract author
        author_selectors = [
            'meta[name="author"]', 'meta[property="article:author"]',
            ".author", ".byline", ".post-author", '[rel="author"]'
        ]
        for selector in author_selectors:
            elem = soup.select_one(selector)
            if elem:
                if elem.name == "meta":
                    metadata["author"] = elem.get("content", "").strip()
                else:
                    metadata["author"] = elem.get_text().strip()
                if metadata["author"]:
                    break

        # Extract publication date
        date_selectors = [
            'meta[property="article:published_time"]', 'meta[name="date"]',
            'meta[name="pubdate"]', 'time[datetime]', ".publish-date"
        ]
        for selector in date_selectors:
            elem = soup.select_one(selector)
            if elem:
                date_value = None
                if elem.name == "meta":
                    date_value = elem.get("content", "").strip()
                elif elem.get("datetime"):
                    date_value = elem.get("datetime").strip()
                else:
                    date_value = elem.get_text().strip()

                if date_value:
                    try:
                        parsed_date = dateutil.parser.parse(date_value)
                        if "published" in selector or "pubdate" in selector:
                            metadata["publish_date"] = parsed_date
                        else:
                            metadata["modified_date"] = parsed_date
                    except (ValueError, TypeError):
                        pass
                break

        # Extract category
        category_selectors = [
            'meta[property="article:section"]', ".category",
            ".post-category", ".breadcrumb a:last-child"
        ]
        for selector in category_selectors:
            elem = soup.select_one(selector)
            if elem:
                if elem.name == "meta":
                    metadata["category"] = elem.get("content", "").strip()
                else:
                    metadata["category"] = elem.get_text().strip()
                if metadata["category"]:
                    break

        # Extract tags
        tag_selectors = ['meta[name="keywords"]', 'meta[property="article:tag"]', ".tags a", ".tag"]
        for selector in tag_selectors:
            elems = soup.select(selector)
            if elems:
                for elem in elems:
                    if elem.name == "meta":
                        content = elem.get("content", "")
                        if content:
                            tags = [tag.strip() for tag in content.split(",") if tag.strip()]
                            metadata["tags"].extend(tags)
                    else:
                        tag_text = elem.get_text().strip()
                        if tag_text:
                            metadata["tags"].append(tag_text)
                break

        metadata["tags"] = list(set(metadata["tags"]))
        return metadata

    def _determine_page_type(self, url: str, title: str) -> str:
        """Determine the type of page"""
        url_lower = url.lower()
        if "news" in url_lower or "press" in url_lower:
            return "news"
        elif "data" in url_lower or "report" in url_lower:
            return "data"
        elif "about" in url_lower:
            return "about"
        elif "products" in url_lower or "services" in url_lower:
            return "products"
        return "page"

    def _determine_section(self, url: str) -> str:
        """Determine section from URL"""
        url_lower = url.lower()
        if "single-family" in url_lower:
            return "single-family"
        elif "multifamily" in url_lower:
            return "multifamily"
        elif "capital-markets" in url_lower:
            return "capital-markets"
        elif "corporate" in url_lower:
            return "corporate"
        return "general"

    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
        """Extract links from page"""
        links = []
        base_domain = urlparse(base_url).netloc

        for a in soup.find_all("a", href=True):
            href = a.get("href")
            if not href:
                continue

            if href.startswith("//"):
                href = "https:" + href
            elif href.startswith("/"):
                href = urljoin(base_url, href)
            elif not href.startswith("http"):
                href = urljoin(base_url, href)

            link_domain = urlparse(href).netloc
            is_internal = link_domain == base_domain or link_domain == ""
            link_type = "internal" if is_internal else "external"

            links.append({
                "url": href,
                "text": a.get_text(strip=True),
                "type": link_type,
            })

        return links

    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
        """Extract images from page"""
        images = []
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src")
            if not src:
                continue

            if src.startswith("//"):
                src = "https:" + src
            elif src.startswith("/"):
                src = urljoin(base_url, src)
            elif not src.startswith("http"):
                src = urljoin(base_url, src)

            images.append({
                "url": src,
                "alt": img.get("alt", ""),
                "width": img.get("width"),
                "height": img.get("height"),
            })

        return images

    def _extract_documents(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
        """Extract document links from page"""
        documents = []
        for a in soup.find_all("a", href=True):
            href = a.get("href")
            if not href or not self._is_downloadable_file(href):
                continue

            if href.startswith("//"):
                href = "https:" + href
            elif href.startswith("/"):
                href = urljoin(base_url, href)
            elif not href.startswith("http"):
                href = urljoin(base_url, href)

            documents.append({
                "url": href,
                "name": a.get_text(strip=True) or os.path.basename(urlparse(href).path),
                "file_type": self._get_file_type(href),
            })

        return documents

    def __del__(self):
        """Cleanup on deletion"""
        if self.session and not self.session.closed:
            loop = self._get_event_loop()
            if loop and not loop.is_closed():
                loop.run_until_complete(self._close_session())

