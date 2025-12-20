"""
HousingWire article schemas
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class HousingWireArticleResponse(BaseModel):
    """HousingWire article response schema"""

    id: int
    url: str
    title: str
    author: Optional[str] = None
    published_date: Optional[date] = None
    category: Optional[str] = None
    content: Optional[str] = None
    summary: Optional[str] = None
    scraped_at: datetime
    updated_at: datetime
    is_active: bool

    # Enhanced metadata fields
    author_link: Optional[str] = None
    author_bio: Optional[str] = None
    author_image_url: Optional[str] = None
    featured_image_url: Optional[str] = None
    primary_category: Optional[str] = None
    secondary_categories: Optional[List[str]] = None
    article_metadata: Optional[Dict[str, Any]] = None

    # Tags (from relationship)
    tags: Optional[List[str]] = None

    class Config:
        from_attributes = True


class HousingWireArticleList(BaseModel):
    """HousingWire article list response schema"""

    items: list[HousingWireArticleResponse]
    total: int
    page: int
    size: int
    pages: int


class HousingWireKeywordMatch(BaseModel):
    """Keyword match information"""

    keyword: str
    main_category: str
    subcategory: str
    score: float
    match_type: str
    priority: str
    relevance: str

    class Config:
        from_attributes = True


class HousingWireClassificationResponse(BaseModel):
    """Classification result for an article"""

    id: int
    article_id: int
    main_category: str
    subcategory: str
    confidence_score: float
    keyword_matches: Optional[List[HousingWireKeywordMatch]] = None
    classification_method: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class HousingWireClassificationListResponse(BaseModel):
    """List of classifications for an article"""

    article_id: int
    classifications: List[HousingWireClassificationResponse]
    total: int


class KeywordMappingResponse(BaseModel):
    """Keyword mapping response schema"""

    id: int
    main_category: str
    subcategory: str
    subcategory_variants: Optional[str] = None
    keyword_phrase: str
    priority: str
    relevance: str
    match_type: str
    polarity: str
    base_weight: float
    modifier: float
    multiplier: float
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class KeywordMappingListResponse(BaseModel):
    """List of keyword mappings"""

    items: List[KeywordMappingResponse]
    total: int
    page: int
    size: int
    pages: int
