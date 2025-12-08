"""
Base scraper interface
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class ScraperResult:
    """Scraper result data structure"""

    url: str
    title: Optional[str] = None
    content: Optional[str] = None
    excerpt: Optional[str] = None
    author: Optional[str] = None
    publication_date: Optional[datetime] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None
    success: bool = True
    error: Optional[str] = None


class BaseScraper(ABC):
    """Base scraper interface that all scrapers must implement"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize scraper with configuration"""
        self.config = config or {}
        self.delay = self.config.get("delay", 1.0)
        # Use SCRAPER_TIMEOUT from settings if not specified in config
        from app.core.config import settings

        self.timeout = self.config.get("timeout", settings.SCRAPER_TIMEOUT)

    @abstractmethod
    def get_name(self) -> str:
        """Get scraper name"""
        pass

    @abstractmethod
    def scrape_url(self, url: str) -> ScraperResult:
        """Scrape a single URL"""
        pass

    @abstractmethod
    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        """Scrape multiple URLs"""
        pass

    @abstractmethod
    def get_initial_urls(self) -> List[str]:
        """Get initial URLs to scrape (e.g., from sitemap)"""
        pass

    def resume_from_cursor(self, cursor_state: Dict[str, Any]) -> List[str]:
        """Resume scraping from cursor state"""
        # Default implementation: return all URLs after cursor position
        all_urls = self.get_initial_urls()
        last_url = cursor_state.get("last_url")
        if last_url and last_url in all_urls:
            last_index = all_urls.index(last_url)
            return all_urls[last_index + 1 :]
        return all_urls

    def update_cursor_state(
        self,
        current_url: str,
        position: int,
        additional_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Update cursor state for resume functionality"""
        return {
            "last_url": current_url,
            "last_position": position,
            "additional_data": additional_data or {},
        }
