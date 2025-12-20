# Development Guide

## Overview

This guide covers setting up a development environment for the Unified Web Scraper Platform.

## Prerequisites

- Python 3.9+
- PostgreSQL 12+
- Redis
- Git
- Virtual environment tool (venv, virtualenv, etc.)

## Development Setup

### 1. Clone Repository

```bash
git clone <repository-url>
cd backend
```

### 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Development Dependencies

```bash
pip install pytest pytest-cov black isort mypy
```

### 5. Configure Environment

```bash
cp env.example .env
# Edit .env with development settings
```

**Development `.env` settings:**
```bash
DEBUG=True
DB_ECHO=True
CORS_ORIGINS=http://localhost:3000,http://localhost:5173
```

### 6. Set Up Database

```bash
# Create database
createdb scraper_db

# Run migrations
alembic upgrade head

# Initialize database
python scripts/setup_db.py
```

### 7. Start Redis

```bash
# Linux/macOS
redis-server

# Windows (WSL)
# See deployment/WINDOWS_SETUP.md
```

### 8. Start Development Server

```bash
# Option 1: Using uvicorn directly
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Option 2: Using Python module
python -m app.main
```

### 9. Start RQ Workers (Separate Terminal)

```bash
python -m app.workers.worker
```

## Project Structure

```
backend/
├── app/
│   ├── api/v1/          # API endpoints
│   ├── core/            # Core utilities
│   ├── models/          # Database models
│   ├── schemas/         # Pydantic schemas
│   ├── services/        # Business logic
│   ├── scrapers/        # Scraper implementations
│   ├── scheduler/       # Job scheduling
│   ├── tasks/           # RQ tasks
│   └── workers/         # RQ workers
├── alembic/             # Database migrations
├── docs/                # Documentation
├── scripts/             # Utility scripts
├── tests/               # Tests
└── logs/                # Log files
```

## Code Style

### Formatting

We use **Black** for code formatting:

```bash
black app/
```

### Import Sorting

We use **isort** for import sorting:

```bash
isort app/
```

### Type Checking

We use **mypy** for type checking:

```bash
mypy app/
```

### Pre-commit Hooks

Pre-commit hooks are configured in `.pre-commit-config.yaml` and will automatically run formatting and linting checks before each commit.

**Setup pre-commit hooks:**

```bash
# Option 1: Use the setup script (recommended)
python scripts/setup_pre_commit.py

# Option 2: Manual setup
pip install -r requirements.txt
pre-commit install
```

**What runs on commit:**
- **Black**: Code formatting
- **isort**: Import sorting
- **Pylint**: Code linting (with relaxed rules)
- **File checks**: Trailing whitespace, end-of-file fixes, YAML/JSON validation, etc.

**Manual execution:**
```bash
# Run on all files
pre-commit run --all-files

# Run on staged files only (default on commit)
pre-commit run

# Run specific hook
pre-commit run black --all-files
pre-commit run isort --all-files
pre-commit run pylint --all-files
```

**Configuration:**
- Formatting settings are in `pyproject.toml`
- Pre-commit hooks are configured in `.pre-commit-config.yaml`
- Line length is set to 120 characters

## Testing

### Running Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_auth.py

# Run with coverage
pytest --cov=app --cov-report=html

# Run with verbose output
pytest -v
```

### Writing Tests

Create test files in `tests/` directory:

```python
# tests/test_auth.py
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_register_user():
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "test@example.com",
            "username": "testuser",
            "password": "testpass123"
        }
    )
    assert response.status_code == 201
    assert response.json()["email"] == "test@example.com"
```

### Test Database

Use a separate test database:

```bash
# Create test database
createdb scraper_db_test

# Set in .env
TEST_DATABASE_URL=postgresql://user:pass@localhost/scraper_db_test
```

## Database Migrations

### Creating Migrations

```bash
# Auto-generate migration
alembic revision --autogenerate -m "Description"

# Create empty migration
alembic revision -m "Description"
```

### Applying Migrations

```bash
# Apply all pending migrations
alembic upgrade head

