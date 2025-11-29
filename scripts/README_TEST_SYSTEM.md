# Unified System Test Script

This is the consolidated test script that combines all previous testing functionality into one comprehensive tool.

## Features

- **API Testing**: Authentication, endpoints, data retrieval
- **Scraper Testing**: Direct scraper testing with/without database
- **Parallel Execution**: Test all scrapers simultaneously
- **Full System Integration**: Complete end-to-end testing

## Environment Variables

### Scraper Configuration

The script uses environment variables for scraper configuration:

#### Global Settings (applied to all scrapers if not overridden)
- `SCRAPER_BATCH_SIZE` (default: 50) - Number of URLs to process in each batch
- `DEFAULT_SCRAPER_DELAY` (default: 1.0) - Delay in seconds between requests

#### Scraper-Specific Settings (override global settings)
- `REGGORA_SCRAPER_DELAY` - Delay for Reggora scraper
- `REGGORA_SCRAPER_BATCH_SIZE` - Batch size for Reggora scraper
- `FANNIE_MAE_SCRAPER_DELAY` - Delay for Fannie Mae scraper
- `FANNIE_MAE_SCRAPER_BATCH_SIZE` - Batch size for Fannie Mae scraper
- `HOUSINGWIRE_SCRAPER_DELAY` - Delay for HousingWire scraper
- `HOUSINGWIRE_SCRAPER_BATCH_SIZE` - Batch size for HousingWire scraper

### Example .env Configuration

```env
# Global scraper settings
SCRAPER_BATCH_SIZE=50
DEFAULT_SCRAPER_DELAY=1.0

# Scraper-specific overrides
REGGORA_SCRAPER_DELAY=0.5
REGGORA_SCRAPER_BATCH_SIZE=100
FANNIE_MAE_SCRAPER_DELAY=2.0
FANNIE_MAE_SCRAPER_BATCH_SIZE=25
HOUSINGWIRE_SCRAPER_DELAY=1.5
HOUSINGWIRE_SCRAPER_BATCH_SIZE=75
```

## Usage

### Basic Usage

```bash
# Full system test (default)
python scripts/test_system.py

# Test API only
python scripts/test_system.py --mode api

# Test scrapers only (sequential)
python scripts/test_system.py --mode scrapers

# Test scrapers in parallel
python scripts/test_system.py --mode parallel

# Limit URLs per scraper
python scripts/test_system.py --mode scrapers --max-urls 100
```

### Command Line Options

- `--mode`: Test mode - `full`, `api`, `scrapers`, or `parallel` (default: `full`)
- `--base-url`: API base URL (default: `http://localhost:8000`)
- `--max-urls`: Maximum URLs to scrape per scraper (default: all)
- `--admin-username`: Super admin username (default: `admin`)
- `--admin-password`: Super admin password (default: from env or `admin123`)
- `--admin-email`: Super admin email (default: `admin@example.com`)

### Examples

```bash
# Full system test with limited URLs
python scripts/test_system.py --mode full --max-urls 50

# Test only API endpoints
python scripts/test_system.py --mode api

# Test scrapers in parallel with custom admin
python scripts/test_system.py --mode parallel --admin-username myadmin --admin-password mypass

# Test with custom API URL
python scripts/test_system.py --base-url http://localhost:8080
```

## Test Modes

### 1. Full Mode (`--mode full`)
- Tests all API endpoints
- Tests all scrapers sequentially
- Saves results to database
- Generates comprehensive report

### 2. API Mode (`--mode api`)
- Tests authentication endpoints
- Tests job management endpoints
- Tests data retrieval endpoints
- No scraper execution

### 3. Scrapers Mode (`--mode scrapers`)
- Tests all scrapers sequentially
- Saves results to database
- Shows detailed progress for each scraper

### 4. Parallel Mode (`--mode parallel`)
- Tests all scrapers simultaneously
- Faster execution for large-scale testing
- Saves results to database
- Shows combined progress

## Output

The script generates:
1. **Console Output**: Real-time colored logs showing test progress
2. **JSON Report**: Detailed test results saved to `logs/test_results.json`
3. **Database Records**: All scraped data saved to database tables

## Exit Codes

- `0`: All tests passed
- `1`: One or more tests failed

## Deprecated Scripts

The following scripts have been consolidated into `test_system.py`:
- `test_complete_system.py` - Use `--mode full`
- `test_scrapers_independent.py` - Use `--mode scrapers`
- `test_scrapers_async_db.py` - Use `--mode parallel`

These scripts are kept for reference but should not be used for new testing.



