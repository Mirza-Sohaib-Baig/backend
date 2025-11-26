"""
Native Reggora scraper implementation
Uses unified database connection and saves to scraper-specific tables
"""

import time
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urljoin, urlparse
from decimal import Decimal

import requests
from bs4 import BeautifulSoup, Tag
from dateutil import parser as date_parser

from app.scrapers.base import BaseScraper, ScraperResult
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging_config import get_logger
from app.models.scraper_specific import ReggoraSitemapUrl, ReggoraResource

logger = get_logger(__name__)


class ReggoraScraper(BaseScraper):
    """Native Reggora scraper using unified database"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = self.config.get("base_url", "https://www.reggora.com")
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': (
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/91.0.4472.124 Safari/537.36'
            )
        })
        self._urls_cache: Optional[List[str]] = None

    def get_name(self) -> str:
        """Get scraper name"""
        return "reggora"

    def get_initial_urls(self) -> List[str]:
        """Get initial URLs from sitemap, filtered to exclude already-scraped URLs"""
        if self._urls_cache:
            logger.info("Using cached URLs: %d URLs", len(self._urls_cache))
            return self._filter_already_scraped(self._urls_cache)

        logger.info("Fetching URLs from Reggora sitemap...")
        urls = self._fetch_urls_from_sitemap()
        logger.info("Fetched %d URLs from sitemap/database", len(urls))
        self._urls_cache = urls

        if not urls:
            logger.warning(
                "No URLs found from sitemap! "
                "This may indicate a problem with sitemap fetching."
            )
            return []

        # Filter out already-scraped URLs
        new_urls = self._filter_already_scraped(urls)
        filtered_count = len(urls) - len(new_urls)
        logger.info(
            "Found %d URLs from sitemap, %d new URLs to scrape "
            "(filtered out %d already-scraped URLs)",
            len(urls), len(new_urls), filtered_count
        )

        if not new_urls:
            logger.warning(
                "All URLs have already been scraped! "
                "No new URLs to process."
            )

        return new_urls

    def _fetch_urls_from_sitemap(self) -> List[str]:
        """Fetch URLs from Reggora sitemap and store in database"""
        db = SessionLocal()
        try:
            all_urls: List[Tuple[str, str, Optional[str], Optional[str], Optional[float]]] = []
            sitemap_urls = []
            sitemap_index_url = f"{self.base_url}/sitemap.xml"

            try:
                # Try main sitemap
                logger.info("Fetching sitemap index: %s", sitemap_index_url)

                response = self.session.get(sitemap_index_url, timeout=30)
                if response.status_code == 200:
                    try:
                        root = ET.fromstring(response.content)
                        sitemap_ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

                        # Handle sitemap index - collect sitemap files
                        for sitemap in root.findall(f".//{sitemap_ns}sitemap"):
                            loc = sitemap.find(f"{sitemap_ns}loc")
                            if loc is not None and loc.text:
                                sitemap_urls.append(loc.text)

                        # Handle individual URLs in main sitemap
                        for url in root.findall(f".//{sitemap_ns}url"):
                            loc = url.find(f"{sitemap_ns}loc")
                            if loc is not None and loc.text:
                                all_urls.append(
                                    (loc.text, sitemap_index_url, None, None, None)
                                )

                        logger.info(
                            "Found %d sitemap files and %d URLs in main sitemap",
                            len(sitemap_urls), len(all_urls)
                        )
                    except ET.ParseError as e:
                        logger.warning("Failed to parse sitemap index as XML: %s", e)
                else:
                    logger.warning(
                        "Sitemap index returned status %d", response.status_code
                    )
            except requests.RequestException as e:
                logger.warning("Error fetching sitemap index: %s", e)

            # Fetch URLs from each sitemap file
            sitemap_ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
            for sitemap_url in sitemap_urls:
                try:
                    logger.info("Fetching sitemap: %s", sitemap_url)
                    response = self.session.get(sitemap_url, timeout=30)
                    if response.status_code == 200:
                        try:
                            root = ET.fromstring(response.content)
                            for url in root.findall(f".//{sitemap_ns}url"):
                                loc = url.find(f"{sitemap_ns}loc")
                                lastmod = url.find(f"{sitemap_ns}lastmod")
                                changefreq = url.find(f"{sitemap_ns}changefreq")
                                priority = url.find(f"{sitemap_ns}priority")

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
                                    parsed_priority = None
                                    if priority is not None and priority.text:
                                        try:
                                            parsed_priority = float(priority.text)
                                        except (ValueError, TypeError):
                                            parsed_priority = None
                                    all_urls.append(
                                        (
                                            loc.text, sitemap_url,
                                            lastmod_text, changefreq_text, parsed_priority
                                        )
                                    )

                            url_count = len(root.findall(f".//{sitemap_ns}url"))
                            logger.info(
                                "Fetched %d URLs from %s", url_count, sitemap_url
                            )
                        except ET.ParseError as e:
                            logger.warning(
                                "Failed to parse sitemap %s: %s", sitemap_url, e
                            )
                    else:
                        logger.warning(
                            "Failed to fetch sitemap %s: HTTP %d",
                            sitemap_url, response.status_code
                        )
                except requests.RequestException as e:
                    logger.error("Error fetching sitemap %s: %s", sitemap_url, e)

            # Store URLs in database
            stored_count = 0
            for url_tuple in all_urls:
                try:
                    page_url: str = url_tuple[0]
                    sitemap_url_str: str = url_tuple[1]
                    lastmod_str: Optional[str] = url_tuple[2]
                    changefreq_str: Optional[str] = url_tuple[3]
                    priority_val: Optional[float] = url_tuple[4]

                    # Check if already exists
                    existing = db.query(ReggoraSitemapUrl).filter(
                        ReggoraSitemapUrl.page_url == page_url
                    ).first()

                    if not existing:
                        lastmod_dt = None
                        if lastmod_str:
                            try:
                                lastmod_dt = date_parser.parse(lastmod_str)
                            except (ValueError, TypeError):
                                pass

                        priority_decimal = None
                        if priority_val is not None:
                            try:
                                priority_decimal = Decimal(str(priority_val))
                            except (ValueError, TypeError):
                                priority_decimal = None

                        sitemap_entry = ReggoraSitemapUrl(
                            sitemap_url=sitemap_url_str,
                            page_url=page_url,
                            last_modified=lastmod_dt,
                            change_frequency=changefreq_str,
                            priority=priority_decimal,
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
            all_stored_urls = db.query(ReggoraSitemapUrl.page_url).all()
            unique_urls = [url[0] for url in all_stored_urls]
            logger.info("Retrieved %d URLs from database cache", len(unique_urls))

            # Filter for Reggora content pages
            filtered_urls = [
                url for url in unique_urls
                if any(
                    path in url
                    for path in ['/resource/', '/blog/', '/case-studies/']
                )
            ]

            logger.info(
                "Total unique URLs in database: %d, Filtered URLs: %d",
                len(unique_urls), len(filtered_urls)
            )
            return filtered_urls if filtered_urls else unique_urls
        finally:
            db.close()

    def _filter_already_scraped(self, urls: List[str]) -> List[str]:
        """Filter out URLs that have already been scraped"""
        db = SessionLocal()
        try:
            # Get all already-scraped URLs
            scraped_urls = set(
                url[0] for url in db.query(ReggoraResource.url).all()
            )

            # Filter out already-scraped URLs
            new_urls = [url for url in urls if url not in scraped_urls]
            logger.info(
                "Filtered %d URLs: %d new, %d already scraped",
                len(urls), len(new_urls), len(scraped_urls)
            )
            return new_urls
        finally:
            db.close()

    def scrape_url(self, url: str) -> ScraperResult:
        """Scrape a single URL"""
        try:
            response = self.session.get(url, timeout=self.timeout)
            if response.status_code != 200:
                return ScraperResult(
                    url=url,
                    success=False,
                    error=f"HTTP {response.status_code}",
                )

            soup = BeautifulSoup(response.content, 'html.parser')
            result = self._extract_page_data(url, soup)
            return result

        except requests.RequestException as e:
            logger.error("Error fetching %s: %s", url, str(e))
            return ScraperResult(
                url=url,
                success=False,
                error=str(e),
            )
        except (ValueError, AttributeError, KeyError, TypeError) as e:
            logger.error("Error parsing/scraping %s: %s", url, str(e), exc_info=True)
            return ScraperResult(
                url=url,
                success=False,
                error=f"Parsing error: {str(e)}",
            )
        except Exception as e:  # pylint: disable=broad-exception-caught
            # Catch-all for unexpected errors
            logger.error("Unexpected error scraping %s: %s", url, str(e), exc_info=True)
            return ScraperResult(
                url=url,
                success=False,
                error=str(e),
            )

    def _extract_page_data(self, url: str, soup: BeautifulSoup) -> ScraperResult:
        """Extract data from a page"""
        try:
            # Extract title
            title = self._extract_title(soup)

            # Extract content
            content = self._extract_content(soup)

            # Extract excerpt/meta description
            excerpt = self._extract_excerpt(soup)

            # Extract author
            author = self._extract_author(soup)

            # Extract publication date
            publication_date = self._extract_publication_date(soup)

            # Determine category from URL
            category = self._extract_category(url)

            # Extract tags
            tags = self._extract_tags(soup)

            # Extract images
            images = self._extract_images(soup, url)

            # Extract links
            links = self._extract_links(soup, url)

            # Calculate word count
            word_count = len(content.split()) if content else 0

            return ScraperResult(
                url=url,
                title=title,
                content=content,
                excerpt=excerpt,
                author=author,
                publication_date=publication_date,
                category=category,
                tags=tags,
                metadata={
                    "images": images,
                    "links": links,
                    "word_count": word_count,
                },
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
            logger.error(
                "Unexpected error extracting data from %s: %s", url, str(e), exc_info=True
            )
            return ScraperResult(
                url=url,
                success=False,
                error=f"Extraction error: {str(e)}",
            )

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract title from page"""
        title_selectors = [
            'h1',
            'title',
            '.entry-title',
            '.post-title',
            '.page-title',
            '[data-testid="title"]'
        ]

        for selector in title_selectors:
            title_elem = soup.select_one(selector)
            if title_elem and title_elem.get_text(strip=True):
                return title_elem.get_text(strip=True)

        return "No title found"

    def _extract_content(self, soup: BeautifulSoup) -> str:
        """Extract main content from page"""
        # Try different content selectors
        content_selectors = [
            'article',
            '.entry-content',
            '.post-content',
            '.page-content',
            'main',
            '[role="main"]'
        ]

        for selector in content_selectors:
            content_elem = soup.select_one(selector)
            if content_elem:
                # Clean unwanted elements
                for tag_name in ["script", "style", "nav", "header", "footer", "aside"]:
                    for unwanted in content_elem.find_all(tag_name):
                        unwanted.decompose()

                # Remove unwanted classes
                unwanted_selectors = [
                    '[class*="related"]', '[class*="social"]', '[class*="share"]',
                    '[class*="author-box"]', '[class*="newsletter"]', '[class*="ad"]',
                    '[class*="cookie"]', '[class*="banner"]', '[id*="ot-"]', '[class*="privacy"]'
                ]
                for selector in unwanted_selectors:
                    try:
                        for unwanted in content_elem.select(selector):
                            unwanted.decompose()
                    except (ValueError, AttributeError, KeyError, TypeError):
                        pass

                text = content_elem.get_text(separator='\n', strip=True)
                if text and len(text) > 50:
                    return text

        return ""

    def _extract_excerpt(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract excerpt/meta description"""
        # Try meta description first
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if meta_desc and isinstance(meta_desc, Tag):
            content_attr = meta_desc.get('content')
            if isinstance(content_attr, str):
                return content_attr

        # Try og:description
        og_desc = soup.find('meta', attrs={'property': 'og:description'})
        if og_desc and isinstance(og_desc, Tag):
            content_attr = og_desc.get('content')
            if isinstance(content_attr, str):
                return content_attr

        return None

    def _extract_author(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract author from page"""
        author_selectors = [
            '.author',
            '[rel="author"]',
            '.by-author',
            'meta[property="article:author"]',
            'meta[name="author"]'
        ]

        for selector in author_selectors:
            elem = soup.select_one(selector)
            if elem and isinstance(elem, Tag):
                if elem.name == 'meta':
                    content_attr = elem.get('content')
                    if isinstance(content_attr, str):
                        return content_attr
                else:
                    text = elem.get_text(strip=True)
                    if text:
                        return text

        return None

    def _extract_publication_date(self, soup: BeautifulSoup) -> Optional[datetime]:
        """Extract publication date from page"""
        date_selectors = [
            'time[datetime]',
            'meta[property="article:published_time"]',
            'meta[name="date"]',
            '.published-date',
            '.post-date'
        ]

        for selector in date_selectors:
            elem = soup.select_one(selector)
            if elem:
                if elem.name == 'meta':
                    date_str = elem.get('content')
                elif elem.get('datetime'):
                    date_str = elem.get('datetime')
                else:
                    date_str = elem.get_text(strip=True)

                if date_str and isinstance(date_str, str):
                    try:
                        # Try parsing ISO format
                        return date_parser.parse(date_str)
                    except (ValueError, TypeError):
                        pass

        return None

    def _extract_category(self, url: str) -> Optional[str]:
        """Extract category from URL"""
        if '/resource/' in url:
            return 'resource'
        elif '/blog/' in url:
            return 'blog'
        elif '/case-studies/' in url:
            return 'case_study'
        return None

    def _extract_tags(self, soup: BeautifulSoup) -> List[str]:
        """Extract tags from page"""
        tags = []

        # Try different tag selectors
        tag_selectors = [
            '.tags a',
            '.tag',
            '[rel="tag"]',
            'meta[property="article:tag"]'
        ]

        for selector in tag_selectors:
            elems = soup.select(selector)
            for elem in elems:
                if isinstance(elem, Tag):
                    if elem.name == 'meta':
                        tag_attr = elem.get('content')
                        tag = tag_attr if isinstance(tag_attr, str) else None
                    else:
                        tag = elem.get_text(strip=True)

                    if tag and isinstance(tag, str) and tag not in tags:
                        tags.append(tag)

        return tags

    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
        """Extract images from page"""
        images = []

        # Find all images in content area
        content_area = soup.select_one('article, .entry-content, .post-content, main')
        if not content_area:
            content_area = soup

        for img in content_area.find_all('img'):
            src = img.get('src') or img.get('data-src')
            if not src:
                continue

            # Make absolute URL
            if src.startswith('//'):
                src = 'https:' + src
            elif src.startswith('/'):
                src = urljoin(base_url, src)
            elif not src.startswith('http'):
                src = urljoin(base_url, src)

            images.append({
                'url': src,
                'alt': img.get('alt', ''),
                'caption': None,  # Could extract from nearby figcaption
                'width': img.get('width'),
                'height': img.get('height'),
            })

        return images

    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
        """Extract links from page"""
        links = []
        base_domain = urlparse(base_url).netloc

        # Find all links in content area
        content_area = soup.select_one('article, .entry-content, .post-content, main')
        if not content_area:
            content_area = soup

        for a in content_area.find_all('a', href=True):
            href = a.get('href')
            if not href:
                continue

            # Make absolute URL
            if href.startswith('//'):
                href = 'https:' + href
            elif href.startswith('/'):
                href = urljoin(base_url, href)
            elif not href.startswith('http'):
                href = urljoin(base_url, href)

            link_domain = urlparse(href).netloc
            is_internal = link_domain == base_domain or link_domain == ''
            is_external = not is_internal

            links.append({
                'url': href,
                'text': a.get_text(strip=True),
                'is_internal': is_internal,
                'is_external': is_external,
            })

        return links

    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        """Scrape multiple URLs"""
        results = []
        delay = settings.get_scraper_delay("reggora")

        for url in urls:
            result = self.scrape_url(url)
            results.append(result)
            time.sleep(delay)

        return results
