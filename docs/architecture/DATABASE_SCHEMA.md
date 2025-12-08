# Database Schema Documentation

## Overview

The database uses PostgreSQL with SQLAlchemy ORM. The schema is organized into core tables (users, jobs, RBAC) and scraper-specific tables (one set per scraper).

## Core Tables

### users

User accounts with authentication information.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| email | String(255) | Unique email address |
| username | String(100) | Unique username |
| hashed_password | String(255) | Bcrypt hashed password |
| full_name | String(255) | User's full name (optional) |
| is_active | Boolean | Account active status |
| is_superuser | Boolean | Superuser flag (all permissions) |
| role | String(50) | Legacy role field (backward compatibility) |
| created_at | DateTime | Account creation timestamp |
| updated_at | DateTime | Last update timestamp |

**Relationships:**
- One-to-many with `scraping_jobs`
- Many-to-many with `roles` via `user_role`

**Indexes:**
- `email` (unique)
- `username` (unique)

### roles

Role definitions for RBAC system.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| name | String(100) | Unique role name |
| description | Text | Role description |
| is_system | Boolean | System role (cannot be deleted) |
| is_active | Boolean | Role active status |
| created_at | DateTime | Creation timestamp |
| updated_at | DateTime | Last update timestamp |

**Relationships:**
- Many-to-many with `permissions` via `role_permission`
- Many-to-many with `users` via `user_role`

**Indexes:**
- `name` (unique)

### permissions

Permission definitions for RBAC system.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| name | String(100) | Unique permission name (format: `resource:action`) |
| description | Text | Permission description |
| resource | String(50) | Resource name (e.g., "job", "user") |
| action | String(50) | Action name (e.g., "create", "read") |
| created_at | DateTime | Creation timestamp |

**Relationships:**
- Many-to-many with `roles` via `role_permission`

**Indexes:**
- `name` (unique)
- `resource`

### role_permission

Association table for Role-Permission many-to-many relationship.

| Column | Type | Description |
|--------|------|-------------|
| role_id | Integer | Foreign key to `roles.id` |
| permission_id | Integer | Foreign key to `permissions.id` |

**Primary Key:** (role_id, permission_id)

### user_role

Association table for User-Role many-to-many relationship.

| Column | Type | Description |
|--------|------|-------------|
| user_id | Integer | Foreign key to `users.id` |
| role_id | Integer | Foreign key to `roles.id` |

**Primary Key:** (user_id, role_id)

## Job Management Tables

### scraping_jobs

Scraping job definitions and schedules.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| name | String(255) | Job name |
| description | Text | Job description (optional) |
| scraper_type | Enum | Scraper type (reggora, fannie_mae, housingwire) |
| status | Enum | Job status (pending, running, paused, completed, failed, cancelled) |
| schedule_type | Enum | Schedule type (manual, interval, daily, hourly, weekly) |
| schedule_config | JSON | Schedule configuration (e.g., `{"minutes": 60}`) |
| config | JSON | Scraper-specific configuration |
| user_id | Integer | Foreign key to `users.id` |
| created_at | DateTime | Creation timestamp |
| updated_at | DateTime | Last update timestamp |
| last_run_at | DateTime | Last execution timestamp |
| next_run_at | DateTime | Next scheduled execution |
| is_active | Boolean | Job active status |

**Relationships:**
- Many-to-one with `users`
- One-to-many with `scraping_task_runs`
- One-to-one with `scraper_cursor_state`

**Indexes:**
- `status`
- `user_id`

### scraping_task_runs

Individual job execution logs.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| job_id | Integer | Foreign key to `scraping_jobs.id` |
| status | Enum | Run status (running, completed, failed) |
| started_at | DateTime | Execution start time |
| completed_at | DateTime | Execution completion time |
| items_scraped | Integer | Number of items successfully scraped |
| items_failed | Integer | Number of items that failed |
| logs | JSON | Execution logs (array of log entries) |
| error_message | Text | Error message if failed |

**Relationships:**
- Many-to-one with `scraping_jobs`

**Indexes:**
- `job_id`
- `status`

### scraper_cursor_state

Resume state for interrupted scrapes.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| job_id | Integer | Foreign key to `scraping_jobs.id` (unique) |
| last_url | String(1000) | Last successfully scraped URL |
| last_position | Integer | Last position in URL list |
| total_items | Integer | Total number of items to scrape |
| completed_items | Integer | Number of completed items |
| failed_items | Integer | Number of failed items |
| progress_data | JSON | Additional progress information |

**Relationships:**
- One-to-one with `scraping_jobs`

