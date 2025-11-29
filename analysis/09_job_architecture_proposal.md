# Robust Job Architecture Proposal - RQ (Redis Queue)

## Executive Summary

This document proposes a production-ready job architecture for the unified scraper platform using **RQ (Redis Queue)** for queue management, Redis as both the message broker and result backend, worker pools for parallel execution, and comprehensive throttling, retry policies, and monitoring capabilities.

**Why RQ instead of Celery?**
- ✅ Simpler setup and maintenance
- ✅ Lower overhead
- ✅ Sufficient features for scraper use case (3 scrapers)
- ✅ Built on Redis (already using Redis)
- ✅ Easier to understand and debug
- ✅ Good performance for small-medium scale
- ⚠️ Less features than Celery, but sufficient for our needs

## System Design

### Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Application                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │   API Layer  │  │ Service Layer│  │  Scraper     │     │
│  │              │  │              │  │  Layer       │     │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘     │
└─────────┼──────────────────┼──────────────────┼─────────────┘
          │                  │                  │
          │ Creates Jobs     │                  │
          ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────┐
│              APScheduler (Scheduler) - Keep                 │
│  - Periodic task scheduling                                 │
│  - Enqueues jobs to RQ queues                              │
│  - Cron-like scheduling                                     │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            │ Enqueues Jobs
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    Redis (Queue & Results)                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ Fannie Mae   │  │ HousingWire  │  │   Reggora    │     │
│  │    Queue     │  │    Queue     │  │    Queue     │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│  ┌──────────────────────────────────────────────────────┐  │
│  │         Job Results (stored in Redis)                │  │
│  └──────────────────────────────────────────────────────┘  │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            │ Distributes Jobs
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                  RQ Worker Pool                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ Fannie Mae   │  │ HousingWire  │  │   Reggora    │     │
│  │   Workers    │  │   Workers    │  │   Workers    │     │
│  │  (2 each)    │  │  (2 each)    │  │  (2 each)    │     │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘     │
└─────────┼──────────────────┼──────────────────┼─────────────┘
          │                  │                  │
          │ Executes Jobs    │                  │
          ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────┐
│              PostgreSQL (Data Storage)                      │
│  - Scraped data storage                                     │
│  - Job tracking (scraping_jobs table)                       │
│  - Task run history                                         │
└─────────────────────────────────────────────────────────────┘
```

## Technology Stack

### Core Components

#### 1. RQ (Redis Queue)
- **Purpose**: Simple job queue system
- **Version**: 1.15+
- **Features**:
  - Job queuing and distribution
  - Worker pool management
  - Built-in retry support
  - Failed job handling
  - Job result storage in Redis
  - Simple API

#### 2. Redis
- **Purpose**: Queue storage and result backend
- **Version**: 7.0+
- **Features**:
  - Fast message queue
  - Job result storage
  - Pub/sub for events (optional)
  - Caching

#### 3. APScheduler
- **Purpose**: Periodic task scheduling (keep existing)
- **Version**: 3.10+
- **Features**:
  - Cron-like scheduling
  - Interval scheduling
  - Enqueues jobs to RQ

#### 4. PostgreSQL
- **Purpose**: Data storage and job tracking
- **Version**: 14+
- **Features**:
  - Scraped data storage
  - Job tracking
  - Task run history

#### 5. RQ Dashboard (Optional)
- **Purpose**: Web UI for monitoring
- **Version**: Latest
- **Features**:
  - Real-time monitoring
  - Job tracking
  - Worker status
  - Queue statistics

## Detailed Component Design

### 1. RQ Configuration

#### Configuration File

```python
# app/rq_config.py
import redis
from rq import Queue
from app.core.config import settings

# Redis connection
redis_conn = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=settings.REDIS_DB,
    password=settings.REDIS_PASSWORD if hasattr(settings, 'REDIS_PASSWORD') else None,
    decode_responses=False  # RQ needs bytes
)

