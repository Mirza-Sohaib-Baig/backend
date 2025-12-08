"""
Base seeder class
"""

from abc import ABC, abstractmethod
from sqlalchemy.orm import Session
from typing import Optional
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class BaseSeeder(ABC):
    """Base class for all seeders"""
    
    def __init__(self, db: Session):
        self.db = db
    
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
    
    def run(self, force: bool = False) -> bool:
        """
        Run the seeder
        
        Args:
            force: If True, run even if data already exists
            
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Running seeder: {self.get_name()}")
            result = self.seed()
            if result:
                logger.info(f"✓ {self.get_name()} completed successfully")
            else:
                logger.warning(f"⚠ {self.get_name()} completed with warnings")
            return result
        except Exception as e:
            logger.error(f"✗ {self.get_name()} failed: {e}", exc_info=True)
            return False



