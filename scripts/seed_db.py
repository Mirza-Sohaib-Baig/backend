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
    # RolesAndUsersSeeder arguments
    parser.add_argument(
        "--admin-username",
        default="admin",
        help="Admin username for RolesAndUsersSeeder (default: admin)",
    )
    parser.add_argument(
        "--admin-email",
        default="admin@example.com",
        help="Admin email for RolesAndUsersSeeder (default: admin@example.com)",
    )
    parser.add_argument(
        "--admin-password",
        help="Admin password for RolesAndUsersSeeder (required to create admin user)",
    )
    parser.add_argument(
        "--reader-username",
        default="reader",
        help="Reader username for RolesAndUsersSeeder (default: reader)",
    )
    parser.add_argument(
        "--reader-email",
        default="reader@example.com",
        help="Reader email for RolesAndUsersSeeder (default: reader@example.com)",
    )
    parser.add_argument(
        "--reader-password",
        help="Reader password for RolesAndUsersSeeder (default: reader123456 if not provided)",
    )

    args = parser.parse_args()

    kwargs = {}
    if args.run_immediately:
        kwargs["run_immediately"] = True
    # RolesAndUsersSeeder kwargs
    kwargs["admin_username"] = args.admin_username
    kwargs["admin_email"] = args.admin_email
    if args.admin_password:
        kwargs["admin_password"] = args.admin_password
    kwargs["reader_username"] = args.reader_username
    kwargs["reader_email"] = args.reader_email
    if args.reader_password:
        kwargs["reader_password"] = args.reader_password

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
