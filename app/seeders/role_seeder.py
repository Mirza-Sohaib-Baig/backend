"""
Seeder for roles
"""

from sqlalchemy.orm import Session
from app.seeders.base_seeder import BaseSeeder
from app.services.permission_service import RoleService
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class RoleSeeder(BaseSeeder):
    """Seeder for initializing default roles"""
    
    def get_name(self) -> str:
        return "Role Seeder"
    
    def seed(self) -> bool:
        """Initialize default roles with their permissions"""
        try:
            # Initialize roles (this also ensures permissions exist)
            RoleService.initialize_default_roles(self.db)
            
            # Get count of roles
            roles = RoleService.list_roles(self.db, limit=1000)
            logger.info(f"  → Initialized {len(roles)} roles")
            
            # Log role details
            for role in roles:
                permission_count = len(role.permissions) if role.permissions else 0
                logger.info(f"    • {role.name}: {permission_count} permissions")
            
            return True
        except Exception as e:
            logger.error(f"Error seeding roles: {e}", exc_info=True)
            return False



