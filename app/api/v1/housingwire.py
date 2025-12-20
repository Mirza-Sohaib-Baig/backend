"""
HousingWire articles endpoints
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, require_permission
from app.core.permissions import Permission
from app.models.scraper_specific import HousingWireArticle, HousingWireArticleClassification, HousingWireKeywordMapping
from app.models.user import User
from app.schemas.housingwire_article import (
    HousingWireArticleList,
    HousingWireArticleResponse,
    HousingWireClassificationListResponse,
    HousingWireClassificationResponse,
    KeywordMappingListResponse,
    KeywordMappingResponse,
)
from app.seeders.housingwire_keyword_mappings_seeder import HousingWireKeywordMappingsSeeder
from app.services.housingwire_classification_service import HousingWireClassificationService

router = APIRouter()


@router.get("", response_model=HousingWireArticleList)
def get_housingwire_articles(
    search: Optional[str] = Query(None, description="Search in title, content, author, and summary"),
    primary_category: Optional[str] = Query(None, description="Filter by primary category"),
    secondary_category: Optional[str] = Query(
        None, description="Filter by secondary category (checks if category exists in secondary_categories JSON array)"
    ),
    author: Optional[str] = Query(None, description="Filter by author name"),
    published_from: Optional[str] = Query(None, description="Filter articles published from this date (YYYY-MM-DD)"),
    published_to: Optional[str] = Query(None, description="Filter articles published to this date (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Items per page"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get HousingWire articles with search, pagination, and filtering.

    Supports:
    - Search across title, content, author, and summary
    - Filter by primary category
    - Filter by secondary category (checks JSON array)
    - Filter by author
    - Filter by publication date range
    - Pagination
    """
    from datetime import datetime as dt

    # Base query - only active articles
    query = db.query(HousingWireArticle).filter(HousingWireArticle.is_active == True)

    # Search functionality - search in title, content, author, and summary
    if search:
        search_filter = or_(
            HousingWireArticle.title.ilike(f"%{search}%"),
            HousingWireArticle.content.ilike(f"%{search}%"),
            HousingWireArticle.author.ilike(f"%{search}%"),
            HousingWireArticle.summary.ilike(f"%{search}%"),
        )
        query = query.filter(search_filter)

    # Filter by primary category
    if primary_category:
        query = query.filter(HousingWireArticle.primary_category == primary_category)

    # Filter by secondary category (check if category exists in JSON array)
    if secondary_category:
        # PostgreSQL JSON array contains check
        # Use the @> operator for JSON array containment
        import json

        from sqlalchemy.dialects.postgresql import JSON

        # Create a JSON array with the category to search for
        search_array = json.dumps([secondary_category])
        # Use PostgreSQL's @> operator - this checks if left JSON contains right JSON
        # Cast the search array to JSON type for proper comparison
        query = query.filter(HousingWireArticle.secondary_categories.op("@>")(search_array))

    # Filter by author
    if author:
        query = query.filter(HousingWireArticle.author.ilike(f"%{author}%"))

    # Filter by publication date range
    if published_from:
        try:
            from_date = dt.strptime(published_from, "%Y-%m-%d").date()
            query = query.filter(HousingWireArticle.published_date >= from_date)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid published_from date format. Use YYYY-MM-DD",
            ) from exc

    if published_to:
        try:
            to_date = dt.strptime(published_to, "%Y-%m-%d").date()
            query = query.filter(HousingWireArticle.published_date <= to_date)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid published_to date format. Use YYYY-MM-DD",
            ) from exc

    # Get total count before pagination
    total = query.count()

    # Order by published date (newest first), then by scraped_at
    query = query.order_by(
        desc(HousingWireArticle.published_date),
        desc(HousingWireArticle.scraped_at),
    )

    # Apply pagination
    items = query.offset((page - 1) * size).limit(size).all()

    # Convert articles to response format with tags as strings
    article_responses = []
    for article in items:
        # Convert tags relationship to list of strings
        tags_list = [tag.name for tag in article.tags] if article.tags else []
        # Convert article to dict, excluding the tags relationship
        article_dict = {
            "id": article.id,
            "url": article.url,
            "title": article.title,
            "author": article.author,
            "published_date": article.published_date,
            "category": article.category,
            "content": article.content,
            "summary": article.summary,
            "scraped_at": article.scraped_at,
            "updated_at": article.updated_at,
            "is_active": article.is_active,
            "author_link": article.author_link,
            "author_bio": article.author_bio,
            "author_image_url": article.author_image_url,
            "featured_image_url": article.featured_image_url,
            "primary_category": article.primary_category,
            "secondary_categories": article.secondary_categories,
            "article_metadata": article.article_metadata,
            "tags": tags_list,  # Add tags as strings
        }
        # Create response object from dict
        article_responses.append(HousingWireArticleResponse.model_validate(article_dict))

    pages = (total + size - 1) // size if total > 0 else 0

    return {
        "items": article_responses,
        "total": total,
        "page": page,
        "size": size,
        "pages": pages,
    }


