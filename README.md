# Unified Web Scraper Platform Backend

A production-grade FastAPI backend that integrates multiple web scrapers with JWT authentication, role-based access control (RBAC), task scheduling, and a robust PostgreSQL database. The platform supports parallel job execution using Redis Queue (RQ) and provides comprehensive logging and monitoring capabilities.

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [Documentation](#documentation)
- [API Reference](#api-reference)
- [Database Schema](#database-schema)
- [Scrapers](#scrapers)
- [Configuration](#configuration)
- [Development](#development)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)

## Features

### Core Features

- **Unified Scraper Interface**: Integrates Reggora, Fannie Mae, and HousingWire scrapers through a common interface
- **JWT Authentication**: Secure access and refresh tokens with configurable expiration
- **Role-Based Access Control (RBAC)**: Fine-grained permissions system with roles and permissions
- **Task Scheduling**: APScheduler integration for flexible job scheduling (interval, hourly, daily, weekly)
- **Queue-Based Architecture**: Redis Queue (RQ) for scalable, parallel job processing
- **Resume Functionality**: Cursor-based state management for resuming interrupted scrapes
- **RESTful API**: Fully documented OpenAPI/Swagger endpoints
- **PostgreSQL Database**: SQLAlchemy ORM with Alembic migrations
- **Comprehensive Logging**: Scraper-specific log files with daily rotation
- **Windows-Compatible**: Full support for Windows development and deployment

### Advanced Features

- **Scraper-Specific Tables**: Each scraper maintains its own optimized database schema
- **Batch Processing**: Configurable batch sizes for efficient URL processing
- **Rate Limiting Protection**: Built-in delays and job staggering to prevent rate limiting
- **Error Handling**: Comprehensive error handling with retry mechanisms
- **Session Management**: Authentication session persistence for scrapers that require it
- **Content Validation**: Automatic validation of scraped content quality
- **Progress Tracking**: Real-time progress tracking with cursor state management

## Architecture

```
backend/
├── app/
│   ├── api/v1/          # API endpoints (auth, scrapers, data, permissions)
│   ├── core/            # Core configuration and utilities
│   │   ├── config.py    # Application settings
│   │   ├── database.py  # Database connection and session management
│   │   ├── security.py  # JWT and password hashing
│   │   ├── rbac.py      # Role-based access control utilities
│   │   ├── permissions.py # Permission definitions
│   │   └── logging_config.py # Logging configuration
│   ├── models/          # SQLAlchemy database models
│   │   ├── user.py      # User and authentication models
│   │   ├── permission.py # RBAC models (Role, Permission)
│   │   ├── scraping_job.py # Job scheduling models
│   │   ├── scraping_task_run.py # Task execution tracking
│   │   ├── scraper_cursor_state.py # Resume state management
│   │   └── scraper_specific.py # Scraper-specific models
│   ├── schemas/         # Pydantic request/response schemas
│   ├── services/        # Business logic layer
│   │   ├── auth_service.py # Authentication logic
│   │   ├── scraper_service.py # Scraping orchestration
│   │   └── permission_service.py # Permission management
│   ├── scrapers/        # Unified scraper implementations
│   │   ├── base.py      # Base scraper interface
│   │   ├── factory.py   # Scraper factory pattern
│   │   ├── reggora.py   # Reggora scraper
│   │   ├── fannie_mae.py # Fannie Mae scraper
│   │   └── housingwire.py # HousingWire scraper
│   ├── scheduler/       # Task scheduling (APScheduler)
│   ├── tasks/           # RQ job task definitions
│   ├── workers/         # RQ worker scripts
│   ├── rq_config.py     # Redis Queue configuration
│   └── main.py          # FastAPI application entry point
├── alembic/             # Database migrations
├── docs/                # Documentation
├── scripts/             # Utility scripts
├── logs/                # Application logs
└── downloads/           # Downloaded files (scraper-specific)
```

### System Flow

1. **Job Creation**: User creates a scraping job via API
2. **Scheduling**: APScheduler schedules the job based on configuration
3. **Enqueuing**: Job is enqueued to appropriate RQ queue (scraper-specific)
4. **Processing**: RQ worker picks up job and executes scraping task
5. **Execution**: ScraperService orchestrates the scraping process
6. **Data Storage**: Scraped data saved to scraper-specific tables
7. **State Management**: Cursor state updated for resume capability
8. **Logging**: All operations logged to scraper-specific log files

## Quick Start

### Prerequisites

- Python 3.9+
- PostgreSQL 12+
- Redis (for RQ queue system)
- pip

### Installation

1. **Clone and navigate to backend directory**:
```bash
cd backend
```

2. **Create virtual environment**:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**:
```bash
pip install -r requirements.txt
```

4. **Configure environment**:
```bash
cp env.example .env
# Edit .env with your database credentials and secret key
```

5. **Run database migrations**:
```bash
alembic upgrade head
```

6. **Initialize database** (first time setup):
```bash
python scripts/setup_db.py
```

7. **Start Redis** (required for RQ queue system):
```bash
# On Linux/macOS
redis-server

# On Windows with WSL
# See docs/deployment/WINDOWS_SETUP.md for details
```

8. **Start RQ workers** (REQUIRED - jobs won't execute without workers):
```bash
# Option 1: Start worker for all queues (single terminal)
python -m app.workers.worker

# Option 2: Start workers for specific queues (recommended for production)
python -m app.workers.worker fannie_mae
python -m app.workers.worker housingwire
python -m app.workers.worker reggora

# Option 3: Use helper scripts
# Windows PowerShell:
.\scripts\start_workers.ps1

# Linux/macOS:
./scripts/start_workers.sh
```

**⚠️ IMPORTANT**: If you see jobs being enqueued in logs but no execution logs, it means workers are not running. See [RQ Setup Guide](docs/deployment/RQ_SETUP.md) for details.

9. **Start the server**:
```bash
python -m app.main
# Or with uvicorn directly:
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

10. **Access API documentation**:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Documentation

Comprehensive documentation is available in the `docs/` directory:

### Getting Started
- **[Quick Start Guide](docs/getting_started/QUICKSTART.md)** - Step-by-step setup instructions
- **[Configuration Guide](docs/configuration/CONFIGURATION.md)** - Detailed configuration options

### Architecture & Design
- **[Architecture Overview](docs/architecture/ARCHITECTURE.md)** - System design and components
- **[Database Schema](docs/architecture/DATABASE_SCHEMA.md)** - Complete database structure
- **[API Reference](docs/api/API_REFERENCE.md)** - Complete API endpoint documentation

### Development
- **[Development Guide](docs/development/DEVELOPMENT.md)** - Setting up development environment
- **[Scraper Development Guide](docs/development/SCRAPER_DEVELOPMENT.md)** - How to add new scrapers
- **[Testing Guide](docs/development/TESTING.md)** - Testing strategies and examples

### Deployment
- **[Deployment Guide](docs/deployment/DEPLOYMENT.md)** - Production deployment instructions
- **[RQ Setup Guide](docs/deployment/RQ_SETUP.md)** - Redis Queue configuration
- **[Windows Setup](docs/deployment/WINDOWS_SETUP.md)** - Windows-specific setup instructions

### Features
- **[RBAC System](docs/features/RBAC.md)** - Role-based access control documentation
- **[Job Scheduling](docs/features/JOB_SCHEDULING.md)** - Scheduling system details
- **[Scraper Details](docs/features/SCRAPERS.md)** - Individual scraper documentation

### Frontend Integration
- **[RBAC Frontend Integration](docs/frontend/RBAC_INTEGRATION.md)** - Complete guide for integrating RBAC with frontend
- **[Permission Quick Reference](docs/frontend/PERMISSION_QUICK_REFERENCE.md)** - Quick reference for all permissions

### Troubleshooting
- **[Troubleshooting Guide](docs/troubleshooting/TROUBLESHOOTING.md)** - Common issues and solutions
- **[Logging Guide](docs/troubleshooting/LOGGING.md)** - Understanding log files

## API Reference

### Authentication Endpoints

- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login and get tokens
- `POST /api/v1/auth/refresh` - Refresh access token
- `POST /api/v1/auth/logout` - Logout
- `GET /api/v1/auth/me` - Get current user info

### Scraper Endpoints

- `POST /api/v1/scrape/run-now` - Run scraper immediately
- `POST /api/v1/scrape/schedule` - Schedule a scraping job
- `GET /api/v1/scrape/jobs` - List all jobs (paginated)
- `GET /api/v1/scrape/jobs/{job_id}` - Get job details
- `PATCH /api/v1/scrape/jobs/{job_id}/pause` - Pause job
- `PATCH /api/v1/scrape/jobs/{job_id}/resume` - Resume job
- `DELETE /api/v1/scrape/jobs/{job_id}` - Delete job
- `GET /api/v1/scrape/logs` - Get scraping logs

### HousingWire Endpoints

- `GET /api/v1/housingwire` - List HousingWire articles (with search, pagination, and filtering)
- `GET /api/v1/housingwire/{id}` - Get specific HousingWire article
- `DELETE /api/v1/housingwire/{id}` - Delete HousingWire article (requires `DATA_DELETE` permission)

### Permissions & Roles Endpoints

- `GET /api/v1/permissions` - List all permissions
- `GET /api/v1/permissions/roles` - List all roles
- `POST /api/v1/permissions/roles` - Create role
- `GET /api/v1/permissions/roles/{role_id}` - Get role details
- `PATCH /api/v1/permissions/roles/{role_id}` - Update role
- `DELETE /api/v1/permissions/roles/{role_id}` - Delete role
- `POST /api/v1/permissions/roles/{role_id}/assign` - Assign role to user
- `POST /api/v1/permissions/roles/{role_id}/revoke` - Revoke role from user

For detailed API documentation, see [API Reference](docs/api/API_REFERENCE.md).

## Database Schema

### Core Tables

- **users**: User accounts with authentication
- **roles**: Role definitions for RBAC
- **permissions**: Permission definitions
- **role_permission**: Many-to-many relationship between roles and permissions
- **user_role**: Many-to-many relationship between users and roles

### Job Management Tables

- **scraping_jobs**: Scheduled and manual scraping jobs
- **scraping_task_runs**: Individual job execution logs
- **scraper_cursor_state**: Resume state for interrupted scrapes

### Scraper-Specific Tables

Each scraper maintains its own set of tables:

#### Reggora
- `reggora_resources` - Main resource/articles table
- `reggora_images` - Images related to resources
- `reggora_links` - Links related to resources
- `reggora_sitemap_urls` - Sitemap URL cache

#### Fannie Mae
- `fannie_mae_pages` - Main pages table
- `fannie_mae_page_links` - Links on pages
- `fannie_mae_page_images` - Images on pages
- `fannie_mae_page_documents` - Documents on pages
- `fannie_mae_sitemap_urls` - Sitemap URL cache

#### HousingWire
- `housingwire_articles` - Main articles table
- `housingwire_tags` - Article tags
- `housingwire_categories` - Article categories
- `housingwire_article_tags` - Many-to-many relationship
- `housingwire_sitemap_urls` - Sitemap URL cache

For complete schema documentation, see [Database Schema](docs/architecture/DATABASE_SCHEMA.md).

## Scrapers

### Supported Scrapers

1. **Reggora Scraper** (`reggora`)
   - Scrapes resources, blog posts, and case studies
   - Extracts images, links, and metadata
   - Supports resume functionality

2. **Fannie Mae Scraper** (`fannie_mae`)
   - Scrapes pages and documents
   - Handles binary file downloads
   - Async processing support

3. **HousingWire Scraper** (`housingwire`)
   - Scrapes articles with authentication support
   - Extracts author information, categories, tags
   - Enhanced metadata extraction
   - See [HousingWire Improvements](docs/HOUSINGWIRE_SCRAPER_IMPROVEMENTS.md)

### Scraper Configuration

Each scraper can be configured with:
- `delay`: Delay between requests (seconds)
- `timeout`: Request timeout (seconds)
- `batch_size`: Number of URLs to process per batch

Scraper-specific settings can be configured in `.env`:
- `REGGORA_SCRAPER_DELAY`, `FANNIE_MAE_SCRAPER_DELAY`, `HOUSINGWIRE_SCRAPER_DELAY`
- `REGGORA_SCRAPER_BATCH_SIZE`, `FANNIE_MAE_SCRAPER_BATCH_SIZE`, `HOUSINGWIRE_SCRAPER_BATCH_SIZE`

For detailed scraper documentation, see [Scrapers](docs/features/SCRAPERS.md).

## Configuration

### Environment Variables

Key configuration options (see `env.example` for complete list):

```bash
# Database
DATABASE_URL=postgresql://user:password@localhost:5432/scraper_db

# JWT
SECRET_KEY=your-secret-key-here
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# Redis
REDIS_URL=redis://localhost:6379/0

# Scraper Settings
DEFAULT_SCRAPER_DELAY=1.0
SCRAPER_TIMEOUT=30
SCRAPER_BATCH_SIZE=50

# HousingWire Authentication (optional)
HOUSINGWIRE_SESSION_FILE=path/to/session.txt
HOUSINGWIRE_EMAIL=your-email@example.com
HOUSINGWIRE_TOKEN=your-token
```

For complete configuration documentation, see [Configuration Guide](docs/configuration/CONFIGURATION.md).

## Development

### Running Tests

```bash
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_auth.py

# Test with coverage
pytest --cov=app tests/
```

### Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

### Code Style

We use **Black** for formatting and **isort** for import sorting. Pre-commit hooks are configured to run these automatically on commit.

**Setup pre-commit hooks:**
```bash
python scripts/setup_pre_commit.py
```

**Manual formatting:**
```bash
black app/ scripts/ alembic/
isort app/ scripts/ alembic/
```

**Configuration:**
- Formatting settings: `pyproject.toml`
- Pre-commit hooks: `.pre-commit-config.yaml`
- Line length: 120 characters

For development setup, see [Development Guide](docs/development/DEVELOPMENT.md).

## Deployment

### Production Checklist

1. Set `DEBUG=False` in `.env`
2. Use a strong `SECRET_KEY` (generate with `python scripts/generate_secret_key.py`)
3. Configure proper `CORS_ORIGINS`
4. Use a production WSGI server (e.g., Gunicorn with Uvicorn workers)
5. Set up PostgreSQL connection pooling
6. Configure Redis for RQ (with persistence enabled)
7. Set up multiple RQ workers for parallel processing
8. Configure logging and monitoring
9. Set up RQ Dashboard for job monitoring: `rq-dashboard`
10. On Windows, ensure workers use `SimpleWorker` (automatically configured)

### Windows-Specific Notes

- Workers automatically use `SimpleWorker` on Windows (threading-based instead of fork-based)
- Log rotation handles Windows file locking with retry logic
- Job timeout mechanism is disabled on Windows (SIGALRM not available)

For detailed deployment instructions, see [Deployment Guide](docs/deployment/DEPLOYMENT.md).

## Logging

### Log Files

All log files are stored in the `logs/` directory:

- **`app.log`**: General application logs (rotated daily)
- **`error.log`**: Error-level logs only (rotated daily)
- **`api.log`**: API-specific logs (rotated daily)
- **`housingwire.log`**: HousingWire scraper logs (rotated daily)
- **`fannie_mae.log`**: Fannie Mae scraper logs (rotated daily)
- **`reggora.log`**: Reggora scraper logs (rotated daily)

### Viewing Logs

```bash
# View general application logs
tail -f logs/app.log

# View error logs only
tail -f logs/error.log

# View specific scraper logs
tail -f logs/housingwire.log
```

On Windows PowerShell:
```powershell
Get-Content logs\housingwire.log -Wait
```

For logging details, see [Logging Guide](docs/troubleshooting/LOGGING.md).

## Troubleshooting

### Common Issues

1. **Jobs not executing**: Ensure RQ workers are running
2. **Redis connection errors**: Check Redis is running and `REDIS_URL` is correct
3. **Database connection errors**: Verify `DATABASE_URL` and PostgreSQL is running
4. **Permission denied errors**: Check user roles and permissions

For detailed troubleshooting, see [Troubleshooting Guide](docs/troubleshooting/TROUBLESHOOTING.md).

## License

MIT

## Support

For issues, questions, or contributions, please refer to the documentation or open an issue in the repository.
