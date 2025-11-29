# Scheduling System Analysis

## Executive Summary

This document analyzes the current APScheduler-based scheduling system in the new FastAPI implementation, identifies limitations, and proposes a robust queue-based architecture with worker pools, parallel execution, throttling, and monitoring capabilities.

## Current Implementation Analysis

### APScheduler Architecture

#### Current Setup
```python
# app/scheduler/scheduler.py
scheduler = BackgroundScheduler()

def schedule_job(job: ScrapingJob):
    # Schedules job with APScheduler
    # Runs directly in scheduler thread
    # No queue, no workers
```

#### Supported Schedule Types
1. **MANUAL**: No automatic scheduling
2. **INTERVAL**: Run every N minutes
3. **HOURLY**: Run every hour
4. **DAILY**: Run at specific time (CronTrigger)
5. **WEEKLY**: Not implemented

#### Job Execution Flow
```
APScheduler triggers job
  → run_scheduled_job(job_id)
    → ScraperService.run_scraping_job()
      → Executes synchronously
      → Blocks until complete
      → No parallel execution
```

### Current Limitations

#### 1. No Queue System
**Problem:**
- Jobs execute directly when triggered
- No job queuing
- No job prioritization
- No job persistence

**Impact:**
- Cannot queue multiple jobs
- Jobs block each other
- Lost jobs on restart
- No job management

#### 2. No Parallel Execution
**Problem:**
- One job at a time
- Sequential execution
- Cannot run 3 scrapers simultaneously

**Impact:**
- Slow overall execution
- Underutilized resources
- Poor scalability

#### 3. No Worker Pool
**Problem:**
- No distributed workers
- Single-threaded execution
- No load distribution

**Impact:**
- Cannot scale horizontally
- Limited throughput
- No fault tolerance

#### 4. No Job Persistence
**Problem:**
- Scheduler state in-memory
- Jobs lost on restart
- No job history

**Impact:**
- Data loss on restart
- No job recovery
- Limited observability

#### 5. No Priority Queues
**Problem:**
- All jobs equal priority
- No job prioritization
- FIFO only

**Impact:**
- Cannot prioritize urgent jobs
- No job scheduling flexibility

#### 6. No Dead Letter Queue
**Problem:**
- Failed jobs not tracked
- No retry mechanism
- No error recovery

**Impact:**
- Lost failed jobs
- No error analysis
- Manual recovery needed

#### 7. No Dynamic Scaling
**Problem:**
- Fixed execution model
- Cannot adjust workers
- No load-based scaling

**Impact:**
- Cannot adapt to load
- Over/under provisioning
- Poor resource utilization

#### 8. Limited Throttling
**Problem:**
- Basic delays only
- No global rate limiting
- No per-domain limits
- No adaptive throttling

**Impact:**
- May overwhelm servers
- No rate limit protection
- Poor throttling control

## Industry Best Practices

### Queue-Based Architecture

**Common Patterns:**
1. **Job Queue**: Central queue for all jobs
2. **Worker Pool**: Multiple workers process jobs
3. **Priority Queues**: Different priorities for jobs
4. **Dead Letter Queue**: Failed jobs go to DLQ
5. **Job Persistence**: Jobs stored in database/Redis
6. **Result Backend**: Store job results

### Technology Options

#### Option 1: RQ (Redis Queue) - **RECOMMENDED**
**Pros:**
- Simple, lightweight
- Easy to use and set up
- Good for small-medium scale (perfect for 3 scrapers)
- Built on Redis (already using Redis)
- Simple API
- Lower overhead
- Easier maintenance
- Built-in retry support
- Job result storage
- Worker pools

