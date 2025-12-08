"""
Seeder for super admin user
"""

from typing import Optional
from sqlalchemy.orm import Session
from app.seeders.base_seeder import BaseSeeder
from app.models.user import User
from app.core.security import get_password_hash
from app.services.permission_service import RoleService
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class SuperAdminSeeder(BaseSeeder):
    """Seeder for creating super admin user"""
    
    def __init__(self, db: Session, username: str = "admin", email: str = "admin@example.com", password: Optional[str] = None):
        super().__init__(db)
        self.username = username
        self.email = email
        self.password = password
    
    def get_name(self) -> str:
        return "Super Admin Seeder"
    
    def seed(self) -> bool:
        """Create super admin user if it doesn't exist"""
        try:
            # Check if super admin already exists
            existing = self.db.query(User).filter(User.is_superuser.is_(True)).first()
            if existing:
                logger.info(f"  → Super admin already exists: {existing.username}")
                # Ensure admin role is assigned
                admin_role = RoleService.get_role_by_name(self.db, "admin")
                if admin_role and admin_role not in existing.roles:
                    existing.roles.append(admin_role)
                    self.db.commit()
                    logger.info(f"  → Assigned admin role to existing super admin")
                return True
            
            # Check if user with same username/email exists
            existing_user = self.db.query(User).filter(
                (User.username == self.username) | (User.email == self.email)
            ).first()
            
            if existing_user:
                logger.warning(f"  → User with username '{self.username}' or email '{self.email}' already exists")
                logger.warning(f"  → Skipping super admin creation")
                return False
            
            # If no password provided, skip creation (require explicit password)
            if not self.password:
                logger.warning(f"  → No password provided, skipping super admin creation")
                logger.warning(f"  → Use setup_db.py or provide password to create super admin")
                return False
            
            if len(self.password) < 8:
                logger.error(f"  → Password must be at least 8 characters long")
                return False
            
            # Create super admin user
            hashed_password = get_password_hash(self.password)
            user = User(
                username=self.username,
                email=self.email,
                hashed_password=hashed_password,
                full_name="Super Administrator",
                is_active=True,
                is_superuser=True,
            )
            self.db.add(user)
            self.db.flush()
            
            # Assign admin role
            admin_role = RoleService.get_role_by_name(self.db, "admin")
            if admin_role:
                user.roles.append(admin_role)
            
            self.db.commit()
            logger.info(f"  → Created super admin: {self.username} ({self.email})")
            return True
            
        except Exception as e:
            logger.error(f"Error seeding super admin: {e}", exc_info=True)
            self.db.rollback()
            return False



