# Configuration Guide

## Overview

The application is configured using environment variables loaded from a `.env` file. Copy `env.example` to `.env` and customize the values.

## Configuration File

### Creating Configuration File

```bash
cp env.example .env
```

Edit `.env` with your specific values.

## Configuration Options

### Project Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `PROJECT_NAME` | Unified Web Scraper Platform | Project name |
| `VERSION` | 1.0.0 | Application version |
| `DEBUG` | False | Enable debug mode |
| `HOST` | 0.0.0.0 | Server host |
| `PORT` | 8000 | Server port |

### CORS Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `CORS_ORIGINS` | http://localhost:3000,http://localhost:5173 | Comma-separated list of allowed origins |

**Example:**
```bash
CORS_ORIGINS=http://localhost:3000,http://localhost:5173,https://example.com
```

### Database Configuration

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `DB_ECHO` | No | Enable SQLAlchemy query logging |

**Database URL Format:**
```
postgresql://username:password@host:port/database_name
```

**Example:**
```bash
DATABASE_URL=postgresql://scraper_user:password123@localhost:5432/scraper_db
DB_ECHO=False
```

### JWT Authentication

| Variable | Required | Description |
|----------|----------|-------------|
| `SECRET_KEY` | Yes | Secret key for JWT token signing |
| `ALGORITHM` | No | JWT algorithm (default: HS256) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Access token expiration (default: 30) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | No | Refresh token expiration (default: 7) |

**Generate Secret Key:**
```bash
python scripts/generate_secret_key.py
```

**Example:**
```bash
SECRET_KEY=your-secret-key-here-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

### Redis Configuration

| Variable | Required | Description |
|----------|----------|-------------|
| `REDIS_URL` | No | Redis connection URL (recommended) |
| `REDIS_HOST` | No | Redis host (if not using REDIS_URL) |
| `REDIS_PORT` | No | Redis port (if not using REDIS_URL) |
| `REDIS_DB` | No | Redis database number (if not using REDIS_URL) |
| `REDIS_PASSWORD` | No | Redis password (if not using REDIS_URL) |
| `RQ_RESULT_TTL` | No | RQ result TTL in seconds (default: 3600) |

**Redis URL Format:**
```
redis://[password@]host:port/db
```

**Examples:**
```bash
# Local Redis
REDIS_URL=redis://localhost:6379/0

# Redis with password
REDIS_URL=redis://:password@localhost:6379/0

# WSL Redis
REDIS_URL=redis://172.20.10.2:6379/0