# Create queues for each scraper
fannie_mae_queue = Queue('fannie_mae', connection=redis_conn)
housingwire_queue = Queue('housingwire', connection=redis_conn)
reggora_queue = Queue('reggora', connection=redis_conn)

# Default queue
default_queue = Queue('default', connection=redis_conn)

# Queue mapping
QUEUE_MAP = {
    'fannie_mae': fannie_mae_queue,
    'housingwire': housingwire_queue,
    'reggora': reggora_queue,
}
```

### 2. Job Functions

#### Scraping Job Functions

```python
# app/tasks/scraping_tasks.py
from rq import Retry
from app.services.scraper_service import ScraperService
from app.core.database import SessionLocal
from app.core.config import settings
from functools import wraps
import time

def monitor_job(func):
    """Decorator to monitor job execution"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            # Log metrics
            logger.info(f"Job {func.__name__} completed in {duration:.2f}s")
            return result
        except Exception as e:
            logger.error(f"Job {func.__name__} failed: {e}")
            raise
    return wrapper

@monitor_job
def run_scraping_job(job_id: int, user_id: int):
    """Run a scraping job as an RQ job"""
    db = SessionLocal()
    try:
        task_run = ScraperService.run_scraping_job(db, job_id, user_id)
        return {
            "task_run_id": task_run.id,
            "status": task_run.status.value,
            "items_scraped": task_run.items_scraped,
            "items_failed": task_run.items_failed,
        }
    finally:
        db.close()

def scrape_fannie_mae(job_id: int, user_id: int):
    """Scrape Fannie Mae as an RQ job"""
    return run_scraping_job(job_id, user_id)

def scrape_housingwire(job_id: int, user_id: int):
    """Scrape HousingWire as an RQ job"""
    return run_scraping_job(job_id, user_id)

def scrape_reggora(job_id: int, user_id: int):
    """Scrape Reggora as an RQ job"""
    return run_scraping_job(job_id, user_id)
```

### 3. APScheduler Integration (Keep Existing)

#### Periodic Task Configuration

```python
# app/scheduler/scheduler.py
from apscheduler.schedulers.background import BackgroundScheduler
from app.rq_config import QUEUE_MAP
from app.tasks.scraping_tasks import run_scraping_job
from app.core.database import SessionLocal
from app.models.scraping_job import ScrapingJob, ScheduleType
from datetime import datetime

scheduler = BackgroundScheduler()

def enqueue_scraping_job(job_id: int, user_id: int, scraper_type: str):
    """Enqueue a scraping job to the appropriate RQ queue"""
    queue = QUEUE_MAP.get(scraper_type)
    if queue:
        job = queue.enqueue(
            run_scraping_job,
            job_id,
            user_id,
            retry=Retry(max=3, interval=[10, 30, 60])  # Exponential backoff
        )
        return job.id
    return None

def schedule_job(job: ScrapingJob):
    """Schedule a job using APScheduler"""
    if job.schedule_type == ScheduleType.MANUAL:
        return
    
    if job.schedule_type == ScheduleType.INTERVAL:
        interval_minutes = job.schedule_config.get("minutes", 60)
        scheduler.add_job(
            enqueue_scraping_job,
            'interval',
            minutes=interval_minutes,
            args=[job.id, job.user_id, job.scraper_type.value],
            id=f"job_{job.id}",
            replace_existing=True
        )
    elif job.schedule_type == ScheduleType.DAILY:
        hour = job.schedule_config.get("hour", 0)
        minute = job.schedule_config.get("minute", 0)
        scheduler.add_job(
            enqueue_scraping_job,
            'cron',
            hour=hour,
            minute=minute,
            args=[job.id, job.user_id, job.scraper_type.value],
            id=f"job_{job.id}",
            replace_existing=True
        )
    elif job.schedule_type == ScheduleType.HOURLY:
        scheduler.add_job(
            enqueue_scraping_job,
            'cron',
            minute=0,
            args=[job.id, job.user_id, job.scraper_type.value],
            id=f"job_{job.id}",
            replace_existing=True
        )

def load_scheduled_jobs():
    """Load scheduled jobs from database"""
    db = SessionLocal()
    try:
        jobs = db.query(ScrapingJob).filter(
            ScrapingJob.is_active == True,
            ScrapingJob.schedule_type != ScheduleType.MANUAL
        ).all()
        
        for job in jobs:
            schedule_job(job)
    finally:
        db.close()

# Start scheduler
scheduler.start()
load_scheduled_jobs()
```

### 4. Worker Pool Configuration

#### Worker Startup Scripts

```bash
# Start Fannie Mae workers (2 workers)
rq worker fannie_mae --url redis://localhost:6379/0 &
rq worker fannie_mae --url redis://localhost:6379/0 &

# Start HousingWire workers (2 workers)
rq worker housingwire --url redis://localhost:6379/0 &
rq worker housingwire --url redis://localhost:6379/0 &

# Start Reggora workers (2 workers)
rq worker reggora --url redis://localhost:6379/0 &
rq worker reggora --url redis://localhost:6379/0 &
```

#### Docker Compose Configuration

```yaml
# docker-compose.yml
version: '3.8'

services:
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
  
  rq-worker-fannie-mae-1:
    build: .
    command: rq worker fannie_mae --url redis://redis:6379/0
    depends_on:
      - redis
      - db
    deploy:
      replicas: 1
  
  rq-worker-fannie-mae-2:
    build: .
    command: rq worker fannie_mae --url redis://redis:6379/0
    depends_on:
      - redis
      - db
    deploy:
      replicas: 1
  
  rq-worker-housingwire-1:
    build: .
    command: rq worker housingwire --url redis://redis:6379/0
    depends_on:
      - redis
      - db
    deploy:
      replicas: 1
  
  rq-worker-housingwire-2:
    build: .
    command: rq worker housingwire --url redis://redis:6379/0
    depends_on:
      - redis
      - db
    deploy:
      replicas: 1
  
  rq-worker-reggora-1:
    build: .
    command: rq worker reggora --url redis://redis:6379/0
    depends_on:
      - redis
      - db
    deploy:
      replicas: 1
  
  rq-worker-reggora-2:
    build: .
    command: rq worker reggora --url redis://redis:6379/0
    depends_on:
      - redis
      - db
    deploy:
      replicas: 1
  
  rq-dashboard:
    build: .
    command: rq-dashboard --redis-url redis://redis:6379/0
    ports:
      - "9181:9181"
    depends_on:
      - redis
```

### 5. Throttling Implementation

#### Multi-Level Throttling

```python
# app/core/throttling.py
from functools import wraps
from time import sleep
from collections import defaultdict
from datetime import datetime, timedelta
from app.core.config import settings

class RateLimiter:
    """Multi-level rate limiter"""
    
    def __init__(self):
        self.global_requests = []
        self.scraper_requests = defaultdict(list)
        self.domain_requests = defaultdict(list)
    
    def check_global_limit(self):
        """Check global rate limit"""
        limit = settings.GLOBAL_RATE_LIMIT  # e.g., "100/minute"
        rate, period = self._parse_rate_limit(limit)
        
        now = datetime.now()
        cutoff = now - timedelta(seconds=period)
        
        # Remove old requests
        self.global_requests = [r for r in self.global_requests if r > cutoff]
        
        if len(self.global_requests) >= rate:
            sleep_time = (self.global_requests[0] - cutoff).total_seconds()
            sleep(sleep_time)
        
        self.global_requests.append(now)
    
    def check_scraper_limit(self, scraper_type: str):
        """Check per-scraper rate limit"""
        limit = settings.get_scraper_rate_limit(scraper_type)
        if not limit:
            return
        
        rate, period = self._parse_rate_limit(limit)
        now = datetime.now()
        cutoff = now - timedelta(seconds=period)
        
        requests = self.scraper_requests[scraper_type]
        requests = [r for r in requests if r > cutoff]
        
        if len(requests) >= rate:
            sleep_time = (requests[0] - cutoff).total_seconds()
            sleep(sleep_time)
        
        requests.append(now)
        self.scraper_requests[scraper_type] = requests
    
    def check_domain_limit(self, domain: str):
        """Check per-domain rate limit"""
        limit = settings.get_domain_rate_limit(domain)
        if not limit:
            return
        
        rate, period = self._parse_rate_limit(limit)
        now = datetime.now()
        cutoff = now - timedelta(seconds=period)
        
        requests = self.domain_requests[domain]
        requests = [r for r in requests if r > cutoff]
        
        if len(requests) >= rate:
            sleep_time = (requests[0] - cutoff).total_seconds()
            sleep(sleep_time)
        
        requests.append(now)
        self.domain_requests[domain] = requests
    
    def _parse_rate_limit(self, limit: str) -> tuple:
        """Parse rate limit string (e.g., '100/minute')"""
        rate, period = limit.split("/")
        rate = int(rate)
        
        period_map = {
            "second": 1,
            "minute": 60,
            "hour": 3600,
        }
        period_seconds = period_map.get(period.lower(), 60)
        
        return rate, period_seconds

# Global rate limiter instance
rate_limiter = RateLimiter()
```

### 6. Retry Policies

#### Built-in RQ Retry

```python
from rq import Retry

# Enqueue with retry
job = queue.enqueue(
    run_scraping_job,
    job_id,
    user_id,
    retry=Retry(max=3, interval=[10, 30, 60])  # Exponential backoff
)
```

#### Custom Retry with Exponential Backoff

```python
# app/core/retry_policies.py
from rq import Retry
from functools import wraps
import time

def retry_with_backoff(max_retries=3, base_delay=2):
    """Decorator for retry with exponential backoff"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            retry_count = kwargs.pop('retry_count', 0)
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if retry_count < max_retries:
                    delay = min(base_delay ** retry_count, 600)  # Max 10 minutes
                    time.sleep(delay)
                    kwargs['retry_count'] = retry_count + 1
                    return wrapper(*args, **kwargs)
                raise
        return wrapper
    return decorator

