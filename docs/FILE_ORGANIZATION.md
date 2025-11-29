# File Organization Summary

This document describes the organized file structure of the scraper backend project.

## Changes Made

### Test Files Organization

**Before:**
```
backend/
├── test_redis_connection.py  ❌ (loose in root)
├── tests/
│   ├── test_auth.py
│   └── conftest.py
└── scripts/
    └── test_system.py
```

**After:**
```
backend/
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_auth.py
│   ├── README.md              ✅ (new)
│   ├── utils/                 ✅ (new)
│   │   ├── __init__.py
│   │   └── test_redis_connection.py  ✅ (moved)
│   └── integration/           ✅ (new)
│       └── __init__.py
└── scripts/
    └── test_system.py         ✅ (stays - utility script)
```

### Documentation Organization

**Before:**
```
backend/
├── README.md
├── QUICKSTART.md              ❌ (loose in root)
├── START_APP.md               ❌ (loose in root)
├── ARCHITECTURE.md            ❌ (loose in root)
├── PROJECT_SUMMARY.md         ❌ (loose in root)
├── IMPLEMENTATION_SUMMARY.md  ❌ (loose in root)
├── RBAC_IMPLEMENTATION.md     ❌ (loose in root)
├── RBAC_USAGE.md              ❌ (loose in root)
├── TESTING_GUIDE.md           ❌ (loose in root)
├── RQ_SETUP.md                ❌ (loose in root)
├── WSL_REDIS_SETUP.md         ❌ (loose in root)
└── FILE_ORGANIZATION.md       ❌ (loose in root)
```

**After:**
```
backend/
├── README.md                  ✅ (stays in root)
├── docs/                      ✅ (new)
│   ├── README.md              ✅ (documentation index)
│   ├── FILE_ORGANIZATION.md   ✅ (moved)
│   ├── setup/                 ✅ (new)
│   │   ├── QUICKSTART.md
│   │   ├── START_APP.md
│   │   ├── RQ_SETUP.md
│   │   └── WSL_REDIS_SETUP.md
│   ├── architecture/          ✅ (new)
│   │   ├── ARCHITECTURE.md
│   │   ├── PROJECT_SUMMARY.md
│   │   └── IMPLEMENTATION_SUMMARY.md
│   └── features/              ✅ (new)
│       ├── RBAC_IMPLEMENTATION.md
│       ├── RBAC_USAGE.md
│       └── TESTING_GUIDE.md
└── analysis/                  ✅ (stays - analysis reports)
```

## Directory Structure

### `/tests/` - Test Files
- **Purpose**: Contains all test-related files
- **Structure**:
  - `test_*.py` - Pytest unit tests
  - `conftest.py` - Pytest configuration and fixtures
  - `utils/` - Test utility scripts (standalone scripts for testing)
  - `integration/` - Integration tests (for future use)

### `/scripts/` - Utility Scripts
- **Purpose**: Contains utility scripts for setup, initialization, and system testing
- **Files**:
  - `generate_secret_key.py` - Generate secret keys
  - `init_database.py` - Initialize database
  - `init_permissions.py` - Initialize permissions
  - `setup_super_admin.py` - Setup super admin user
  - `test_system.py` - Comprehensive system test script

### `/docs/` - Documentation
- **Purpose**: All project documentation organized by category
- **Structure**:
  - `setup/` - Setup and configuration guides
  - `architecture/` - Architecture and design documents
  - `features/` - Feature-specific documentation
  - `README.md` - Documentation index

### `/app/` - Application Code
- **Structure**: Well-organized with clear separation of concerns
  - `api/` - API endpoints
  - `core/` - Core functionality (config, database, security)
  - `models/` - Database models
  - `schemas/` - Pydantic schemas
  - `scrapers/` - Scraper implementations
  - `services/` - Business logic services
  - `scheduler/` - Job scheduling
  - `tasks/` - RQ task definitions
  - `workers/` - RQ worker scripts
  - `rq_config.py` - RQ configuration (stays in app root for easy imports)

### `/analysis/` - Analysis Reports
- **Purpose**: Detailed analysis of scraper migration
- **Files**: Multiple analysis documents from the migration review

## File Locations

### Test Files
- **Pytest Tests**: `tests/test_*.py`
- **Test Utilities**: `tests/utils/`
- **Test Configuration**: `tests/conftest.py`

### Utility Scripts
- **System Scripts**: `scripts/`
- **Test Utilities**: `tests/utils/`

### Documentation
- **Main README**: `README.md` (root)
- **Documentation Index**: `docs/README.md`
- **Setup Guides**: `docs/setup/`
- **Architecture Docs**: `docs/architecture/`
- **Feature Docs**: `docs/features/`
- **Analysis Reports**: `analysis/`

## Running Tests

### Pytest Tests
```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_auth.py

# Run with verbose output
pytest -v
```

### Test Utilities
```bash
# Test Redis connection
python -m tests.utils.test_redis_connection
# or
python tests/utils/test_redis_connection.py
```

### System Test Script
```bash
# Run comprehensive system test
python scripts/test_system.py --mode full
```

## Best Practices

1. **Test Files**: All pytest test files should be in `tests/` with `test_*.py` naming
2. **Test Utilities**: Standalone test scripts go in `tests/utils/`
3. **Integration Tests**: Future integration tests go in `tests/integration/`
4. **Utility Scripts**: Setup and initialization scripts stay in `scripts/`
5. **Documentation**: All documentation organized in `docs/` by category
6. **Main README**: Keep `README.md` in root as project entry point

## Notes

- `rq_config.py` remains in `app/` root for easy imports across the application
- `sitemap_cache.json` in root is a runtime cache file (can be gitignored)
- Old scraper directories (`fanniemae-scraper/`, `housingwire_scraper/`, `reggors-scrapper/`) are kept for reference but not part of the main application
- `README.md` stays in root as the main project entry point

