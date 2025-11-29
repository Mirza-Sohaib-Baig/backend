# Database Schema Analysis & Unified Schema Proposal

## Executive Summary

This document analyzes the database schemas from all legacy scrapers and the new FastAPI implementation, identifies differences and missing fields, and proposes a unified schema that covers all extractable content across all scrapers while maintaining scraper-specific flexibility.

## Current Schema Analysis

### Old Fannie Mae Schema

#### Core Tables (15+ tables)

**Main Content:**
- `pages` - Main pages table with comprehensive metadata
  - 30+ fields including enhanced metadata
  - UUID primary key
  - JSONB for arrays and objects

**Related Data:**
- `page_links` - Links found on pages
- `page_images` - Images with dimensions
- `page_documents` - Downloadable documents
- `news_articles` - Extracted news articles
- `financial_data` - Financial data and reports
- `products_services` - Products/services information
- `contact_info` - Contact information
- `forms` - Form information

**Tracking:**
- `scraping_sessions` - Session tracking
- `scraping_errors` - Error logging
- `sitemap_urls` - Sitemap URL cache
- `downloaded_files` - File download tracking

**Key Features:**
- Comprehensive metadata (15+ fields)
- JSONB for flexible data storage
- UUID primary keys
- Extensive indexing
- Database views for common queries

### Old HousingWire Schema

#### Core Tables (3 main tables)

**Main Content:**
- `articles` - Main articles table
  - Basic fields: url, title, author, published_date, category, content, summary
  - Integer primary key
  - Many-to-many with tags

**Related Data:**
- `tags` - Tags table
- `article_tags` - Association table (many-to-many)
- `categories` - Categories table (defined but unused)

**Key Features:**
- Normalized tag structure
- Simple article model
- Date-based indexing

### Old Reggora Schema

#### Core Tables (6 main tables)

**Main Content:**
- `resources` - Main resources table
  - Fields: url, title, content, excerpt, author, publication_date, category, tags (JSON)
  - Integer primary key
  - One-to-many with images and links

**Related Data:**
- `images` - Images related to resources
- `links` - Links related to resources

**Tracking:**
- `scraping_logs` - General scraping logs
- `scraping_progress` - URL-level progress tracking
- `scraping_sessions` - Session management

**Key Features:**
- Tags stored as JSON string (denormalized)
- Comprehensive progress tracking
- Session-based management

### New FastAPI Schema

#### Unified Job Management

**Job Tables:**
- `scraping_jobs` - Job definitions
- `scraping_task_runs` - Task execution tracking
- `scraper_cursor_state` - Resume state

#### Scraper-Specific Tables

**Fannie Mae:**
- `fannie_mae_pages` - Main pages (similar to old, but simplified)
- `fannie_mae_page_links` - Links
- `fannie_mae_page_images` - Images
- `fannie_mae_page_documents` - Documents
- `fannie_mae_news_articles` - News articles
- `fannie_mae_financial_data` - Financial data
- `fannie_mae_products_services` - Products/services
- `fannie_mae_contact_info` - Contact info
- `fannie_mae_forms` - Forms
- `fannie_mae_downloaded_files` - File tracking
- `fannie_mae_scraping_sessions` - Sessions
- `fannie_mae_scraping_errors` - Errors
- `fannie_mae_sitemap_urls` - Sitemap cache

**HousingWire:**
- `housingwire_articles` - Main articles
- `housingwire_tags` - Tags
- `housingwire_article_tags` - Association table
- `housingwire_categories` - Categories (unused)
- `housingwire_sitemap_urls` - Sitemap cache

**Reggora:**
- `reggora_resources` - Main resources
- `reggora_images` - Images
- `reggora_links` - Links
- `reggora_scraping_logs` - Logs
- `reggora_scraping_progress` - Progress tracking
- `reggora_scraping_sessions` - Sessions
- `reggora_sitemap_urls` - Sitemap cache

**Key Design Decision:**
- Each scraper maintains separate tables
- No unified `scraped_data` table
- Allows scraper-specific fields
- Maintains data isolation

## Schema Comparison

### Field Mapping

#### Common Fields Across All Scrapers

| Field | Old Fannie Mae | Old HousingWire | Old Reggora | New Fannie Mae | New HousingWire | New Reggora |
|-------|---------------|-----------------|-------------|----------------|-----------------|-------------|
| url | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| title | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| content | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| author | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| publication_date | ✅ (publish_date) | ✅ | ✅ | ✅ (publish_date) | ✅ | ✅ |
| category | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| tags | ✅ (array) | ✅ (M2M) | ✅ (JSON) | ✅ (JSON) | ✅ (JSON) | ✅ (JSON) |
| excerpt/summary | ✅ (excerpt) | ✅ (summary) | ✅ (excerpt) | ⚠️ (excerpt) | ✅ (summary) | ✅ (excerpt) |

#### Fannie Mae Specific Fields

