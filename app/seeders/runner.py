"""
Seeder runner - executes all seeders
"""

from typing import Optional
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.core.logging_config import setup_logging, get_logger
from app.seeders.permission_seeder import PermissionSeeder
from app.seeders.role_seeder import RoleSeeder

setup_logging()
logger = get_logger(__name__)


def run_all_seeders(db: Optional[Session] = None, force: bool = False) -> bool:
    """
    Run all seeders in order
    
    Args:
        db: Database session (if None, creates a new one)
        force: If True, run even if data already exists
        
    Returns:
        True if all seeders succeeded, False otherwise
    """
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True
    
    try:
        logger.info("=" * 80)
        logger.info("RUNNING DATABASE SEEDERS")
        logger.info("=" * 80)
        logger.info("")
        
        seeders = [
            PermissionSeeder(db),
            RoleSeeder(db),
        ]
        
        success = True
        for seeder in seeders:
            if not seeder.run(force=force):
                success = False
                logger.error(f"Seeder {seeder.get_name()} failed")
            logger.info("")
        
        if success:
            logger.info("=" * 80)
            logger.info("ALL SEEDERS COMPLETED SUCCESSFULLY!")
            logger.info("=" * 80)
        else:
            logger.error("=" * 80)
            logger.error("SOME SEEDERS FAILED!")
            logger.error("=" * 80)
        
        return success
        
    finally:
        if should_close:
            db.close()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Run database seeders")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force run seeders even if data already exists"
    )
    
    args = parser.parse_args()
    
    success = run_all_seeders(force=args.force)
    exit(0 if success else 1)

