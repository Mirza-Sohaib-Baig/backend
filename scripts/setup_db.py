"""
Unified database setup script
Creates database, runs migrations, and optionally initializes permissions and super admin
Uses DATABASE_URL from environment variables
"""

import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

# Add parent directory to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.logging_config import get_logger, setup_logging

setup_logging()
logger = get_logger(__name__)


def create_database_if_not_exists():
    """Create the database if it doesn't exist"""
    try:
        # Parse DATABASE_URL to get connection details
        db_url = str(settings.DATABASE_URL)
        parsed = urlparse(db_url)

        # Extract database name
        db_name = parsed.path.lstrip("/")

        # Create connection URL without database name (connect to postgres database)
        # Split the URL to remove the database name and connect to 'postgres' database
        url_parts = str(db_url).rsplit("/", 1)
        admin_url = url_parts[0] + "/postgres"

        logger.info(f"Checking if database '{db_name}' exists...")

        # Connect to postgres database to check/create target database
        admin_engine = create_engine(admin_url)
        with admin_engine.connect() as conn:
            # Check if database exists
            result = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :db_name"),
                {"db_name": db_name},
            )
            exists = result.fetchone() is not None

            if not exists:
                logger.info(f"Database '{db_name}' does not exist. Creating...")
                # Terminate existing connections to the database
                conn.execute(
                    text(
                        f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{db_name}' AND pid <> pg_backend_pid()"
                    )
                )
                # Create database
                conn.execute(text("COMMIT"))  # End transaction
                conn.execute(text(f'CREATE DATABASE "{db_name}"'))
                logger.info(f"✓ Database '{db_name}' created successfully")
            else:
                logger.info(f"✓ Database '{db_name}' already exists")

        admin_engine.dispose()
        return True

    except Exception as e:
        logger.error(f"Error creating database: {e}", exc_info=True)
        return False


def run_alembic_migrations():
    """Run Alembic migrations to create/update database schema"""
    logger.info("Running Alembic migrations...")
    try:
        # Run alembic upgrade head
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            cwd=backend_dir,
            capture_output=True,
            text=True,
            check=False,
        )

        if result.returncode == 0:
            logger.info("✓ Alembic migrations completed successfully")
            if result.stdout:
                logger.debug(result.stdout)
            return True
        else:
            logger.error(f"Alembic migration failed: {result.stderr}")
            return False

    except Exception as e:
        logger.error(f"Error running Alembic migrations: {e}", exc_info=True)
        return False


def init_permissions_and_roles():
    """Initialize permissions and roles using seeders"""
    logger.info("Initializing permissions and roles...")
    try:
        from app.core.database import SessionLocal
        from app.seeders import run_all_seeders

        db = SessionLocal()
        try:
            # Run only PermissionSeeder and RoleSeeder
            return run_all_seeders(
                db=db,
                force=False,
                include=["PermissionSeeder", "RoleSeeder"],
            )
        finally:
            db.close()

    except Exception as e:
        logger.error(f"Error initializing permissions/roles: {e}", exc_info=True)
        return False


def create_super_admin():
    """Create super admin user interactively using seeder"""
    logger.info("Creating super admin user...")
    try:
        import getpass

        from app.core.database import SessionLocal
        from app.seeders import run_all_seeders

        # Get admin details
        username = input("Enter super admin username [admin]: ").strip() or "admin"
        email = input("Enter super admin email [admin@example.com]: ").strip() or "admin@example.com"
        password = getpass.getpass("Enter super admin password: ")
        password_confirm = getpass.getpass("Confirm password: ")

        if password != password_confirm:
            logger.error("Passwords do not match!")
            return False

        if len(password) < 8:
            logger.error("Password must be at least 8 characters long!")
            return False

        # Use seeder runner to create super admin
        db = SessionLocal()
        try:
            return run_all_seeders(
                db=db,
                include=["RolesAndUsersSeeder"],
                admin_username=username,
                admin_email=email,
                admin_password=password,
            )
        finally:
            db.close()

    except Exception as e:
        logger.error(f"Error creating super admin: {e}", exc_info=True)
        return False


def main():
    """Main setup function"""
    import argparse

    parser = argparse.ArgumentParser(description="Setup database and run migrations")
    parser.add_argument(
        "--skip-db-create",
        action="store_true",
        help="Skip database creation (assume database already exists)",
    )
    parser.add_argument(
        "--skip-permissions",
        action="store_true",
        help="Skip permissions and roles initialization",
    )
    parser.add_argument("--skip-admin", action="store_true", help="Skip super admin creation")
    parser.add_argument(
        "--admin-username",
        default="admin",
        help="Super admin username (if not skipping admin creation)",
    )
    parser.add_argument(
        "--admin-email",
        default="admin@example.com",
        help="Super admin email (if not skipping admin creation)",
    )
    parser.add_argument(
        "--admin-password",
        help="Super admin password (if not skipping admin creation, will prompt if not provided)",
    )

    args = parser.parse_args()

    logger.info("=" * 80)
    logger.info("DATABASE SETUP")
    logger.info("=" * 80)
    logger.info("")

    success = True

    # Step 1: Create database if needed
    if not args.skip_db_create:
        if not create_database_if_not_exists():
            logger.error("Failed to create database")
            success = False
        logger.info("")

    # Step 2: Run Alembic migrations
    if success:
        if not run_alembic_migrations():
            logger.error("Failed to run migrations")
            success = False
        logger.info("")

    # Step 3: Initialize permissions and roles
    if success and not args.skip_permissions:
        if not init_permissions_and_roles():
            logger.error("Failed to initialize permissions/roles")
            success = False
        logger.info("")

        # Step 4: Create super admin
        if success and not args.skip_admin:
            # Use provided credentials or create interactively
            try:
                from app.core.database import SessionLocal
                from app.seeders import run_all_seeders

                db = SessionLocal()
                try:
                    if args.admin_password:
                        # Non-interactive mode with provided password
                        success = (
                            run_all_seeders(
                                db=db,
                                force=False,
                                include=["RolesAndUsersSeeder"],
                                admin_username=args.admin_username,
                                admin_email=args.admin_email,
                                admin_password=args.admin_password,
                            )
                            and success
                        )
                    else:
                        # Interactive mode
                        if not create_super_admin():
                            success = False
                finally:
                    db.close()
            except Exception as e:
                logger.error(f"Error creating super admin: {e}", exc_info=True)
                success = False
            logger.info("")

    if success:
        logger.info("=" * 80)
        logger.info("DATABASE SETUP COMPLETE!")
        logger.info("=" * 80)
        logger.info("")
        logger.info("You can now start the application with:")
        logger.info("  uvicorn app.main:app --reload")
        logger.info("")
    else:
        logger.error("=" * 80)
        logger.error("DATABASE SETUP FAILED!")
        logger.error("=" * 80)
        sys.exit(1)


if __name__ == "__main__":
    main()
