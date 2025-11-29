# New FastAPI Implementation - Architecture Analysis

## Executive Summary

The new FastAPI-based scraper platform is a unified architecture that consolidates three independent scrapers (Fannie Mae, HousingWire, Reggora) into a single, scalable system. It uses a job-based execution model, unified BaseScraper interface, and scraper-specific database tables. The system includes basic scheduling with APScheduler, cursor-based resume functionality, and task run tracking for observability.

## Architecture Overview

### Technology Stack
- **Framework**: FastAPI
- **Language**: Python 3
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Scheduler**: APScheduler (BackgroundScheduler)
- **HTTP Clients**: aiohttp (Fannie Mae), requests (HousingWire, Reggora)
- **HTML Parsing**: BeautifulSoup
- **Authentication**: JWT-based (FastAPI security)

### Key Design Patterns
- **Factory Pattern**: ScraperFactory for creating scraper instances
- **Strategy Pattern**: BaseScraper interface with multiple implementations
- **Service Layer**: ScraperService for business logic
- **Repository Pattern**: SQLAlchemy models for data access
- **Job-Based Execution**: ScrapingJob model for task management
- **Cursor State**: Resume capability via cursor tracking

## System Architecture

### Component Diagram

```
FastAPI Application
├── API Layer (app/api/v1/)
│   ├── scrapers.py - Scraper management endpoints
│   ├── auth.py - Authentication endpoints
│   └── data.py - Data access endpoints
├── Service Layer (app/services/)
│   ├── scraper_service.py - Scraping orchestration
│   ├── auth_service.py - Authentication logic
│   └── permission_service.py - RBAC
├── Scraper Layer (app/scrapers/)
│   ├── base.py - BaseScraper interface
│   ├── factory.py - ScraperFactory
│   ├── fannie_mae.py - Fannie Mae implementation
│   ├── housingwire.py - HousingWire implementation
│   └── reggora.py - Reggora implementation
├── Model Layer (app/models/)
│   ├── scraping_job.py - Job management
│   ├── scraping_task_run.py - Task execution tracking
│   ├── scraper_cursor_state.py - Resume state
│   ├── scraper_specific.py - Scraper-specific tables
│   └── scraped_data.py - Unified data model (unused)
├── Scheduler (app/scheduler/)
│   └── scheduler.py - APScheduler integration
└── Core (app/core/)
    ├── config.py - Configuration management
    ├── database.py - Database connection
    └── dependencies.py - FastAPI dependencies
```

## BaseScraper Interface

### Interface Definition

```python
class BaseScraper(ABC):
    @abstractmethod
    def get_name(self) -> str
    
    @abstractmethod
    def scrape_url(self, url: str) -> ScraperResult
    
    @abstractmethod
    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]
    
    @abstractmethod
    def get_initial_urls(self) -> List[str]
    
    def resume_from_cursor(self, cursor_state: Dict) -> List[str]
    def update_cursor_state(self, current_url: str, position: int) -> Dict
```

### ScraperResult Structure

```python
@dataclass
class ScraperResult:
    url: str
    title: Optional[str]
    content: Optional[str]
    excerpt: Optional[str]
    author: Optional[str]
    publication_date: Optional[datetime]
    category: Optional[str]
    tags: Optional[List[str]]
    metadata: Optional[Dict[str, Any]]
    success: bool
    error: Optional[str]
```

**Key Features:**
- Unified result structure across all scrapers
- Success/error flag for easy handling
- Metadata field for scraper-specific data
- Consistent interface for all implementations

**Code Location**: `app/scrapers/base.py`

## Scraper Implementations

### 1. Fannie Mae Scraper

#### Architecture
- **HTTP Client**: aiohttp (async)
- **Event Loop**: Manages asyncio event loop
- **Concurrency**: Semaphore-based (default: 5 concurrent)
- **Sitemap**: Fetches from sitemap.xml, stores in `fannie_mae_sitemap_urls`

#### Key Features
- Async/await architecture
- Sitemap URL caching in database
- URL filtering (already-scraped URLs)
- Binary file detection
- Basic content extraction
- Metadata extraction (simplified)
- Links and images extraction

#### Missing Features (vs Old)
- File downloads
- Comprehensive metadata extraction
- Problematic URL filtering
- Exponential backoff for 403
- Financial data extraction
- Products/services extraction
- Contact info extraction
- Forms extraction
- News articles extraction

**Code Location**: `app/scrapers/fannie_mae.py`

### 2. HousingWire Scraper

#### Architecture
- **HTTP Client**: requests (synchronous)
- **Sitemap**: Fetches from sitemap_index.xml, stores in `housingwire_sitemap_urls`
- **Content**: Article-focused extraction

