# Architecture Overview

## System Architecture

The Unified Web Scraper Platform is built using a layered architecture with clear separation of concerns:

```
┌─────────────────────────────────────────────────────────────┐
│                      Client Applications                     │
│              (Web Frontend, Mobile App, CLI)                │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       │ HTTP/REST API
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                    FastAPI Application                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │   API Layer  │  │  Auth Layer  │  │  RBAC Layer  │     │
│  │  (v1 routes) │  │  (JWT)       │  │ (Permissions)│     │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘     │
│         │                  │                  │              │
│  ┌──────▼──────────────────▼──────────────────▼───────┐    │
│  │              Service Layer                          │    │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐   │    │
│  │  │   Auth     │  │  Scraper   │  │ Permission │   │    │
│  │  │  Service   │  │  Service   │  │  Service   │   │    │
│  │  └────────────┘  └─────┬──────┘  └────────────┘   │    │
│  └─────────────────────────┼──────────────────────────┘    │
└────────────────────────────┼───────────────────────────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
┌───────▼────────┐  ┌────────▼────────┐  ┌───────▼────────┐
│   PostgreSQL   │  │      Redis      │  │   Scrapers     │
│   Database     │  │   (RQ Queues)   │  │  (Reggora,     │
│                │  │                 │  │   Fannie Mae,  │
│  - Users       │  │  - Job Queues   │  │   HousingWire) │
│  - Jobs        │  │  - Results      │  │                │
│  - Data        │  │                 │  │                │
└────────────────┘  └─────────────────┘  └────────────────┘
```

## Component Overview

### 1. API Layer (`app/api/v1/`)

The API layer provides RESTful endpoints organized by resource:

- **`auth.py`**: Authentication endpoints (register, login, refresh, logout)
- **`scrapers.py`**: Scraper job management endpoints
- **`data.py`**: Scraped data access endpoints
- **`permissions.py`**: RBAC management endpoints

All endpoints use dependency injection for:
- Database sessions (`get_db`)
- Current user authentication (`get_current_active_user`)
- Permission checks (via RBAC utilities)

### 2. Core Layer (`app/core/`)

Core utilities and configuration:

- **`config.py`**: Application settings using Pydantic Settings
- **`database.py`**: SQLAlchemy engine and session management
- **`security.py`**: JWT token generation/validation, password hashing
- **`rbac.py`**: Role-based access control utilities
- **`permissions.py`**: Permission definitions and enums
- **`dependencies.py`**: FastAPI dependencies (auth, database)
- **`logging_config.py`**: Centralized logging configuration
- **`error_handling.py`**: Global error handlers

### 3. Service Layer (`app/services/`)

Business logic layer:

- **`auth_service.py`**: User registration, authentication, token management
- **`scraper_service.py`**: Scraping orchestration, job execution, data saving
- **`permission_service.py`**: Role and permission management

### 4. Model Layer (`app/models/`)

SQLAlchemy ORM models:

- **`user.py`**: User model with authentication fields
- **`permission.py`**: Role and Permission models for RBAC
- **`scraping_job.py`**: Job scheduling and status models
- **`scraping_task_run.py`**: Task execution tracking
- **`scraper_cursor_state.py`**: Resume state management
- **`scraped_data.py`**: Legacy unified data model
- **`scraper_specific.py`**: Scraper-specific models (Reggora, Fannie Mae, HousingWire)

### 5. Scraper Layer (`app/scrapers/`)

Unified scraper interface:

- **`base.py`**: Abstract base class defining scraper interface
- **`factory.py`**: Factory pattern for creating scraper instances
- **`reggora.py`**: Reggora scraper implementation
- **`fannie_mae.py`**: Fannie Mae scraper implementation
- **`housingwire.py`**: HousingWire scraper implementation

All scrapers implement the `BaseScraper` interface:
- `get_name()`: Return scraper name
- `scrape_url(url)`: Scrape single URL
- `scrape_batch(urls)`: Scrape multiple URLs
- `get_initial_urls()`: Get URLs from sitemap
- `resume_from_cursor(cursor_state)`: Resume from last position

### 6. Task Layer (`app/tasks/`)

RQ job definitions:

- **`scraping_tasks.py`**: RQ job functions for scraping operations

### 7. Worker Layer (`app/workers/`)

RQ worker scripts:

- **`worker.py`**: Worker script for processing RQ jobs

### 8. Scheduler Layer (`app/scheduler/`)

Job scheduling:

- **`scheduler.py`**: APScheduler integration for scheduled jobs

## Data Flow

### Job Execution Flow

1. **Job Creation**
   ```
   User → API → Service → Database
   ```

2. **Job Scheduling**
   ```
   Database → Scheduler → APScheduler
   ```

3. **Job Execution**
   ```
   APScheduler → Enqueue to RQ → Worker picks up → Service → Scraper → Database
   ```

