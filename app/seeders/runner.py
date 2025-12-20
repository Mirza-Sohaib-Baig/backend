"""
Seeder runner - executes all seeders with dependency resolution
"""

from typing import Dict, List, Optional, Type

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.logging_config import get_logger, setup_logging
from app.seeders.base_seeder import BaseSeeder
from app.seeders.database_seeder import DatabaseSeeder
from app.seeders.housingwire_keyword_mappings_seeder import HousingWireKeywordMappingsSeeder
from app.seeders.permission_seeder import PermissionSeeder
from app.seeders.role_seeder import RoleSeeder
from app.seeders.roles_and_users_seeder import RolesAndUsersSeeder
from app.seeders.scheduled_jobs_seeder import ScheduledJobsSeeder

setup_logging()
logger = get_logger(__name__)

# Registry of all available seeders
SEEDER_REGISTRY: Dict[str, Type[BaseSeeder]] = {
    "DatabaseSeeder": DatabaseSeeder,
    "PermissionSeeder": PermissionSeeder,
    "RoleSeeder": RoleSeeder,
    "RolesAndUsersSeeder": RolesAndUsersSeeder,
    "ScheduledJobsSeeder": ScheduledJobsSeeder,
    "HousingWireKeywordMappingsSeeder": HousingWireKeywordMappingsSeeder,
}


def resolve_dependencies(seeders: List[BaseSeeder]) -> List[BaseSeeder]:
    """
    Resolve seeder dependencies and return seeders in correct order

    Args:
        seeders: List of seeder instances

    Returns:
        List of seeders in dependency order
    """
    # Create maps for both display names and registry keys
    seeder_map_by_name = {seeder.get_name(): seeder for seeder in seeders}
    # Also create a map by registry key for dependency resolution
    seeder_map_by_key: Dict[str, BaseSeeder] = {}
    for seeder in seeders:
        # Find the registry key for this seeder
        for key, seeder_class in SEEDER_REGISTRY.items():
            if isinstance(seeder, seeder_class):
                seeder_map_by_key[key] = seeder
                break

    resolved = []
    visited: set = set()

    def visit(seeder: BaseSeeder):
        """Visit a seeder and its dependencies"""
        seeder_name = seeder.get_name()
        if seeder_name in visited:
            return

        # Visit dependencies first
        for dep_name in seeder.get_dependencies():
            # Try registry key first, then display name
            dep_seeder = None
            if dep_name in seeder_map_by_key:
                dep_seeder = seeder_map_by_key[dep_name]
            elif dep_name in seeder_map_by_name:
                dep_seeder = seeder_map_by_name[dep_name]

            if dep_seeder:
                visit(dep_seeder)
            else:
                # Only warn if dependency was actually requested but not found
                # (dependencies are auto-included, so this shouldn't happen often)
                logger.debug(f"  Dependency '{dep_name}' not found for {seeder_name} (may be auto-included)")

        visited.add(seeder_name)
        resolved.append(seeder)

    # Visit all seeders
    for seeder in seeders:
        visit(seeder)

    return resolved


def _collect_dependencies(seeder_name: str, include_set: set, visited: set):
    """
    Recursively collect all dependencies for a seeder

    Args:
        seeder_name: Name of seeder to collect dependencies for
        include_set: Set to add seeder names to
        visited: Set of already visited seeders to avoid cycles
    """
    if seeder_name in visited or seeder_name not in SEEDER_REGISTRY:
        return

    visited.add(seeder_name)
    include_set.add(seeder_name)

    # Create temporary instance to get dependencies
    try:
        seeder_class = SEEDER_REGISTRY[seeder_name]
        # Create a dummy instance just to call get_dependencies
        # We'll use a mock db session - this is just for dependency resolution
        from unittest.mock import MagicMock

        temp_seeder = seeder_class(db=MagicMock())
        deps = temp_seeder.get_dependencies()

        # Recursively collect dependencies
        for dep_name in deps:
            _collect_dependencies(dep_name, include_set, visited)
    except Exception:
        # If we can't create the seeder, just add it to the set
        include_set.add(seeder_name)