**Indexes:**
- `job_id` (unique)

## Scraper-Specific Tables

### Reggora Tables

#### reggora_resources

Main table for Reggora resources/articles.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| url | String(500) | Unique resource URL |
| title | String(500) | Resource title |
| content | Text | Full content |
| excerpt | Text | Content excerpt |
| author | String(200) | Author name |
| publication_date | DateTime | Publication date |
| last_modified | DateTime | Last modification date |
| category | String(100) | Category (resource, blog, case_study) |
| tags | JSON | Array of tags |
| meta_description | Text | Meta description |
| meta_keywords | Text | Meta keywords |
| word_count | Integer | Word count |
| scraped_at | DateTime | Scraping timestamp |
| is_active | Boolean | Active status |
| created_at | DateTime | Creation timestamp |
| updated_at | DateTime | Last update timestamp |

**Relationships:**
- One-to-many with `reggora_images`
- One-to-many with `reggora_links`

**Indexes:**
- `url` (unique)
- `category`
- `scraped_at`

#### reggora_images

Images related to Reggora resources.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| resource_id | Integer | Foreign key to `reggora_resources.id` |
| url | String(1000) | Image URL |
| alt_text | String(500) | Alt text |
| caption | Text | Image caption |
| file_size | Integer | File size in bytes |
| width | Integer | Image width |
| height | Integer | Image height |
| scraped_at | DateTime | Scraping timestamp |

**Relationships:**
- Many-to-one with `reggora_resources`

**Indexes:**
- `resource_id`

#### reggora_links

Links related to Reggora resources.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| resource_id | Integer | Foreign key to `reggora_resources.id` |
| url | String(1000) | Link URL |
| text | String(500) | Link text |
| is_internal | Boolean | Internal link flag |
| is_external | Boolean | External link flag |
| scraped_at | DateTime | Scraping timestamp |

**Relationships:**
- Many-to-one with `reggora_resources`

**Indexes:**
- `resource_id`

#### reggora_sitemap_urls

Sitemap URL cache for Reggora.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| sitemap_url | Text | Sitemap URL |
| page_url | String(500) | Unique page URL |
| last_modified | DateTime | Last modified date |
| change_frequency | String(20) | Change frequency |
| priority | DECIMAL(3,2) | Priority value |
| discovered_at | DateTime | Discovery timestamp |

**Indexes:**
- `page_url` (unique)
- `sitemap_url`

### Fannie Mae Tables

#### fannie_mae_pages

Main table for Fannie Mae pages.

| Column | Type | Description |
|--------|------|-------------|
| id | String(UUID) | Primary key (UUID) |
| url | String(1000) | Unique page URL |
| title | String(500) | Page title |
| content | Text | Full content |
| useful_content | Text | Extracted useful content |
| page_type | String(100) | Page type |
| section | String(100) | Section name |
| author | String(200) | Author name |
| publish_date | DateTime | Publication date |
| category | String(100) | Category |
| tags | JSON | Array of tags |
| local_file_path | String(1000) | Local file path (for binary files) |
| file_type | String(50) | File type (for binary files) |
| scraped_at | DateTime | Scraping timestamp |
| created_at | DateTime | Creation timestamp |
| updated_at | DateTime | Last update timestamp |

**Relationships:**
- One-to-many with `fannie_mae_page_links`
- One-to-many with `fannie_mae_page_images`
- One-to-many with `fannie_mae_page_documents`

**Indexes:**
- `url` (unique)
- `page_type`
- `scraped_at`

#### fannie_mae_page_links

Links on Fannie Mae pages.

| Column | Type | Description |
|--------|------|-------------|
| id | String(UUID) | Primary key (UUID) |
| source_page_id | String(UUID) | Foreign key to `fannie_mae_pages.id` |
| target_url | String(1000) | Target URL |
| link_text | String(500) | Link text |
| link_type | String(50) | Link type (internal, external) |

**Relationships:**
- Many-to-one with `fannie_mae_pages`

**Indexes:**
- `source_page_id`

#### fannie_mae_page_images

Images on Fannie Mae pages.

| Column | Type | Description |
|--------|------|-------------|
| id | String(UUID) | Primary key (UUID) |
| page_id | String(UUID) | Foreign key to `fannie_mae_pages.id` |
| image_url | String(1000) | Image URL |
| alt_text | String(500) | Alt text |
| width | Integer | Image width |
| height | Integer | Image height |

**Relationships:**
- Many-to-one with `fannie_mae_pages`

**Indexes:**
- `page_id`

#### fannie_mae_page_documents

Documents on Fannie Mae pages.