# Usage
@retry_with_backoff(max_retries=3, base_delay=2)
def scrape_url(url, scraper_type, retry_count=0):
    # Scraping logic
    pass
```

### 7. Monitoring & Observability

#### RQ Dashboard

```bash
# Install RQ Dashboard
pip install rq-dashboard

# Start dashboard
rq-dashboard --redis-url redis://localhost:6379/0

# Access at http://localhost:9181
```

#### Prometheus Metrics

```python
# app/core/metrics.py
from prometheus_client import Counter, Histogram, Gauge

# Metrics
scraping_jobs_total = Counter(
    "scraping_jobs_total",
    "Total scraping jobs",
    ["scraper_type", "status"]
)

scraping_duration = Histogram(
    "scraping_duration_seconds",
    "Scraping job duration",
    ["scraper_type"]
)

active_workers = Gauge(
    "rq_active_workers",
    "Number of active RQ workers",
    ["queue"]
)

queue_length = Gauge(
    "rq_queue_length",
    "Queue length",
    ["queue"]
)

# Usage in job functions
def run_scraping_job(job_id, user_id):
    start_time = time.time()
    scraper_type = get_scraper_type(job_id)
    
    try:
        result = do_scraping()
        scraping_jobs_total.labels(scraper_type=scraper_type, status="success").inc()
        return result
    except Exception as e:
        scraping_jobs_total.labels(scraper_type=scraper_type, status="error").inc()
        raise
    finally:
        duration = time.time() - start_time
        scraping_duration.labels(scraper_type=scraper_type).observe(duration)
