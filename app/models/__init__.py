"""Database models"""

from app.models.user import User
from app.models.scraping_job import ScrapingJob
from app.models.scraping_task_run import ScrapingTaskRun
from app.models.scraped_data import ScrapedData
from app.models.scraper_cursor_state import ScraperCursorState
from app.models.permission import Permission, Role

# Import scraper-specific models
from app.models.scraper_specific import (
    # Reggora models
    ReggoraResource,
    ReggoraImage,
    ReggoraLink,
    ReggoraScrapingLog,
    ReggoraScrapingProgress,
    ReggoraScrapingSession,
    ReggoraSitemapUrl,
    # Fannie Mae models
    FannieMaePage,
    FannieMaePageLink,
    FannieMaePageImage,
    FannieMaePageDocument,
    FannieMaeNewsArticle,
    FannieMaeFinancialData,
    FannieMaeProductService,
    FannieMaeContactInfo,
    FannieMaeForm,
    FannieMaeDownloadedFile,
    FannieMaeScrapingSession,
    FannieMaeScrapingError,
    FannieMaeSitemapUrl,
    # HousingWire models
    HousingWireArticle,
    HousingWireTag,
    HousingWireCategory,
    HousingWireSitemapUrl,
)

__all__ = [
    "User",
    "ScrapingJob",
    "ScrapingTaskRun",
    "ScrapedData",
    "ScraperCursorState",
    "Permission",
    "Role",
    # Reggora models
    "ReggoraResource",
    "ReggoraImage",
    "ReggoraLink",
    "ReggoraScrapingLog",
    "ReggoraScrapingProgress",
    "ReggoraScrapingSession",
    "ReggoraSitemapUrl",
    # Fannie Mae models
    "FannieMaePage",
    "FannieMaePageLink",
    "FannieMaePageImage",
    "FannieMaePageDocument",
    "FannieMaeNewsArticle",
    "FannieMaeFinancialData",
    "FannieMaeProductService",
    "FannieMaeContactInfo",
    "FannieMaeForm",
    "FannieMaeDownloadedFile",
    "FannieMaeScrapingSession",
    "FannieMaeScrapingError",
    "FannieMaeSitemapUrl",
    # HousingWire models
    "HousingWireArticle",
    "HousingWireTag",
    "HousingWireCategory",
    "HousingWireSitemapUrl",
]