@router.get("/{article_id}", response_model=HousingWireArticleResponse)
def get_housingwire_article(
    article_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get a specific HousingWire article by ID"""
    article = (
        db.query(HousingWireArticle)
        .filter(
            HousingWireArticle.id == article_id,
            HousingWireArticle.is_active == True,
        )
        .first()
    )

    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article not found",
        )

    # Convert tags relationship to list of strings
    tags_list = [tag.name for tag in article.tags] if article.tags else []

    # Convert article to dict with tags as strings
    article_dict = {
        "id": article.id,
        "url": article.url,
        "title": article.title,
        "author": article.author,
        "published_date": article.published_date,
        "category": article.category,
        "content": article.content,
        "summary": article.summary,
        "scraped_at": article.scraped_at,
        "updated_at": article.updated_at,
        "is_active": article.is_active,
        "author_link": article.author_link,
        "author_bio": article.author_bio,
        "author_image_url": article.author_image_url,
        "featured_image_url": article.featured_image_url,
        "primary_category": article.primary_category,
        "secondary_categories": article.secondary_categories,
        "article_metadata": article.article_metadata,
        "tags": tags_list,  # Add tags as strings
    }

    # Create response object from dict
    return HousingWireArticleResponse.model_validate(article_dict)


@router.delete("/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_housingwire_article(
    article_id: int,
    current_user: User = Depends(require_permission(Permission.DATA_DELETE)),
    db: Session = Depends(get_db),
):
    """
    Delete a HousingWire article by ID.

    Requires DATA_DELETE permission.
    """
    article = db.query(HousingWireArticle).filter(HousingWireArticle.id == article_id).first()

    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article not found",
        )

    # Delete the article (hard delete)
    db.delete(article)
    db.commit()

    return None


@router.get("/{article_id}/classifications", response_model=HousingWireClassificationListResponse)
def get_article_classifications(
    article_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get classification results for a specific article.

    Returns all classifications with confidence scores and matched keywords.
    """
    # Verify article exists
    article = (
        db.query(HousingWireArticle)
        .filter(
            HousingWireArticle.id == article_id,
            HousingWireArticle.is_active == True,
        )
        .first()
    )

    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article not found",
        )

    # Get classifications
    classifications = (
        db.query(HousingWireArticleClassification)
        .filter(HousingWireArticleClassification.article_id == article_id)
        .order_by(desc(HousingWireArticleClassification.confidence_score))
        .all()
    )

    # Convert keyword_matches JSON to list of keyword match objects
    classification_responses = []
    for classification in classifications:
        keyword_matches = None
        if classification.keyword_matches:
            from app.schemas.housingwire_article import HousingWireKeywordMatch

            keyword_matches = [
                HousingWireKeywordMatch.model_validate(match) for match in classification.keyword_matches
            ]

        classification_responses.append(
            HousingWireClassificationResponse(
                id=classification.id,
                article_id=classification.article_id,
                main_category=classification.main_category,
                subcategory=classification.subcategory,
                confidence_score=float(classification.confidence_score),
                keyword_matches=keyword_matches,
                classification_method=classification.classification_method,
                created_at=classification.created_at,
                updated_at=classification.updated_at,
            )
        )

    return {
        "article_id": article_id,
        "classifications": classification_responses,
        "total": len(classification_responses),
    }


