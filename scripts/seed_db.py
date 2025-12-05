"""
Database seeder script
Run this to seed the database with initial data (permissions, roles, etc.)
"""

import sys
from pathlib import Path

# Add parent directory to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.logging_config import setup_logging
from app.seeders import run_all_seeders

setup_logging()


def main():
    """Main seeder function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Seed database with initial data")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force run seeders even if data already exists"
    )
    
    args = parser.parse_args()
    
    success = run_all_seeders(force=args.force)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

