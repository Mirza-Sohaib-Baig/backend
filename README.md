# Unified Web Scraper Platform Backend

A production-grade FastAPI backend that integrates multiple web scrapers with JWT authentication, task scheduling, and a robust PostgreSQL database.

## Features

- **Unified Scraper Interface**: Integrates Reggora, Fannie Mae, and HousingWire scrapers
- **JWT Authentication**: Access and refresh tokens with role-based access control
- **Task Scheduling**: APScheduler for interval/daily/hourly scheduling
- **Resume Functionality**: Cursor-based state management for resuming interrupted scrapes
- **RESTful API**: Fully documented OpenAPI/Swagger endpoints
- **PostgreSQL Database**: SQLAlchemy ORM with Alembic migrations
- **Production Ready**: Error handling, logging, and comprehensive documentation

## Architecture

```
backend/
├── app/
│   ├── api/v1/          # API endpoints
│   ├── core/            # Core configuration and utilities
│   ├── models/          # SQLAlchemy database models
│   ├── schemas/         # Pydantic request/response schemas
│   ├── services/        # Business logic layer
│   ├── scrapers/        # Unified scraper interface and adapters
│   └── scheduler/       # Task scheduling
├── alembic/             # Database migrations
└── tests/               # Test suite
```

## Database Schema

### Tables

- **users**: User accounts with authentication
- **scraping_jobs**: Scheduled and manual scraping jobs
- **scraping_task_runs**: Individual job execution logs
- **scraped_data**: Scraped content storage
- **scraper_cursor_state**: Resume state for interrupted scrapes

## Setup

### Prerequisites

- Python 3.9+
- PostgreSQL 12+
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
cp .env.example .env
# Edit .env with your database credentials and secret key
```

5. **Run database migrations**:
```bash
alembic upgrade head
```

6. **Start the server**:
```bash
python -m app.main
# Or with uvicorn directly:
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## API Documentation

Once the server is running, access the interactive API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## API Endpoints

### Authentication

- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login and get tokens
- `POST /api/v1/auth/refresh` - Refresh access token
- `POST /api/v1/auth/logout` - Logout
- `GET /api/v1/auth/me` - Get current user info

### Scrapers

- `POST /api/v1/scrape/run-now` - Run scraper immediately
- `POST /api/v1/scrape/schedule` - Schedule a scraping job
- `GET /api/v1/scrape/jobs` - List all jobs
- `GET /api/v1/scrape/jobs/{job_id}` - Get job details
- `PATCH /api/v1/scrape/jobs/{job_id}/pause` - Pause job
- `PATCH /api/v1/scrape/jobs/{job_id}/resume` - Resume job
- `GET /api/v1/scrape/logs` - Get scraping logs

### Data

- `GET /api/v1/data` - List scraped data
- `GET /api/v1/data/{id}` - Get specific data item
- `DELETE /api/v1/data/{id}` - Delete data item

## Usage Examples

### Register and Login

```bash
# Register
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "username": "testuser",
    "password": "securepassword123"
  }'

# Login
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "securepassword123"
  }'
```

### Run Scraper

```bash
# Run scraper immediately
curl -X POST "http://localhost:8000/api/v1/scrape/run-now" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Reggora Scrape",
    "scraper_type": "reggora",
    "config": {"delay": 1.0}
  }'
```

### Schedule Job

```bash
# Schedule daily scraping
curl -X POST "http://localhost:8000/api/v1/scrape/schedule" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Daily HousingWire Scrape",
    "scraper_type": "housingwire",
    "schedule_type": "daily",
    "schedule_config": {"hour": 2, "minute": 0}
  }'
```

## Scraper Integration

The platform uses adapter pattern to integrate existing scrapers:

1. **ReggoraScraperAdapter**: Wraps the Reggora scraper
2. **FannieMaeScraperAdapter**: Wraps the Fannie Mae async scraper
3. **HousingWireScraperAdapter**: Wraps the HousingWire scraper

Each adapter implements the `BaseScraper` interface, providing:
- `scrape_url(url)`: Scrape single URL
- `scrape_batch(urls)`: Scrape multiple URLs
- `get_initial_urls()`: Get URLs from sitemap
- `resume_from_cursor(cursor_state)`: Resume from last position

## Task Scheduling

Jobs can be scheduled with:
- **Manual**: Run on-demand only
- **Interval**: Run every N minutes
- **Hourly**: Run every hour
- **Daily**: Run at specific time daily
- **Weekly**: Run on specific day/time (future)

## Development

### Running Tests

```bash
pytest tests/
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

```bash
black app/
isort app/
```

## Production Deployment

1. Set `DEBUG=False` in `.env`
2. Use a strong `SECRET_KEY`
3. Configure proper `CORS_ORIGINS`
4. Use a production WSGI server (e.g., Gunicorn with Uvicorn workers)
5. Set up PostgreSQL connection pooling
6. Configure logging and monitoring

## License

MIT

