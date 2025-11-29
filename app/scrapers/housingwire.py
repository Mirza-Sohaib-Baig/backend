"""
Native HousingWire scraper implementation
Uses unified database connection and saves to scraper-specific tables
"""

import re
import time
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Tag
from dateutil import parser as date_parser

from app.scrapers.base import BaseScraper, ScraperResult
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging_config import get_logger
from app.models.scraper_specific import HousingWireSitemapUrl, HousingWireArticle
from app.scrapers.housingwire_auth import setup_authentication

logger = get_logger(__name__)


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
        
        # Set up authentication if credentials are provided
        self._setup_authentication()
    
    def _setup_authentication(self):
        """Set up authentication for HousingWire"""
        session_file = settings.HOUSINGWIRE_SESSION_FILE
        token_url = settings.HOUSINGWIRE_TOKEN_URL
        email = settings.HOUSINGWIRE_EMAIL
        token = settings.HOUSINGWIRE_TOKEN
        
        # Only set up authentication if at least one method is configured
        if session_file or token_url or (email and token):
            logger.info("Setting up HousingWire authentication...")
            auth = setup_authentication(
                session=self.session,
                session_file=session_file,
                token_url=token_url,
                email=email,
                token=token
            )
            if auth.is_authenticated:
                logger.info("HousingWire authentication successful")
            else:
                logger.warning("HousingWire authentication failed, proceeding without authentication")
        else:
            logger.debug("No HousingWire authentication credentials provided, proceeding without authentication")

    def get_name(self) -> str:
        """Get scraper name"""
        return "housingwire"

    def get_initial_urls(self) -> List[str]:
        """Get initial URLs from sitemap, filtered to exclude already-scraped URLs"""
        if self._urls_cache:
            logger.info("Using cached URLs: %d URLs", len(self._urls_cache))
            return self._filter_already_scraped(self._urls_cache)

        logger.info("Fetching URLs from HousingWire sitemap...")
        urls = self._fetch_urls_from_sitemap()
        logger.info("Fetched %d URLs from sitemap/database", len(urls))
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
            all_urls_data = []

            try:
                # Get sitemap URLs from index
                sitemap_urls = self._get_sitemap_urls(self.sitemap_index_url)
                if not sitemap_urls:
                    logger.warning("No sitemaps found in index")
                    # Try to get URLs from database cache
                    cached_urls = db.query(HousingWireSitemapUrl.page_url).all()
                    return [url[0] for url in cached_urls]

                # Filter for post sitemaps
                post_sitemaps = [url for url in sitemap_urls if "post-sitemap" in url]
                logger.info("Found %d post sitemaps", len(post_sitemaps))

                # Fetch URLs from each post sitemap
                for sitemap_url in post_sitemaps:
                    try:
                        urls_data = self._get_urls_from_sitemap(sitemap_url)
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
                            "Fetched %d URLs from %s", len(urls_data), sitemap_url
                        )
                        time.sleep(1)  # Delay between sitemaps
                    except requests.RequestException as e:
                        logger.error("Error fetching sitemap %s: %s", sitemap_url, e)

            except requests.RequestException as e:
                logger.error("Error fetching sitemap index: %s", e)
                # Try to get URLs from database cache
                cached_urls = db.query(HousingWireSitemapUrl.page_url).all()
                return [url[0] for url in cached_urls]

            # Store URLs in database
            stored_count = 0
            for page_url, sitemap_url, lastmod in all_urls_data:
                try:
                    # Check if already exists
                    existing = (
                        db.query(HousingWireSitemapUrl)
                        .filter(HousingWireSitemapUrl.page_url == page_url)
                        .first()
                    )

                    if not existing:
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
                except Exception as e:
                    logger.error("Error storing sitemap URL %s: %s", page_url, e)
                    db.rollback()
                    raise  # Re-raise to fail fast if table doesn't exist

            db.commit()
            logger.info("Stored %d new sitemap URLs in database", stored_count)

            # Get all URLs from database (including previously stored ones)
            all_stored_urls = db.query(HousingWireSitemapUrl.page_url).all()
            unique_urls = [url[0] for url in all_stored_urls]
            logger.info("Retrieved %d URLs from database cache", len(unique_urls))

            logger.info("Total URLs in database: %d", len(unique_urls))
            return unique_urls
        finally:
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
        self, sitemap_index_url: str, max_retries: int = 3
    ) -> List[str]:
        """Get sitemap URLs from sitemap index"""
        for attempt in range(max_retries):
            try:
                response = self.session.get(sitemap_index_url, timeout=30)
                response.raise_for_status()

                root = ET.fromstring(response.content)
                sitemap_urls = []
                sitemap_ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
                for sitemap in root.findall(f".//{sitemap_ns}sitemap"):
                    loc = sitemap.find(f"{sitemap_ns}loc")
                    if loc is not None and loc.text:
                        sitemap_urls.append(loc.text)

                return sitemap_urls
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
        """Get URLs from a single sitemap"""
        for attempt in range(max_retries):
            try:
                response = self.session.get(sitemap_url, timeout=30)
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
                    "Unexpected error scraping %s: %s",
                    url, str(e), exc_info=True
                )
                return ScraperResult(
                    url=url,
                    success=False,
                    error=str(e),
                )

        return ScraperResult(url=url, success=False, error="Max retries exceeded")

    def _extract_article_data(self, url: str, soup: BeautifulSoup) -> ScraperResult:
        """Extract article data from page"""
        try:
            # Extract title
            title_elem = soup.find("h1", class_="entry-title") or soup.find("h1")
            title = title_elem.get_text(strip=True) if title_elem else ""

            # Extract author
            author_elem = soup.find("a", class_="author") or soup.find(
                "span", class_="author"
            )
            author = author_elem.get_text(strip=True) if author_elem else None

            # Extract date
            date_elem = soup.find("time") or soup.find("span", class_="date")
            publication_date = None
            if date_elem and isinstance(date_elem, Tag):
                datetime_attr = date_elem.get("datetime")
                if datetime_attr and isinstance(datetime_attr, str):
                    try:
                        publication_date = date_parser.parse(datetime_attr)
                    except (ValueError, TypeError):
                        pass
                else:
                    date_text = date_elem.get_text(strip=True)
                    if date_text:
                        try:
                            publication_date = date_parser.parse(date_text)
                        except (ValueError, TypeError):
                            pass

            # Extract category from URL
            parsed_url = urlparse(url)
            path_parts = parsed_url.path.split("/")
            category = None
            if "category" in path_parts:
                cat_index = path_parts.index("category")
                if cat_index + 1 < len(path_parts):
                    category = path_parts[cat_index + 1]

            # Extract content
            content = ""
            content_elem = None
            
            # Try multiple selectors to find content
            content_selectors = [
                "div.entry-content",
                "article .entry-content",
                "article",
                ".post-content",
                ".article-content",
                "main article",
                "main .content",
                "[role='article']",
                "[itemprop='articleBody']",
            ]
            
            for selector in content_selectors:
                try:
                    content_elem = soup.select_one(selector)
                    if content_elem and isinstance(content_elem, Tag):
                        # Check if it has meaningful content
                        raw_text = content_elem.get_text(strip=True)
                        if len(raw_text) > 100:  # Minimum content length
                            logger.debug("Found content using selector: %s (length: %d)", selector, len(raw_text))
                            break
                        content_elem = None
                except (ValueError, AttributeError, KeyError, TypeError):
                    continue
            
            # Fallback to simple find if selectors didn't work
            if not content_elem:
                content_elem = soup.find("div", class_="entry-content") or soup.find("article")
            
            if content_elem and isinstance(content_elem, Tag):
                # Remove script and style elements
                for script in content_elem.find_all(["script", "style", "nav", "header", "footer", "aside"]):
                    if isinstance(script, Tag):
                        script.decompose()
                
                # Remove unwanted elements
                unwanted_selectors = [
                    '.related-posts', '.social-share', '.author-box',
                    '.newsletter', '.advertisement', '[class*="nav"]',
                    '[class*="menu"]', '[class*="sidebar"]', '[class*="social"]',
                    '[class*="share"]', '[class*="related"]', '[class*="comment"]',
                    '[class*="author-box"]', '[class*="newsletter"]', '[class*="ad"]',
                ]
                for unwanted_selector in unwanted_selectors:
                    try:
                        for unwanted in content_elem.select(unwanted_selector):
                            if isinstance(unwanted, Tag):
                                unwanted.decompose()
                    except (ValueError, AttributeError, KeyError, TypeError):
                        pass
                
                # Extract text with proper formatting
                content = content_elem.get_text(separator='\n', strip=True)
                
                # Clean up content - remove very short lines and navigation items
                lines = content.split('\n')
                cleaned_lines = []
                for line in lines:
                    line = line.strip()
                    if (line and len(line) > 10 and
                        not line.lower().startswith(("home", "about", "contact", "privacy", "terms")) and
                        "©" not in line and
                        "all rights reserved" not in line.lower()):
                        cleaned_lines.append(line)
                
                content = '\n'.join(cleaned_lines)
                
                if not content or len(content.strip()) == 0:
                    logger.warning("No content extracted for URL: %s", url)
                elif len(content.strip()) < 50:
                    logger.warning("Content too short for URL: %s (length: %d)", url, len(content))
                else:
                    logger.debug("Extracted content for URL: %s (length: %d)", url, len(content))

            # Extract summary
            summary_elem = soup.find("meta", attrs={"name": "description"})
            summary: Optional[str] = None
            if summary_elem and isinstance(summary_elem, Tag):
                content_attr = summary_elem.get("content", "")
                summary = content_attr if isinstance(content_attr, str) else None
            elif content_elem and isinstance(content_elem, Tag):
                first_p = content_elem.find("p")
                if first_p and isinstance(first_p, Tag):
                    summary = first_p.get_text(strip=True)

            # Extract tags
            tag_elems = soup.find_all("a", class_="tag") or soup.find_all(
                "a", href=re.compile(r"/tag/")
            )
            tags = [
                tag.get_text(strip=True)
                for tag in tag_elems
                if isinstance(tag, Tag) and tag.get_text(strip=True)
            ]

            return ScraperResult(
                url=url,
                title=title,
                content=content,
                excerpt=summary,
                author=author,
                publication_date=publication_date,
                category=category,
                tags=tags,
                metadata={},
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
                url, str(e), exc_info=True
            )
            return ScraperResult(
                url=url,
                success=False,
                error=f"Extraction error: {str(e)}",
            )

    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        """Scrape multiple URLs"""
        results = []
        delay = settings.get_scraper_delay("housingwire")

        for url in urls:
            result = self.scrape_url(url)
            results.append(result)
            time.sleep(delay)

        return results
