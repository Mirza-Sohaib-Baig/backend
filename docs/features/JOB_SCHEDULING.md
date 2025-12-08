# Job Scheduling

## Overview

The Unified Web Scraper Platform supports flexible job scheduling using APScheduler for scheduling and Redis Queue (RQ) for execution.

## Schedule Types

### Manual

Jobs that run only when explicitly triggered via API.

```json
{
  "schedule_type": "manual"
}
```

### Interval

Run at regular intervals (e.g., every 60 minutes).

```json
{
  "schedule_type": "interval",
  "schedule_config": {
    "minutes": 60
  }
}
```

### Hourly

Run every hour.

```json
{
  "schedule_type": "hourly",
  "schedule_config": {}
}
```

### Daily

Run once per day at a specific time.

```json
{
  "schedule_type": "daily",
  "schedule_config": {
    "hour": 2,
    "minute": 0
  }
}
```

### Weekly

Run once per week on a specific day and time.

```json
{
  "schedule_type": "weekly",
  "schedule_config": {
    "day_of_week": 0,  // 0=Monday, 6=Sunday
    "hour": 2,
    "minute": 0
  }
}
```

## Creating Scheduled Jobs

### Via API

```bash
POST /api/v1/scrape/schedule
{
  "name": "Daily HousingWire Scrape",
  "scraper_type": "housingwire",
  "schedule_type": "daily",
  "schedule_config": {
    "hour": 2,
    "minute": 0
  },
  "config": {
    "delay": 1.0,
    "batch_size": 50
  }
}
```

### Job Configuration

Jobs can include scraper-specific configuration:

```json
{
  "config": {
    "delay": 1.0,           // Delay between requests (seconds)
    "timeout": 30,          // Request timeout (seconds)
    "batch_size": 50        // URLs per batch
  }
}
```

## Job Execution Flow

1. **Scheduling**: APScheduler schedules job based on `schedule_type` and `schedule_config`
2. **Enqueuing**: When scheduled time arrives, job is enqueued to appropriate RQ queue
3. **Processing**: RQ worker picks up job from queue
4. **Execution**: Worker executes scraping task
5. **Completion**: Results saved to database, job status updated

## Job Status

Jobs can have the following statuses:

- **pending**: Job is scheduled but not yet run
- **running**: Job is currently executing
- **paused**: Job is paused (won't run until resumed)
- **completed**: Job completed successfully
- **failed**: Job failed with errors
- **cancelled**: Job was cancelled

## Managing Jobs

### Pause Job

```bash
PATCH /api/v1/scrape/jobs/{job_id}/pause
```

Paused jobs won't execute until resumed.

### Resume Job

```bash
PATCH /api/v1/scrape/jobs/{job_id}/resume
```

Resume a paused job.

### Delete Job

```bash
DELETE /api/v1/scrape/jobs/{job_id}
```

Delete a job (also removes from scheduler).

## Job Execution Details

### Immediate Execution

Run a job immediately without scheduling:

```bash
POST /api/v1/scrape/run-now
{
  "name": "Immediate Scrape",
  "scraper_type": "reggora",
  "config": {
    "delay": 1.0
  }
}
```

### Concurrent Job Prevention

Only one job per scraper type runs at a time. If a job is already running for a scraper type, new jobs are queued.

### Job Retry

Jobs automatically retry on failure with exponential backoff:
- First retry: 10 seconds
- Second retry: 30 seconds
- Third retry: 60 seconds

### Job Staggering

When multiple jobs of the same type are scheduled, they are staggered to avoid rate limiting:
- HousingWire: 120 seconds between jobs
- Other scrapers: 5 seconds between jobs

## Monitoring Jobs

### View Job Status

```bash
GET /api/v1/scrape/jobs/{job_id}
```

### View Job Logs

```bash
GET /api/v1/scrape/logs?job_id={job_id}
```

### View All Jobs

```bash
GET /api/v1/scrape/jobs?page=1&size=10
```

## Best Practices

1. **Schedule Off-Peak Hours**: Schedule jobs during low-traffic periods
2. **Appropriate Delays**: Configure delays to avoid rate limiting
3. **Batch Sizes**: Use appropriate batch sizes for your use case
4. **Monitor Jobs**: Regularly check job status and logs
5. **Error Handling**: Set up alerts for failed jobs

## Examples

### Daily Morning Scrape

```json
{
  "name": "Daily Morning Scrape",
  "scraper_type": "housingwire",
  "schedule_type": "daily",
  "schedule_config": {
    "hour": 6,
    "minute": 0
  }
}
```

### Hourly Updates

```json
{
  "name": "Hourly Updates",
  "scraper_type": "reggora",
  "schedule_type": "hourly",
  "schedule_config": {}
}
```

### Weekly Summary

```json
{
  "name": "Weekly Summary",
  "scraper_type": "fannie_mae",
  "schedule_type": "weekly",
  "schedule_config": {
    "day_of_week": 0,  // Monday
    "hour": 8,
    "minute": 0
  }
}
```

## Troubleshooting

### Jobs Not Running

1. Check workers are running
2. Verify job is active (`is_active: true`)
3. Check job status (not paused)
4. Verify schedule configuration
5. Check scheduler logs

### Jobs Running Too Frequently

1. Verify `schedule_config` is correct
2. Check for duplicate jobs
3. Verify scheduler is not restarting frequently

### Jobs Failing

1. Check job logs for errors
2. Verify scraper configuration
3. Check network connectivity
4. Verify scraper-specific requirements (auth, etc.)