```

## Environment Variable Configuration

### Complete Configuration

```bash
# Redis Configuration
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=

# Worker Configuration
FANNIE_MAE_WORKERS=2
HOUSINGWIRE_WORKERS=2
REGGORA_WORKERS=2

# Rate Limiting
GLOBAL_RATE_LIMIT=100/minute
FANNIE_MAE_RATE_LIMIT=30/minute
HOUSINGWIRE_RATE_LIMIT=30/minute
REGGORA_RATE_LIMIT=30/minute

# Per-Domain Rate Limits
FANNIE_MAE_DOMAIN_RATE_LIMIT=20/minute
HOUSINGWIRE_DOMAIN_RATE_LIMIT=20/minute
REGGORA_DOMAIN_RATE_LIMIT=20/minute

# Throttling Delays
FANNIE_MAE_DELAY=2.0
HOUSINGWIRE_DELAY=2.0
REGGORA_DELAY=1.0

# Retry Configuration
MAX_RETRIES=3
RETRY_BACKOFF=True
RETRY_BACKOFF_MAX=600

# Monitoring
RQ_DASHBOARD_PORT=9181
PROMETHEUS_PORT=9090
ENABLE_METRICS=True
```

### Configuration Class Updates

```python
# app/core/config.py
class Settings(BaseSettings):
    # ... existing settings ...
    
    # Redis
    REDIS_HOST: str = Field(default="localhost", env="REDIS_HOST")
    REDIS_PORT: int = Field(default=6379, env="REDIS_PORT")
    REDIS_DB: int = Field(default=0, env="REDIS_DB")
    REDIS_PASSWORD: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    
    # Workers
    FANNIE_MAE_WORKERS: int = Field(default=2, env="FANNIE_MAE_WORKERS")
    HOUSINGWIRE_WORKERS: int = Field(default=2, env="HOUSINGWIRE_WORKERS")
    REGGORA_WORKERS: int = Field(default=2, env="REGGORA_WORKERS")
    
    # Rate Limiting
    GLOBAL_RATE_LIMIT: str = Field(default="100/minute", env="GLOBAL_RATE_LIMIT")
    FANNIE_MAE_RATE_LIMIT: str = Field(default="30/minute", env="FANNIE_MAE_RATE_LIMIT")
    HOUSINGWIRE_RATE_LIMIT: str = Field(default="30/minute", env="HOUSINGWIRE_RATE_LIMIT")
    REGGORA_RATE_LIMIT: str = Field(default="30/minute", env="REGGORA_RATE_LIMIT")
    
    # Retry
    MAX_RETRIES: int = Field(default=3, env="MAX_RETRIES")
    RETRY_BACKOFF: bool = Field(default=True, env="RETRY_BACKOFF")
    RETRY_BACKOFF_MAX: int = Field(default=600, env="RETRY_BACKOFF_MAX")
    
    def get_scraper_rate_limit(self, scraper_type: str) -> Optional[str]:
        """Get rate limit for scraper type"""
        rate_limit_map = {
            "fannie_mae": self.FANNIE_MAE_RATE_LIMIT,
            "housingwire": self.HOUSINGWIRE_RATE_LIMIT,
            "reggora": self.REGGORA_RATE_LIMIT,
        }
        return rate_limit_map.get(scraper_type.lower())