| Column | Type | Description |
|--------|------|-------------|
| id | String(UUID) | Primary key (UUID) |
| page_id | String(UUID) | Foreign key to `fannie_mae_pages.id` |
| document_url | String(1000) | Document URL |
| document_type | String(50) | Document type |
| local_file_path | String(1000) | Local file path |
| file_size | Integer | File size in bytes |

**Relationships:**
- Many-to-one with `fannie_mae_pages`

**Indexes:**
- `page_id`

#### fannie_mae_sitemap_urls

Sitemap URL cache for Fannie Mae.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| sitemap_url | Text | Sitemap URL |
| page_url | String(500) | Unique page URL |
| last_modified | DateTime | Last modified date |
| change_frequency | String(20) | Change frequency |
| priority | DECIMAL(3,2) | Priority value |
| discovered_at | DateTime | Discovery timestamp |

**Indexes:**
- `page_url` (unique)
- `sitemap_url`

### HousingWire Tables

#### housingwire_articles

Main table for HousingWire articles.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| url | String(1000) | Unique article URL |
| title | String(500) | Article title |
| content | Text | Full content |
| summary | Text | Article summary |
| author | String(200) | Author name |
| published_date | Date | Publication date |
| category | String(100) | Primary category |
| author_link | String(1000) | Author profile link |
| author_bio | Text | Author biography |
| author_image_url | String(1000) | Author image URL |
| primary_category | String(100) | Primary category |
| secondary_categories | JSON | Array of secondary categories |
| article_metadata | JSON | Additional metadata |
| scraped_at | DateTime | Scraping timestamp |
| created_at | DateTime | Creation timestamp |
| updated_at | DateTime | Last update timestamp |

**Relationships:**
- Many-to-many with `housingwire_tags` via `housingwire_article_tags`
- Many-to-one with `housingwire_categories`

**Indexes:**
- `url` (unique)
- `category`
- `scraped_at`

#### housingwire_tags

Article tags.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| name | String(100) | Unique tag name |
| created_at | DateTime | Creation timestamp |

**Relationships:**
- Many-to-many with `housingwire_articles` via `housingwire_article_tags`

**Indexes:**
- `name` (unique)

#### housingwire_categories

Article categories.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| name | String(100) | Unique category name |
| slug | String(100) | Category slug |
| description | Text | Category description |
| created_at | DateTime | Creation timestamp |

**Relationships:**
- One-to-many with `housingwire_articles`

**Indexes:**
- `name` (unique)
- `slug` (unique)

#### housingwire_article_tags

Association table for Article-Tag many-to-many relationship.

| Column | Type | Description |
|--------|------|-------------|
| article_id | Integer | Foreign key to `housingwire_articles.id` |
| tag_id | Integer | Foreign key to `housingwire_tags.id` |

**Primary Key:** (article_id, tag_id)

#### housingwire_sitemap_urls

Sitemap URL cache for HousingWire.

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| sitemap_url | Text | Sitemap URL |
| page_url | String(500) | Unique page URL |
| last_modified | DateTime | Last modified date |
| change_frequency | String(20) | Change frequency |
| priority | DECIMAL(3,2) | Priority value |
| discovered_at | DateTime | Discovery timestamp |

**Indexes:**
- `page_url` (unique)
- `sitemap_url`

## Database Migrations

Database schema changes are managed using Alembic migrations located in `alembic/versions/`.

### Running Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

### Migration History

Key migrations:
- `001_initial_migration.py`: Initial schema
- `002_add_rbac_system.py`: RBAC tables
- `3d81df21d9f9_create_scraper_specific_tables.py`: Scraper-specific tables
- Additional migrations for schema updates

## Indexes and Performance

### Key Indexes

- **User lookups**: `users.email`, `users.username`
- **Job queries**: `scraping_jobs.status`, `scraping_jobs.user_id`
- **URL lookups**: All scraper tables have unique indexes on `url`
- **Scraping timestamps**: Indexes on `scraped_at` for time-based queries

### Query Optimization

- Connection pooling via SQLAlchemy
- Eager loading for relationships where needed
- Batch inserts for bulk operations
- Indexed foreign keys

## Data Integrity

### Constraints

- **Unique constraints**: URLs, emails, usernames
- **Foreign key constraints**: All relationships have proper foreign keys
- **Check constraints**: Enum values enforced at database level
- **Cascade deletes**: Related records deleted when parent is deleted

### Validation

- **Application level**: Pydantic schemas for input validation
- **Database level**: Column types, constraints, and foreign keys
- **Business logic**: Service layer validation







