# Environment Configuration Setup

This guide helps you set up your `.env` file properly.

## Quick Setup

### Option 1: Using the Migration Script (Recommended)

Run the migration script to automatically update your `.env` file:

```bash
python scripts/create_env.py
```

This will:
- Read your existing `.env` file
- Preserve all your current values
- Add all new configuration options from `env.example`
- Create a backup of your old `.env` as `.env.backup`

### Option 2: Manual Setup

1. **Backup your current .env**:
   ```bash
   cp .env .env.backup
   ```

2. **Copy the example file**:
   ```bash
   cp env.example .env
   ```

3. **Update the required values** in `.env`:
   - `DATABASE_URL` - Your PostgreSQL connection string
   - `SECRET_KEY` - Generate a secure key: `python scripts/generate_secret_key.py`
   - `REDIS_URL` - Redis connection (if using RQ queue system)

## Required Settings

### Database Configuration
```env
DATABASE_URL=postgresql://username:password@localhost:5432/scraper_db
```

### JWT Secret Key
Generate a secure key:
```bash
python scripts/generate_secret_key.py
```

Then update in `.env`:
```env
SECRET_KEY=your-generated-secret-key-here
```

### Redis Configuration (for RQ Queue System)

**Local Redis:**
```env
REDIS_URL=redis://localhost:6379/0
```

**WSL Redis:**
```env
REDIS_URL=redis://172.20.10.2:6379/0
```
(Replace with your WSL IP - see [WSL Redis Setup](WSL_REDIS_SETUP.md))

**With Password:**
```env
REDIS_URL=redis://:yourpassword@localhost:6379/0
```

## Optional Settings

### HousingWire Authentication

If you need to scrape protected HousingWire content:

**Method 1: Session File**
```env
HOUSINGWIRE_SESSION_FILE=path/to/session.txt
```

**Method 2: Token URL**
```env
HOUSINGWIRE_TOKEN_URL=https://www.housingwire.com/wp-login.php?token=...
```

**Method 3: Email/Token**
```env
HOUSINGWIRE_EMAIL=your-email@example.com
HOUSINGWIRE_TOKEN=your-token-here
```

### Scraper-Specific Settings

Override default delays or batch sizes for specific scrapers:

```env
# Custom delays (seconds)
REGGORA_SCRAPER_DELAY=2.0
FANNIE_MAE_SCRAPER_DELAY=1.5
HOUSINGWIRE_SCRAPER_DELAY=1.0

# Custom batch sizes
REGGORA_SCRAPER_BATCH_SIZE=100
FANNIE_MAE_SCRAPER_BATCH_SIZE=50
HOUSINGWIRE_SCRAPER_BATCH_SIZE=75
```

## Verification

After setting up your `.env` file, verify the configuration:

```bash
# Test Redis connection
python -m tests.utils.test_redis_connection

# Check if all required settings are present
python -c "from app.core.config import settings; print('✅ Configuration loaded successfully')"
```

## Production Checklist

Before deploying to production, ensure:

- [ ] `DEBUG=False`
- [ ] `SECRET_KEY` is a strong, randomly generated key
- [ ] `DATABASE_URL` uses secure credentials
- [ ] `REDIS_URL` includes password if Redis is exposed
- [ ] `CORS_ORIGINS` only includes trusted domains
- [ ] All sensitive values are kept secure (never commit `.env` to git)

## Troubleshooting

### Configuration Not Loading

1. Ensure `.env` file exists in the project root
2. Check file encoding (should be UTF-8)
3. Verify no syntax errors (each line should be `KEY=VALUE`)

### Redis Connection Issues

See [WSL Redis Setup](WSL_REDIS_SETUP.md) for WSL-specific instructions.

### Database Connection Issues

1. Verify PostgreSQL is running
2. Check `DATABASE_URL` format: `postgresql://user:pass@host:port/dbname`
3. Ensure database exists: `CREATE DATABASE scraper_db;`

