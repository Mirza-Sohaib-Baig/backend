"""
Seeder for permissions
"""

from sqlalchemy.orm import Session
from app.seeders.base_seeder import BaseSeeder
from app.services.permission_service import PermissionService
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class PermissionSeeder(BaseSeeder):
    """Seeder for initializing permissions"""
    
    def get_name(self) -> str:
        return "Permission Seeder"
    
    def seed(self) -> bool:
        """Initialize all permissions from the Permission enum"""
        try:
            # Initialize permissions
            PermissionService.initialize_permissions(self.db)
            
            # Get count of permissions
            permissions = PermissionService.list_permissions(self.db, limit=1000)
            logger.info(f"  → Initialized {len(permissions)} permissions")
            
            return True
        except Exception as e:
            logger.error(f"Error seeding permissions: {e}", exc_info=True)
            return False



