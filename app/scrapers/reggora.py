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

# Use scraper-specific logger for better debugging
logger = get_logger("app.scrapers.reggora")


class ReggoraScraper(BaseScraper):
    """Native Reggora scraper using unified database"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = self.config.get("base_url", "https://www.reggora.com")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/91.0.4472.124 Safari/537.36"
                )
            }
        )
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
        """Fetch URLs from Reggora sitemap and store in database"""
        db = SessionLocal()
        try:
            all_urls: List[
                Tuple[str, str, Optional[str], Optional[str], Optional[float]]
            ] = []
            sitemap_urls = []
            sitemap_index_url = f"{self.base_url}/sitemap.xml"

            try:
                # Try main sitemap
                logger.info("Fetching sitemap index: %s", sitemap_index_url)

                response = self.session.get(sitemap_index_url, timeout=self.timeout)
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
                            len(sitemap_urls),
                            len(all_urls),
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
                    response = self.session.get(sitemap_url, timeout=self.timeout)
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
                                            loc.text,
                                            sitemap_url,
                                            lastmod_text,
                                            changefreq_text,
                                            parsed_priority,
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
                            sitemap_url,
                            response.status_code,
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
                    existing = (
                        db.query(ReggoraSitemapUrl)
                        .filter(ReggoraSitemapUrl.page_url == page_url)
                        .first()
                    )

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
                url
                for url in unique_urls
                if any(
                    path in url for path in ["/resource/", "/blog/", "/case-studies/"]
                )
            ]

            logger.info(
                "Total unique URLs in database: %d, Filtered URLs: %d",
                len(unique_urls),
                len(filtered_urls),
            )
            return filtered_urls if filtered_urls else unique_urls
        finally:
            db.close()

    def _filter_already_scraped(self, urls: List[str]) -> List[str]:
        """Filter out URLs that have already been scraped"""
        db = SessionLocal()
        try:
            # Get all already-scraped URLs
            scraped_urls = set(url[0] for url in db.query(ReggoraResource.url).all())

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

            soup = BeautifulSoup(response.content, "html.parser")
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
            if not content or len(content.strip()) == 0:
                logger.warning("No content extracted for URL: %s", url)
            elif len(content.strip()) < 50:
                logger.warning(
                    "Content too short for URL: %s (length: %d)", url, len(content)
                )
            else:
                logger.debug(
                    "Extracted content for URL: %s (length: %d)", url, len(content)
                )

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

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract title from page"""
        title_selectors = [
            "h1",
            "title",
            ".entry-title",
            ".post-title",
            ".page-title",
            '[data-testid="title"]',
        ]

        for selector in title_selectors:
            title_elem = soup.select_one(selector)
            if title_elem and title_elem.get_text(strip=True):
                return title_elem.get_text(strip=True)

        return "No title found"

    def _extract_content_by_sections(self, content_elem) -> str:
        """Extract content organized by h2 sections (for Reggora case studies and blogs)"""
        sections = []
        current_section = None
        current_content: List[str] = []

        # Clean unwanted elements first
        elem_copy = BeautifulSoup(str(content_elem), "html.parser")
        for tag_name in ["script", "style", "nav", "header", "footer", "aside"]:
            for unwanted in elem_copy.find_all(tag_name):
                unwanted.decompose()

        # Remove unwanted elements like related links, social shares, privacy preferences
        unwanted_selectors = [
            '[class*="related"]',
            '[class*="social"]',
            '[class*="share"]',
            '[class*="author-box"]',
            '[class*="newsletter"]',
            '[class*="ad"]',
            '[class*="cookie"]',
            '[class*="banner"]',
            '[id*="ot-"]',
            '[class*="privacy"]',
        ]
        for selector in unwanted_selectors:
            try:
                for unwanted in elem_copy.select(selector):
                    unwanted.decompose()
            except (ValueError, AttributeError, KeyError, TypeError):
                pass

        # Find all h2 headings and extract content between them
        h2_list = list(elem_copy.find_all("h2", recursive=False))

        if not h2_list:
            # No h2 headings, try recursive search
            h2_list = list(elem_copy.find_all("h2"))

        # Filter out any remaining unwanted h2 headings
        h2_list = [
            h2
            for h2 in h2_list
            if not any(
                keyword in h2.get_text(strip=True).lower()
                for keyword in [
                    "privacy preference",
                    "related blog",
                    "related case",
                    "cookie",
                ]
            )
        ]

        if h2_list:
            # Extract content by sections
            for h2 in h2_list:
                section_title = h2.get_text(strip=True)
                section_content_parts = []

                # Get all siblings after this h2 until next h2 or end
                current = h2.next_sibling
                while current:
                    if hasattr(current, "name"):
                        # Stop at next h2
                        if current.name == "h2":
                            break
                        # Collect content
                        text = current.get_text(separator="\n", strip=True)
                        if text and len(text) > 10:
                            section_content_parts.append(text)
                    current = getattr(current, "next_sibling", None)

                if section_content_parts:
                    section_text = "\n\n".join(section_content_parts).strip()
                    sections.append(f"## {section_title}\n\n{section_text}")

        # Fallback: use sequential approach if h2-based didn't work
        if not sections:
            all_elements = list(elem_copy.children)

            for elem in all_elements:
                if not hasattr(elem, "name"):
                    continue

                # Check if it's an h2 heading
                if elem.name == "h2":
                    # Save previous section if exists
                    if current_section:
                        section_text = "\n".join(current_content).strip()
                        if section_text:
                            sections.append(f"## {current_section}\n\n{section_text}")
                    # Start new section
                    current_section = elem.get_text(strip=True)
                    current_content = []
                elif current_section:
                    # Add content to current section
                    text = elem.get_text(separator="\n", strip=True)
                    if text and len(text) > 10:  # Skip tiny fragments
                        current_content.append(text)

        # Don't forget the last section
        if current_section:
            section_text = "\n".join(current_content).strip()
            if section_text:
                sections.append(f"## {current_section}\n\n{section_text}")

        # If we have sections, add intro content if it exists
        if sections:
            # Get intro content (content before first h2)
            intro_parts = []
            if h2_list:
                first_h2 = h2_list[0]
                # Find all elements before first h2
                for elem in elem_copy.find_all(["p", "div", "blockquote"]):
                    # Check if element comes before first h2 by comparing positions
                    try:
                        elem_siblings = (
                            list(first_h2.parent.children) if first_h2.parent else []
                        )
                        first_h2_index = (
                            elem_siblings.index(first_h2)
                            if first_h2 in elem_siblings
                            else -1
                        )
                        elem_index = (
                            elem_siblings.index(elem) if elem in elem_siblings else -1
                        )
                        if (
                            elem_index >= 0
                            and first_h2_index >= 0
                            and elem_index < first_h2_index
                        ):
                            text = elem.get_text(strip=True)
                            if text and len(text) > 20:
                                intro_parts.append(text)
                    except (ValueError, AttributeError):
                        pass

            # Build final content
            result_parts = []
            if intro_parts:
                result_parts.append("\n\n".join(intro_parts))
            result_parts.extend(sections)
            return "\n\n".join(result_parts)
        else:
            # Fallback: just return all text, but clean it
            full_text = elem_copy.get_text(separator="\n", strip=True)
            # Remove very short or duplicate lines
            lines = [
                line.strip()
                for line in full_text.split("\n")
                if line.strip() and len(line.strip()) > 5
            ]
            return "\n\n".join(lines)

    def _extract_content(self, soup: BeautifulSoup) -> str:
        """Extract main content from the page"""
        # First, try Reggora-specific selectors (based on actual site structure)
        reggora_selectors = [
            # Reggora uses .rich-txt-block.w-richtext for main content
            ".rich-txt-block.w-richtext",
            ".rich-txt-block",
            ".w-richtext",
            # Case study specific
            '[class*="case"] .rich-txt-block',
            '[class*="case"] .w-richtext',
            # Blog specific
            '[class*="blog"] .rich-txt-block',
        ]

        # Try Reggora-specific selectors first
        for selector in reggora_selectors:
            try:
                content_elem = soup.select_one(selector)
                if content_elem:
                    # Extract content organized by sections (h2 headings)
                    content_text = self._extract_content_by_sections(content_elem)
                    if content_text and len(content_text) > 200:
                        logger.debug(
                            "Found content using Reggora selector: %s (length: %d)",
                            selector,
                            len(content_text),
                        )
                        return content_text
            except Exception as e:  # pylint: disable=broad-exception-caught
                logger.debug("Error with Reggora selector %s: %s", selector, str(e))
                continue

        # Try different selectors for main content - ordered by specificity
        content_selectors = [
            # More specific blog/content selectors first
            "article .entry-content",
            "article .post-content",
            "article .content",
            "article main",
            ".entry-content",
            ".post-content",
            ".blog-content",
            ".resource-content",
            ".post-body",
            ".article-body",
            ".post-text",
            ".article-text",
            ".entry-body",
            '[role="article"]',
            '[itemprop="articleBody"]',
            "main article",
            "main .content",
            "article",
            "main",
            # Generic content selectors
            ".content",
            "#content",
            "#main-content",
            ".main-content",
            # Content wrapper divs
            'div[class*="content"]',
            'div[class*="post"]',
            'div[class*="article"]',
            'div[class*="entry"]',
            'div[class*="blog"]',
            'section[class*="content"]',
            'section[class*="article"]',
        ]

        best_content = None
        max_content_length = 0

        # Try each selector and find the one with the most content
        for selector in content_selectors:
            try:
                content_elems = soup.select(selector)
                for content_elem in content_elems:
                    if not content_elem:
                        continue

                    # Skip if it's too small (likely navigation or sidebar)
                    raw_text = content_elem.get_text(strip=True)
                    if len(raw_text) < 100:
                        continue

                    # Make a copy to work with
                    elem_copy = BeautifulSoup(str(content_elem), "html.parser")

                    # Remove unwanted elements
                    for tag_name in [
                        "script",
                        "style",
                        "nav",
                        "header",
                        "footer",
                        "aside",
                    ]:
                        for unwanted in elem_copy.find_all(tag_name):
                            unwanted.decompose()

                    # Remove elements with unwanted classes using selectors
                    unwanted_selectors = [
                        ".sidebar",
                        ".navigation",
                        ".menu",
                        ".social-share",
                        ".related-posts",
                        ".comments",
                        ".author-box",
                        ".newsletter",
                        ".advertisement",
                        '[class*="nav"]',
                        '[class*="menu"]',
                        '[class*="sidebar"]',
                        '[class*="social"]',
                        '[class*="share"]',
                        '[class*="related"]',
                        '[class*="comment"]',
                        '[class*="author-box"]',
                        '[class*="newsletter"]',
                        '[class*="ad"]',
                        '[class*="advertisement"]',
                    ]
                    for unwanted_selector in unwanted_selectors:
                        try:
                            for unwanted in elem_copy.select(unwanted_selector):
                                unwanted.decompose()
                        except (ValueError, AttributeError, KeyError, TypeError):
                            pass

                    # Get clean text
                    clean_text = elem_copy.get_text(separator="\n", strip=True)

                    # Count paragraphs - main content usually has multiple paragraphs
                    paragraphs = len(elem_copy.find_all(["p", "div"]))

                    # Heuristic: prefer longer content with multiple paragraphs
                    content_score = len(clean_text) + (paragraphs * 50)

                    if content_score > max_content_length and len(clean_text) > 200:
                        max_content_length = content_score
                        best_content = clean_text
                        logger.debug(
                            "Found content using selector: %s (length: %d, score: %d)",
                            selector,
                            len(clean_text),
                            content_score,
                        )
            except Exception as e:  # pylint: disable=broad-exception-caught
                # Skip selectors that cause errors
                logger.debug("Error with selector %s: %s", selector, str(e))
                continue

        # If we found good content, return it
        if best_content and len(best_content) > 200:
            logger.debug("Returning best content (length: %d)", len(best_content))
            return best_content

        # Fallback: Try to find the main content area by analyzing body structure
        body = soup.find("body")
        if body and isinstance(body, Tag):
            # Find the largest text-containing element that's not nav/header/footer
            main_candidates = []

            for elem in body.find_all(["main", "article", "div", "section"]):
                if not isinstance(elem, Tag):
                    continue
                # Skip navigation, headers, footers
                class_attr = elem.get("class", [])
                if isinstance(class_attr, list):
                    classes = " ".join(class_attr).lower()
                else:
                    classes = str(class_attr).lower() if class_attr else ""
                elem_id_str = elem.get("id")
                elem_id = str(elem_id_str).lower() if elem_id_str else ""

                if any(
                    skip in classes or skip in elem_id
                    for skip in [
                        "nav",
                        "menu",
                        "header",
                        "footer",
                        "sidebar",
                        "social",
                        "share",
                        "related",
                        "comment",
                        "author-box",
                        "newsletter",
                        "ad",
                        "advertisement",
                        "cookie",
                        "banner",
                    ]
                ):
                    continue

                # Get text from this element
                elem_copy = BeautifulSoup(str(elem), "html.parser")
                for tag_name in ["script", "style", "nav", "header", "footer", "aside"]:
                    for unwanted in elem_copy.find_all(tag_name):
                        unwanted.decompose()
                for unwanted in elem_copy.select(".sidebar, .navigation"):
                    unwanted.decompose()

                text = elem_copy.get_text(separator="\n", strip=True)
                if text and len(text) > 200:
                    main_candidates.append((len(text), text))

            if main_candidates:
                # Return the longest candidate
                main_candidates.sort(reverse=True)
                logger.debug(
                    "Found fallback content from body analysis (length: %d)",
                    main_candidates[0][0],
                )
                return main_candidates[0][1]

        logger.warning("No content found for page")
        return ""

    def _extract_excerpt(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract excerpt/meta description"""
        # Try meta description first
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc and isinstance(meta_desc, Tag):
            content_attr = meta_desc.get("content")
            if isinstance(content_attr, str):
                return content_attr

        # Try og:description
        og_desc = soup.find("meta", attrs={"property": "og:description"})
        if og_desc and isinstance(og_desc, Tag):
            content_attr = og_desc.get("content")
            if isinstance(content_attr, str):
                return content_attr

        return None

    def _extract_author(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract author from page"""
        author_selectors = [
            ".author",
            '[rel="author"]',
            ".by-author",
            'meta[property="article:author"]',
            'meta[name="author"]',
        ]

        for selector in author_selectors:
            elem = soup.select_one(selector)
            if elem and isinstance(elem, Tag):
                if elem.name == "meta":
                    content_attr = elem.get("content")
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
            "time[datetime]",
            'meta[property="article:published_time"]',
            'meta[name="date"]',
            ".published-date",
            ".post-date",
        ]

        for selector in date_selectors:
            elem = soup.select_one(selector)
            if elem:
                if elem.name == "meta":
                    date_str = elem.get("content")
                elif elem.get("datetime"):
                    date_str = elem.get("datetime")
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
        if "/resource/" in url:
            return "resource"
        elif "/blog/" in url:
            return "blog"
        elif "/case-studies/" in url:
            return "case_study"
        return None

    def _extract_tags(self, soup: BeautifulSoup) -> List[str]:
        """Extract tags from page"""
        tags = []

        # Try different tag selectors
        tag_selectors = [
            ".tags a",
            ".tag",
            '[rel="tag"]',
            'meta[property="article:tag"]',
        ]

        for selector in tag_selectors:
            elems = soup.select(selector)
            for elem in elems:
                if isinstance(elem, Tag):
                    if elem.name == "meta":
                        tag_attr = elem.get("content")
                        tag = tag_attr if isinstance(tag_attr, str) else None
                    else:
                        tag = elem.get_text(strip=True)

                    if tag and isinstance(tag, str) and tag not in tags:
                        tags.append(tag)

        return tags

    def _extract_images(
        self, soup: BeautifulSoup, base_url: str
    ) -> List[Dict[str, Any]]:
        """Extract images from page"""
        images = []

        # Find all images in content area
        content_area = soup.select_one("article, .entry-content, .post-content, main")
        if not content_area:
            content_area = soup

        for img in content_area.find_all("img"):
            src = img.get("src") or img.get("data-src")
            if not src:
                continue

            # Make absolute URL
            if src.startswith("//"):
                src = "https:" + src
            elif src.startswith("/"):
                src = urljoin(base_url, src)
            elif not src.startswith("http"):
                src = urljoin(base_url, src)

            images.append(
                {
                    "url": src,
                    "alt": img.get("alt", ""),
                    "caption": None,  # Could extract from nearby figcaption
                    "width": img.get("width"),
                    "height": img.get("height"),
                }
            )

        return images

    def _extract_links(
        self, soup: BeautifulSoup, base_url: str
    ) -> List[Dict[str, Any]]:
        """Extract links from page"""
        links = []
        base_domain = urlparse(base_url).netloc

        # Find all links in content area
        content_area = soup.select_one("article, .entry-content, .post-content, main")
        if not content_area:
            content_area = soup

        for a in content_area.find_all("a", href=True):
            href = a.get("href")
            if not href:
                continue

            # Make absolute URL
            if href.startswith("//"):
                href = "https:" + href
            elif href.startswith("/"):
                href = urljoin(base_url, href)
            elif not href.startswith("http"):
                href = urljoin(base_url, href)

            link_domain = urlparse(href).netloc
            is_internal = link_domain == base_domain or link_domain == ""
            is_external = not is_internal

            links.append(
                {
                    "url": href,
                    "text": a.get_text(strip=True),
                    "is_internal": is_internal,
                    "is_external": is_external,
                }
            )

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
