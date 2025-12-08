"""
Base seeder class
"""

from abc import ABC, abstractmethod
from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging_config import get_logger

logger = get_logger(__name__)


class BaseSeeder(ABC):
    """Base class for all seeders"""

    def __init__(self, db: Session):
        self.db = db
        self._dry_run = False
        self._stats = {"created": 0, "updated": 0, "skipped": 0, "errors": 0}

    @abstractmethod
    def seed(self) -> bool:
        """
        Execute the seeder logic

        Returns:
            True if successful, False otherwise
        """
        pass

    @abstractmethod
    def get_name(self) -> str:
        """Get the name of this seeder"""
        pass

    def get_dependencies(self) -> list:
        """
        Get list of seeder names that must run before this seeder.
        Returns empty list by default.

        Returns:
            List of seeder names (e.g., ["PermissionSeeder"])
        """
        return []

    def validate(self) -> bool:
        """
        Validate prerequisites before seeding.
        Override this method to add custom validation.

        Returns:
            True if validation passes, False otherwise
        """
        return True

    def should_run(self, force: bool = False) -> bool:
        """
        Check if seeder should run.
        Override this method to add custom logic for checking if data already exists.

        Args:
            force: If True, always return True

        Returns:
            True if seeder should run, False otherwise
        """
        return True

    def get_stats(self) -> dict:
        """Get statistics about what was seeded"""
        return self._stats.copy()

    def reset_stats(self):
        """Reset statistics"""
        self._stats = {"created": 0, "updated": 0, "skipped": 0, "errors": 0}

    def run(self, force: bool = False, dry_run: bool = False) -> bool:
        """
        Run the seeder

        Args:
            force: If True, run even if data already exists
            dry_run: If True, simulate the run without making changes

        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Running seeder: {self.get_name()}")

            # Validate prerequisites
            if not self.validate():
                logger.error(f"✗ {self.get_name()} validation failed")
                self._stats["errors"] += 1
                return False

            # Check if should run
            if not force and not self.should_run(force=force):
                logger.info(f"⊘ {self.get_name()} skipped (data already exists)")
                self._stats["skipped"] += 1
                return True

            # Dry run mode
            if dry_run:
                logger.info(f"[DRY RUN] {self.get_name()} would execute")
                self._dry_run = True
                result = self.seed()
                self._dry_run = False
                logger.info(f"[DRY RUN] {self.get_name()} would {'succeed' if result else 'fail'}")
                return result

            # Actual run
            self.reset_stats()
            self._dry_run = False
            result = self.seed()

            if result:
                stats_str = ", ".join([f"{k}: {v}" for k, v in self._stats.items() if v > 0])
                if stats_str:
                    logger.info(f"✓ {self.get_name()} completed successfully ({stats_str})")
                else:
                    logger.info(f"✓ {self.get_name()} completed successfully")
            else:
                logger.warning(f"⚠ {self.get_name()} completed with warnings")
            return result
        except Exception as e:
            logger.error(f"✗ {self.get_name()} failed: {e}", exc_info=True)
            self._stats["errors"] += 1
            return False
