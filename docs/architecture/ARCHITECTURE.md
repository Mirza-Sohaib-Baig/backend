# Architecture Overview

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      React Frontend                          │
│                    (Future Integration)                      │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP/REST
┌──────────────────────▼──────────────────────────────────────┐
│                    FastAPI Backend                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │   Auth API   │  │ Scraper API  │  │   Data API   │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │            Unified Scraper Interface                │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐        │    │
│  │  │ Reggora  │  │ Fannie   │  │ Housing  │        │    │
│  │  │ Scraper  │  │ Mae      │  │ Wire     │        │    │
│  │  │          │  │ Scraper  │  │ Scraper  │        │    │
│  │  └──────────┘  └──────────┘  └──────────┘        │    │
│  └────────────────────────────────────────────────────┘    │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │         APScheduler + RQ (Redis Queue)             │    │
│  │         (Task Scheduling & Execution)              │    │
│  └────────────────────────────────────────────────────┘    │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                   PostgreSQL Database                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │  users   │  │   jobs   │  │ task_runs│  │   data   │  │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  │
│  ┌────────────────────────────────────────────────────┐    │
│  │         scraper_cursor_state                        │    │
│  └────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                    Redis (RQ Queue)                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                │
│  │ fannie_ │  │ housing- │  │ reggora  │                │
│  │ mae_q   │  │ wire_q   │  │ _q       │                │
│  └──────────┘  └──────────┘  └──────────┘                │
└─────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. API Layer (`app/api/v1/`)

- **auth.py**: Authentication endpoints (register, login, refresh, logout)
- **scrapers.py**: Scraper management (run, schedule, pause, resume)
- **data.py**: Scraped data retrieval and management
- **permissions.py**: RBAC permission and role management

### 2. Core Layer (`app/core/`)

- **config.py**: Application configuration with environment variables
- **database.py**: SQLAlchemy engine and session management
- **security.py**: JWT token generation and password hashing
- **dependencies.py**: FastAPI dependencies for authentication
- **error_handling.py**: Advanced error handling utilities
- **rbac.py**: Role-based access control utilities
- **permissions.py**: Permission definitions

### 3. Models Layer (`app/models/`)

- **user.py**: User model with roles
- **scraping_job.py**: Job configuration and status
- **scraping_task_run.py**: Execution logs
- **scraped_data.py**: Scraped content storage
- **scraper_cursor_state.py**: Resume state management
- **scraper_specific.py**: Scraper-specific data models
- **permission.py**: RBAC permission and role models

### 4. Schemas Layer (`app/schemas/`)

Pydantic models for:
- Request validation
- Response serialization
- API documentation

### 5. Services Layer (`app/services/`)

- **auth_service.py**: Authentication business logic
- **scraper_service.py**: Scraping orchestration and job management
- **permission_service.py**: RBAC management

### 6. Scrapers Layer (`app/scrapers/`)

- **base.py**: Abstract base class for all scrapers
- **factory.py**: Factory pattern for creating scraper instances
- **fannie_mae.py**: Fannie Mae scraper implementation
- **housingwire.py**: HousingWire scraper implementation
- **housingwire_auth.py**: HousingWire authentication module
- **reggora.py**: Reggora scraper implementation

### 7. Scheduler Layer (`app/scheduler/`)

- **scheduler.py**: APScheduler integration for scheduled jobs

### 8. Queue System (`app/tasks/`, `app/workers/`)

- **tasks/scraping_tasks.py**: RQ job task definitions
- **workers/worker.py**: RQ worker script
- **rq_config.py**: RQ configuration

## Data Flow

### Scraping Flow

1. User creates/schedules a job via API
2. Job stored in database with status `PENDING`
3. APScheduler or manual trigger enqueues job to RQ
4. RQ worker picks up job from queue
5. Scraper service:
   - Loads cursor state (if resuming)
   - Gets URLs to scrape
   - Creates task run record
   - Executes scraper
   - Saves results to database
   - Updates cursor state
6. Task run marked as `COMPLETED` or `FAILED`

### Authentication Flow

1. User registers/login via API
2. Auth service validates credentials
3. JWT tokens generated (access + refresh)
4. Access token used for authenticated requests
5. Refresh token used to get new access token

## Database Schema

### Relationships

```
users (1) ──< (many) scraping_jobs
scraping_jobs (1) ──< (many) scraping_task_runs
scraping_jobs (1) ──< (many) scraped_data (via scraper-specific tables)
scraping_jobs (1) ──< (1) scraper_cursor_state
users (many) ──< (many) roles (via user_role)
roles (many) ──< (many) permissions (via role_permission)
```

## Security

- **JWT Tokens**: Access tokens (30 min) and refresh tokens (7 days)
- **Password Hashing**: bcrypt with passlib
- **CORS**: Configurable origins
- **Role-Based Access Control**: Granular permissions system
- **RBAC**: 40+ permissions covering all actions

## Scalability Considerations

- **Database Connection Pooling**: SQLAlchemy pool configuration
- **Async Support**: Ready for async scrapers (Fannie Mae)
- **Queue System**: RQ with Redis for distributed job processing
- **Worker Pools**: Multiple workers for parallel execution
- **Caching**: Redis for queue management

## Extension Points

1. **New Scrapers**: Implement `BaseScraper` interface
2. **Custom Schedules**: Extend `ScheduleType` enum
3. **Additional Auth**: Add OAuth2 providers
4. **Webhooks**: Add webhook notifications for job completion
5. **Analytics**: Add metrics collection and reporting

