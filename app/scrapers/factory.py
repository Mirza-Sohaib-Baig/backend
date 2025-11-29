"""
Scraper factory for creating scraper instances
"""

from typing import Dict, Any, Optional, Type
from app.scrapers.base import BaseScraper
from app.scrapers.reggora import ReggoraScraper
from app.scrapers.fannie_mae import FannieMaeScraper
from app.scrapers.housingwire import HousingWireScraper
from app.models.scraping_job import ScraperType


class ScraperFactory:
    """Factory for creating scraper instances"""

    _scrapers: Dict[ScraperType, Type[BaseScraper]] = {
        ScraperType.REGGORA: ReggoraScraper,
        ScraperType.FANNIE_MAE: FannieMaeScraper,
        ScraperType.HOUSINGWIRE: HousingWireScraper,
    }

    @classmethod
    def create_scraper(
        cls, scraper_type: ScraperType, config: Optional[Dict[str, Any]] = None
    ) -> BaseScraper:
        """Create a scraper instance"""
        scraper_class: Optional[Type[BaseScraper]] = cls._scrapers.get(scraper_type)
        if not scraper_class:
            raise ValueError(f"Unknown scraper type: {scraper_type}")

        return scraper_class(config or {})
