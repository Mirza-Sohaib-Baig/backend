# Quick Start Guide

## Prerequisites

- Python 3.9+
- PostgreSQL 12+
- Redis (for RQ queue system)
- pip

## Setup Steps

### 1. Install Dependencies

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Database

Create a PostgreSQL database:

```sql
CREATE DATABASE scraper_db;
```

### 3. Configure Environment

Copy the example environment file and edit it:

```bash
cp env.example .env
```

Edit `.env` and set:
- `DATABASE_URL`: Your PostgreSQL connection string
- `SECRET_KEY`: A random secret key for JWT tokens
- `REDIS_URL`: Redis connection (see [WSL Redis Setup](WSL_REDIS_SETUP.md) if using WSL)

Example `.env`:
```env
DATABASE_URL=postgresql://postgres:password@localhost:5432/scraper_db
SECRET_KEY=your-super-secret-key-change-this-in-production
REDIS_URL=redis://localhost:6379/0
```

### 4. Run Migrations

```bash
alembic upgrade head
```

### 5. Start Redis

```bash
# On Linux/macOS
redis-server

# On Windows with WSL
# See docs/setup/WSL_REDIS_SETUP.md for details
```

### 6. Start RQ Workers

```bash
# Start worker for all queues
python -m app.workers.worker
```

### 7. Start the Server

```bash
python -m app.main
```

Or with uvicorn directly:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 8. Access API Documentation

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## First Steps

### 1. Register a User

```bash
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@example.com",
    "username": "admin",
    "password": "admin123"
  }'
```

### 2. Login

```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "password": "admin123"
  }'
```

Save the `access_token` from the response.

### 3. Run a Scraper

```bash
curl -X POST "http://localhost:8000/api/v1/scrape/run-now" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test Reggora Scrape",
    "scraper_type": "reggora",
    "config": {"delay": 1.0}
  }'
```

### 4. View Scraped Data

```bash
curl -X GET "http://localhost:8000/api/v1/data" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

## Troubleshooting

### Database Connection Issues

- Ensure PostgreSQL is running
- Check `DATABASE_URL` in `.env` is correct
- Verify database exists: `psql -l`

### Redis Connection Issues

- Ensure Redis is running
- Check `REDIS_URL` in `.env` is correct
- See [WSL Redis Setup](WSL_REDIS_SETUP.md) for WSL-specific instructions

### Import Errors

- Ensure you're in the `backend` directory
- Activate virtual environment
- Install dependencies: `pip install -r requirements.txt`