#### Key Features
- Sitemap URL caching in database
- URL filtering (already-scraped URLs)
- Article content extraction
- Basic metadata extraction
- Category extraction from URL

#### Missing Features (vs Old)
- Authentication support
- Sitemap file caching
- CSV fallback
- Real-time batch saving with progress
- Tag many-to-many relationship (uses JSON array)
- Progress bars

**Code Location**: `app/scrapers/housingwire.py`

### 3. Reggora Scraper

#### Architecture
- **HTTP Client**: requests (synchronous)
- **Sitemap**: Fetches from sitemap.xml, stores in `reggora_sitemap_urls`
- **Content**: Section-based extraction (h2 headings)

#### Key Features
- Sitemap URL caching in database
- URL filtering (already-scraped URLs)
- Section-based content extraction (preserved from old)
- Category determination (resource/blog/case_study)
- Images and links extraction

#### Missing Features (vs Old)
- Progress management CLI
- Session-based progress tracking
- Force update mode
- Retry failed URLs command
- Comprehensive progress tracking

**Code Location**: `app/scrapers/reggora.py`

## Service Layer

### ScraperService

#### Responsibilities
- Job execution orchestration
- Scraper instance creation
- Data persistence to scraper-specific tables
- Cursor state management
- Task run tracking

#### Key Methods

```python
class ScraperService:
    @staticmethod
    def run_scraping_job(db, job_id, user_id) -> ScrapingTaskRun
    @staticmethod
    def _save_scraper_data(db, result, scraper_type, job_id)
    @staticmethod
    def _save_reggora_data(db, result, job_id) -> int
    @staticmethod
    def _save_fannie_mae_data(db, result, job_id) -> str
    @staticmethod
    def _save_housingwire_data(db, result, job_id) -> int
    @staticmethod
    def pause_job(db, job_id, user_id) -> ScrapingJob
    @staticmethod
    def resume_job(db, job_id, user_id) -> ScrapingJob
```

#### Job Execution Flow

```
run_scraping_job()
  → Load ScrapingJob from database
  → Create ScrapingTaskRun (status: RUNNING)
  → Create scraper instance via ScraperFactory
  → Get or create ScraperCursorState
  → If cursor exists: resume_from_cursor()
  → Else: get_initial_urls()
  → Process URLs in batches:
    → scraper.scrape_batch(batch_urls)
    → For each result:
      → _save_scraper_data() - Save to scraper-specific table
      → Update cursor state
      → Commit transaction
  → Update task run (status: COMPLETED)
  → Update job (status: COMPLETED)
```

**Key Features:**
- Batch processing (configurable batch size)
- Cursor state tracking for resume
- Error handling with rollback
- Progress tracking via cursor state

**Code Location**: `app/services/scraper_service.py`

## Database Models

### Unified Job Management

#### 1. ScrapingJob
- **Purpose**: Defines a scraping job configuration
- **Key Fields**:
  - name, description, scraper_type
  - status (PENDING/RUNNING/PAUSED/COMPLETED/FAILED/CANCELLED)
  - schedule_type (MANUAL/INTERVAL/DAILY/HOURLY/WEEKLY)
  - schedule_config (JSON)
  - config (JSON - scraper-specific)
  - user_id, is_active
  - last_run_at, next_run_at

#### 2. ScrapingTaskRun
- **Purpose**: Tracks individual job executions
- **Key Fields**:
  - job_id, status
  - started_at, completed_at
  - items_scraped, items_failed
  - error_message, logs (JSON)
  - run_metadata (JSON)

#### 3. ScraperCursorState
- **Purpose**: Enables resume capability
- **Key Fields**:
  - job_id (unique)
  - last_url, last_position
  - progress_data (JSON)
  - total_items, completed_items, failed_items

### Scraper-Specific Tables

#### Fannie Mae Tables
- `fannie_mae_pages` - Main pages
- `fannie_mae_page_links` - Links
- `fannie_mae_page_images` - Images
- `fannie_mae_page_documents` - Documents
- `fannie_mae_news_articles` - News
- `fannie_mae_financial_data` - Financial data
- `fannie_mae_products_services` - Products
- `fannie_mae_contact_info` - Contact info
- `fannie_mae_forms` - Forms
- `fannie_mae_downloaded_files` - File tracking
- `fannie_mae_scraping_sessions` - Sessions
- `fannie_mae_scraping_errors` - Errors
- `fannie_mae_sitemap_urls` - Sitemap cache

#### HousingWire Tables
- `housingwire_articles` - Main articles
- `housingwire_tags` - Tags
- `housingwire_article_tags` - Article-tag association
- `housingwire_categories` - Categories (unused)
- `housingwire_sitemap_urls` - Sitemap cache