def get_all_seeders(
    db: Session,
    include: Optional[List[str]] = None,
    exclude: Optional[List[str]] = None,
    **kwargs,
) -> List[BaseSeeder]:
    """
    Get all seeders with optional filtering

    Args:
        db: Database session
        include: List of seeder names to include (if None, include all)
        exclude: List of seeder names to exclude
        **kwargs: Additional arguments to pass to seeder constructors

    Returns:
        List of seeder instances
    """
    # If include is specified, automatically add dependencies
    if include:
        include_set = set(include)
        visited = set()
        for seeder_name in list(include_set):  # Iterate over copy to allow modification
            _collect_dependencies(seeder_name, include_set, visited)
        include = list(include_set)

    seeders = []

    for seeder_name, seeder_class in SEEDER_REGISTRY.items():
        # Apply filters
        if include and seeder_name not in include:
            continue
        if exclude and seeder_name in exclude:
            continue

        # Create seeder instance with kwargs
        try:
            if seeder_name == "RolesAndUsersSeeder":
                seeder = seeder_class(
                    db=db,
                    admin_username=kwargs.get("admin_username", "admin"),
                    admin_email=kwargs.get("admin_email", "admin@example.com"),
                    admin_password=kwargs.get("admin_password"),
                    reader_username=kwargs.get("reader_username", "reader"),
                    reader_email=kwargs.get("reader_email", "reader@example.com"),
                    reader_password=kwargs.get("reader_password"),
                )
            elif seeder_name == "ScheduledJobsSeeder":
                seeder = seeder_class(
                    db=db,
                    run_immediately=kwargs.get("run_immediately", False),
                    admin_user=kwargs.get("admin_user"),
                )
            elif seeder_name == "HousingWireKeywordMappingsSeeder":
                seeder = seeder_class(
                    db=db,
                    excel_file_path=kwargs.get("excel_file_path"),
                )
            else:
                seeder = seeder_class(db=db)
            seeders.append(seeder)
        except Exception as e:
            logger.error(f"Error creating {seeder_name}: {e}", exc_info=True)

    return seeders


def run_all_seeders(
    db: Optional[Session] = None,
    force: bool = False,
    dry_run: bool = False,
    include: Optional[List[str]] = None,
    exclude: Optional[List[str]] = None,
    **kwargs,
) -> bool:
    """
    Run all seeders in dependency order

    Args:
        db: Database session (if None, creates a new one)
        force: If True, run even if data already exists
        dry_run: If True, simulate the run without making changes
        include: List of seeder names to include (if None, include all)
        exclude: List of seeder names to exclude
        **kwargs: Additional arguments to pass to seeder constructors

    Returns:
        True if all seeders succeeded, False otherwise
    """
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True

    try:
        logger.info("=" * 80)
        if dry_run:
            logger.info("DRY RUN: DATABASE SEEDERS (no changes will be made)")
        else:
            logger.info("RUNNING DATABASE SEEDERS")
        logger.info("=" * 80)
        logger.info("")

        # Get all seeders
        seeders = get_all_seeders(db, include=include, exclude=exclude, **kwargs)

        if not seeders:
            logger.warning("No seeders to run")
            return True

        # Resolve dependencies
        ordered_seeders = resolve_dependencies(seeders)

        logger.info(f"Running {len(ordered_seeders)} seeder(s) in order:")
        for i, seeder in enumerate(ordered_seeders, 1):
            deps = seeder.get_dependencies()
            deps_str = f" (depends on: {', '.join(deps)})" if deps else ""
            logger.info(f"  {i}. {seeder.get_name()}{deps_str}")
        logger.info("")

        # Run seeders
        success = True
        total_stats = {"created": 0, "updated": 0, "skipped": 0, "errors": 0}

        for seeder in ordered_seeders:
            if not seeder.run(force=force, dry_run=dry_run):
                success = False
                logger.error(f"Seeder {seeder.get_name()} failed")
            else:
                # Aggregate statistics
                stats = seeder.get_stats()
                for key in total_stats:
                    total_stats[key] += stats.get(key, 0)
            logger.info("")

        # Print summary
        if dry_run:
            logger.info("=" * 80)
            logger.info("DRY RUN SUMMARY")
            logger.info("=" * 80)
        else:
            logger.info("=" * 80)
            if success:
                logger.info("ALL SEEDERS COMPLETED SUCCESSFULLY!")
            else:
                logger.error("SOME SEEDERS FAILED!")
            logger.info("=" * 80)

        # Print statistics
        stats_str = ", ".join([f"{k}: {v}" for k, v in total_stats.items() if v > 0])
        if stats_str:
            logger.info(f"Total: {stats_str}")
            logger.info("")

        return success

    finally:
        if should_close:
            db.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run database seeders")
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
    exit(0 if success else 1)
