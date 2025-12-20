"""
Seeder for basic roles and users
Creates:
- super_admin role with all permissions
- reader role with read-only permissions
- admin user (admin@example.com) with super_admin role
- reader user (reader@example.com) with reader role
"""

from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging_config import get_logger
from app.core.security import get_password_hash
from app.models.permission import Role
from app.models.user import User
from app.seeders.base_seeder import BaseSeeder
from app.services.permission_service import PermissionService, RoleService

logger = get_logger(__name__)


class RolesAndUsersSeeder(BaseSeeder):
    """Seeder for creating basic roles and users"""

    def __init__(
        self,
        db: Session,
        admin_username: str = "admin",
        admin_email: str = "admin@example.com",
        admin_password: Optional[str] = None,
        reader_username: str = "reader",
        reader_email: str = "reader@example.com",
        reader_password: Optional[str] = None,
    ):
        super().__init__(db)
        self.admin_username = admin_username
        self.admin_email = admin_email
        self.admin_password = admin_password
        self.reader_username = reader_username
        self.reader_email = reader_email
        self.reader_password = reader_password

    def get_name(self) -> str:
        return "Roles and Users Seeder"

    def get_dependencies(self) -> list:
        """Depends on PermissionSeeder to ensure permissions exist"""
        return ["PermissionSeeder"]

    def validate(self) -> bool:
        """Ensure permissions exist"""
        permissions = PermissionService.list_permissions(self.db, limit=1)
        if len(permissions) == 0:
            logger.warning("  ⚠ No permissions found. PermissionSeeder should run first.")
            return False
        return True

    def should_run(self, force: bool = False) -> bool:
        """Check if roles and users already exist"""
        if force:
            return True

        # Check if super_admin role exists
        super_admin_role = RoleService.get_role_by_name(self.db, "super_admin")
        # Check if reader role exists
        reader_role = RoleService.get_role_by_name(self.db, "reader")
        # Check if admin user exists
        admin_user = (
            self.db.query(User)
            .filter((User.email == self.admin_email) | (User.username == self.admin_username))
            .first()
        )
        # Check if reader user exists
        reader_user = (
            self.db.query(User)
            .filter((User.email == self.reader_email) | (User.username == self.reader_username))
            .first()
        )

        return super_admin_role is None or reader_role is None or admin_user is None or reader_user is None

    def _create_super_admin_role(self) -> Optional[Role]:
        """Create or get the super_admin role with all permissions"""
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

    def _create_reader_role(self) -> Optional[Role]:
        """Create or get the reader role with read-only permissions"""
        role = RoleService.get_role_by_name(self.db, "reader")
        if role:
            if self._dry_run:
                logger.info("  → Reader role already exists")
                return role
            logger.info("  → Reader role already exists")
            return role

        if self._dry_run:
            self._stats["created"] += 1
            logger.info("  → Would create reader role with read-only permissions")
            return None

        # Define read-only permissions
        from app.core.permissions import Permission

        read_permissions = [
            Permission.AUTH_LOGIN,
            Permission.AUTH_LOGOUT,
            Permission.AUTH_REFRESH_TOKEN,
            Permission.AUTH_VIEW_PROFILE,
            Permission.JOB_READ,
            Permission.JOB_LIST,
            Permission.JOB_VIEW_LOGS,
            Permission.DATA_READ,
            Permission.DATA_LIST,
        ]

        # Get permission objects
        all_permissions = PermissionService.list_permissions(self.db, limit=1000)
        permission_map = {p.name: p for p in all_permissions}
        reader_permissions = [permission_map[perm.value] for perm in read_permissions if perm.value in permission_map]

        # Create reader role
        from app.schemas.permission import RoleCreate

        role_data = RoleCreate(
            name="reader",
            description="Reader role with read-only access to articles and files",
            is_system=True,
            is_active=True,
            permission_ids=[p.id for p in reader_permissions],
        )

        role = RoleService.create_role(self.db, role_data)
        self._stats["created"] += 1
        logger.info(f"  → Created reader role with {len(reader_permissions)} read-only permissions")
        return role

    def _create_admin_user(self, super_admin_role: Role) -> bool:
        """Create the admin user"""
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
            is_superuser=True,
        )
        self.db.add(user)
        self.db.flush()

        # Assign super_admin role
        user.roles.append(super_admin_role)

        self.db.commit()
        self._stats["created"] += 1
        logger.info(f"  → Created admin user: {self.admin_username} ({self.admin_email})")
        return True

    def _create_reader_user(self, reader_role: Role) -> bool:
        """Create the reader user"""
        existing = (
            self.db.query(User)
            .filter((User.email == self.reader_email) | (User.username == self.reader_username))
            .first()
        )

        if existing:
            if self._dry_run:
                logger.info(f"  → Reader user already exists: {existing.username}")
                return True

            # Ensure reader role is assigned
            if reader_role not in existing.roles:
                existing.roles.append(reader_role)
                self.db.commit()
                logger.info(f"  → Assigned reader role to existing reader user")
            else:
                logger.info(f"  → Reader user already exists with reader role: {existing.username}")
            return True

        # If no password provided, use default
        password = self.reader_password or "reader123456"
        if len(password) < 8:
            logger.warning(f"  → Reader password too short, using default")
            password = "reader123456"

        if self._dry_run:
            self._stats["created"] += 1
            logger.info(f"  → Would create reader user: {self.reader_username} ({self.reader_email})")
            return True

        # Create reader user
        hashed_password = get_password_hash(password)
        user = User(
            username=self.reader_username,
            email=self.reader_email,
            hashed_password=hashed_password,
            full_name="Reader User",
            is_active=True,
            is_superuser=False,
        )
        self.db.add(user)
        self.db.flush()

        # Assign reader role
        user.roles.append(reader_role)

        self.db.commit()
        self._stats["created"] += 1
        logger.info(f"  → Created reader user: {self.reader_username} ({self.reader_email})")
        logger.info(f"    Password: {password if self.reader_password else 'reader123456 (default)'}")
        return True

    def seed(self) -> bool:
        """Create roles and users"""
        try:
            # Step 1: Create super_admin role
            super_admin_role = self._create_super_admin_role()
            if not super_admin_role and not self._dry_run:
                logger.error("  → Failed to create super_admin role")
                self._stats["errors"] += 1
                return False

            # Step 2: Create reader role
            reader_role = self._create_reader_role()
            if not reader_role and not self._dry_run:
                logger.error("  → Failed to create reader role")
                self._stats["errors"] += 1
                return False

            # Step 3: Create admin user
            if not self._create_admin_user(super_admin_role):
                if not self._dry_run:
                    # Admin user creation is optional if no password provided
                    logger.warning("  → Skipping admin user creation (no password provided)")

            # Step 4: Create reader user
            if not self._create_reader_user(reader_role):
                self._stats["errors"] += 1
                return False

            return True

        except Exception as e:
            logger.error(f"Error seeding roles and users: {e}", exc_info=True)
            self.db.rollback()
            self._stats["errors"] += 1
            return False
