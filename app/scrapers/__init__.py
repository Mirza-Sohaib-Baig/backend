"""Unified scraper interface and native scrapers"""

from app.scrapers.base import BaseScraper, ScraperResult
from app.scrapers.factory import ScraperFactory
from app.scrapers.fannie_mae import FannieMaeScraper
from app.scrapers.housingwire import HousingWireScraper
from app.scrapers.reggora import ReggoraScraper

__all__ = [
    "BaseScraper",
    "ScraperResult",
    "ScraperFactory",
    "ReggoraScraper",
    "FannieMaeScraper",
    "HousingWireScraper",
]