```

## Implementation Guide

### Step 1: Install Dependencies

```bash
pip install rq redis rq-dashboard prometheus-client
```

### Step 2: Update Configuration

Add RQ settings to `app/core/config.py` (see above)

### Step 3: Create RQ Configuration

Create `app/rq_config.py` (see configuration above)

### Step 4: Create Job Functions

Create `app/tasks/scraping_tasks.py` (see job functions above)

### Step 5: Update Service Layer

Modify `app/services/scraper_service.py` to work with RQ:

```python
# Instead of direct execution
# task_run = ScraperService.run_scraping_job(db, job_id, user_id)

# Use RQ job
from app.rq_config import QUEUE_MAP
from app.tasks.scraping_tasks import run_scraping_job

queue = QUEUE_MAP.get(scraper_type)
if queue:
    job = queue.enqueue(run_scraping_job, job_id, user_id)
    return {"job_id": job.id}
```

### Step 6: Update API Endpoints

Modify `app/api/v1/scrapers.py`:

```python
from app.rq_config import QUEUE_MAP
from app.tasks.scraping_tasks import run_scraping_job

@router.post("/run-now")
def run_scraper_now(...):
    # Create job
    job = ScrapingJob(...)
    db.add(job)
    db.commit()
    
    # Enqueue to RQ
    queue = QUEUE_MAP.get(job.scraper_type.value)
    if queue:
        rq_job = queue.enqueue(run_scraping_job, job.id, current_user.id)
        return {"job_id": job.id, "rq_job_id": rq_job.id}
