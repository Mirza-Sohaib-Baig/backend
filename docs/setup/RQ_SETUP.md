# RQ (Redis Queue) Setup Guide

## Overview

This application uses **RQ (Redis Queue)** for asynchronous job processing. Jobs are enqueued by the scheduler or API, but they require **workers** to be running to actually execute them.

## Architecture

```
┌─────────────┐      ┌──────────┐      ┌──────────┐      ┌─────────┐
│  FastAPI    │─────▶│  Redis   │─────▶│   RQ     │─────▶│ Workers │
│   Server    │      │  Queue   │      │  Jobs    │      │         │
└─────────────┘      └──────────┘      └──────────┘      └─────────┘
     │                     │                  │                │
     │ Enqueues jobs       │ Stores jobs      │ Job queue      │ Executes jobs
     └─────────────────────┴──────────────────┴────────────────┘
```

## Why Are Scraper Logs Empty?

If you see jobs being enqueued in `app.log` but no execution logs in `scraper.log`, it means:

1. ✅ **Jobs are being created** (scheduler/API is working)
2. ✅ **Jobs are being enqueued to Redis** (RQ is working)
3. ❌ **Workers are NOT running** (jobs are waiting in queue)

**Solution**: Start RQ workers to process the queued jobs.

## Prerequisites

1. **Redis must be running**
   ```bash
   # Check if Redis is running
   redis-cli ping
   # Should return: PONG
   ```

2. **Redis connection configured in `.env`**
   ```env
   REDIS_URL=redis://localhost:6379/0
   # OR
   REDIS_HOST=localhost
   REDIS_PORT=6379
   REDIS_DB=0
   ```

## Starting Workers

### Option 1: Single Worker (All Queues)

Start one worker that processes jobs from all queues:

```bash
python -m app.workers.worker
```

### Option 2: Multiple Workers (One Per Queue)

For better performance and isolation, start separate workers for each scraper:

**Terminal 1 - Fannie Mae Worker:**
```bash
python -m app.workers.worker fannie_mae
```

**Terminal 2 - HousingWire Worker:**
```bash
python -m app.workers.worker housingwire
```

**Terminal 3 - Reggora Worker:**
```bash
python -m app.workers.worker reggora
```

### Option 3: Using a Process Manager

#### Windows (PowerShell)

Create `start_workers.ps1`:
```powershell
# Start multiple workers in background
Start-Process python -ArgumentList "-m", "app.workers.worker", "fannie_mae" -WindowStyle Minimized
Start-Process python -ArgumentList "-m", "app.workers.worker", "housingwire" -WindowStyle Minimized
Start-Process python -ArgumentList "-m", "app.workers.worker", "reggora" -WindowStyle Minimized
```

#### Linux/macOS

Create `start_workers.sh`:
```bash
#!/bin/bash
# Start workers in background
python -m app.workers.worker fannie_mae &
python -m app.workers.worker housingwire &
python -m app.workers.worker reggora &
wait
```

## Verifying Workers Are Running

### 1. Check Worker Logs

Workers will output logs to console and `logs/app.log`. You should see:
```
Starting RQ worker for queues: ['fannie_mae']
```

### 2. Check Queue Status

Use RQ CLI tools:
```bash
# Install RQ CLI (if not already installed)
pip install rq

# Check queue status
rq info --url redis://localhost:6379/0
```

### 3. Check Redis Queue

```bash
redis-cli
> LLEN rq:queue:fannie_mae    # Check queue length
> LRANGE rq:queue:fannie_mae 0 -1  # List jobs in queue
```

### 4. Monitor Job Execution

Once workers are running, you should see:
- Jobs being processed in `logs/scraper.log`
- Job execution logs in `logs/app.log`
- Task run records in the database

## RQ Dashboard (Optional)

For a web-based monitoring interface:

```bash
# Install RQ Dashboard
pip install rq-dashboard

# Start dashboard
rq-dashboard --redis-url redis://localhost:6379/0
```

Then open: http://localhost:9181

## Troubleshooting

### Problem: Workers won't start on Windows

**Error**: `AttributeError: module 'os' has no attribute 'fork'`

**Solution**:
The worker code has been updated to automatically use `SimpleWorker` (threading-based) on Windows instead of the default `Worker` (fork-based). This should work automatically. If you still see this error, ensure you're using the latest version of the worker code.

**Note**: The worker automatically detects Windows and uses `SimpleWorker`, which uses threading instead of forking. This is required because Windows doesn't support the `fork()` system call.

### Problem: Workers won't start

**Error**: `Failed to connect to Redis`

**Solution**:
1. Ensure Redis is running: `redis-cli ping`
2. Check Redis connection settings in `.env`
3. If using WSL, ensure Redis is accessible from Windows (see `docs/setup/WSL_REDIS_SETUP.md`)

### Problem: Jobs enqueued but not executing

**Symptoms**:
- Jobs appear in `app.log` as "enqueued"
- No logs in `scraper.log`
- Jobs stuck in queue

**Solution**:
1. Verify workers are running: Check for worker process
2. Check worker logs for errors
3. Verify Redis connection from worker
4. Check queue names match between enqueue and worker

### Problem: Workers crash immediately

**Possible causes**:
1. Database connection issues
2. Missing environment variables
3. Import errors in task functions

**Solution**:
1. Check worker logs for error messages
2. Verify `.env` file is configured correctly
3. Test database connection: `python -c "from app.core.database import SessionLocal; db = SessionLocal(); db.close()"`

## Production Deployment

For production, use a process manager like:

- **systemd** (Linux)
- **supervisord** (Cross-platform)
- **PM2** (Node.js-based, works with Python)
- **Docker Compose** (Containerized)

### Example: systemd Service

Create `/etc/systemd/system/rq-worker@.service`:
```ini
[Unit]
Description=RQ Worker (%i)
After=network.target redis.service

[Service]
Type=simple
User=your-user
WorkingDirectory=/path/to/backend
Environment="PATH=/path/to/venv/bin"
ExecStart=/path/to/venv/bin/python -m app.workers.worker %i
Restart=always

[Install]
WantedBy=multi-user.target
```

Start workers:
```bash
sudo systemctl start rq-worker@fannie_mae
sudo systemctl start rq-worker@housingwire
sudo systemctl start rq-worker@reggora
```

## Best Practices

1. **Run multiple workers** for better throughput
2. **Monitor worker health** - restart if they crash
3. **Use separate queues** for different scrapers (already configured)
4. **Set up monitoring** - RQ Dashboard or custom monitoring
5. **Log everything** - workers log to `logs/app.log` and `logs/scraper.log`

## Quick Start Checklist

- [ ] Redis is running (`redis-cli ping`)
- [ ] Redis connection configured in `.env`
- [ ] At least one worker is running (`python -m app.workers.worker`)
- [ ] Jobs are being processed (check `logs/scraper.log`)
- [ ] (Optional) RQ Dashboard is running for monitoring

