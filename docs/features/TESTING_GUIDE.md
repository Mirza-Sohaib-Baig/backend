# Complete System Testing Guide

This guide explains the comprehensive testing system that has been implemented for the scraper backend.

## Overview

A complete testing infrastructure has been created that:
- Tests all subsystems (authentication, jobs, data retrieval)
- Tests the job scheduling pipeline
- Scrapes entire websites (not just samples)
- Generates comprehensive logs with 3-day retention
- Populates the database with scraped data

## What Was Created

### 1. Logging System (`app/core/logging_config.py`)
- **File rotation**: Daily rotation at midnight
- **3-day retention**: Automatically keeps logs for 3 days
- **Separate log files**:
  - `logs/app.log` - General application logs
  - `logs/error.log` - Error logs only
  - `logs/scraper.log` - Scraper-specific logs
  - `logs/api.log` - API request logs
- **Structured logging**: Includes timestamps, log levels, function names, line numbers

### 2. Enhanced Scraper Service (`app/services/scraper_service.py`)
- **Batch processing**: Processes URLs in batches (default: 50 URLs per batch)
- **Progress tracking**: Tracks progress with cursor state
- **Full website scraping**: Can scrape entire websites, not just samples
- **Resume capability**: Can resume from last position if interrupted

### 3. Enhanced Scheduler (`app/scheduler/scheduler.py`)
- **Immediate job execution**: Queue-like behavior with `execute_job_immediately()`
- **Multiple schedule types**: Interval, hourly, daily
- **Job management**: Proper scheduling and execution
- **RQ Integration**: Jobs are enqueued to RQ for parallel execution

### 4. Comprehensive Test Script (`scripts/test_system.py`)
- **Full system testing**: Tests all subsystems
- **Job pipeline testing**: Tests scheduling, queuing, execution
- **Full website scraping**: Scrapes entire websites through job system
- **Progress reporting**: Real-time progress updates
- **Result generation**: JSON test results file

## Usage

### Basic Usage

```bash
# Make sure your API server is running first
# Then run the test script
python scripts/test_system.py
```

### Options

```bash
# Sample-only mode (faster, for development)
python scripts/test_system.py --mode scrapers --sample-only

# Skip scraper tests (only test API endpoints)
python scripts/test_system.py --mode api

# Custom API URL
python scripts/test_system.py --base-url http://localhost:8000
```

## Test Phases

For each scraper type (Reggora, Fannie Mae, HousingWire):

### Phase 1: Direct Scraper Test
- Quick validation with sample URLs
- Tests scraper functionality directly
- Fast execution

### Phase 2: Full Website Scraping
- **Scrapes entire website** (all URLs from sitemap)
- Uses job system for execution
- Processes in batches for efficiency
- Tracks progress with cursor state
- Can take significant time for large websites

### Phase 3: Job Scheduling Pipeline
Tests the job queue/scheduling system:
- **Interval jobs**: Creates jobs that run every N minutes
- **Hourly jobs**: Creates hourly scheduled jobs
- **Daily jobs**: Creates daily scheduled jobs
- **Immediate execution**: Tests queue-like immediate job execution via RQ

### Phase 4: Pause/Resume
- Tests job pause functionality
- Tests job resume functionality

## Job Scheduling Pipeline

The system now supports a job queue with RQ:

### Creating Scheduled Jobs

```python
# Interval job (runs every N minutes)
job = ScrapingJob(
    name="Interval Job",
    scraper_type=ScraperType.HOUSINGWIRE,
    schedule_type=ScheduleType.INTERVAL,
    schedule_config={"minutes": 30},
    user_id=user_id
)

# Hourly job
job = ScrapingJob(
    name="Hourly Job",
    scraper_type=ScraperType.REGGORA,
    schedule_type=ScheduleType.HOURLY,
    user_id=user_id
)

# Daily job
job = ScrapingJob(
    name="Daily Job",
    scraper_type=ScraperType.FANNIE_MAE,
    schedule_type=ScheduleType.DAILY,
    schedule_config={"hour": 2, "minute": 0},  # 2:00 AM
    user_id=user_id
)
```