| Field | Old | New | Status |
|-------|-----|-----|--------|
| useful_content | ✅ | ✅ | ✅ Present |
| page_type | ✅ | ✅ | ✅ Present |
| section | ✅ | ✅ | ✅ Present |
| meta_description | ✅ | ✅ | ✅ Present |
| meta_keywords | ✅ | ✅ | ✅ Present |
| canonical_url | ✅ | ❌ | ❌ Missing |
| robots_meta | ✅ | ❌ | ❌ Missing |
| local_file_path | ✅ | ❌ | ❌ Missing |
| file_type | ✅ | ❌ | ❌ Missing |
| modified_date | ✅ | ❌ | ❌ Missing |
| language | ✅ | ❌ | ❌ Missing |
| word_count | ✅ | ❌ | ❌ Missing |
| reading_time | ✅ | ❌ | ❌ Missing |
| social_media_links | ✅ | ❌ | ❌ Missing |
| related_articles | ✅ | ❌ | ❌ Missing |
| content_source | ✅ | ❌ | ❌ Missing |
| target_audience | ✅ | ❌ | ❌ Missing |
| content_format | ✅ | ❌ | ❌ Missing |
| geographic_scope | ✅ | ❌ | ❌ Missing |

### Missing Tables in New Implementation

#### Fannie Mae
- All tables exist but with missing fields (see above)

#### HousingWire
- All tables exist

#### Reggora
- All tables exist

### Missing Relationships

#### Old vs New
- **Fannie Mae**: All relationships preserved
- **HousingWire**: Tag many-to-many preserved
- **Reggora**: Image/link relationships preserved

## Unified Schema Proposal

### Design Principles

1. **Scraper-Specific Tables**: Maintain separate tables per scraper for flexibility
2. **Common Patterns**: Use consistent patterns across scrapers
3. **Extensibility**: Support future scrapers easily
4. **Data Integrity**: Foreign keys and constraints
5. **Performance**: Appropriate indexing
6. **Flexibility**: JSONB for flexible metadata

### Proposed Schema Structure

#### 1. Unified Job Management (Already Implemented)
```sql
-- Already exists and is good
scraping_jobs
scraping_task_runs
scraper_cursor_state
```

#### 2. Scraper-Specific Content Tables

**Pattern for All Scrapers:**
```sql
-- Main content table (per scraper)
{scraper}_content (
    id PRIMARY KEY,
    url UNIQUE,
    title,
    content,
    useful_content,  -- Extracted text (if applicable)
    excerpt/summary,
    author,
    publication_date,
    modified_date,   -- Add if missing
    category,
    tags JSONB,      -- Normalize if needed
    metadata JSONB,  -- Flexible scraper-specific data
    scraped_at,
    created_at,
    updated_at
)

-- Related data tables (per scraper)
{scraper}_images
{scraper}_links
{scraper}_documents  -- If applicable
```

#### 3. Enhanced Fannie Mae Schema

**Add Missing Fields to `fannie_mae_pages`:**
```sql
ALTER TABLE fannie_mae_pages ADD COLUMN IF NOT EXISTS
    canonical_url TEXT,
    robots_meta TEXT,
    local_file_path TEXT,
    file_type VARCHAR(20),
    modified_date TIMESTAMP WITH TIME ZONE,
    language VARCHAR(10) DEFAULT 'en',
    word_count INTEGER,
    reading_time INTEGER,
    social_media_links JSONB,
    related_articles JSONB,
    content_source VARCHAR(100),
    target_audience VARCHAR(100),
    content_format VARCHAR(50),
    geographic_scope VARCHAR(100);
```

**Ensure All Related Tables Exist:**
- ✅ page_links
- ✅ page_images
- ✅ page_documents
- ✅ news_articles
- ✅ financial_data
- ✅ products_services
- ✅ contact_info
- ✅ forms
- ✅ downloaded_files

#### 4. Enhanced HousingWire Schema

**Current schema is adequate, but consider:**
- Keep tag many-to-many (better than JSON)
- Use categories table if needed
- Add metadata JSONB field for flexibility

#### 5. Enhanced Reggora Schema

**Current schema is adequate, but consider:**
- Normalize tags (create tags table)
- Add metadata JSONB field
- Keep section-based content structure

### Unified Metadata Field Pattern

**Proposed: Add `metadata` JSONB field to all main content tables**

```sql
-- Example for all scrapers
ALTER TABLE {scraper}_content ADD COLUMN metadata JSONB;

-- Store scraper-specific metadata
-- Fannie Mae: social_media_links, related_articles, etc.
-- HousingWire: custom fields
-- Reggora: section structure, etc.
```

**Benefits:**
- Flexible for scraper-specific data
- Easy to extend
- Queryable with JSONB operators
- Maintains type safety for common fields

### Sitemap Caching Pattern

**Current Pattern (Good):**
```sql
-- Per-scraper sitemap tables
{scraper}_sitemap_urls (
    id,
    sitemap_url,
    page_url UNIQUE,
    last_modified,
    change_frequency,
    priority,
    discovered_at
)
```

**Recommendation:** Keep current pattern (works well)

### Progress Tracking Pattern

