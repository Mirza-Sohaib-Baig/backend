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
        help="Force run seeders even if data already exists",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate the run without making changes",
    )
    parser.add_argument(
        "--include",
        nargs="+",
        help="Only run these seeders (e.g., --include PermissionSeeder RoleSeeder)",
    )
    parser.add_argument(
        "--exclude",
        nargs="+",
        help="Exclude these seeders (e.g., --exclude ScheduledJobsSeeder)",
    )
    parser.add_argument(
        "--run-immediately",
        action="store_true",
        help="For ScheduledJobsSeeder: set jobs to run immediately",
    )

    args = parser.parse_args()

    kwargs = {}
    if args.run_immediately:
        kwargs["run_immediately"] = True

    success = run_all_seeders(
        force=args.force,
        dry_run=args.dry_run,
        include=args.include,
        exclude=args.exclude,
        **kwargs,
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
