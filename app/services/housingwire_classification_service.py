"""
Classification service for HousingWire articles
Reads keyword mappings from database and classifies articles based on weighted scoring
"""

import re
from decimal import Decimal
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.logging_config import get_logger
from app.models.scraper_specific import (
    HousingWireArticle,
    HousingWireArticleClassification,
    HousingWireClassificationConfig,
    HousingWireKeywordMapping,
)

logger = get_logger(__name__)


class HousingWireClassificationService:
    """Service for classifying HousingWire articles using weighted keyword matching"""

    def __init__(self):
        """Initialize classification service"""
        self._config_cache: Optional[Dict] = None
        self._mappings_cache: Optional[List[HousingWireKeywordMapping]] = None

    def classify_article(self, article: HousingWireArticle, db: Session) -> List[HousingWireArticleClassification]:
        """
        Classify an article based on keyword matches

        Args:
            article: HousingWireArticle to classify
            db: Database session

        Returns:
            List of HousingWireArticleClassification objects
        """
        try:
            # Load config and mappings from database
            self._load_config_from_db(db)  # Load config (cached)
            mappings = self._load_keyword_mappings_from_db(db)

            # Combine article text for matching
            article_text = self._combine_article_text(article)
            normalized_text = self._normalize_text(article_text)

            # Find keyword matches
            matches = []
            for mapping in mappings:
                if mapping.polarity == "Exclude":
                    continue  # Skip exclude keywords for now

                keyword_phrase = str(mapping.keyword_phrase)
                match_type = str(mapping.match_type)
                if self._match_keyword(normalized_text, keyword_phrase, match_type):
                    score = self._calculate_keyword_score(mapping)
                    matches.append(
                        {
                            "keyword": mapping.keyword_phrase,
                            "main_category": mapping.main_category,
                            "subcategory": mapping.subcategory,
                            "score": float(score),
                            "match_type": mapping.match_type,
                            "priority": mapping.priority,
                            "relevance": mapping.relevance,
                        }
                    )

            # Aggregate scores by category/subcategory
            aggregated = self._aggregate_scores(matches)

            # Create classification results
            classifications = []
            for (main_category, subcategory), data in aggregated.items():
                classification = HousingWireArticleClassification(
                    article_id=article.id,
                    main_category=main_category,
                    subcategory=subcategory,
                    confidence_score=Decimal(str(data["total_score"])),
                    keyword_matches=data["matches"],  # type: ignore
                    classification_method="weighted_algorithm",
                )
                classifications.append(classification)

            # Delete existing classifications for this article
            db.query(HousingWireArticleClassification).filter(
                HousingWireArticleClassification.article_id == article.id
            ).delete()

            # Add new classifications
            for classification in classifications:
                db.add(classification)

            db.flush()

            logger.info(
                f"Classified article {article.id}: {len(classifications)} categories, "
                f"{len(matches)} keyword matches"
            )

            return classifications

        except Exception as e:
            logger.error(f"Error classifying article {article.id}: {e}", exc_info=True)
            # Return empty list on error - don't fail article save
            return []

    def _load_config_from_db(self, db: Session) -> Dict:
        """Load scoring configuration from database"""
        if self._config_cache is not None:
            return self._config_cache

        config = {
            "priority": {},
            "relevance": {},
            "match_type": {},
        }

        configs = db.query(HousingWireClassificationConfig).all()
        for cfg in configs:
            if cfg.config_type == "priority":
                config["priority"][cfg.config_key] = {"base_weight": cfg.base_weight}
            elif cfg.config_type == "relevance":
                config["relevance"][cfg.config_key] = {"modifier": cfg.modifier}
            elif cfg.config_type == "match_type":
                config["match_type"][cfg.config_key] = {"multiplier": cfg.multiplier}

        self._config_cache = config
        return config

    def _load_keyword_mappings_from_db(self, db: Session) -> List[HousingWireKeywordMapping]:
        """Load all keyword mappings from database"""
        if self._mappings_cache is not None:
            return self._mappings_cache

        mappings = db.query(HousingWireKeywordMapping).all()
        self._mappings_cache = mappings
        return mappings

    def clear_cache(self):
        """Clear cached config and mappings"""
        self._config_cache = None
        self._mappings_cache = None

    def _combine_article_text(self, article: HousingWireArticle) -> str:
        """Combine article title, content, and summary for matching"""
        parts = []
        if article.title:
            parts.append(article.title)
        if article.content:
            parts.append(article.content)
        if article.summary:
            parts.append(article.summary)
        return " ".join(parts)

    def _normalize_text(self, text: str) -> str:
        """
        Normalize text for matching
        - Lowercase
        - Normalize whitespace
        - Remove extra punctuation
        """
        if not text:
            return ""
        # Lowercase
        text = text.lower()
        # Normalize whitespace
        text = re.sub(r"\s+", " ", text)
        # Remove leading/trailing whitespace
        text = text.strip()
        return text

    def _match_keyword(self, text: str, keyword: str, match_type: str) -> bool:
        """
        Match keyword in text based on match type

        Args:
            text: Normalized text to search in
            keyword: Keyword/phrase to match
            match_type: PHRASE, TERM, or ACRONYM

        Returns:
            True if match found, False otherwise
        """
        if not text or not keyword:
            return False

        keyword_lower = keyword.lower().strip()

        if match_type == "PHRASE":
            # Exact phrase match (case-insensitive)
            return keyword_lower in text

        elif match_type == "TERM":
            # Word boundary match
            # Use word boundaries to match whole words only
            pattern = r"\b" + re.escape(keyword_lower) + r"\b"
            return bool(re.search(pattern, text))

        elif match_type == "ACRONYM":
            # Case-insensitive acronym match
            # For acronyms, match as whole word (case-insensitive)
            pattern = r"\b" + re.escape(keyword_lower) + r"\b"
            return bool(re.search(pattern, text))

        else:
            # Default to phrase match
            return keyword_lower in text

    def _calculate_keyword_score(self, mapping: HousingWireKeywordMapping) -> Decimal:
        """
        Calculate score for a keyword match using formula:
        score = (base_weight + modifier) × multiplier
        Clamped to [1, 10] and rounded to 1 decimal

        Args:
            mapping: HousingWireKeywordMapping

        Returns:
            Calculated score as Decimal
        """
        # Calculate score
        score = (mapping.base_weight + mapping.modifier) * mapping.multiplier

        # Clamp to [1, 10]
        score = max(Decimal("1.0"), min(Decimal("10.0"), score))

        # Round to 1 decimal place
        score = round(score, 1)

        return score

    def _aggregate_scores(self, matches: List[Dict]) -> Dict:
        """
        Aggregate scores by main_category and subcategory

        Args:
            matches: List of match dictionaries

        Returns:
            Dict keyed by (main_category, subcategory) with total_score and matches
        """
        aggregated: Dict = {}

        for match in matches:
            key = (match["main_category"], match["subcategory"])

            if key not in aggregated:
                aggregated[key] = {
                    "total_score": Decimal("0.0"),
                    "matches": [],
                }

            aggregated[key]["total_score"] += Decimal(str(match["score"]))
            aggregated[key]["matches"].append(match)

        # Round total scores to 1 decimal
        for data in aggregated.values():
            data["total_score"] = round(float(data["total_score"]), 1)

        return aggregated
