"""
Native Fannie Mae scraper implementation
Uses unified database connection and saves to scraper-specific tables
Converts async operations to work with SQLAlchemy
"""

import asyncio
import aiohttp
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
from app.models.scraper_specific import FannieMaeSitemapUrl, FannieMaePage
import uuid

logger = get_logger(__name__)


class FannieMaeScraper(BaseScraper):
    """Native Fannie Mae scraper using unified database"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = self.config.get("base_url", "https://www.fanniemae.com")
        self.downloads_dir = settings.FANNIE_MAE_DOWNLOADS_DIR
        self.session: Optional[aiohttp.ClientSession] = None
        self._urls_cache = None
        self._loop = None
        self._semaphore = None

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

    def _filter_already_scraped(self, urls: List[str]) -> List[str]:
        """Filter out URLs that have already been scraped"""
        db = SessionLocal()
        try:
            # Get all already-scraped URLs
            scraped_urls = set(
                url[0] for url in db.query(FannieMaePage.url).all()
            )
            
            # Filter out already-scraped URLs
            new_urls = [url for url in urls if url not in scraped_urls]
            logger.info(f"Filtered {len(urls)} URLs: {len(new_urls)} new, {len(scraped_urls)} already scraped")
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
            for attempt in range(max_retries):
                try:
                    async with self.session.get(url, allow_redirects=True) as response:
                        if response.status == 200:
                            # Check if binary file
                            is_binary = self._is_downloadable_file(url)
                            if is_binary:
                                content = f"[Binary file - {self._get_file_type(url).upper()}]"
                            else:
                                content = await response.text()

                            # Extract page data
                            page_data = self._extract_page_info(url, content)
                            return ScraperResult(
                                url=url,
                                title=page_data.get("title"),
                                content=page_data.get("useful_content") or page_data.get("content"),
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
                            if attempt < max_retries - 1:
                                wait_time = 2 ** attempt  # Exponential backoff
                                await asyncio.sleep(wait_time)
                                continue
                            else:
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

                except asyncio.TimeoutError:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2)
                        continue
                    return ScraperResult(url=url, success=False, error="Request timeout")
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
        return "other"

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
        for script in soup(["script", "style", "nav", "header", "footer", "aside"]):
            script.decompose()

        content_selectors = [
            "main", ".main-content", ".content", ".article-content",
            ".post-content", ".entry-content", ".news-content",
            ".press-release", "article", ".article"
        ]

        main_content = None
        for selector in content_selectors:
            main_content = soup.select_one(selector)
            if main_content:
                break

        if not main_content:
            main_content = soup.find("body")

        if not main_content:
            return ""

        text_content = main_content.get_text(separator="\n", strip=True)
        lines = text_content.split("\n")
        cleaned_lines = [line.strip() for line in lines 
                        if line.strip() and len(line.strip()) > 10
                        and not line.lower().startswith(("home", "about", "contact", "privacy", "terms"))
                        and "©" not in line]

        return "\n".join(cleaned_lines)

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

