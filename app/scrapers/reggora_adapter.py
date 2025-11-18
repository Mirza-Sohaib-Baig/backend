"""
Reggora scraper adapter
"""

import sys
import os
from typing import List, Dict, Any, Optional
from datetime import datetime
import time

# Add parent directories to path to import existing scrapers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../.."))

from app.scrapers.base import BaseScraper, ScraperResult

try:
    # Try to import the existing Reggora scraper
    from scraper import ReggoraScraper as OriginalReggoraScraper
except ImportError:
    # Fallback: create a minimal implementation
    OriginalReggoraScraper = None


class ReggoraScraperAdapter(BaseScraper):
    """Adapter for Reggora scraper"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = self.config.get("base_url", "https://www.reggora.com")
        if OriginalReggoraScraper:
            self.scraper = OriginalReggoraScraper(
                base_url=self.base_url, delay=self.delay
            )
        else:
            self.scraper = None

    def get_name(self) -> str:
        """Get scraper name"""
        return "reggora"

    def get_initial_urls(self) -> List[str]:
        """Get initial URLs from sitemap"""
        if self.scraper:
            return self.scraper.get_urls_from_sitemap()
        return []

    def scrape_url(self, url: str) -> ScraperResult:
        """Scrape a single URL"""
        if not self.scraper:
            return ScraperResult(
                url=url,
                success=False,
                error="Reggora scraper not available",
            )

        try:
            result = self.scraper.scrape_page(url)
            if result:
                return ScraperResult(
                    url=url,
                    title=result.get("title"),
                    content=result.get("content"),
                    excerpt=result.get("excerpt"),
                    author=result.get("author"),
                    publication_date=result.get("publication_date"),
                    category=result.get("category"),
                    tags=result.get("tags", []),
                    metadata={
                        "images": result.get("images", []),
                        "links": result.get("links", []),
                        "word_count": result.get("word_count"),
                    },
                    success=True,
                )
            else:
                return ScraperResult(
                    url=url,
                    success=False,
                    error="Failed to scrape page",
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

