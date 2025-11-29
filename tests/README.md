# Tests Directory

This directory contains all test files for the scraper backend system.

## Directory Structure

```
tests/
├── __init__.py              # Package initialization
├── conftest.py              # Pytest configuration and fixtures
├── test_auth.py             # Authentication tests (pytest)
├── utils/                   # Test utility scripts
│   ├── __init__.py
│   └── test_redis_connection.py  # Redis connection test utility
└── integration/             # Integration tests (future)
    └── __init__.py
```

## Running Tests

### Pytest Tests

Run all pytest tests:
```bash
pytest
```

Run specific test file:
```bash
pytest tests/test_auth.py
```

Run with verbose output:
```bash
pytest -v
```

### Test Utilities

Test Redis connection:
```bash
python -m tests.utils.test_redis_connection
# or
python tests/utils/test_redis_connection.py
```

## Test Categories

### Unit Tests
- `test_auth.py` - Authentication and authorization tests

### Integration Tests
- Integration tests will be added to `tests/integration/`

### Test Utilities
- `tests/utils/test_redis_connection.py` - Utility script to test Redis connection from Windows to WSL

## Test Configuration

Test configuration is in `tests/conftest.py`:
- Test database setup
- Test client fixtures
- Database session fixtures

## Adding New Tests

1. **Unit Tests**: Add to `tests/` directory with `test_*.py` naming
2. **Integration Tests**: Add to `tests/integration/` directory
3. **Test Utilities**: Add to `tests/utils/` directory

## Test Database

Tests use a separate test database (`test_scraper_db`) to avoid affecting development data.