#### Reggora Tables
- `reggora_resources` - Main resources
- `reggora_images` - Images
- `reggora_links` - Links
- `reggora_scraping_logs` - Logs
- `reggora_scraping_progress` - Progress tracking
- `reggora_scraping_sessions` - Sessions
- `reggora_sitemap_urls` - Sitemap cache

**Key Design Decision**: Each scraper maintains separate tables rather than a unified `scraped_data` table. This allows for scraper-specific fields and relationships.

**Code Location**: `app/models/scraper_specific.py`

## Scheduler System

### Current Implementation (APScheduler)

#### Architecture
- **Scheduler Type**: BackgroundScheduler
- **Storage**: In-memory (no persistence)
- **Triggers**: IntervalTrigger, CronTrigger, DateTrigger

#### Supported Schedule Types
1. **MANUAL**: No automatic scheduling
2. **INTERVAL**: Run every N minutes
3. **HOURLY**: Run every hour
4. **DAILY**: Run at specific time each day
5. **WEEKLY**: Not implemented

#### Key Functions

```python
def schedule_job(job: ScrapingJob)
def run_scheduled_job(job_id: int)
def execute_job_immediately(job_id: int)
def load_scheduled_jobs()
def start_scheduler()
def shutdown_scheduler()
```

#### Limitations
- **No Queue System**: Jobs run directly, blocking
- **No Parallel Execution**: One job at a time
- **No Worker Pool**: No distributed workers
- **No Persistence**: Jobs lost on restart
- **No Priority**: All jobs equal priority
- **No Dead Letter Queue**: Failed jobs not tracked
- **No Dynamic Scaling**: Fixed execution model

**Code Location**: `app/scheduler/scheduler.py`

## API Endpoints

### Scraper Management

#### POST `/api/v1/scrapers/run-now`
- Run a scraper immediately
- Creates temporary job
- Executes synchronously
- Returns task run

#### POST `/api/v1/scrapers/schedule`
- Schedule a scraper job
- Creates persistent job
- Schedules with APScheduler
- Returns job

#### GET `/api/v1/scrapers/jobs`
- List all jobs for current user
- Pagination support
- Filtering by status

#### GET `/api/v1/scrapers/jobs/{job_id}`
- Get specific job details

#### PATCH `/api/v1/scrapers/jobs/{job_id}/pause`
- Pause a running job

#### PATCH `/api/v1/scrapers/jobs/{job_id}/resume`
- Resume a paused job

#### GET `/api/v1/scrapers/logs`
- Get task run logs
- Filter by job_id
- Pagination support

**Code Location**: `app/api/v1/scrapers.py`

## Configuration Management

### Settings Class

```python
class Settings(BaseSettings):
    # Scraper defaults
    DEFAULT_SCRAPER_DELAY: float = 1.0
    MAX_CONCURRENT_SCRAPERS: int = 3
    SCRAPER_TIMEOUT: int = 30
    SCRAPER_BATCH_SIZE: int = 50
    
    # Scraper-specific delays
    REGGORA_SCRAPER_DELAY: Optional[float]
    FANNIE_MAE_SCRAPER_DELAY: Optional[float]
    HOUSINGWIRE_SCRAPER_DELAY: Optional[float]
    
    # Scraper-specific batch sizes
    REGGORA_SCRAPER_BATCH_SIZE: Optional[int]
    FANNIE_MAE_SCRAPER_BATCH_SIZE: Optional[int]
    HOUSINGWIRE_SCRAPER_BATCH_SIZE: Optional[int]
    
    # Download directories
    REGGORA_DOWNLOADS_DIR: str
    FANNIE_MAE_DOWNLOADS_DIR: str
    HOUSINGWIRE_DOWNLOADS_DIR: str
```

### Configuration Methods

```python
def get_scraper_delay(scraper_type: str) -> float
def get_scraper_batch_size(scraper_type: str) -> int
```

**Key Features:**
- Environment variable-based configuration
- Scraper-specific overrides
- Default fallbacks
- Type-safe settings

**Code Location**: `app/core/config.py`

## Job Execution Flow

### Complete Flow

```
1. User creates job via API
   → POST /api/v1/scrapers/schedule
   → Creates ScrapingJob record
   → Schedules with APScheduler (if not MANUAL)

2. Scheduler triggers job
   → run_scheduled_job(job_id)
   → ScraperService.run_scraping_job()

3. Job execution
   → Create ScrapingTaskRun (RUNNING)
   → Create scraper via ScraperFactory
   → Get/create ScraperCursorState
   → Get URLs (resume or initial)
   → Process in batches:
     → scraper.scrape_batch()
     → Save results to scraper-specific tables
     → Update cursor state
   → Update task run (COMPLETED)
   → Update job (COMPLETED)

4. Error handling
   → Catch exceptions
   → Update task run (FAILED)
   → Update job (FAILED)
   → Log errors
```