# Individual settings (alternative to REDIS_URL)
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=
```

### Scraper General Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `DEFAULT_SCRAPER_DELAY` | 1.0 | Default delay between requests (seconds) |
| `MAX_CONCURRENT_SCRAPERS` | 3 | Maximum concurrent scrapers |
| `SCRAPER_TIMEOUT` | 30 | Request timeout (seconds) |
| `SCRAPER_BATCH_SIZE` | 50 | Batch size for processing URLs |

### Scraper-Specific Delays

Override `DEFAULT_SCRAPER_DELAY` for specific scrapers. Leave empty to use default.

| Variable | Default | Description |
|----------|---------|-------------|
| `REGGORA_SCRAPER_DELAY` | (empty) | Delay for Reggora scraper |
| `FANNIE_MAE_SCRAPER_DELAY` | (empty) | Delay for Fannie Mae scraper |
| `HOUSINGWIRE_SCRAPER_DELAY` | (empty) | Delay for HousingWire scraper |

**Example:**
```bash
REGGORA_SCRAPER_DELAY=0.5
FANNIE_MAE_SCRAPER_DELAY=2.0
HOUSINGWIRE_SCRAPER_DELAY=3.0
```

### Scraper-Specific Batch Sizes

Override `SCRAPER_BATCH_SIZE` for specific scrapers. Leave empty to use default.

| Variable | Default | Description |
|----------|---------|-------------|
| `REGGORA_SCRAPER_BATCH_SIZE` | (empty) | Batch size for Reggora scraper |
| `FANNIE_MAE_SCRAPER_BATCH_SIZE` | (empty) | Batch size for Fannie Mae scraper |
| `HOUSINGWIRE_SCRAPER_BATCH_SIZE` | (empty) | Batch size for HousingWire scraper |

**Example:**
```bash
REGGORA_SCRAPER_BATCH_SIZE=100
FANNIE_MAE_SCRAPER_BATCH_SIZE=25
HOUSINGWIRE_SCRAPER_BATCH_SIZE=50
```

### Download Directories

| Variable | Default | Description |
|----------|---------|-------------|
| `REGGORA_DOWNLOADS_DIR` | downloads/reggora | Directory for Reggora downloads |
| `FANNIE_MAE_DOWNLOADS_DIR` | downloads/fannie_mae | Directory for Fannie Mae downloads |
| `HOUSINGWIRE_DOWNLOADS_DIR` | downloads/housingwire | Directory for HousingWire downloads |

### HousingWire Authentication

HousingWire requires authentication for some content. Configure one of the following methods:

| Variable | Required | Description |
|----------|----------|-------------|
| `HOUSINGWIRE_SESSION_FILE` | No | Path to session cookies file |
| `HOUSINGWIRE_TOKEN_URL` | No | Token URL for authentication |
| `HOUSINGWIRE_EMAIL` | No | Email for authentication |
| `HOUSINGWIRE_TOKEN` | No | Token for authentication |

**Method 1: Session File**
```bash
HOUSINGWIRE_SESSION_FILE=path/to/session.txt
```

**Method 2: Token URL**
```bash
HOUSINGWIRE_TOKEN_URL=https://www.housingwire.com/wp-login.php?token=...
```

**Method 3: Email/Token**
```bash
HOUSINGWIRE_EMAIL=your-email@example.com
HOUSINGWIRE_TOKEN=your-token-here
```

### Scheduler Job Enqueue Delays

| Variable | Default | Description |
|----------|---------|-------------|
| `HOUSINGWIRE_JOB_ENQUEUE_DELAY` | 120 | Delay between enqueuing HousingWire jobs (seconds) |
| `DEFAULT_JOB_ENQUEUE_DELAY` | 5 | Default delay between enqueuing jobs (seconds) |

These delays prevent rate limiting when multiple scheduled jobs need to run.

## Environment-Specific Configuration

### Development

```bash
DEBUG=True
DB_ECHO=True
CORS_ORIGINS=http://localhost:3000,http://localhost:5173
```

### Production

```bash
DEBUG=False
DB_ECHO=False
CORS_ORIGINS=https://yourdomain.com
SECRET_KEY=<strong-secret-key>
```

## Configuration Validation

The application validates configuration on startup. Missing required variables will cause startup to fail with clear error messages.

## Configuration Best Practices

1. **Never commit `.env` files** to version control
2. **Use strong secret keys** in production
3. **Restrict CORS origins** to known domains
4. **Use connection pooling** for database connections
5. **Enable Redis persistence** for production
6. **Set appropriate timeouts** based on your network conditions
7. **Configure scraper delays** to avoid rate limiting
8. **Use environment-specific values** for different deployments

## Troubleshooting Configuration

### Common Issues

1. **Database Connection Errors**
   - Verify `DATABASE_URL` is correct
   - Check PostgreSQL is running
   - Verify credentials and permissions

2. **Redis Connection Errors**
   - Verify `REDIS_URL` or individual Redis settings
   - Check Redis is running
   - Test connection: `redis-cli ping`

3. **JWT Errors**
   - Ensure `SECRET_KEY` is set
   - Verify `SECRET_KEY` is consistent across instances

4. **CORS Errors**
   - Add your frontend URL to `CORS_ORIGINS`
   - Ensure URLs are comma-separated without spaces

## Configuration Scripts

### Generate Secret Key

```bash
python scripts/generate_secret_key.py
```

### Create Environment File

```bash
# Python
python scripts/create_env.py

# PowerShell (Windows)
.\scripts\create_env.ps1
```

### Migrate Environment Variables

```bash
python scripts/migrate_env.py
```







