"""
Script to classify all existing HousingWire articles
Useful for classifying articles that were scraped before the classification system was implemented
"""

import sys
from pathlib import Path

# Add parent directory to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.database import SessionLocal
from app.core.logging_config import get_logger, setup_logging
from app.models.scraper_specific import HousingWireArticle
from app.services.housingwire_classification_service import HousingWireClassificationService

setup_logging()
logger = get_logger(__name__)


def classify_all_articles(limit: int = None, offset: int = 0, batch_size: int = 100):
    """
    Classify all existing HousingWire articles

    Args:
        limit: Maximum number of articles to classify (None for all)
        offset: Number of articles to skip (for resuming)
        batch_size: Number of articles to process before committing
    """
    db = SessionLocal()

    try:
        # Get all active articles
        query = (
            db.query(HousingWireArticle).filter(HousingWireArticle.is_active == True).order_by(HousingWireArticle.id)
        )

        if offset > 0:
            query = query.offset(offset)

        if limit:
            query = query.limit(limit)

        articles = query.all()
        total_articles = len(articles)

        if total_articles == 0:
            logger.info("No articles found to classify")
            return

        logger.info(f"Found {total_articles} articles to classify")
        if offset > 0:
            logger.info(f"Starting from offset {offset}")
        if limit:
            logger.info(f"Processing up to {limit} articles")
        logger.info("")

        # Initialize classifier
        classifier = HousingWireClassificationService()

        # Process articles in batches
        classified_count = 0
        error_count = 0

        for i, article in enumerate(articles, 1):
            try:
                logger.info(f"[{i}/{total_articles}] Classifying article {article.id}: {article.title[:60]}...")

                classifications = classifier.classify_article(article, db)

                if classifications:
                    logger.info(f"  ✓ Classified into {len(classifications)} categories")
                    for cls in classifications:
                        logger.info(f"    - {cls.main_category} > {cls.subcategory} (score: {cls.confidence_score})")
                else:
                    logger.info(f"  ⊘ No classifications found")

                classified_count += 1

                # Commit in batches
                if i % batch_size == 0:
                    db.commit()
                    logger.info(f"  → Committed batch ({i}/{total_articles})")

            except Exception as e:
                error_count += 1
                logger.error(f"  ✗ Error classifying article {article.id}: {e}", exc_info=True)
                db.rollback()
                continue

        # Final commit
        db.commit()
        logger.info("")
        logger.info("=" * 80)
        logger.info("CLASSIFICATION COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Total articles processed: {total_articles}")
        logger.info(f"Successfully classified: {classified_count}")
        logger.info(f"Errors: {error_count}")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        db.rollback()
        raise
    finally:
        db.close()


def main():
    """Main function"""
    import argparse

    parser = argparse.ArgumentParser(description="Classify all existing HousingWire articles")
    parser.add_argument(
        "--limit",
        type=int,
        help="Maximum number of articles to classify (default: all)",
    )
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="Number of articles to skip (for resuming, default: 0)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Number of articles to process before committing (default: 100)",
    )

    args = parser.parse_args()

    classify_all_articles(
        limit=args.limit,
        offset=args.offset,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    main()