### Cursor State Management

```
Initial Run:
  → get_initial_urls() - Get all URLs
  → Create ScraperCursorState
  → Process URLs, update cursor after each

Resume:
  → Load ScraperCursorState
  → resume_from_cursor() - Get URLs after last_url
  → Continue processing from last position
```

**Code Location**: `app/services/scraper_service.py:268-468`

## Error Handling

### Current Implementation
- **Basic Retry**: Configurable max_retries (default: 3)
- **Fixed Delays**: No exponential backoff
- **Error Logging**: Errors stored in task run logs
- **Transaction Rollback**: Database rollback on errors

### Error Types
- HTTP errors (4xx, 5xx)
- Network errors
- Parsing errors
- Database errors
- Timeout errors

### Limitations
- No exponential backoff
- No per-error-type handling
- No retry policies
- No dead letter queue
- Limited error recovery

**Code Location**: Individual scraper implementations

## Throttling & Rate Limiting

### Current Implementation
- **Fixed Delays**: Per-scraper configurable delays
- **No Global Rate Limiting**: Only per-request delays
- **No Concurrency Control**: Sequential batch processing
- **No Dynamic Throttling**: Fixed delays only

### Configuration
- `DEFAULT_SCRAPER_DELAY`: 1.0s (default)
- Scraper-specific overrides via environment variables
- Applied between requests in batch

### Limitations
- No adaptive rate limiting
- No per-domain rate limiting
- No burst handling
- No rate limit monitoring

**Code Location**: `app/core/config.py`, individual scrapers

## Resume Capability

### Cursor-Based Resume

#### Cursor State Structure
```python
{
    "last_url": "https://example.com/page-100",
    "last_position": 100,
    "progress_data": {
        "total_urls": 1000,
        "processed": 100,
        "percentage": 10.0
    }
}
```

#### Resume Flow
1. Load ScraperCursorState for job
2. If exists: Call `scraper.resume_from_cursor(cursor_state)`
3. Scraper returns URLs after `last_url`
4. Continue processing from that point

#### Default Implementation
```python
def resume_from_cursor(self, cursor_state):
    all_urls = self.get_initial_urls()
    last_url = cursor_state.get("last_url")
    if last_url and last_url in all_urls:
        last_index = all_urls.index(last_url)
        return all_urls[last_index + 1:]
    return all_urls
```

**Key Features:**
- Job-level resume (not session-level)
- Position-based tracking
- Progress data in cursor state
- Flexible for different scraper needs

**Code Location**: `app/scrapers/base.py:56-74, app/services/scraper_service.py:300-360`

## Comparison with Old Scrapers

### Architectural Improvements
1. **Unified Interface**: BaseScraper interface
2. **Factory Pattern**: Centralized scraper creation
3. **Job-Based Model**: Better for scheduling
4. **Service Layer**: Separation of concerns
5. **API Layer**: RESTful interface
6. **Configuration Management**: Centralized settings

### Missing Features
1. **File Downloads**: Fannie Mae doesn't download files
2. **Authentication**: HousingWire authentication not implemented
3. **Progress CLI**: No command-line tools
4. **Session Management**: Simplified vs old Reggora
5. **Comprehensive Metadata**: Simplified extraction
6. **Advanced Error Handling**: Basic retry only
7. **Queue System**: No job queue
8. **Parallel Execution**: Sequential only
9. **Worker Pool**: No distributed workers

## Strengths

1. **Unified Architecture**: Consistent interface across scrapers
2. **Scalable Design**: Job-based model supports scaling
3. **API-First**: RESTful API for integration
4. **Configuration**: Environment-based configuration
5. **Resume Capability**: Cursor-based resume
6. **Observability**: Task run tracking
7. **Type Safety**: Pydantic models, type hints

## Weaknesses

1. **No Queue System**: Jobs run directly
2. **No Parallel Execution**: Sequential processing
3. **Limited Error Handling**: Basic retry only
4. **No Worker Pool**: Single-threaded execution
5. **Missing Features**: Many old features not migrated
6. **No Monitoring**: Limited observability
7. **No Rate Limiting**: Basic delays only
8. **No Persistence**: Scheduler state not persisted

## Recommendations

### High Priority
1. Implement queue-based job system (Celery/RQ)
2. Add parallel execution support
3. Implement file downloads for Fannie Mae
4. Add HousingWire authentication
5. Enhance error handling with exponential backoff

### Medium Priority
1. Add progress management CLI
2. Implement comprehensive session management
3. Add monitoring and alerting
4. Enhance metadata extraction
5. Add rate limiting

### Low Priority
1. Add CSV fallback option
2. Advanced content extraction
3. Performance optimizations
4. Add dead letter queue

