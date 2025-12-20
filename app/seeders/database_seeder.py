"""
Seeder for database setup
Creates database if it doesn't exist and runs migrations to set up the database structure
"""

import subprocess
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import engine
from app.core.logging_config import get_logger
from app.seeders.base_seeder import BaseSeeder

logger = get_logger(__name__)


class DatabaseSeeder(BaseSeeder):
    """Seeder for creating database and running migrations"""

    def get_name(self) -> str:
        return "Database Seeder"

    def get_dependencies(self) -> list:
        """No dependencies - this should run first"""
        return []

    def validate(self) -> bool:
        """Validate database connection"""
        try:
            # Try to connect to the database
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.warning(f"  ⚠ Database connection failed: {e}")
            logger.warning("  ⚠ Will attempt to create database if it doesn't exist")
            return True  # Still try to create database

    def should_run(self, force: bool = False) -> bool:
        """Always run to ensure database and structure are up to date"""
        return True

    def _create_database_if_not_exists(self) -> bool:
        """Create the database if it doesn't exist"""
        try:
            # Parse DATABASE_URL to get connection details
            db_url = str(settings.DATABASE_URL)
            parsed = urlparse(db_url)

            # Extract database name
            db_name = parsed.path.lstrip("/")

            if self._dry_run:
                logger.info(f"  → Would check if database '{db_name}' exists")
                return True

            # Create connection URL without database name (connect to postgres database)
            url_parts = str(db_url).rsplit("/", 1)
            admin_url = url_parts[0] + "/postgres"

            logger.info(f"  → Checking if database '{db_name}' exists...")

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
                    logger.info(f"  → Database '{db_name}' does not exist. Creating...")
                    # Terminate existing connections to the database
                    conn.execute(
                        text(
                            f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{db_name}' AND pid <> pg_backend_pid()"
                        )
                    )
                    # Create database
                    conn.execute(text("COMMIT"))  # End transaction
                    conn.execute(text(f'CREATE DATABASE "{db_name}"'))
                    logger.info(f"  ✓ Database '{db_name}' created successfully")
                    self._stats["created"] += 1
                else:
                    logger.info(f"  ✓ Database '{db_name}' already exists")
                    self._stats["skipped"] += 1

            admin_engine.dispose()
            return True

        except Exception as e:
            logger.error(f"  ✗ Error creating database: {e}", exc_info=True)
            self._stats["errors"] += 1
            return False

    def _run_migrations(self) -> bool:
        """Run Alembic migrations to create/update database schema"""
        try:
            if self._dry_run:
                logger.info("  → Would run Alembic migrations")
                return True

            logger.info("  → Running Alembic migrations...")

            # Get backend directory
            backend_dir = Path(__file__).parent.parent.parent

            # Run alembic upgrade head
            result = subprocess.run(
                ["alembic", "upgrade", "head"],
                cwd=backend_dir,
                capture_output=True,
                text=True,
                check=False,
            )

            if result.returncode == 0:
                logger.info("  ✓ Alembic migrations completed successfully")
                if result.stdout:
                    # Log migration output
                    for line in result.stdout.strip().split("\n"):
                        if line.strip():
                            logger.debug(f"    {line}")
                self._stats["updated"] += 1
                return True
            else:
                logger.error(f"  ✗ Alembic migration failed: {result.stderr}")
                if result.stdout:
                    logger.error(f"    {result.stdout}")
                self._stats["errors"] += 1
                return False

        except Exception as e:
            logger.error(f"  ✗ Error running Alembic migrations: {e}", exc_info=True)
            self._stats["errors"] += 1
            return False

    def seed(self) -> bool:
        """Create database and run migrations"""
        try:
            # Step 1: Create database if it doesn't exist
            if not self._create_database_if_not_exists():
                return False

            # Step 2: Run migrations
            if not self._run_migrations():
                return False

            return True

        except Exception as e:
            logger.error(f"Error seeding database: {e}", exc_info=True)
            self._stats["errors"] += 1
            return False
