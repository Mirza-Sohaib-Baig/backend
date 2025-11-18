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

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