4. **Data Storage**
   ```
   Scraper → Service → Scraper-Specific Tables → Database
   ```

### Authentication Flow

1. **Login**
   ```
   User → API → Auth Service → Verify Credentials → Generate Tokens → Return to User
   ```

2. **Request Authentication**
   ```
   Request → Extract Token → Validate Token → Get User → Inject into Endpoint
   ```

3. **Permission Check**
   ```
   Endpoint → Get User → Check Permissions → Allow/Deny
   ```

## Database Architecture

### Core Tables

- **users**: User accounts
- **roles**: Role definitions
- **permissions**: Permission definitions
- **role_permission**: Role-Permission mapping
- **user_role**: User-Role mapping

### Job Management

- **scraping_jobs**: Job definitions and schedules
- **scraping_task_runs**: Execution history
- **scraper_cursor_state**: Resume state

### Scraper-Specific Tables

Each scraper has its own schema optimized for its data structure:

- **Reggora**: `reggora_resources`, `reggora_images`, `reggora_links`
- **Fannie Mae**: `fannie_mae_pages`, `fannie_mae_page_links`, `fannie_mae_page_images`
- **HousingWire**: `housingwire_articles`, `housingwire_tags`, `housingwire_categories`

See [Database Schema](DATABASE_SCHEMA.md) for detailed schema documentation.

## Queue Architecture

### Redis Queue (RQ) Setup

The system uses RQ for asynchronous job processing:

- **Separate Queues**: One queue per scraper type
  - `fannie_mae` queue
  - `housingwire` queue
  - `reggora` queue
  - `default` queue (fallback)

- **Workers**: Can listen to one or multiple queues
  - Single worker for all queues (development)
  - Dedicated workers per queue (production)

- **Job Processing**:
  - Jobs enqueued by scheduler or API
  - Workers pick up jobs from queues
  - Jobs execute in separate processes/threads
  - Results stored in Redis with TTL

### Queue Flow

```
Scheduler/API → Enqueue Job → Redis Queue → Worker → Execute → Update Database
```

## Security Architecture

### Authentication

- **JWT Tokens**: Access tokens (short-lived) and refresh tokens (long-lived)
- **Password Hashing**: bcrypt with automatic salt generation
- **Token Validation**: Signature verification and expiration checks

### Authorization

- **RBAC System**: Role-based access control
- **Permission Checks**: Fine-grained permission checking
- **User Context**: User information injected into endpoints

### Security Best Practices

- Passwords never stored in plain text
- Tokens signed with secret key
- CORS configured for allowed origins
- SQL injection prevention via SQLAlchemy ORM
- Input validation via Pydantic schemas

## Scalability Considerations

### Horizontal Scaling

- **Stateless API**: FastAPI application can be scaled horizontally
- **Database Connection Pooling**: SQLAlchemy connection pooling
- **Redis for State**: Job queues and results in Redis
- **Multiple Workers**: Can run multiple RQ workers

### Performance Optimizations

- **Batch Processing**: URLs processed in batches
- **Async Operations**: Async scrapers where supported
- **Database Indexing**: Indexes on frequently queried fields
- **Connection Pooling**: Database connection reuse

### Monitoring

- **Logging**: Comprehensive logging to files
- **RQ Dashboard**: Monitor job queues and workers
- **Database Monitoring**: Track query performance
- **Error Tracking**: Centralized error logging

## Technology Stack

- **Framework**: FastAPI (Python web framework)
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Queue**: Redis Queue (RQ)
- **Scheduler**: APScheduler
- **Authentication**: JWT (python-jose)
- **Validation**: Pydantic
- **Scraping**: BeautifulSoup4, requests, aiohttp
- **Migrations**: Alembic

## Design Patterns

### Factory Pattern

ScraperFactory creates scraper instances based on type:
```python
scraper = ScraperFactory.create_scraper(ScraperType.HOUSINGWIRE, config)
```

### Strategy Pattern

Each scraper implements the same interface but with different strategies:
- Reggora: Standard HTTP scraping
- Fannie Mae: Async HTTP with file downloads
- HousingWire: Authenticated scraping with session management

### Repository Pattern

Service layer abstracts database operations:
- `AuthService`: User operations
- `ScraperService`: Job and scraping operations
- `PermissionService`: RBAC operations

### Dependency Injection

FastAPI's dependency injection system:
- Database sessions
- Current user
- Permission checks

## Future Enhancements

Potential improvements:

1. **Caching Layer**: Redis caching for frequently accessed data
2. **Message Queue**: RabbitMQ/Kafka for more advanced queuing
3. **Monitoring**: Prometheus metrics and Grafana dashboards
4. **API Rate Limiting**: Per-user rate limiting
5. **Webhooks**: Notifications for job completion
6. **Data Export**: CSV/JSON export functionality
7. **Search**: Full-text search on scraped content
8. **Analytics**: Job performance analytics







