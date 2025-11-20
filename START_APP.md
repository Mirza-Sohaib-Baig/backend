# How to Start the Application

## Prerequisites

1. Make sure you have a `.env` file with all required variables (copy from `env.example`)
2. Database should be set up and migrations run
3. Virtual environment should be activated

## Starting the Application

### Method 1: Using Python directly (Recommended for Development)

```bash
python -m app.main
```

Or:

```bash
python app/main.py
```

### Method 2: Using Uvicorn directly

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Method 3: Using Uvicorn with custom settings

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 --log-level info
```

## Accessing the API Documentation

Once the app is running, you can access:

### Swagger UI (Interactive Documentation)
**URL:** http://localhost:8000/docs

This provides an interactive interface where you can:
- View all available endpoints
- Test API calls directly from the browser
- See request/response schemas
- Authenticate and make authenticated requests

### ReDoc (Alternative Documentation)
**URL:** http://localhost:8000/redoc

This provides a clean, readable documentation format.

### OpenAPI JSON Schema
**URL:** http://localhost:8000/api/v1/openapi.json

Raw OpenAPI schema in JSON format.

## Quick Start Commands

```bash
# 1. Activate virtual environment (if not already active)
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

# 2. Start the application
python -m app.main

# 3. Open your browser and go to:
# http://localhost:8000/docs
```

## Default Configuration

- **Host:** 0.0.0.0 (accessible from all network interfaces)
- **Port:** 8000
- **API Base URL:** http://localhost:8000/api/v1
- **Swagger Docs:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

## Testing the API

1. Start the application
2. Open http://localhost:8000/docs in your browser
3. Try the endpoints:
   - First, register a user: `POST /api/v1/auth/register`
   - Then login: `POST /api/v1/auth/login`
   - Click "Authorize" button and paste your access token
   - Now you can test protected endpoints

## Troubleshooting

### Port already in use
If port 8000 is already in use, change it in your `.env` file:
```
PORT=8001
```

Or specify it when running:
```bash
uvicorn app.main:app --reload --port 8001
```

### Database connection errors
Make sure:
- PostgreSQL is running
- DATABASE_URL in `.env` is correct
- Migrations have been run: `alembic upgrade head`

### Missing environment variables
Make sure your `.env` file has all required variables (see `env.example`)

