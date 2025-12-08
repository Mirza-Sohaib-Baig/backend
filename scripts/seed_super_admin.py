"""
Script to seed super admin user
"""

import sys
import getpass
from pathlib import Path

# Add parent directory to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.database import SessionLocal
from app.core.logging_config import setup_logging, get_logger
from app.seeders.super_admin_seeder import SuperAdminSeeder

setup_logging()
logger = get_logger(__name__)


def main():
    """Main seeder function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Seed super admin user")
    parser.add_argument(
        "--username",
        default="admin",
        help="Super admin username (default: admin)"
    )
    parser.add_argument(
        "--email",
        default="admin@example.com",
        help="Super admin email (default: admin@example.com)"
    )
    parser.add_argument(
        "--password",
        help="Super admin password (will prompt if not provided)"
    )
    
    args = parser.parse_args()
    
    # Get password if not provided
    password = args.password
    if not password:
        password = getpass.getpass("Enter super admin password: ")
        password_confirm = getpass.getpass("Confirm password: ")
        if password != password_confirm:
            logger.error("Passwords do not match!")
            sys.exit(1)
    
    if len(password) < 8:
        logger.error("Password must be at least 8 characters long!")
        sys.exit(1)
    
    # Run seeder
    db = SessionLocal()
    try:
        seeder = SuperAdminSeeder(
            db=db,
            username=args.username,
            email=args.email,
            password=password
        )
        success = seeder.run()
        sys.exit(0 if success else 1)
    finally:
        db.close()


if __name__ == "__main__":
    main()



