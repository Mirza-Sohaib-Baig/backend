"""
Comprehensive database initialization script

This script:
1. Creates all database tables
2. Initializes all permissions
3. Creates default roles (admin, user, viewer)
4. Creates a super admin user
5. Verifies everything is set up correctly
"""

import argparse
import getpass
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# pylint: disable=wrong-import-position
from app.core.database import SessionLocal, engine, Base
from app.core.logging_config import setup_logging, get_logger
from app.core.security import get_password_hash
from app.models.user import User
from app.services.permission_service import PermissionService, RoleService

# Setup logging
setup_logging(log_dir="logs", log_level="INFO")
logger = get_logger(__name__)


def create_tables():
    """Create all database tables"""
    logger.info("Creating database tables...")
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("✓ Database tables created/verified")
        return True
    # pylint: disable-next=broad-exception-caught
    except Exception as e:
        logger.error("Error creating tables: %s", str(e), exc_info=True)
        return False


def init_permissions():
    """Initialize all permissions"""
    logger.info("Initializing permissions...")
    db = SessionLocal()
    try:
        PermissionService.initialize_permissions(db)
        all_permissions = PermissionService.list_permissions(db)
        logger.info(
            "✓ Permissions initialized (%d permissions)", len(all_permissions)
        )
        return True
    except Exception as e:  # pylint: disable=broad-exception-caught
        logger.error("Error initializing permissions: %s", str(e), exc_info=True)
        db.rollback()
        return False
    finally:
        db.close()


def init_roles():
    """Initialize default roles"""
    logger.info("Initializing default roles...")
    db = SessionLocal()
    try:
        RoleService.initialize_default_roles(db)
        all_roles = RoleService.list_roles(db)
        logger.info("✓ Default roles initialized (%d roles)", len(all_roles))

        # Log role details
        for role in all_roles:
            logger.info(
                "  - %s: %d permissions", role.name, len(role.permissions)
            )

        return True
    except Exception as e:  # pylint: disable=W0718
        logger.error("Error initializing roles: %s", str(e), exc_info=True)
        db.rollback()
        return False
    finally:
        db.close()


def create_super_admin(
    username="admin",
    email="admin@example.com",
    password=None,
    full_name="Super Administrator",
):
    """Create super admin user"""
    logger.info("Creating super admin user...")
    db = SessionLocal()
    try:
        # Check if user exists
        existing_user = (
            db.query(User)
            .filter((User.username == username) | (User.email == email))
            .first()
        )

        if existing_user:
            logger.info("User already exists: %s", existing_user.username)

            # Update to super admin
            if not existing_user.is_superuser:
                existing_user.is_superuser = True
                existing_user.is_active = True

                # Assign admin role
                admin_role = RoleService.get_role_by_name(db, "admin")
                if admin_role and admin_role not in existing_user.roles:
                    existing_user.roles.append(admin_role)

                db.commit()
                logger.info(
                    "✓ User %s updated to super admin", existing_user.username
                )
            else:
                # Ensure admin role
                admin_role = RoleService.get_role_by_name(db, "admin")
                if admin_role and admin_role not in existing_user.roles:
                    existing_user.roles.append(admin_role)
                    db.commit()
                logger.info(
                    "✓ User %s is already a super admin", existing_user.username
                )

            return existing_user

        # Get password
        if not password:
            password = getpass.getpass("Enter password for super admin: ")
            password_confirm = getpass.getpass("Confirm password: ")
            if password != password_confirm:
                logger.error("Passwords do not match!")
                return None

        # Validate password length
        password_bytes = password.encode("utf-8")
        if len(password_bytes) > 72:
            logger.warning(
                "Password is %d bytes, truncating to 72 bytes", len(password_bytes)
            )
            password = password_bytes[:72].decode("utf-8", errors="ignore")
        # Create user
        hashed_password = get_password_hash(password)
        user = User(
            username=username,
            email=email,
            hashed_password=hashed_password,
            full_name=full_name,
            is_active=True,
            is_superuser=True,
        )
        db.add(user)
        db.flush()

        # Assign admin role
        admin_role = RoleService.get_role_by_name(db, "admin")
        if admin_role:
            user.roles.append(admin_role)

        db.commit()
        db.refresh(user)

        logger.info("✓ Super admin created: %s", user.username)
        logger.info("  Email: %s", user.email)
        logger.info("  Superuser: %s", user.is_superuser)
        logger.info("  Roles: %s", [r.name for r in user.roles])

        return user

    # pylint: disable-next=broad-exception-caught
    except Exception as e:
        logger.error("Error creating super admin: %s", str(e), exc_info=True)
        db.rollback()
        return None
    finally:
        db.close()


def verify_setup():
    """Verify the setup is correct"""
    logger.info("Verifying setup...")
    db = SessionLocal()
    try:
        # Check permissions
        permissions = PermissionService.list_permissions(db)
        logger.info("✓ Found %d permissions", len(permissions))

        # Check roles
        roles = RoleService.list_roles(db)
        logger.info("✓ Found %d roles", len(roles))

        # Check super admin
        super_admin = db.query(User).filter(User.is_superuser.is_(True)).first()
        if super_admin:
            logger.info("✓ Super admin exists: %s", super_admin.username)
            logger.info("  Roles: %s", [r.name for r in super_admin.roles])
        else:
            logger.warning("⚠ No super admin user found")

        return True
    # pylint: disable-next=broad-exception-caught
    except Exception as e:
        logger.error("Error verifying setup: %s", str(e), exc_info=True)
        return False
    finally:
        db.close()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Initialize database and create super admin"
    )
    parser.add_argument("--username", default="admin", help="Super admin username")
    parser.add_argument(
        "--email", default="admin@example.com", help="Super admin email"
    )
    parser.add_argument("--password", help="Super admin password")
    parser.add_argument(
        "--full-name", default="Super Administrator", help="Super admin full name"
    )
    parser.add_argument(
        "--skip-admin", action="store_true", help="Skip super admin creation"
    )
    args = parser.parse_args()

    logger.info("=" * 80)
    logger.info("DATABASE INITIALIZATION")
    logger.info("=" * 80)
    logger.info("")

    success = True

    # Step 1: Create tables
    if not create_tables():
        success = False
    logger.info("")

    # Step 2: Initialize permissions
    if success and not init_permissions():
        success = False
    logger.info("")

    # Step 3: Initialize roles
    if success and not init_roles():
        success = False
    logger.info("")

    # Step 4: Create super admin
    if success and not args.skip_admin:
        if not create_super_admin(
            username=args.username,
            email=args.email,
            password=args.password,
            full_name=args.full_name,
        ):
            success = False
        logger.info("")

    # Step 5: Verify setup
    if success:
        verify_setup()
        logger.info("")

    if success:
        logger.info("=" * 80)
        logger.info("INITIALIZATION COMPLETE!")
        logger.info("=" * 80)
        if not args.skip_admin:
            logger.info("You can now log in with username: %s", args.username)
        logger.info("")
    else:
        logger.error("=" * 80)
        logger.error("INITIALIZATION FAILED!")
        logger.error("=" * 80)
        sys.exit(1)


if __name__ == "__main__":
    main()