# Apply specific migration
alembic upgrade <revision>

# Rollback one migration
alembic downgrade -1

# Rollback to specific revision
alembic downgrade <revision>
```

### Migration Best Practices

1. Always review auto-generated migrations
2. Test migrations on development database first
3. Never edit existing migrations (create new ones)
4. Include both upgrade and downgrade logic
5. Test rollback procedures

## API Development

### Adding New Endpoints

1. Create endpoint in appropriate router file (`app/api/v1/`)
2. Add Pydantic schemas (`app/schemas/`)
3. Implement business logic in service layer (`app/services/`)
4. Add tests
5. Update API documentation

### Example: Adding New Endpoint

```python
# app/api/v1/example.py
from fastapi import APIRouter, Depends
from app.core.dependencies import get_current_active_user
from app.models.user import User

router = APIRouter()

@router.get("/example")
def get_example(current_user: User = Depends(get_current_active_user)):
    return {"message": "Hello, " + current_user.username}
```

Register in `app/api/v1/__init__.py`:
```python
from app.api.v1 import example
api_router.include_router(example.router, prefix="/example", tags=["example"])
```

## Debugging

### Logging

Use the logging system:

```python
from app.core.logging_config import get_logger

logger = get_logger(__name__)

logger.debug("Debug message")
logger.info("Info message")
logger.warning("Warning message")
logger.error("Error message")
```

### Debug Mode

Enable debug mode in `.env`:
```bash
DEBUG=True
```

This enables:
- Detailed error messages
- SQL query logging (if `DB_ECHO=True`)
- Debug-level logging

### Debugging with VS Code

Create `.vscode/launch.json`:

```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Python: FastAPI",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/app/main.py",
            "console": "integratedTerminal",
            "justMyCode": true,
            "env": {
                "PYTHONPATH": "${workspaceFolder}"
            }
        }
    ]
}
```

## Common Development Tasks

### Adding a New Model

1. Create model in `app/models/`
2. Create migration: `alembic revision --autogenerate -m "Add new model"`
3. Review and apply migration
4. Create Pydantic schemas in `app/schemas/`
5. Add service methods if needed

### Adding a New Service

1. Create service file in `app/services/`
2. Implement business logic
3. Add tests
4. Use in API endpoints

### Adding a New Scraper

See [Scraper Development Guide](SCRAPER_DEVELOPMENT.md)

## Git Workflow

### Branching Strategy

- `main`: Production-ready code
- `develop`: Development branch
- `feature/*`: Feature branches
- `bugfix/*`: Bug fix branches

### Commit Messages

Follow conventional commits:
```
feat: Add new scraper endpoint
fix: Fix authentication bug
docs: Update API documentation
refactor: Refactor service layer
test: Add tests for auth service
```

### Pull Requests

1. Create feature branch
2. Make changes
3. Write/update tests
4. Update documentation
5. Create pull request
6. Address review comments
7. Merge after approval

## Performance Optimization

### Database Queries

- Use eager loading for relationships
- Add database indexes
- Use query optimization techniques
- Monitor slow queries

### Caching

Consider adding caching for:
- Frequently accessed data
- Sitemap URLs
- User permissions

### Async Operations

Use async where appropriate:
- Async scrapers (Fannie Mae)
- Async database operations
- Async HTTP requests

## Troubleshooting

### Import Errors

Ensure Python path is set:
```bash
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
```

### Database Connection Issues

1. Verify PostgreSQL is running
2. Check `DATABASE_URL` in `.env`
3. Verify database exists
4. Check user permissions

### Redis Connection Issues

1. Verify Redis is running
2. Check `REDIS_URL` in `.env`
3. Test connection: `redis-cli ping`

### Migration Issues

1. Check migration history: `alembic history`
2. Verify current revision: `alembic current`
3. Review migration files
4. Test on development database first

## Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [Alembic Documentation](https://alembic.sqlalchemy.org/)
- [Pydantic Documentation](https://docs.pydantic.dev/)
- [RQ Documentation](https://python-rq.org/)
