# Database Seeders Documentation

## Overview

The database seeding system has been enhanced to provide a unified, flexible, and powerful way to initialize database data. All database initialization scripts have been converted to use the seeder pattern for consistency and maintainability.

## Architecture

### Base Seeder (`app/seeders/base_seeder.py`)

All seeders inherit from `BaseSeeder`, which provides:

- **Dry-run mode**: Test what would be seeded without making changes
- **Dependency management**: Declare dependencies between seeders
- **Validation hooks**: Validate prerequisites before seeding
- **Statistics tracking**: Track created/updated/skipped/errors
- **Transaction handling**: Automatic rollback on errors
- **Better logging**: Structured logging with progress indicators

### Available Seeders

1. **PermissionSeeder** (`app/seeders/permission_seeder.py`)
   - Initializes all permissions from the Permission enum
   - No dependencies

2. **RoleSeeder** (`app/seeders/role_seeder.py`)
   - Initializes default roles with their permissions
   - Depends on: `PermissionSeeder`

3. **UserSeeder** (`app/seeders/user_seeder.py`)
   - Creates "super_admin" role with all permissions
   - Creates admin user (admin@example.com) with super_admin role
   - Creates normal user with read-only permissions (viewer role)
   - Depends on: `RoleSeeder`
   - Options: admin_username, admin_email, admin_password, normal_user_username, normal_user_email, normal_user_password

4. **ScheduledJobsSeeder** (`app/seeders/scheduled_jobs_seeder.py`)
   - Creates default scheduled scraping jobs for all scrapers
   - Depends on: `UserSeeder`
   - Options: `run_immediately` flag

### Seeder Runner (`app/seeders/runner.py`)

The runner provides:

- **Dependency resolution**: Automatically orders seeders based on dependencies
- **Selective execution**: Run only specific seeders with `--include` or `--exclude`
- **Dry-run support**: Test without making changes
- **Statistics aggregation**: Summary of all operations
- **Error handling**: Continues or stops based on configuration

## Usage

### Command Line

#### Run all seeders
```bash
python scripts/seed_db.py
```

#### Run specific seeders
```bash
python scripts/seed_db.py --include PermissionSeeder RoleSeeder
```

#### Exclude specific seeders
```bash
python scripts/seed_db.py --exclude ScheduledJobsSeeder
```

#### Dry run (test without changes)
```bash
python scripts/seed_db.py --dry-run
```

#### Force run (even if data exists)
```bash
python scripts/seed_db.py --force
```

#### Run scheduled jobs seeder with immediate execution
```bash
python scripts/seed_db.py --include ScheduledJobsSeeder --run-immediately
```

#### Create users (admin and normal user)
```bash
python scripts/seed_db.py --include UserSeeder --admin-password "secure_password"
```

### Programmatic Usage

```python
from app.seeders import run_all_seeders

# Run all seeders
success = run_all_seeders()

# Run specific seeders with options
success = run_all_seeders(
    include=["PermissionSeeder", "RoleSeeder"],
    force=False,
    dry_run=False,
    admin_username="admin",
    admin_email="admin@example.com",
    admin_password="secure_password",
    run_immediately=False,
)
```

## Scripts

All database scripts now use seeders:

### `scripts/seed_db.py`
Main seeding script with full CLI support.

### Creating Super Admin
Use `seed_db.py` with the UserSeeder:
```bash
python scripts/seed_db.py --include UserSeeder --admin-username admin --admin-email admin@example.com --admin-password "your_password"
```

Or use interactive mode in `setup_db.py` when no password is provided.

### Setting Up Scheduled Jobs
Use `seed_db.py` with the ScheduledJobsSeeder:
```bash
python scripts/seed_db.py --include ScheduledJobsSeeder
```

Or with immediate execution:
```bash
python scripts/seed_db.py --include ScheduledJobsSeeder --run-immediately
```

