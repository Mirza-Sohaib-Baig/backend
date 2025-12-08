"""
Seeder for creating default users and roles
Creates:
- A "super_admin" role with all permissions
- An admin user (admin@example.com) with super_admin role
- A normal user with read-only permissions (viewer role)
"""

from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging_config import get_logger
from app.core.permissions import Permission
from app.core.security import get_password_hash
from app.models.permission import Role
from app.models.user import User
from app.seeders.base_seeder import BaseSeeder
from app.services.permission_service import PermissionService, RoleService

logger = get_logger(__name__)


class UserSeeder(BaseSeeder):
    """Seeder for creating default users and roles"""

    def __init__(
        self,
        db: Session,
        admin_username: str = "admin",
        admin_email: str = "admin@example.com",
        admin_password: Optional[str] = None,
        normal_user_username: str = "user",
        normal_user_email: str = "user@example.com",
        normal_user_password: Optional[str] = None,
    ):
        super().__init__(db)
        self.admin_username = admin_username
        self.admin_email = admin_email
        self.admin_password = admin_password
        self.normal_user_username = normal_user_username
        self.normal_user_email = normal_user_email
        self.normal_user_password = normal_user_password

    def get_name(self) -> str:
        return "User Seeder"

    def get_dependencies(self) -> list:
        """Depends on RoleSeeder to ensure default roles exist"""
        return ["RoleSeeder"]

    def validate(self) -> bool:
        """Ensure permissions and roles exist"""
        # Check if permissions exist
        permissions = PermissionService.list_permissions(self.db, limit=1)
        if len(permissions) == 0:
            logger.warning("  ⚠ No permissions found. PermissionSeeder should run first.")
            return False

        # Check if admin role exists (from RoleSeeder)
        admin_role = RoleService.get_role_by_name(self.db, "admin")
        if not admin_role:
            logger.warning("  ⚠ Admin role not found. RoleSeeder should run first.")
            return False

        return True

    def should_run(self, force: bool = False) -> bool:
        """Check if users already exist"""
        if force:
            return True

        # Check if super admin user exists
        existing_admin = (
            self.db.query(User)
            .filter((User.email == self.admin_email) | (User.username == self.admin_username))
            .first()
        )

        # Check if normal user exists
        existing_user = (
            self.db.query(User)
            .filter((User.email == self.normal_user_email) | (User.username == self.normal_user_username))
            .first()
        )

        # Check if super_admin role exists
        super_admin_role = RoleService.get_role_by_name(self.db, "super_admin")

        return existing_admin is None or existing_user is None or super_admin_role is None

    def _create_super_admin_role(self) -> Optional[Role]:
        """Create or get the super_admin role with all permissions"""
        # Check if role already exists
        role = RoleService.get_role_by_name(self.db, "super_admin")
        if role:
            if self._dry_run:
                logger.info("  → Super admin role already exists")
                return role

            # Ensure it has all permissions
            all_permissions = PermissionService.list_permissions(self.db, limit=1000)
            role.permissions = all_permissions
            self.db.commit()
            self.db.refresh(role)
            logger.info("  → Super admin role already exists, updated permissions")
            return role

        if self._dry_run:
            self._stats["created"] += 1
            logger.info("  → Would create super_admin role with all permissions")
            return None

        # Get all permissions
        all_permissions = PermissionService.list_permissions(self.db, limit=1000)

        # Create super_admin role
        from app.schemas.permission import RoleCreate

        role_data = RoleCreate(
            name="super_admin",
            description="Super administrator with all system permissions",
            is_system=True,
            is_active=True,
            permission_ids=[p.id for p in all_permissions],
        )

        role = RoleService.create_role(self.db, role_data)
        self._stats["created"] += 1
        logger.info(f"  → Created super_admin role with {len(all_permissions)} permissions")
        return role

    def _create_admin_user(self, super_admin_role: Role) -> bool:
        """Create the admin user"""
        # Check if user already exists
        existing = (
            self.db.query(User)
            .filter((User.email == self.admin_email) | (User.username == self.admin_username))
            .first()
        )

        if existing:
            if self._dry_run:
                logger.info(f"  → Admin user already exists: {existing.username}")
                return True

            # Ensure super_admin role is assigned
            if super_admin_role not in existing.roles:
                existing.roles.append(super_admin_role)
                self.db.commit()
                logger.info(f"  → Assigned super_admin role to existing admin user")
            else:
                logger.info(f"  → Admin user already exists with super_admin role: {existing.username}")
            return True

        # If no password provided, skip creation
        if not self.admin_password:
            logger.warning(f"  → No admin password provided, skipping admin user creation")
            logger.warning(f"  → Use --admin-password to create admin user")
            return False

        if len(self.admin_password) < 8:
            logger.error(f"  → Admin password must be at least 8 characters long")
            return False

        if self._dry_run:
            self._stats["created"] += 1
            logger.info(f"  → Would create admin user: {self.admin_username} ({self.admin_email})")
            return True

        # Create admin user
        hashed_password = get_password_hash(self.admin_password)
        user = User(
            username=self.admin_username,
            email=self.admin_email,
            hashed_password=hashed_password,
            full_name="System Administrator",
            is_active=True,
            is_superuser=True,  # Keep is_superuser flag for backward compatibility
        )
        self.db.add(user)
        self.db.flush()

        # Assign super_admin role
        user.roles.append(super_admin_role)

        self.db.commit()
        self._stats["created"] += 1
        logger.info(f"  → Created admin user: {self.admin_username} ({self.admin_email})")
        return True

    def _create_normal_user(self) -> bool:
        """Create a normal user with read-only permissions"""
        # Check if user already exists
        existing = (
            self.db.query(User)
            .filter((User.email == self.normal_user_email) | (User.username == self.normal_user_username))
            .first()
        )

        if existing:
            if self._dry_run:
                logger.info(f"  → Normal user already exists: {existing.username}")
                return True

            # Ensure viewer role is assigned
            viewer_role = RoleService.get_role_by_name(self.db, "viewer")
            if viewer_role and viewer_role not in existing.roles:
                existing.roles.append(viewer_role)
                self.db.commit()
                logger.info(f"  → Assigned viewer role to existing normal user")
            else:
                logger.info(f"  → Normal user already exists: {existing.username}")
            return True

        # If no password provided, use default
        password = self.normal_user_password or "user123456"
        if len(password) < 8:
            logger.warning(f"  → Normal user password too short, using default")
            password = "user123456"

        if self._dry_run:
            self._stats["created"] += 1
            logger.info(f"  → Would create normal user: {self.normal_user_username} ({self.normal_user_email})")
            return True

        # Get viewer role (should exist from RoleSeeder)
        viewer_role = RoleService.get_role_by_name(self.db, "viewer")
        if not viewer_role:
            logger.error("  → Viewer role not found. RoleSeeder should create it.")
            return False

        # Create normal user
        hashed_password = get_password_hash(password)
        user = User(
            username=self.normal_user_username,
            email=self.normal_user_email,
            hashed_password=hashed_password,
            full_name="Normal User",
            is_active=True,
            is_superuser=False,
        )
        self.db.add(user)
        self.db.flush()

        # Assign viewer role (read-only permissions)
        user.roles.append(viewer_role)

        self.db.commit()
        self._stats["created"] += 1
        logger.info(f"  → Created normal user: {self.normal_user_username} ({self.normal_user_email})")
        logger.info(f"    Password: {password if self.normal_user_password else 'user123456 (default)'}")
        return True

    def seed(self) -> bool:
        """Create users and roles"""
        try:
            # Step 1: Create super_admin role
            super_admin_role = self._create_super_admin_role()
            if not super_admin_role and not self._dry_run:
                logger.error("  → Failed to create super_admin role")
                self._stats["errors"] += 1
                return False

            # Step 2: Create admin user
            if not self._create_admin_user(super_admin_role):
                if not self._dry_run:
                    # Admin user creation is optional if no password provided
                    logger.warning("  → Skipping admin user creation (no password provided)")
                # Don't fail the seeder if admin password not provided

            # Step 3: Create normal user
            if not self._create_normal_user():
                self._stats["errors"] += 1
                return False

            return True

        except Exception as e:
            logger.error(f"Error seeding users: {e}", exc_info=True)
            self.db.rollback()
            self._stats["errors"] += 1
            return False