**Current Pattern:**
- Job-level: `scraper_cursor_state` (new)
- Session-level: `{scraper}_scraping_sessions` (old pattern, some scrapers)

**Proposed Unified Pattern:**
```sql
-- Keep job-level cursor state (new)
scraper_cursor_state

-- Add URL-level progress (optional, for detailed tracking)
{scraper}_url_progress (
    id,
    url UNIQUE,
    job_id FK,
    status,  -- pending, in_progress, completed, failed
    attempt_count,
    last_attempt,
    error_message,
    response_time,
    content_id FK,  -- Link to scraped content
    created_at,
    updated_at
)
```

**Benefits:**
- Detailed progress tracking
- Easy resume
- Error analysis
- Performance metrics

### Error Tracking Pattern

**Current Pattern:**
- Job-level: `scraping_task_runs.logs` (JSON)
- Scraper-level: `{scraper}_scraping_errors` (Fannie Mae old)

**Proposed Unified Pattern:**
```sql
-- Keep task run logs (good for job-level)
scraping_task_runs.logs JSONB

-- Add unified error tracking (optional)
scraping_errors (
    id,
    job_id FK,
    task_run_id FK,
    scraper_type,
    url,
    error_type,
    error_message,
    http_status_code,
    attempt_count,
    occurred_at
)
```

**Benefits:**
- Unified error tracking
- Cross-scraper error analysis
- Better observability

## Migration Strategy

### Phase 1: Add Missing Fields

**Fannie Mae:**
1. Add missing metadata fields to `fannie_mae_pages`
2. Ensure all related tables exist
3. Add indexes for new fields

**HousingWire:**
1. Add metadata JSONB field (optional)
2. Keep current structure (adequate)

**Reggora:**
1. Add metadata JSONB field (optional)
2. Consider normalizing tags (low priority)

### Phase 2: Enhance Progress Tracking

1. Add URL-level progress tables (optional)
2. Enhance cursor state with more details
3. Add unified error tracking

### Phase 3: Data Migration (If Needed)

**If migrating from old databases:**
1. Map old schema to new schema
2. Migrate data preserving relationships
3. Validate data integrity
4. Update foreign keys

## Indexing Strategy

### Recommended Indexes

**All Main Content Tables:**
```sql
CREATE INDEX idx_{scraper}_content_url ON {scraper}_content(url);
CREATE INDEX idx_{scraper}_content_scraped_at ON {scraper}_content(scraped_at);
CREATE INDEX idx_{scraper}_content_category ON {scraper}_content(category);
CREATE INDEX idx_{scraper}_content_publication_date ON {scraper}_content(publication_date);
CREATE INDEX idx_{scraper}_content_metadata ON {scraper}_content USING GIN(metadata);
CREATE INDEX idx_{scraper}_content_tags ON {scraper}_content USING GIN(tags);
```

**Sitemap Tables:**
```sql
CREATE INDEX idx_{scraper}_sitemap_urls_page_url ON {scraper}_sitemap_urls(page_url);
CREATE INDEX idx_{scraper}_sitemap_urls_sitemap_url ON {scraper}_sitemap_urls(sitemap_url);
```

**Progress Tables:**
```sql
CREATE INDEX idx_{scraper}_url_progress_url ON {scraper}_url_progress(url);
CREATE INDEX idx_{scraper}_url_progress_job_id ON {scraper}_url_progress(job_id);
CREATE INDEX idx_{scraper}_url_progress_status ON {scraper}_url_progress(status);
```

## Data Retention Policies

### Proposed Policies

**Content Data:**
- Keep indefinitely (main data)
- Archive old data if needed

**Sitemap URLs:**
- Keep indefinitely (reference data)
- Clean up duplicates periodically

**Progress Tracking:**
- Keep for 90 days (configurable)
- Archive older data

**Error Logs:**
- Keep for 30 days (configurable)
- Aggregate statistics for longer retention

**Task Runs:**
- Keep for 90 days (configurable)
- Archive older runs

## Schema Validation

### Validation Rules

1. **URL Uniqueness**: All content tables must have unique URLs
2. **Foreign Key Integrity**: All foreign keys must be valid
3. **Data Types**: Consistent data types across scrapers
4. **Required Fields**: url, title, scraped_at required
5. **Timestamps**: All tables should have created_at, updated_at

## Recommendations

### Immediate Actions
1. Add missing fields to `fannie_mae_pages`
2. Ensure all Fannie Mae related tables exist
3. Add metadata JSONB fields to all content tables

### Short-term Improvements
1. Add URL-level progress tracking (optional)
2. Add unified error tracking
3. Enhance indexing strategy

### Long-term Considerations
1. Consider normalizing tags (if needed)
2. Implement data retention policies
3. Add archiving strategy
4. Consider partitioning for large tables

## Conclusion

The current new FastAPI schema is well-designed with scraper-specific tables. The main gaps are:
1. Missing metadata fields in Fannie Mae
2. Optional URL-level progress tracking
3. Optional unified error tracking

The proposed enhancements maintain the current architecture while adding missing functionality and improving observability.

