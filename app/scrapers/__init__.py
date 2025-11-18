"""Unified scraper interface and adapters"""

from app.scrapers.base import BaseScraper, ScraperResult
from app.scrapers.reggora_adapter import ReggoraScraperAdapter
from app.scrapers.fanniemae_adapter import FannieMaeScraperAdapter
from app.scrapers.housingwire_adapter import HousingWireScraperAdapter
from app.scrapers.factory import ScraperFactory

__all__ = [
    "BaseScraper",
    "ScraperResult",
    "ReggoraScraperAdapter",
    "FannieMaeScraperAdapter",
    "HousingWireScraperAdapter",
    "ScraperFactory",
]

