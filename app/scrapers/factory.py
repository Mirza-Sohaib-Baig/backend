"""
Scraper factory for creating scraper instances
"""

from typing import Dict, Any, Optional
from app.scrapers.base import BaseScraper
from app.scrapers.reggora_adapter import ReggoraScraperAdapter
from app.scrapers.fanniemae_adapter import FannieMaeScraperAdapter
from app.scrapers.housingwire_adapter import HousingWireScraperAdapter
from app.models.scraping_job import ScraperType


class ScraperFactory:
    """Factory for creating scraper instances"""

    _scrapers = {
        ScraperType.REGGORA: ReggoraScraperAdapter,
        ScraperType.FANNIE_MAE: FannieMaeScraperAdapter,
        ScraperType.HOUSINGWIRE: HousingWireScraperAdapter,
    }

    @classmethod
    def create_scraper(
        cls, scraper_type: ScraperType, config: Optional[Dict[str, Any]] = None
    ) -> BaseScraper:
        """Create a scraper instance"""
        scraper_class = cls._scrapers.get(scraper_type)
        if not scraper_class:
            raise ValueError(f"Unknown scraper type: {scraper_type}")

        return scraper_class(config or {})