@router.get("/classifications", response_model=dict)
def get_articles_with_classifications(
    main_category: Optional[str] = Query(None, description="Filter by main category"),
    subcategory: Optional[str] = Query(None, description="Filter by subcategory"),
    min_confidence_score: Optional[float] = Query(None, ge=0, le=10, description="Minimum confidence score"),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Items per page"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    List articles with their classifications.

    Filterable by main_category, subcategory, and minimum confidence score.
    """
    # Base query for classifications
    query = (
        db.query(HousingWireArticleClassification).join(HousingWireArticle).filter(HousingWireArticle.is_active == True)
    )

    # Apply filters
    if main_category:
        query = query.filter(HousingWireArticleClassification.main_category == main_category)
    if subcategory:
        query = query.filter(HousingWireArticleClassification.subcategory == subcategory)
    if min_confidence_score is not None:
        query = query.filter(HousingWireArticleClassification.confidence_score >= min_confidence_score)

    # Get total count
    total = query.count()

    # Apply pagination
    items = (
        query.order_by(desc(HousingWireArticleClassification.confidence_score))
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )

    # Group by article and build response
    article_classifications = {}
    for classification in items:
        article_id = classification.article_id
        if article_id not in article_classifications:
            article_classifications[article_id] = []

        keyword_matches = None
        if classification.keyword_matches:
            from app.schemas.housingwire_article import HousingWireKeywordMatch

            keyword_matches = [
                HousingWireKeywordMatch.model_validate(match) for match in classification.keyword_matches
            ]

        article_classifications[article_id].append(
            HousingWireClassificationResponse(
                id=classification.id,
                article_id=classification.article_id,
                main_category=classification.main_category,
                subcategory=classification.subcategory,
                confidence_score=float(classification.confidence_score),
                keyword_matches=keyword_matches,
                classification_method=classification.classification_method,
                created_at=classification.created_at,
                updated_at=classification.updated_at,
            )
        )

    pages = (total + size - 1) // size if total > 0 else 0

    return {
        "items": [
            {
                "article_id": article_id,
                "classifications": classifications,
            }
            for article_id, classifications in article_classifications.items()
        ],
        "total": total,
        "page": page,
        "size": size,
        "pages": pages,
    }


@router.post("/classifications/reclassify/{article_id}", response_model=HousingWireClassificationListResponse)
def reclassify_article(
    article_id: int,
    current_user: User = Depends(require_permission(Permission.JOB_UPDATE)),
    db: Session = Depends(get_db),
):
    """
    Manually trigger re-classification of an article.

    Useful for testing or after keyword mapping updates.
    Requires DATA_UPDATE permission.
    """
    # Get article
    article = (
        db.query(HousingWireArticle)
        .filter(
            HousingWireArticle.id == article_id,
            HousingWireArticle.is_active == True,
        )
        .first()
    )

    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article not found",
        )

    # Re-classify
    classifier = HousingWireClassificationService()
    classifications = classifier.classify_article(article, db)

    db.commit()

    # Build response
    classification_responses = []
    for classification in classifications:
        keyword_matches = None
        if classification.keyword_matches:
            from app.schemas.housingwire_article import HousingWireKeywordMatch

            keyword_matches = [
                HousingWireKeywordMatch.model_validate(match) for match in classification.keyword_matches
            ]

        classification_responses.append(
            HousingWireClassificationResponse(
                id=classification.id,
                article_id=classification.article_id,
                main_category=classification.main_category,
                subcategory=classification.subcategory,
                confidence_score=float(classification.confidence_score),
                keyword_matches=keyword_matches,
                classification_method=classification.classification_method,
                created_at=classification.created_at,
                updated_at=classification.updated_at,
            )
        )

    return {
        "article_id": article_id,
        "classifications": classification_responses,
        "total": len(classification_responses),
    }


@router.get("/keyword-mappings", response_model=KeywordMappingListResponse)
def get_keyword_mappings(
    main_category: Optional[str] = Query(None, description="Filter by main category"),
    subcategory: Optional[str] = Query(None, description="Filter by subcategory"),
    match_type: Optional[str] = Query(None, description="Filter by match type"),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Items per page"),
    current_user: User = Depends(require_permission(Permission.DATA_READ)),
    db: Session = Depends(get_db),
):
    """
    View keyword mappings.

    Filterable by category, subcategory, and match type.
    Requires DATA_READ permission.
    """
    query = db.query(HousingWireKeywordMapping)

    # Apply filters
    if main_category:
        query = query.filter(HousingWireKeywordMapping.main_category == main_category)
    if subcategory:
        query = query.filter(HousingWireKeywordMapping.subcategory == subcategory)
    if match_type:
        query = query.filter(HousingWireKeywordMapping.match_type == match_type)

    # Get total count
    total = query.count()

    # Apply pagination
    items = (
        query.order_by(
            HousingWireKeywordMapping.main_category,
            HousingWireKeywordMapping.subcategory,
            HousingWireKeywordMapping.keyword_phrase,
        )
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )

    # Convert to response format
    mapping_responses = [
        KeywordMappingResponse(
            id=mapping.id,
            main_category=mapping.main_category,
            subcategory=mapping.subcategory,
            subcategory_variants=mapping.subcategory_variants,
            keyword_phrase=mapping.keyword_phrase,
            priority=mapping.priority,
            relevance=mapping.relevance,
            match_type=mapping.match_type,
            polarity=mapping.polarity,
            base_weight=float(mapping.base_weight),
            modifier=float(mapping.modifier),
            multiplier=float(mapping.multiplier),
            created_at=mapping.created_at,
            updated_at=mapping.updated_at,
        )
        for mapping in items
    ]

    pages = (total + size - 1) // size if total > 0 else 0

    return {
        "items": mapping_responses,
        "total": total,
        "page": page,
        "size": size,
        "pages": pages,
    }


@router.post("/keyword-mappings/reload", status_code=status.HTTP_200_OK)
def reload_keyword_mappings(
    reclassify_all: bool = Query(False, description="Re-classify all articles after reload"),
    current_user: User = Depends(require_permission(Permission.JOB_UPDATE)),
    db: Session = Depends(get_db),
):
    """
    Trigger re-seeding of keyword mappings from Excel file.

    Optionally re-classifies all existing articles after reload.
    Requires DATA_UPDATE permission.
    """
    # Run seeder with force flag
    seeder = HousingWireKeywordMappingsSeeder(db)
    success = seeder.run(force=True, dry_run=False)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to reload keyword mappings",
        )

    stats = seeder.get_stats()

    # Clear classification service cache
    classifier = HousingWireClassificationService()
    classifier.clear_cache()

    result = {
        "message": "Keyword mappings reloaded successfully",
        "stats": stats,
    }

    # Optionally re-classify all articles
    if reclassify_all:
        articles = db.query(HousingWireArticle).filter(HousingWireArticle.is_active == True).all()
        reclassified_count = 0
        for article in articles:
            try:
                classifier.classify_article(article, db)
                reclassified_count += 1
            except Exception as e:
                # Log but continue
                from app.core.logging_config import get_logger

                logger = get_logger(__name__)
                logger.warning(f"Failed to re-classify article {article.id}: {e}")

        db.commit()
        result["reclassified_articles"] = reclassified_count
        result["message"] += f" and {reclassified_count} articles re-classified"

    return result
