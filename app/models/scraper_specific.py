"""
Scraper-specific database models
Each scraper maintains its own complete set of tables - NO unified scraped_data table
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    DECIMAL,
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base

# ============================================================================
# REGGORA SCRAPER MODELS
# ============================================================================


class ReggoraResource(Base):
    """Main table for Reggora resources/articles"""

    __tablename__ = "reggora_resources"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(500), unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    content = Column(Text)
    excerpt = Column(Text)
    author = Column(String(200))
    publication_date = Column(DateTime(timezone=True))
    last_modified = Column(DateTime(timezone=True))
    category = Column(String(100))  # resource, blog, case_study
    tags = Column(JSON)  # Array of tags stored as JSON
    meta_description = Column(Text)
    meta_keywords = Column(Text)
    word_count = Column(Integer)
    scraped_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    images = relationship("ReggoraImage", back_populates="resource", cascade="all, delete-orphan")
    links = relationship("ReggoraLink", back_populates="resource", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_reggora_resources_category", "category"),
        Index("idx_reggora_resources_scraped_at", "scraped_at"),
    )


class ReggoraImage(Base):
    """Images related to Reggora resources"""

    __tablename__ = "reggora_images"

    id = Column(Integer, primary_key=True, index=True)
    resource_id = Column(
        Integer,
        ForeignKey("reggora_resources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    url = Column(String(1000), nullable=False)
    alt_text = Column(String(500))
    caption = Column(Text)
    file_size = Column(Integer)
    width = Column(Integer)
    height = Column(Integer)
    scraped_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    resource = relationship("ReggoraResource", back_populates="images")


class ReggoraLink(Base):
    """Links related to Reggora resources"""

    __tablename__ = "reggora_links"

    id = Column(Integer, primary_key=True, index=True)
    resource_id = Column(
        Integer,
        ForeignKey("reggora_resources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    url = Column(String(1000), nullable=False)
    text = Column(String(500))
    is_internal = Column(Boolean, default=False)
    is_external = Column(Boolean, default=False)
    scraped_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    resource = relationship("ReggoraResource", back_populates="links")


class ReggoraScrapingLog(Base):
    """Scraping logs for Reggora scraper"""

    __tablename__ = "reggora_scraping_logs"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(500), nullable=False, index=True)
    status = Column(String(50), nullable=False)  # success, error, skipped
    error_message = Column(Text)
    response_time = Column(Integer)  # milliseconds
    scraped_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class ReggoraScrapingProgress(Base):
    """Scraping progress tracking for Reggora"""

    __tablename__ = "reggora_scraping_progress"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(500), unique=True, nullable=False, index=True)
    status = Column(String(50), nullable=False)  # pending, in_progress, completed, failed, skipped
    attempt_count = Column(Integer, default=0)
    last_attempt = Column(DateTime(timezone=True))
    error_message = Column(Text)
    response_time = Column(Integer)  # milliseconds
    resource_id = Column(Integer, ForeignKey("reggora_resources.id", ondelete="SET NULL"), nullable=True)
    session_id = Column(
        Integer,
        ForeignKey("reggora_scraping_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    resource = relationship("ReggoraResource", backref="scraping_progress")
    session = relationship("ReggoraScrapingSession", backref="progress_entries")


class ReggoraScrapingSession(Base):
    """Scraping session management for Reggora"""

    __tablename__ = "reggora_scraping_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_name = Column(String(200), nullable=False)
    total_urls = Column(Integer, default=0)
    completed_urls = Column(Integer, default=0)
    failed_urls = Column(Integer, default=0)
    skipped_urls = Column(Integer, default=0)
    status = Column(String(50), default="running")  # running, completed, paused, failed
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))
    last_activity = Column(DateTime(timezone=True), server_default=func.now())
    config = Column(JSON)  # JSON configuration


class ReggoraSitemapUrl(Base):
    """Sitemap URLs cache for Reggora"""

    __tablename__ = "reggora_sitemap_urls"

    id = Column(Integer, primary_key=True, index=True)
    sitemap_url = Column(Text, nullable=False, index=True)
    page_url = Column(String(500), nullable=False, unique=True, index=True)
    last_modified = Column(DateTime(timezone=True))
    change_frequency = Column(String(20))
    priority = Column(DECIMAL(3, 2))
    discovered_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("idx_reggora_sitemap_urls_page_url", "page_url"),)


# ============================================================================
# FANNIE MAE SCRAPER MODELS
# ============================================================================


class FannieMaePage(Base):
    """Main table for Fannie Mae pages"""

    __tablename__ = "fannie_mae_pages"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    url = Column(String(1000), unique=True, nullable=False, index=True)
    title = Column(Text)
    content = Column(Text)
    useful_content = Column(Text)  # Extracted useful content (not full HTML)
    page_type = Column(String(50))  # 'home', 'data', 'news', 'about', 'products', 'services', etc.
    section = Column(String(100))  # 'single-family', 'multifamily', 'capital-markets', 'corporate', etc.
    scraped_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    last_modified = Column(DateTime(timezone=True))
    status_code = Column(Integer)
    content_length = Column(Integer)
    meta_description = Column(Text)
    meta_keywords = Column(Text)
    canonical_url = Column(String(1000))
    robots_meta = Column(Text)
    local_file_path = Column(Text)  # Path to downloaded file if it's a document
    file_type = Column(String(20))  # Type of file if downloaded

    # Enhanced metadata fields
    author = Column(Text)
    publish_date = Column(DateTime(timezone=True))
    modified_date = Column(DateTime(timezone=True))
    category = Column(Text)
    tags = Column(JSON)  # Array of tags
    language = Column(String(10), default="en")
    word_count = Column(Integer)
    reading_time = Column(Integer)  # Estimated reading time in minutes
    social_media_links = Column(JSON)  # Social media sharing links
    related_articles = Column(JSON)  # Array of related article URLs
    content_rating = Column(String(20))
    content_source = Column(String(100))
    content_license = Column(String(100))
    geographic_scope = Column(String(100))
    target_audience = Column(String(100))
    content_format = Column(String(50))  # Format (article, press-release, report, etc.)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    page_links = relationship("FannieMaePageLink", back_populates="page", cascade="all, delete-orphan")
    page_images = relationship("FannieMaePageImage", back_populates="page", cascade="all, delete-orphan")
    page_documents = relationship("FannieMaePageDocument", back_populates="page", cascade="all, delete-orphan")
    news_articles = relationship("FannieMaeNewsArticle", back_populates="page", cascade="all, delete-orphan")
    financial_data = relationship("FannieMaeFinancialData", back_populates="page", cascade="all, delete-orphan")
    products_services = relationship("FannieMaeProductService", back_populates="page", cascade="all, delete-orphan")
    contact_info = relationship("FannieMaeContactInfo", back_populates="page", cascade="all, delete-orphan")
    forms = relationship("FannieMaeForm", back_populates="page", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_fannie_mae_pages_type", "page_type"),
        Index("idx_fannie_mae_pages_section", "section"),
        Index("idx_fannie_mae_pages_scraped_at", "scraped_at"),
        Index("idx_fannie_mae_pages_created_at", "created_at"),
    )


class FannieMaePageLink(Base):
    """Links found on Fannie Mae pages"""

    __tablename__ = "fannie_mae_page_links"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    source_page_id = Column(
        String(36),
        ForeignKey("fannie_mae_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_url = Column(Text, nullable=False)
    link_text = Column(Text)
    link_type = Column(String(50))  # 'internal', 'external', 'email', 'phone'
    anchor_text = Column(Text)
    rel_attributes = Column(Text)  # 'nofollow', 'sponsored', etc.
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    page = relationship("FannieMaePage", back_populates="page_links")

    __table_args__ = (
        Index("idx_fannie_mae_page_links_target", "target_url"),
        Index("idx_fannie_mae_page_links_type", "link_type"),
    )


class FannieMaePageImage(Base):
    """Images found on Fannie Mae pages"""

    __tablename__ = "fannie_mae_page_images"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    page_id = Column(
        String(36),
        ForeignKey("fannie_mae_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    image_url = Column(Text, nullable=False)
    alt_text = Column(Text)
    title = Column(Text)
    width = Column(Integer)
    height = Column(Integer)
    file_size = Column(Integer)
    file_type = Column(String(20))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    page = relationship("FannieMaePage", back_populates="page_images")

    __table_args__ = (Index("idx_fannie_mae_page_images_type", "file_type"),)


class FannieMaePageDocument(Base):
    """Documents found on Fannie Mae pages"""

    __tablename__ = "fannie_mae_page_documents"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    page_id = Column(
        String(36),
        ForeignKey("fannie_mae_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_url = Column(Text, nullable=False)
    document_name = Column(Text)
    file_type = Column(String(20))
    file_size = Column(Integer)
    download_path = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    page = relationship("FannieMaePage", back_populates="page_documents")


class FannieMaeNewsArticle(Base):
    """News articles and press releases from Fannie Mae"""

    __tablename__ = "fannie_mae_news_articles"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    page_id = Column(
        String(36),
        ForeignKey("fannie_mae_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    headline = Column(Text, nullable=False)
    summary = Column(Text)
    author = Column(Text)
    publish_date = Column(Date)
    article_type = Column(String(50))  # 'press-release', 'news', 'announcement', 'blog'
    tags = Column(JSON)  # Array of tags
    featured_image_url = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    page = relationship("FannieMaePage", back_populates="news_articles")

    __table_args__ = (
        Index("idx_fannie_mae_news_articles_date", "publish_date"),
        Index("idx_fannie_mae_news_articles_type", "article_type"),
    )


class FannieMaeFinancialData(Base):
    """Financial data and reports from Fannie Mae"""

    __tablename__ = "fannie_mae_financial_data"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    page_id = Column(
        String(36),
        ForeignKey("fannie_mae_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    data_type = Column(String(100))  # 'loan-performance', 'issuance-data', 'financial-results', etc.
    report_period = Column(String(50))  # 'Q1-2024', '2024', etc.
    data_category = Column(String(100))  # 'single-family', 'multifamily', 'capital-markets'
    file_url = Column(Text)
    file_type = Column(String(20))
    data_points = Column(JSON)  # Store structured data as JSON
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    page = relationship("FannieMaePage", back_populates="financial_data")

    __table_args__ = (
        Index("idx_fannie_mae_financial_data_type", "data_type"),
        Index("idx_fannie_mae_financial_data_category", "data_category"),
        Index("idx_fannie_mae_financial_data_period", "report_period"),
    )


class FannieMaeProductService(Base):
    """Products and services information from Fannie Mae"""

    __tablename__ = "fannie_mae_products_services"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    page_id = Column(
        String(36),
        ForeignKey("fannie_mae_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = Column(Text, nullable=False)
    description = Column(Text)
    category = Column(String(100))  # 'lending', 'technology', 'data', 'analytics'
    target_audience = Column(String(100))  # 'lenders', 'investors', 'borrowers'
    features = Column(JSON)  # Array of features
    pricing_info = Column(Text)
    availability_status = Column(String(50))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    page = relationship("FannieMaePage", back_populates="products_services")

    __table_args__ = (
        Index("idx_fannie_mae_products_category", "category"),
        Index("idx_fannie_mae_products_audience", "target_audience"),
    )


class FannieMaeContactInfo(Base):
    """Contact information from Fannie Mae pages"""

    __tablename__ = "fannie_mae_contact_info"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    page_id = Column(
        String(36),
        ForeignKey("fannie_mae_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_type = Column(String(50))  # 'phone', 'email', 'address', 'social'
    contact_value = Column(Text, nullable=False)
    department = Column(String(100))
    purpose = Column(String(100))  # 'general', 'support', 'sales', 'media'
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    page = relationship("FannieMaePage", back_populates="contact_info")

    __table_args__ = (
        Index("idx_fannie_mae_contact_type", "contact_type"),
        Index("idx_fannie_mae_contact_department", "department"),
    )


class FannieMaeForm(Base):
    """Form information from Fannie Mae pages"""

    __tablename__ = "fannie_mae_forms"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    page_id = Column(
        String(36),
        ForeignKey("fannie_mae_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    form_name = Column(Text)
    form_action = Column(Text)
    form_method = Column(String(10))
    form_fields = Column(JSON)  # Store form fields as JSON
    purpose = Column(String(100))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    page = relationship("FannieMaePage", back_populates="forms")

    __table_args__ = (Index("idx_fannie_mae_forms_purpose", "purpose"),)


class FannieMaeDownloadedFile(Base):
    """Downloaded files metadata for Fannie Mae scraper"""

    __tablename__ = "fannie_mae_downloaded_files"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    original_url = Column(Text, unique=True, nullable=False, index=True)
    local_file_path = Column(Text, nullable=False, index=True)
    file_type = Column(String(20), index=True)
    file_size = Column(Integer)
    download_date = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    last_accessed = Column(DateTime(timezone=True), server_default=func.now())
    download_successful = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class FannieMaeScrapingSession(Base):
    """Scraping session tracking for Fannie Mae"""

    __tablename__ = "fannie_mae_scraping_sessions"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    session_name = Column(String(100))
    start_time = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    end_time = Column(DateTime(timezone=True))
    total_pages = Column(Integer, default=0)
    successful_pages = Column(Integer, default=0)
    failed_pages = Column(Integer, default=0)
    status = Column(String(20), default="running")  # 'running', 'completed', 'failed', 'paused'
    error_log = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("idx_fannie_mae_sessions_status", "status"),)


class FannieMaeScrapingError(Base):
    """Scraping errors for Fannie Mae"""

    __tablename__ = "fannie_mae_scraping_errors"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    session_id = Column(
        String(36),
        ForeignKey("fannie_mae_scraping_sessions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    url = Column(Text, nullable=False)
    error_type = Column(String(100))
    error_message = Column(Text)
    http_status_code = Column(Integer)
    occurred_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    # Relationships
    session = relationship("FannieMaeScrapingSession", backref="errors")

    __table_args__ = (Index("idx_fannie_mae_errors_type", "error_type"),)


class FannieMaeSitemapUrl(Base):
    """Sitemap URLs cache for Fannie Mae"""

    __tablename__ = "fannie_mae_sitemap_urls"

    id = Column(String(36), primary_key=True)  # UUID stored as string
    sitemap_url = Column(Text, nullable=False, index=True)
    page_url = Column(Text, nullable=False, index=True)
    last_modified = Column(DateTime(timezone=True))
    change_frequency = Column(String(20))
    priority = Column(DECIMAL(3, 2))
    discovered_at = Column(DateTime(timezone=True), server_default=func.now())


# ============================================================================
# HOUSINGWIRE SCRAPER MODELS
# ============================================================================

# Association table for many-to-many relationship between articles and tags
housingwire_article_tags = Table(
    "housingwire_article_tags",
    Base.metadata,
    Column(
        "article_id",
        Integer,
        ForeignKey("housingwire_articles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "tag_id",
        Integer,
        ForeignKey("housingwire_tags.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class HousingWireArticle(Base):
    """Main table for HousingWire articles"""

    __tablename__ = "housingwire_articles"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(500), unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    author = Column(String(200))
    published_date = Column(Date, index=True)
    category = Column(String(100), index=True)
    content = Column(Text)
    summary = Column(Text)
    scraped_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    is_active = Column(Boolean, default=True)

    # Enhanced metadata fields
    author_link = Column(String(500), nullable=True)  # URL to author page
    author_bio = Column(Text, nullable=True)  # Author biography
    author_image_url = Column(String(1000), nullable=True)  # URL to author profile image
    featured_image_url = Column(String(1000), nullable=True)  # URL to featured/header image
    primary_category = Column(String(100), nullable=True, index=True)  # Primary category
    secondary_categories = Column(JSON, nullable=True)  # Array of secondary categories
    article_metadata = Column(
        JSON, nullable=True
    )  # Additional metadata (author_role, all_categories, content_paragraph_count, etc.)

    # Relationships
    tags = relationship("HousingWireTag", secondary=housingwire_article_tags, back_populates="articles")
    classifications = relationship(
        "HousingWireArticleClassification", back_populates="article", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_housingwire_articles_category", "category"),
        Index("idx_housingwire_articles_published_date", "published_date"),
        Index("idx_housingwire_articles_primary_category", "primary_category"),
    )


class HousingWireTag(Base):
    """Tags for HousingWire articles"""

    __tablename__ = "housingwire_tags"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    articles = relationship("HousingWireArticle", secondary=housingwire_article_tags, back_populates="tags")


class HousingWireCategory(Base):
    """Categories for HousingWire articles"""

    __tablename__ = "housingwire_categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    slug = Column(String(100), unique=True, nullable=False)
    description = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class HousingWireSitemapUrl(Base):
    """Sitemap URLs cache for HousingWire"""

    __tablename__ = "housingwire_sitemap_urls"

    id = Column(Integer, primary_key=True, index=True)
    sitemap_url = Column(Text, nullable=False, index=True)
    page_url = Column(String(500), nullable=False, unique=True, index=True)
    last_modified = Column(DateTime(timezone=True))
    change_frequency = Column(String(20))
    priority = Column(DECIMAL(3, 2))
    discovered_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("idx_housingwire_sitemap_urls_page_url", "page_url"),)


class HousingWireKeywordMapping(Base):
    """Keyword-to-category mappings for classification"""

    __tablename__ = "housingwire_keyword_mappings"

    id = Column(Integer, primary_key=True, index=True)
    main_category = Column(String(200), nullable=False, index=True)
    subcategory = Column(String(200), nullable=False, index=True)
    subcategory_variants = Column(String(500), nullable=True)  # comma-separated variants
    keyword_phrase = Column(String(500), nullable=False, index=True)  # the keyword/phrase to match
    priority = Column(String(20), nullable=False)  # High, Medium, Low
    relevance = Column(String(50), nullable=False)  # Mandatory, Direct, Integration, etc.
    match_type = Column(String(20), nullable=False, index=True)  # PHRASE, TERM, ACRONYM
    polarity = Column(String(20), nullable=False)  # Include, Exclude
    base_weight = Column(DECIMAL(5, 2), nullable=False)  # calculated from priority
    modifier = Column(DECIMAL(5, 2), nullable=False)  # from relevance
    multiplier = Column(DECIMAL(5, 2), nullable=False)  # from match type
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_keyword_mappings_main_category", "main_category"),
        Index("idx_keyword_mappings_subcategory", "subcategory"),
        Index("idx_keyword_mappings_keyword_phrase", "keyword_phrase"),
        Index("idx_keyword_mappings_match_type", "match_type"),
    )


class HousingWireClassificationConfig(Base):
    """Scoring configuration for classification algorithm"""

    __tablename__ = "housingwire_classification_config"

    id = Column(Integer, primary_key=True, index=True)
    config_type = Column(String(50), nullable=False)  # 'priority', 'relevance', 'match_type'
    config_key = Column(String(100), nullable=False)  # e.g., 'High', 'Direct', 'PHRASE'
    base_weight = Column(DECIMAL(5, 2), nullable=True)  # for priority
    modifier = Column(DECIMAL(5, 2), nullable=True)  # for relevance
    multiplier = Column(DECIMAL(5, 2), nullable=True)  # for match type
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (UniqueConstraint("config_type", "config_key", name="uq_classification_config_type_key"),)


class HousingWireArticleClassification(Base):
    """Classification results for HousingWire articles"""

    __tablename__ = "housingwire_article_classifications"

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("housingwire_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    main_category = Column(String(200), nullable=False, index=True)
    subcategory = Column(String(200), nullable=False, index=True)
    confidence_score = Column(DECIMAL(5, 2), nullable=False, index=True)  # aggregated score
    keyword_matches = Column(JSON, nullable=True)  # array of matched keywords with individual scores
    classification_method = Column(
        String(50), nullable=False, default="weighted_algorithm"
    )  # 'weighted_algorithm', 'manual', etc.
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    article = relationship("HousingWireArticle", back_populates="classifications")

    __table_args__ = (
        Index("idx_article_classifications_article_id", "article_id"),
        Index("idx_article_classifications_main_category", "main_category"),
        Index("idx_article_classifications_subcategory", "subcategory"),
        Index("idx_article_classifications_confidence_score", "confidence_score"),
    )