```

### Step 7: Update Scheduler

Modify `app/scheduler/scheduler.py` to enqueue to RQ (see scheduler integration above)

### Step 8: Start Workers

```bash
# Start Redis
redis-server

# Start workers (in separate terminals or use systemd/supervisor)
rq worker fannie_mae --url redis://localhost:6379/0
rq worker fannie_mae --url redis://localhost:6379/0
rq worker housingwire --url redis://localhost:6379/0
rq worker housingwire --url redis://localhost:6379/0
rq worker reggora --url redis://localhost:6379/0
rq worker reggora --url redis://localhost:6379/0

# Start RQ Dashboard (optional)
rq-dashboard --redis-url redis://localhost:6379/0
```

## Parallel Execution Strategy

### Queue-Based Parallelism

**Design:**
- Separate queue per scraper
- Dedicated workers per queue
- Workers process jobs in parallel
- No blocking between scrapers

**Benefits:**
- True parallel execution
- Isolated resource usage
- Easy throttling per scraper
- Fault isolation

### Concurrency Control

**Per-Queue:**
- 2 workers per queue
- Total: 6 workers across all queues
- Can scale independently by starting more workers

**Example: Running 3 Scrapers in Parallel**

```
Time 0:00 - All 3 scrapers start
  ├── Fannie Mae worker 1: Scraping URL 1
  ├── Fannie Mae worker 2: Scraping URL 2
  ├── HousingWire worker 1: Scraping URL 1
  ├── HousingWire worker 2: Scraping URL 2
  ├── Reggora worker 1: Scraping URL 1
  └── Reggora worker 2: Scraping URL 2

Time 0:05 - All workers continue in parallel
  ├── Fannie Mae: URLs 3-4
  ├── HousingWire: URLs 3-4
  └── Reggora: URLs 3-4
```

## Throttling Strategy

### Multi-Level Throttling

**1. Global Rate Limit**
- Applies to all scrapers combined
- Prevents overwhelming infrastructure
- Example: 100 requests/minute total

**2. Per-Scraper Rate Limit**
- Applies to each scraper independently
- Allows different limits per scraper
- Example: 30 requests/minute per scraper

**3. Per-Domain Rate Limit**
- Applies to each target domain
- Prevents overwhelming target servers
- Example: 20 requests/minute per domain

**4. Request Delay**
- Fixed delay between requests
- Applied after rate limit checks
- Example: 2.0 seconds

## Retry Strategy

### Built-in RQ Retry

```python
from rq import Retry

# Exponential backoff retry
job = queue.enqueue(
    run_scraping_job,
    job_id,
    user_id,
    retry=Retry(max=3, interval=[10, 30, 60])  # 10s, 30s, 60s
)
```

### Custom Retry Logic

```python
# Per-error-type retry
def scrape_url(url, scraper_type):
    try:
        result = do_scraping(url)
        return result
    except HTTP403Error:
        # Special handling for 403
        raise Retry(max=5, interval=[2, 4, 8, 16, 32])  # Exponential
    except TimeoutError:
        # Linear backoff for timeouts
        raise Retry(max=3, interval=[5, 10, 15])
