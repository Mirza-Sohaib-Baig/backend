"""
HousingWire scraper adapter
"""

import sys
import os
from typing import List, Dict, Any, Optional
from datetime import datetime
import time

# Add parent directories to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../housingwire_scraper"))

from app.scrapers.base import BaseScraper, ScraperResult

try:
    from housingwire_scrape.article_scraper import scrape_article
    from housingwire_scrape.sitemap_cache import get_article_urls_with_cache
    from housingwire_scrape.config import Config
except ImportError:
    scrape_article = None
    get_article_urls_with_cache = None
    Config = None


class HousingWireScraperAdapter(BaseScraper):
    """Adapter for HousingWire scraper"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.sitemap_url = self.config.get(
            "sitemap_url", "https://www.housingwire.com/sitemap_index.xml"
        )
        self._urls_cache = None

    def get_name(self) -> str:
        """Get scraper name"""
        return "housingwire"

    def get_initial_urls(self) -> List[str]:
        """Get initial URLs from sitemap"""
        if self._urls_cache:
            return self._urls_cache

        if not get_article_urls_with_cache:
            return []

        try:
            # Load config if available
            if Config:
                Config.load_from_env()
                Config.load_from_file()

            article_data = get_article_urls_with_cache(
                self.sitemap_url, force_refresh=False
            )
            self._urls_cache = [
                article.get("url") for article in article_data if article.get("url")
            ]
            return self._urls_cache or []
        except Exception:
            return []

    def scrape_url(self, url: str) -> ScraperResult:
        """Scrape a single URL"""
        if not scrape_article:
            return ScraperResult(
                url=url,
                success=False,
                error="HousingWire scraper not available",
            )

        try:
            article_data = scrape_article(url, session=None, max_retries=3)
            if article_data and not article_data.get("error"):
                # Parse date if available
                pub_date = None
                date_str = article_data.get("date")
                if date_str:
                    try:
                        from dateutil import parser
                        pub_date = parser.parse(date_str)
                    except Exception:
                        pass

                return ScraperResult(
                    url=url,
                    title=article_data.get("title"),
                    content=article_data.get("content"),
                    excerpt=article_data.get("summary"),
                    author=article_data.get("author"),
                    publication_date=pub_date,
                    category=article_data.get("category"),
                    tags=article_data.get("tags", []),
                    metadata={},
                    success=True,
                )
            else:
                error = article_data.get("error", "Failed to scrape article") if article_data else "No data returned"
                return ScraperResult(
                    url=url,
                    success=False,
                    error=error,
                )
        except Exception as e:
            return ScraperResult(
                url=url,
                success=False,
                error=str(e),
            )

    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        """Scrape multiple URLs"""
        results = []
        for url in urls:
            result = self.scrape_url(url)
            results.append(result)
            time.sleep(self.delay)
        return results

