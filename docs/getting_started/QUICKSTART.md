# Quick Start Guide

## Overview

This guide will help you get the Unified Web Scraper Platform up and running quickly.

## Prerequisites

Before starting, ensure you have:

- Python 3.9 or higher
- PostgreSQL 12 or higher
- Redis (for job queue)
- pip (Python package manager)

## Installation Steps

### 1. Clone and Navigate

```bash
git clone <repository-url>
cd backend
```

### 2. Create Virtual Environment

**Linux/macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Set Up Environment Variables

```bash
# Copy example environment file
cp env.example .env

# Edit .env with your settings
# At minimum, set:
# - DATABASE_URL
# - SECRET_KEY (generate with: python scripts/generate_secret_key.py)
```

### 5. Set Up Database

```bash
# Create PostgreSQL database
createdb scraper_db

# Or using psql:
psql -U postgres
CREATE DATABASE scraper_db;
\q

# Run migrations
alembic upgrade head

# Initialize database (creates default roles and permissions)
python scripts/setup_db.py
```

### 6. Start Redis

**Linux/macOS:**
```bash
redis-server
```

**Windows (WSL):**
```bash
# Install Redis in WSL, then:
redis-server
```

**Verify Redis is running:**
```bash
redis-cli ping
# Should return: PONG
```

### 7. Start RQ Workers

Open a new terminal and start workers:

```bash
# Activate virtual environment
source venv/bin/activate  # Linux/macOS
# or
venv\Scripts\activate  # Windows

# Start worker for all queues
python -m app.workers.worker
```

**Keep this terminal open** - workers need to run continuously.

### 8. Start the API Server

In another terminal:

```bash
# Activate virtual environment
source venv/bin/activate  # Linux/macOS
# or
venv\Scripts\activate  # Windows

# Start server
python -m app.main

# Or with uvicorn:
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 9. Verify Installation

1. **Check API is running:**
   ```bash
   curl http://localhost:8000/health
   # Should return: {"status":"healthy"}
   ```

2. **Access API documentation:**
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
    "password": "securepassword123"
  }'
```

### 2. Login

```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "password": "securepassword123"
  }'
```

Save the `access_token` from the response.

### 3. Create Your First Scraping Job

```bash
curl -X POST "http://localhost:8000/api/v1/scrape/run-now" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test Reggora Scrape",
    "scraper_type": "reggora",
    "config": {
      "delay": 1.0
    }
  }'
```

### 4. Check Job Status

```bash
curl -X GET "http://localhost:8000/api/v1/scrape/jobs" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

## Common Issues

### Issue: Database Connection Error

**Solution:**
- Verify PostgreSQL is running: `pg_isready`
- Check `DATABASE_URL` in `.env`
- Ensure database exists: `psql -l | grep scraper_db`

### Issue: Redis Connection Error

**Solution:**
- Verify Redis is running: `redis-cli ping`
- Check `REDIS_URL` in `.env`
- On Windows, ensure Redis is running in WSL

### Issue: Jobs Not Executing

**Solution:**
- Ensure RQ workers are running (check terminal)
- Verify workers are listening to correct queues
- Check worker logs for errors

### Issue: Import Errors

**Solution:**
- Ensure virtual environment is activated
- Reinstall dependencies: `pip install -r requirements.txt`
- Check Python path: `export PYTHONPATH="${PYTHONPATH}:$(pwd)"`

## Next Steps

1. **Explore API Documentation**: Visit http://localhost:8000/docs
2. **Read Full Documentation**: See [README.md](../../README.md)
3. **Configure Scrapers**: See [Configuration Guide](../configuration/CONFIGURATION.md)
4. **Set Up Scheduled Jobs**: See [Job Scheduling](../features/JOB_SCHEDULING.md)

## Getting Help

- Check [Troubleshooting Guide](../troubleshooting/TROUBLESHOOTING.md)
- Review [API Reference](../api/API_REFERENCE.md)
- Check application logs in `logs/` directory