```

## Monitoring & Alerting

### RQ Dashboard

**Features:**
- Real-time job monitoring
- Worker status
- Queue status
- Failed jobs
- Job history

**Access:**
- URL: http://localhost:9181
- Shows all queues and workers
- Job execution history

### Prometheus Metrics

**Key Metrics:**
- `scraping_jobs_total` - Total jobs by status
- `scraping_duration_seconds` - Job duration
- `rq_active_workers` - Active worker count
- `rq_queue_length` - Queue length per queue
- `error_rate` - Error rate per scraper

## Deployment Strategy

### Development

```bash
# Single machine, all components
redis-server &
rq worker fannie_mae --url redis://localhost:6379/0 &
rq worker housingwire --url redis://localhost:6379/0 &
rq worker reggora --url redis://localhost:6379/0 &
rq-dashboard --redis-url redis://localhost:6379/0 &
uvicorn app.main:app --reload
```

### Production

**Docker Compose:**
- Separate containers for each component
- Redis container
- Multiple worker containers (2 per scraper)
- RQ Dashboard container (optional)

**Kubernetes:**
- Deploy as separate pods
- Use Redis StatefulSet
- Worker deployments with replicas
- Horizontal pod autoscaling

## Performance Considerations

### Worker Scaling

**Vertical Scaling:**
- Start more workers per queue
- Increase worker count

**Horizontal Scaling:**
- Add more worker instances
- Distribute across machines

### Queue Optimization

**Separate Queues:**
- One queue per scraper
- Isolated execution
- Easy throttling

## Security Considerations

### Redis Security

**Redis:**
- Use password authentication
- Use SSL/TLS
- Restrict network access
- Bind to localhost in production

### Job Security

**Input Validation:**
- Validate all job arguments
- Sanitize URLs
- Check permissions

**Result Security:**
- Limit result retention in Redis
- Secure Redis access

## Testing Strategy

### Unit Tests

```python
# Test job execution
def test_scrape_job():
    from app.rq_config import fannie_mae_queue
    from app.tasks.scraping_tasks import run_scraping_job
    
    job = fannie_mae_queue.enqueue(run_scraping_job, job_id, user_id)
    result = job.result
    assert result['status'] == 'completed'
```

### Integration Tests

```python
# Test queue system
def test_parallel_execution():
    # Enqueue multiple jobs
    job1 = fannie_mae_queue.enqueue(run_scraping_job, job_id1, user_id)
    job2 = housingwire_queue.enqueue(run_scraping_job, job_id2, user_id)
    job3 = reggora_queue.enqueue(run_scraping_job, job_id3, user_id)
    
    # Wait for completion
    assert all(j.result for j in [job1, job2, job3])
```

## Migration from APScheduler

### Step-by-Step Migration

1. **Install RQ and Redis**
2. **Create RQ configuration**
3. **Convert jobs to RQ job functions**
4. **Update APScheduler to enqueue to RQ**
5. **Start RQ workers**
6. **Test parallel execution**
7. **Monitor and tune**

### Backward Compatibility

- Keep APScheduler for scheduling
- Run both systems in parallel initially
- Gradually migrate jobs
- Test thoroughly before removing old code

## RQ vs Celery Comparison

### Why RQ is a Good Fit

**Advantages:**
- ✅ Simpler setup and maintenance
- ✅ Lower overhead
- ✅ Easier to understand and debug
- ✅ Built on Redis (already using Redis)
- ✅ Sufficient features for 3 scrapers
- ✅ Good performance for small-medium scale
- ✅ Built-in retry and failed job handling

**Trade-offs:**
- ⚠️ Less features than Celery (but sufficient)
- ⚠️ No built-in periodic scheduling (use APScheduler)
- ⚠️ Less mature ecosystem (but stable)

**Conclusion:**
RQ is a **good replacement** for Celery in this use case because:
1. Simpler to set up and maintain
2. Sufficient features for scraper use case
3. Lower overhead
4. Easier to debug
5. Good performance for 3 scrapers

## Conclusion

This RQ-based architecture provides:
- ✅ Queue-based job system
- ✅ Parallel execution of 3 scrapers
- ✅ Worker pools for scalability
- ✅ Multi-level throttling
- ✅ Advanced retry policies
- ✅ Comprehensive monitoring
- ✅ Production-ready design
- ✅ Simpler than Celery
- ✅ Easier to maintain

RQ is a **good replacement** for Celery for this scraper platform, providing all necessary features with simpler setup and maintenance.