### Immediate Job Execution (Queue)

Jobs are automatically enqueued to RQ when created via API or scheduled.

## Full Website Scraping

The scraper service now handles full website scraping:

### Configuration

```python
job = ScrapingJob(
    name="Full Website Scrape",
    scraper_type=ScraperType.HOUSINGWIRE,
    config={
        "batch_size": 50,  # Process 50 URLs at a time
        "delay": 1.0,      # 1 second delay between requests
    },
    user_id=user_id
)
```

### How It Works

1. **Get all URLs**: Fetches all URLs from sitemap
2. **Batch processing**: Processes URLs in batches (default: 50)
3. **Progress tracking**: Updates cursor state after each batch
4. **Resume capability**: Can resume from last position if interrupted
5. **Database storage**: Saves all scraped data to database

### Progress Tracking

The cursor state tracks:
- `total_items`: Total number of URLs to scrape
- `completed_items`: Number successfully scraped
- `failed_items`: Number that failed
- `last_url`: Last URL processed
- `last_position`: Position in URL list
- `progress_data`: Percentage and detailed progress

## Logging

### Log Files Location
All logs are stored in the `logs/` directory.

### Log Rotation
- **Rotation**: Daily at midnight
- **Retention**: 3 days
- **Format**: Timestamp, logger name, level, message, function:line

### Example Log Entry

```
2024-01-01 12:00:00 - app.services.scraper_service - INFO - run_scraping_job:145 - Job 1 completed: 150 scraped, 2 failed
```

### Viewing Logs

```bash
# View general logs
tail -f logs/app.log

# View error logs only
tail -f logs/error.log

# View scraper logs
tail -f logs/scraper.log

# View API logs
tail -f logs/api.log
```

## Test Results

The test script generates a JSON file with detailed results:

```json
{
  "started_at": "2024-01-01T12:00:00",
  "tests": {
    "health_check": {
      "status": "PASS",
      "message": "Status: 200",
      "timestamp": "2024-01-01T12:00:01"
    },
    "full_job_housingwire": {
      "status": "PASS",
      "message": "Job completed: 150 scraped, 2 failed in 1250.5s",
      "data": {
        "job_id": 1,
        "items_scraped": 150,
        "items_failed": 2,
        "elapsed_time_seconds": 1250.5
      }
    }
  },
  "summary": {
    "total_tests": 50,
    "passed": 48,
    "failed": 2,
    "success_rate": "96.0%"
  }
}
```

## Database Population

The test script populates the database with:
- **Users**: Test user account
- **Scraping Jobs**: Multiple jobs for each scraper type
- **Scraped Data**: All scraped content from websites
- **Task Runs**: Execution history for each job
- **Cursor States**: Progress tracking for each job

## Troubleshooting

### Scheduler Not Running
If you see warnings about the scheduler:
1. Ensure the API server is running
2. The scheduler starts automatically in `main.py`
3. Check logs for scheduler errors

### Database Connection Issues
1. Check your `.env` file has correct `DATABASE_URL`
2. Ensure database is accessible
3. Check database permissions

### Redis Connection Issues
1. Ensure Redis is running
2. Check `REDIS_URL` in `.env` is correct
3. See [WSL Redis Setup](../setup/WSL_REDIS_SETUP.md) for WSL-specific instructions

### Scraper Import Errors
Some scrapers may require external dependencies:
- Check scraper adapter files for requirements
- Ensure all scraper dependencies are installed

### Timeout Issues
For very large websites:
- Increase batch size in config
- Adjust delay between requests
- Consider running during off-peak hours

## Best Practices

1. **Run full tests during off-peak hours**: Full website scraping can take time
2. **Monitor logs**: Check logs regularly for errors
3. **Use sample mode for development**: Use `--sample-only` for faster iteration
4. **Check database regularly**: Monitor scraped data growth
5. **Review test results**: Check JSON results file for detailed information

## Next Steps

1. Run the test script: `python scripts/test_system.py`
2. Review logs in `logs/` directory
3. Check test results in `logs/test_results.json`
4. Verify database population
5. Monitor scheduled jobs execution

