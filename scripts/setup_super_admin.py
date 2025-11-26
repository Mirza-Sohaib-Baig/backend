"""
Script to set up a super admin user with all permissions

This script:
1. Initializes the database (creates tables)
2. Initializes all permissions and default roles
3. Creates a super admin user with is_superuser=True
4. Assigns the admin role to the super admin user
"""

import sys
import os
import getpass
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.database import SessionLocal, engine, Base
from app.core.logging_config import setup_logging, get_logger
from app.core.security import get_password_hash
from app.models.user import User
from app.models.permission import Role
from app.services.permission_service import PermissionService, RoleService

# Setup logging
setup_logging(log_dir="logs", log_level="INFO")
logger = get_logger(__name__)


def initialize_database():
    """Initialize database tables, permissions, and roles"""
    logger.info("=" * 80)
    logger.info("Initializing Database")
    logger.info("=" * 80)
    
    db = SessionLocal()
    try:
        # Create all tables
        logger.info("Creating database tables...")
        Base.metadata.create_all(bind=engine)
        logger.info("✓ Database tables created/verified")
        
        # Initialize permissions
        logger.info("Initializing permissions...")
        PermissionService.initialize_permissions(db)
        all_permissions = PermissionService.list_permissions(db)
        logger.info(f"✓ Permissions initialized ({len(all_permissions)} permissions)")
        
        # Initialize default roles
        logger.info("Initializing default roles...")
        RoleService.initialize_default_roles(db)
        all_roles = RoleService.list_roles(db)
        logger.info(f"✓ Default roles initialized ({len(all_roles)} roles)")
        
        # Log role details
        for role in all_roles:
            logger.info(f"  - {role.name}: {len(role.permissions)} permissions")
        
        db.commit()
        return True
        
    except Exception as e:
        logger.error(f"Error initializing database: {str(e)}", exc_info=True)
        db.rollback()
        return False
    finally:
        db.close()


def create_super_admin(
    username: str = "admin",
    email: str = "admin@example.com",
    password: str = None,
    full_name: str = "Super Administrator"
):
    """Create a super admin user with all permissions"""
    logger.info("=" * 80)
    logger.info("Creating Super Admin User")
    logger.info("=" * 80)
    
    db = SessionLocal()
    try:
        # Check if user already exists
        existing_user = db.query(User).filter(
            (User.username == username) | (User.email == email)
        ).first()
        
        if existing_user:
            logger.info(f"User already exists: {existing_user.username}")
            
            # Update to super admin if not already
            if not existing_user.is_superuser:
                logger.info("Updating user to super admin...")
                existing_user.is_superuser = True
                existing_user.is_active = True
                
                # Assign admin role
                admin_role = RoleService.get_role_by_name(db, "admin")
                if admin_role and admin_role not in existing_user.roles:
                    existing_user.roles.append(admin_role)
                    logger.info(f"✓ Assigned admin role to {existing_user.username}")
                
                db.commit()
                logger.info(f"✓ User {existing_user.username} updated to super admin")
            else:
                # Ensure admin role is assigned
                admin_role = RoleService.get_role_by_name(db, "admin")
                if admin_role and admin_role not in existing_user.roles:
                    existing_user.roles.append(admin_role)
                    db.commit()
                    logger.info(f"✓ Assigned admin role to {existing_user.username}")
                else:
                    logger.info(f"✓ User {existing_user.username} is already a super admin")
            
            return existing_user
        
        # Get password
        if not password:
            password = getpass.getpass("Enter password for super admin: ")
            password_confirm = getpass.getpass("Confirm password: ")
            if password != password_confirm:
                logger.error("Passwords do not match!")
                return None
        
        # Validate password length (bcrypt limit is 72 bytes)
        password_bytes = password.encode('utf-8')
        if len(password_bytes) > 72:
            logger.warning(f"Password is {len(password_bytes)} bytes, truncating to 72 bytes (bcrypt limit)")
            password = password_bytes[:72].decode('utf-8', errors='ignore')
        
        # Hash password
        logger.info(f"Creating new super admin user: {username}")
        hashed_password = get_password_hash(password)
        
        # Create user
        from app.models.user import UserRole
        user = User(
            username=username,
            email=email,
            hashed_password=hashed_password,
            full_name=full_name,
            is_active=True,
            is_superuser=True,  # Superuser flag grants all permissions
            role="admin",  # Use string value directly
        )
        db.add(user)
        db.flush()  # Flush to get user ID
        
        # Assign admin role
        admin_role = RoleService.get_role_by_name(db, "admin")
        if admin_role:
            user.roles.append(admin_role)
            logger.info(f"✓ Assigned admin role to {username}")
        else:
            logger.warning("Admin role not found, but user has is_superuser=True (grants all permissions)")
        
        db.commit()
        db.refresh(user)
        
        logger.info("=" * 80)
        logger.info("Super Admin Created Successfully!")
        logger.info("=" * 80)
        logger.info(f"Username: {user.username}")
        logger.info(f"Email: {user.email}")
        logger.info(f"Full Name: {user.full_name}")
        logger.info(f"Superuser: {user.is_superuser}")
        logger.info(f"Active: {user.is_active}")
        logger.info(f"Roles: {[r.name for r in user.roles]}")
        logger.info("=" * 80)
        
        return user
        
    except Exception as e:
        logger.error(f"Error creating super admin: {str(e)}", exc_info=True)
        db.rollback()
        return None
    finally:
        db.close()


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Set up super admin user")
    parser.add_argument("--username", default="admin", help="Super admin username")
    parser.add_argument("--email", default="admin@example.com", help="Super admin email")
    parser.add_argument("--password", help="Super admin password (will prompt if not provided)")
    parser.add_argument("--full-name", default="Super Administrator", help="Super admin full name")
    parser.add_argument("--skip-init", action="store_true", help="Skip database initialization")
    args = parser.parse_args()
    
    logger.info("=" * 80)
    logger.info("SUPER ADMIN SETUP SCRIPT")
    logger.info("=" * 80)
    logger.info("")
    
    try:
        # Initialize database
        if not args.skip_init:
            if not initialize_database():
                logger.error("Database initialization failed!")
                sys.exit(1)
            logger.info("")
        
        # Create super admin
        super_admin = create_super_admin(
            username=args.username,
            email=args.email,
            password=args.password,
            full_name=args.full_name
        )
        
        if not super_admin:
            logger.error("Failed to create super admin!")
            sys.exit(1)
        
        logger.info("")
        logger.info("Setup completed successfully!")
        logger.info("")
        logger.info("You can now log in with:")
        logger.info(f"  Username: {super_admin.username}")
        logger.info(f"  Email: {super_admin.email}")
        logger.info("")
        
    except KeyboardInterrupt:
        logger.info("\nSetup cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Setup failed: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

