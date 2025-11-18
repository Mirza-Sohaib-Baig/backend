"""
Fannie Mae scraper adapter
"""

import sys
import os
from typing import List, Dict, Any, Optional
from datetime import datetime
import asyncio

# Add parent directories to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../fanniemae-scraper"))

from app.scrapers.base import BaseScraper, ScraperResult

try:
    from scraper import FannieMaeScraper, ScrapingConfig
except ImportError:
    FannieMaeScraper = None
    ScrapingConfig = None


class FannieMaeScraperAdapter(BaseScraper):
    """Adapter for Fannie Mae scraper"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = self.config.get("base_url", "https://www.fanniemae.com")
        self.scraper = None
        self._urls_cache = None

    def get_name(self) -> str:
        """Get scraper name"""
        return "fannie_mae"

    async def _initialize_scraper(self):
        """Initialize the async scraper"""
        if not FannieMaeScraper:
            return None

        if not self.scraper:
            scraping_config = ScrapingConfig(
                base_url=self.base_url,
                request_delay=self.delay,
                timeout=self.timeout,
                database_url=self.config.get("database_url", ""),
            )
            self.scraper = FannieMaeScraper(scraping_config)
            await self.scraper.initialize()
        return self.scraper

    def get_initial_urls(self) -> List[str]:
        """Get initial URLs from sitemap"""
        if self._urls_cache:
            return self._urls_cache

        if not FannieMaeScraper:
            return []

        # Run async function in sync context
        async def fetch_urls():
            scraper = await self._initialize_scraper()
            if scraper:
                return await scraper.fetch_sitemap_urls()
            return []

        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        self._urls_cache = loop.run_until_complete(fetch_urls())
        return self._urls_cache or []

    def scrape_url(self, url: str) -> ScraperResult:
        """Scrape a single URL"""
        if not FannieMaeScraper:
            return ScraperResult(
                url=url,
                success=False,
                error="Fannie Mae scraper not available",
            )

        async def _scrape():
            scraper = await self._initialize_scraper()
            if not scraper:
                return ScraperResult(
                    url=url,
                    success=False,
                    error="Failed to initialize scraper",
                )

            page_response = await scraper.fetch_page(url)
            if not page_response:
                return ScraperResult(
                    url=url,
                    success=False,
                    error="Failed to fetch page",
                )

            page_data = scraper.extract_page_info(url, page_response["content"])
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
                },
                success=True,
            )

        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        return loop.run_until_complete(_scrape())

    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        """Scrape multiple URLs"""
        results = []
        for url in urls:
            result = self.scrape_url(url)
            results.append(result)
        return results