### `scripts/setup_db.py`
Unified database setup that:
1. Creates database (if needed)
2. Runs migrations
3. Seeds permissions and roles
4. Creates super admin

All seeding steps use the seeder system.

## Creating New Seeders

To create a new seeder:

1. Create a new file in `app/seeders/`
2. Inherit from `BaseSeeder`
3. Implement required methods:

```python
from app.seeders.base_seeder import BaseSeeder

class MySeeder(BaseSeeder):
    def get_name(self) -> str:
        return "My Seeder"

    def get_dependencies(self) -> list:
        return ["PermissionSeeder"]  # Optional

    def validate(self) -> bool:
        # Optional: validate prerequisites
        return True

    def should_run(self, force: bool = False) -> bool:
        # Optional: check if already seeded
        if force:
            return True
        # Check if data exists
        return False

    def seed(self) -> bool:
        # Your seeding logic
        try:
            # Use self._dry_run to check if in dry-run mode
            if not self._dry_run:
                # Create/update data
                self._stats["created"] += 1
            else:
                self._stats["created"] += 1
            return True
        except Exception as e:
            self._stats["errors"] += 1
            return False
```

4. Register in `app/seeders/runner.py`:

```python
SEEDER_REGISTRY: Dict[str, Type[BaseSeeder]] = {
    # ... existing seeders
    "MySeeder": MySeeder,
}
```

5. Export in `app/seeders/__init__.py`:

```python
from app.seeders.my_seeder import MySeeder

__all__ = [
    # ... existing exports
    "MySeeder",
]
```

## Best Practices

1. **Always declare dependencies**: Use `get_dependencies()` to ensure proper ordering
2. **Validate prerequisites**: Use `validate()` to check required data exists
3. **Check existing data**: Use `should_run()` to avoid duplicate seeding
4. **Track statistics**: Update `self._stats` for better reporting
5. **Handle dry-run**: Check `self._dry_run` before making changes
6. **Use transactions**: The base class handles rollback, but commit explicitly
7. **Provide clear logging**: Use logger for progress and errors

## Migration from Old Scripts

Old scripts that directly manipulated the database have been converted to use seeders:

- ✅ `setup_scheduled_jobs.py` → Removed (use `seed_db.py --include ScheduledJobsSeeder`)
- ✅ `seed_super_admin.py` → Removed (use `seed_db.py --include UserSeeder`)
- ✅ `setup_db.py` → Uses seeders for all seeding steps

This provides:
- Consistent error handling
- Better logging
- Dependency management
- Dry-run capability
- Statistics tracking

## Examples

### Example 1: Initial Setup
```bash
# 1. Create database and run migrations
python scripts/setup_db.py --admin-password "secure_password"

# 2. Set up scheduled jobs
python scripts/seed_db.py --include ScheduledJobsSeeder
```

### Example 2: Re-seed Permissions Only
```bash
python scripts/seed_db.py --include PermissionSeeder --force
```

### Example 3: Test Scheduled Jobs Setup
```bash
python scripts/seed_db.py --include ScheduledJobsSeeder --dry-run
```

### Example 4: Full Re-seed
```bash
python scripts/seed_db.py --force
```

### Example 5: Create Users
```bash
# Create admin and normal user with password
python scripts/seed_db.py --include UserSeeder --admin-username admin --admin-email admin@example.com --admin-password "secure_password"

# Or use setup_db.py for interactive mode
python scripts/setup_db.py
```

## Troubleshooting

### Seeder fails with dependency error
- Ensure dependent seeders are included or run first
- Check that dependencies are correctly declared

### Dry-run shows different results than actual run
- Check for race conditions or external state
- Ensure `should_run()` logic matches `seed()` logic

### Statistics don't match expectations
- Verify `self._stats` is updated correctly
- Check that dry-run mode updates stats appropriately

## Future Enhancements

Potential improvements:
- Rollback/undo functionality
- Seeder versioning
- Conditional seeding based on environment
- Seeder templates/generators
- Integration with migration system