**Cons:**
- Less features than Celery
- Limited to Redis (acceptable since we're using Redis)
- No built-in periodic scheduling (use APScheduler for scheduling)
- Less mature than Celery (but stable enough)

#### Option 2: Celery
**Pros:**
- Mature, battle-tested
- Rich feature set
- Good documentation
- Supports multiple brokers (Redis, RabbitMQ)
- Task routing, priorities, retries
- Monitoring tools (Flower)
- Built-in periodic scheduling (Celery Beat)

**Cons:**
- More complex setup
- Steeper learning curve
- More overhead
- Overkill for 3 scrapers

#### Option 3: APScheduler + Custom Queue
**Pros:**
- Keep current scheduler
- Add custom queue layer
- More control

**Cons:**
- More development work
- Reinventing the wheel
- Less features

**Recommendation: RQ (Redis Queue)** - Simpler, lighter, sufficient for scraper use case

## Proposed Architecture

### Queue-Based System with RQ (Redis Queue)

#### Architecture Diagram

```
FastAPI Application
  ↓ (creates jobs)
APScheduler (Scheduler) - Keep for periodic tasks
  ↓ (schedules tasks)
Redis (Queue & Result Backend)
  ├── Queue: fannie_mae
  ├── Queue: housingwire
  └── Queue: reggora
  ↓ (queues jobs)
RQ Workers (Worker Pool)
  ├── Worker 1 (Fannie Mae)
  ├── Worker 2 (HousingWire)
  └── Worker 3 (Reggora)
  ↓ (executes jobs)
PostgreSQL (Data Storage)
  ↓ (stores scraped data)
FastAPI API (queries results)
```

#### Components

**1. APScheduler (Scheduler) - Keep Existing**
- Keep APScheduler for periodic task scheduling
- Enqueues jobs to RQ queues
- Handles cron-like scheduling
- Persistent schedule storage

**2. Redis (Queue & Result Backend)**
- Job queue storage (RQ uses Redis directly)
- Job result storage (RQ stores results in Redis)
- Simple, no separate broker needed
- Fast and lightweight

**3. RQ Workers (Worker Pool)**
- Multiple workers per queue
- Parallel execution
- Simple worker management
- Built-in retry support

**4. PostgreSQL (Data Storage)**
- Scraped data storage
- Job tracking (via existing scraping_jobs table)
- Task run history

### Worker Pool Design

#### Worker Configuration

```python
# Per-scraper worker queues
from rq import Queue
import redis

redis_conn = redis.Redis(host='localhost', port=6379, db=0)

fannie_mae_queue = Queue('fannie_mae', connection=redis_conn)
housingwire_queue = Queue('housingwire', connection=redis_conn)
reggora_queue = Queue('reggora', connection=redis_conn)

# Worker pool configuration
# Start workers: rq worker fannie_mae --url redis://localhost:6379/0
# Multiple workers can be started for each queue
```

#### Parallel Execution Strategy

**Option 1: Separate Queues per Scraper**
- Each scraper has own queue
- Dedicated workers per scraper
- Isolated execution
- Easy throttling per scraper

**Option 2: Single Queue with Routing**
- Single queue
- Workers route to scrapers
- More flexible
- Shared resources

**Recommendation: Option 1** (better isolation, easier throttling)

### Throttling Architecture

#### Multi-Level Throttling

**1. Global Rate Limiting**
```python
# Global rate limit (all scrapers combined)
GLOBAL_RATE_LIMIT = "100/minute"  # 100 requests per minute total
```

**2. Per-Scraper Rate Limiting**
```python
# Per-scraper rate limits
FANNIE_MAE_RATE_LIMIT = "30/minute"
HOUSINGWIRE_RATE_LIMIT = "30/minute"
REGGORA_RATE_LIMIT = "30/minute"
```

**3. Per-Domain Rate Limiting**
```python
# Per-domain rate limits
DOMAIN_RATE_LIMITS = {
    "fanniemae.com": "20/minute",
    "housingwire.com": "20/minute",
    "reggora.com": "20/minute",
}
```

**4. Adaptive Throttling**
- Adjust delays based on response times
- Back off on errors
- Increase on success

#### Implementation with RQ

```python
from rq import Queue
from rq.job import Job
from app.core.throttling import rate_limiter

# Rate limiting is handled in the job function itself
def scrape_url(url, scraper_type):
    # Check rate limits before scraping
    rate_limiter.check_global_limit()
    rate_limiter.check_scraper_limit(scraper_type)
    # Task execution
    pass

# Enqueue job
queue = Queue('fannie_mae', connection=redis_conn)
job = queue.enqueue(scrape_url, url, scraper_type)
```

### Retry Policies

#### Exponential Backoff

```python
from rq import Retry
from rq.job import Job

def scrape_url(url, scraper_type, retry_count=0):
    try:
        # Scraping logic
        pass
    except HTTP403Error:
        # Special handling for 403 with exponential backoff
        if retry_count < 3:
            delay = min(2 ** retry_count, 600)  # Max 10 minutes
            raise Retry(delay=delay)
        raise
    except Exception as exc:
        if retry_count < 3:
            delay = min(2 ** retry_count, 600)
            raise Retry(delay=delay)
        raise

# Enqueue with retry support
queue = Queue('fannie_mae', connection=redis_conn)
job = queue.enqueue(scrape_url, url, scraper_type, retry=Retry(max=3))
```

#### Per-Error-Type Retry

```python
RETRY_POLICIES = {
    "HTTP403Error": {
        "max_retries": 5,
        "backoff": "exponential",
        "base_delay": 2,
    },
    "TimeoutError": {
        "max_retries": 3,
        "backoff": "linear",
        "delay": 5,
    },
    "DNSError": {
        "max_retries": 2,
        "backoff": "exponential",
        "base_delay": 10,
    },
}
```

### Environment Variable Configuration

#### Proposed Configuration

```bash
# Queue Configuration
REDIS_URL=redis://localhost:6379/0
REDIS_DB=0

# Worker Configuration
RQ_WORKER_CONCURRENCY=1  # RQ workers are single-threaded, start multiple workers
FANNIE_MAE_WORKERS=2
HOUSINGWIRE_WORKERS=2
REGGORA_WORKERS=2

# Rate Limiting
GLOBAL_RATE_LIMIT=100/minute
FANNIE_MAE_RATE_LIMIT=30/minute
HOUSINGWIRE_RATE_LIMIT=30/minute
REGGORA_RATE_LIMIT=30/minute

# Per-Scraper Configuration
FANNIE_MAE_WORKERS=2
HOUSINGWIRE_WORKERS=2
REGGORA_WORKERS=2

# Throttling
FANNIE_MAE_DELAY=2.0
HOUSINGWIRE_DELAY=2.0
REGGORA_DELAY=1.0

# Retry Configuration
MAX_RETRIES=3
RETRY_BACKOFF=True
RETRY_BACKOFF_MAX=600

# Monitoring
CELERY_SEND_TASK_EVENTS=True
CELERY_TASK_SEND_SENT_EVENT=True
```

### Monitoring & Observability

#### RQ Monitoring Tools

**1. RQ Dashboard (Optional Web UI)**
- Real-time monitoring
- Job status
- Worker status
- Queue status
- Failed jobs
- Simple setup: `pip install rq-dashboard && rq-dashboard`

**2. RQ CLI Tools**
- `rq info` - Queue information
- `rq worker` - Start worker
- `rq stats` - Statistics

**3. Prometheus Metrics**
- Job count
- Job duration
- Error rate
- Worker status
- Queue length

#### Custom Monitoring

```python
# Job monitoring decorator
from functools import wraps
import time

def monitor_job(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            # Log metrics
            log_metric('scraping.success', 1, tags={'scraper': kwargs.get('scraper_type')})
            log_metric('scraping.duration', duration, tags={'scraper': kwargs.get('scraper_type')})
            return result
        except Exception as e:
            log_metric('scraping.error', 1, tags={'scraper': kwargs.get('scraper_type'), 'error': type(e).__name__})
            raise
    return wrapper
```

## Implementation Plan

### Phase 1: Basic Queue System

**Steps:**
1. Install RQ and Redis
2. Configure RQ queues
3. Convert jobs to RQ job functions
4. Update APScheduler to enqueue to RQ
5. Basic worker setup

**Files to Create/Modify:**
- `app/rq_config.py` - RQ queue configuration
- `app/tasks/scraping_tasks.py` - RQ job functions
- Update `app/scheduler/scheduler.py` - Enqueue to RQ
- Update `app/services/scraper_service.py` - Use job functions
- Update `app/api/v1/scrapers.py` - Enqueue jobs

### Phase 2: Worker Pool

**Steps:**
1. Configure worker queues
2. Set up multiple workers
3. Implement task routing
4. Add worker monitoring

**Configuration:**
- Separate queues per scraper
- 2-3 workers per queue
- Worker auto-scaling

### Phase 3: Throttling

**Steps:**
1. Implement global rate limiting
2. Implement per-scraper rate limiting
3. Implement per-domain rate limiting
4. Add adaptive throttling

**Implementation:**
- Custom throttling in job functions
- Rate limiter module
- Environment variable configuration

### Phase 4: Retry Policies

**Steps:**
1. Implement exponential backoff
2. Add per-error-type retry
3. Add dead letter queue
4. Add retry monitoring

**Implementation:**
- RQ built-in retry support
- Custom retry logic with exponential backoff
- Error classification

### Phase 5: Monitoring

**Steps:**
1. Set up RQ Dashboard (optional)
2. Add Prometheus metrics
3. Add custom monitoring
4. Add alerting

**Tools:**
- RQ Dashboard for web UI (optional, simpler than Flower)
- Prometheus for metrics
- Custom logging

## Comparison: Current vs Proposed

| Feature | Current (APScheduler) | Proposed (RQ) |
|---------|---------------------|---------------|
| Queue System | ❌ No | ✅ Yes |
| Parallel Execution | ❌ No | ✅ Yes |
| Worker Pool | ❌ No | ✅ Yes |
| Job Persistence | ❌ No | ✅ Yes (Redis) |
| Priority Queues | ❌ No | ⚠️ Limited (can use multiple queues) |
| Dead Letter Queue | ❌ No | ⚠️ Failed queue (built-in) |
| Rate Limiting | ⚠️ Basic | ✅ Advanced (custom implementation) |
| Retry Policies | ⚠️ Basic | ✅ Yes (built-in retry) |
| Monitoring | ❌ No | ⚠️ Basic (RQ Dashboard available) |
| Scalability | ❌ Limited | ✅ Good (sufficient for 3 scrapers) |
| Fault Tolerance | ❌ Low | ✅ Good |
| Setup Complexity | ✅ Simple | ✅ Simple |

## Migration Path

### Step 1: Install Dependencies
```bash
pip install rq redis
```

### Step 2: Configure RQ
```python
# app/rq_config.py
import redis
from rq import Queue

redis_conn = redis.Redis(host='localhost', port=6379, db=0)

# Create queues for each scraper
fannie_mae_queue = Queue('fannie_mae', connection=redis_conn)
housingwire_queue = Queue('housingwire', connection=redis_conn)
reggora_queue = Queue('reggora', connection=redis_conn)
```

### Step 3: Create Job Functions
```python
# app/tasks/scraping_tasks.py
from app.services.scraper_service import ScraperService
from app.core.database import SessionLocal

def run_scraping_job(job_id, user_id):
    """Run a scraping job as an RQ job"""
    db = SessionLocal()
    try:
        task_run = ScraperService.run_scraping_job(db, job_id, user_id)
        return {
            "task_run_id": task_run.id,
            "status": task_run.status.value,
            "items_scraped": task_run.items_scraped,
        }
    finally:
        db.close()
```

### Step 4: Update Scheduler (Keep APScheduler)
```python
# app/scheduler/scheduler.py
from rq import Queue
from app.rq_config import redis_conn, fannie_mae_queue, housingwire_queue, reggora_queue
from app.tasks.scraping_tasks import run_scraping_job

def schedule_job(job: ScrapingJob):
    """Schedule job using APScheduler, enqueue to RQ"""
    queue_map = {
        'fannie_mae': fannie_mae_queue,
        'housingwire': housingwire_queue,
        'reggora': reggora_queue,
    }
    
    queue = queue_map.get(job.scraper_type.value)
    if queue:
        job_id = queue.enqueue(run_scraping_job, job.id, job.user_id)
        return job_id
```

### Step 5: Update API
```python
# app/api/v1/scrapers.py
from app.rq_config import fannie_mae_queue, housingwire_queue, reggora_queue
from app.tasks.scraping_tasks import run_scraping_job

@router.post("/run-now")
def run_scraper_now(...):
    queue_map = {
        'fannie_mae': fannie_mae_queue,
        'housingwire': housingwire_queue,
        'reggora': reggora_queue,
    }
    
    queue = queue_map.get(scraper_type)
    job = queue.enqueue(run_scraping_job, job_id, user_id)
    return {"job_id": job.id}
```

## Recommendations

### Immediate Actions
1. Implement Celery-based queue system
2. Set up Redis as broker
3. Create worker pool
4. Implement basic rate limiting

### Short-term Improvements
1. Add priority queues
2. Implement dead letter queue
3. Add monitoring (Flower)
4. Enhance retry policies

### Long-term Enhancements
1. Add auto-scaling
2. Implement adaptive throttling
3. Add Prometheus metrics
4. Add alerting

## Conclusion

The current APScheduler implementation is insufficient for production use. An RQ (Redis Queue)-based queue system with worker pools, advanced throttling, and monitoring is recommended for:
- Parallel execution of 3 scrapers
- Simpler setup and maintenance
- Good scalability for scraper use case
- Fault tolerance
- Better observability
- Production readiness

**RQ is a good fit because:**
- Simpler than Celery (less overhead)
- Sufficient features for scraper use case
- Easy to set up and maintain
- Built on Redis (already using Redis)
- Good performance for small-medium scale
- Built-in retry and failed job handling

