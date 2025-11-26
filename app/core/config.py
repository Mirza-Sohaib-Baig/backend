"""
Application configuration
"""

from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings"""

    # Project
    PROJECT_NAME: str = "Unified Web Scraper Platform"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = Field(default=False, env="DEBUG")
    HOST: str = Field(default="0.0.0.0", env="HOST")
    PORT: int = Field(default=8000, env="PORT")

    # CORS
    CORS_ORIGINS: str = Field(
        default="http://localhost:3000,http://localhost:5173",
        env="CORS_ORIGINS",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        """Get CORS origins as a list"""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    # Database
    DATABASE_URL: str = Field(..., env="DATABASE_URL")
    DB_ECHO: bool = Field(default=False, env="DB_ECHO")

    # JWT
    SECRET_KEY: str = Field(..., env="SECRET_KEY")
    ALGORITHM: str = Field(default="HS256", env="ALGORITHM")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30, env="ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, env="REFRESH_TOKEN_EXPIRE_DAYS")

    # Redis (for scheduler)
    REDIS_URL: Optional[str] = Field(default=None, env="REDIS_URL")

    # Scraper settings
    DEFAULT_SCRAPER_DELAY: float = Field(default=1.0, env="DEFAULT_SCRAPER_DELAY")
    MAX_CONCURRENT_SCRAPERS: int = Field(
        default=3, env="MAX_CONCURRENT_SCRAPERS"
    )
    SCRAPER_TIMEOUT: int = Field(default=30, env="SCRAPER_TIMEOUT")
    SCRAPER_BATCH_SIZE: int = Field(default=50, env="SCRAPER_BATCH_SIZE")
    
    # Scraper-specific delays (can override DEFAULT_SCRAPER_DELAY)
    REGGORA_SCRAPER_DELAY: float = Field(default=None, env="REGGORA_SCRAPER_DELAY")
    FANNIE_MAE_SCRAPER_DELAY: float = Field(default=None, env="FANNIE_MAE_SCRAPER_DELAY")
    HOUSINGWIRE_SCRAPER_DELAY: float = Field(default=None, env="HOUSINGWIRE_SCRAPER_DELAY")
    
    # Scraper-specific batch sizes (can override SCRAPER_BATCH_SIZE)
    REGGORA_SCRAPER_BATCH_SIZE: int = Field(default=None, env="REGGORA_SCRAPER_BATCH_SIZE")
    FANNIE_MAE_SCRAPER_BATCH_SIZE: int = Field(default=None, env="FANNIE_MAE_SCRAPER_BATCH_SIZE")
    HOUSINGWIRE_SCRAPER_BATCH_SIZE: int = Field(default=None, env="HOUSINGWIRE_SCRAPER_BATCH_SIZE")
    
    # Scraper-specific download directories
    REGGORA_DOWNLOADS_DIR: str = Field(default="downloads/reggora", env="REGGORA_DOWNLOADS_DIR")
    FANNIE_MAE_DOWNLOADS_DIR: str = Field(default="downloads/fannie_mae", env="FANNIE_MAE_DOWNLOADS_DIR")
    HOUSINGWIRE_DOWNLOADS_DIR: str = Field(default="downloads/housingwire", env="HOUSINGWIRE_DOWNLOADS_DIR")
    
    def get_scraper_delay(self, scraper_type: str) -> float:
        """Get delay for a specific scraper type"""
        delay_map = {
            "reggora": self.REGGORA_SCRAPER_DELAY,
            "fannie_mae": self.FANNIE_MAE_SCRAPER_DELAY,
            "housingwire": self.HOUSINGWIRE_SCRAPER_DELAY,
        }
        return delay_map.get(scraper_type.lower()) or self.DEFAULT_SCRAPER_DELAY
    
    def get_scraper_batch_size(self, scraper_type: str) -> int:
        """Get batch size for a specific scraper type"""
        batch_size_map = {
            "reggora": self.REGGORA_SCRAPER_BATCH_SIZE,
            "fannie_mae": self.FANNIE_MAE_SCRAPER_BATCH_SIZE,
            "housingwire": self.HOUSINGWIRE_SCRAPER_BATCH_SIZE,
        }
        return batch_size_map.get(scraper_type.lower()) or self.SCRAPER_BATCH_SIZE

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

