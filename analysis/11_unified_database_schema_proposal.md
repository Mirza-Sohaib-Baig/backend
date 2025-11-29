# Unified Database Schema Proposal

## Executive Summary

This document proposes a unified database schema that consolidates all scraper data while maintaining scraper-specific flexibility. The schema preserves the current scraper-specific table approach while adding missing fields and enhancing data consistency across all scrapers.

## Design Principles

1. **Scraper-Specific Tables**: Maintain separate tables per scraper for flexibility
2. **Common Patterns**: Use consistent patterns across scrapers
3. **Extensibility**: Support future scrapers easily
4. **Data Integrity**: Foreign keys and constraints
5. **Performance**: Appropriate indexing
6. **Flexibility**: JSONB for flexible metadata

## Current Schema Analysis

### Unified Job Management (Already Implemented)

**Tables:**
- `scraping_jobs` - Job definitions
- `scraping_task_runs` - Task execution tracking
- `scraper_cursor_state` - Resume state

**Status:** ✅ Well-designed, no changes needed

### Scraper-Specific Tables

**Current Approach:** Each scraper maintains separate tables
- ✅ Allows scraper-specific fields
- ✅ Maintains data isolation
- ✅ Flexible for different data structures

**Recommendation:** Keep current approach, enhance with missing fields

## Proposed Schema Enhancements

### 1. Fannie Mae Schema Enhancements

#### Add Missing Fields to `fannie_mae_pages`

```sql
-- Migration script
ALTER TABLE fannie_mae_pages 
ADD COLUMN IF NOT EXISTS canonical_url TEXT,
ADD COLUMN IF NOT EXISTS robots_meta TEXT,
ADD COLUMN IF NOT EXISTS local_file_path TEXT,
ADD COLUMN IF NOT EXISTS file_type VARCHAR(20),
ADD COLUMN IF NOT EXISTS modified_date TIMESTAMP WITH TIME ZONE,
ADD COLUMN IF NOT EXISTS language VARCHAR(10) DEFAULT 'en',
ADD COLUMN IF NOT EXISTS word_count INTEGER,
ADD COLUMN IF NOT EXISTS reading_time INTEGER,
ADD COLUMN IF NOT EXISTS social_media_links JSONB,
ADD COLUMN IF NOT EXISTS related_articles JSONB,
ADD COLUMN IF NOT EXISTS content_source VARCHAR(100),
ADD COLUMN IF NOT EXISTS target_audience VARCHAR(100),
ADD COLUMN IF NOT EXISTS content_format VARCHAR(50),
ADD COLUMN IF NOT EXISTS geographic_scope VARCHAR(100);

-- Add indexes
CREATE INDEX IF NOT EXISTS idx_fannie_mae_pages_canonical_url 
    ON fannie_mae_pages(canonical_url);
CREATE INDEX IF NOT EXISTS idx_fannie_mae_pages_word_count 
    ON fannie_mae_pages(word_count);
CREATE INDEX IF NOT EXISTS idx_fannie_mae_pages_related_articles 
    ON fannie_mae_pages USING GIN(related_articles);
```

#### Ensure All Related Tables Exist

**Verify/Create:**
- ✅ `fannie_mae_page_links`
- ✅ `fannie_mae_page_images`
- ✅ `fannie_mae_page_documents`
- ✅ `fannie_mae_news_articles`
- ✅ `fannie_mae_financial_data`
- ✅ `fannie_mae_products_services`
- ✅ `fannie_mae_contact_info`
- ✅ `fannie_mae_forms`
- ✅ `fannie_mae_downloaded_files` (ensure exists)
- ✅ `fannie_mae_scraping_sessions`
- ✅ `fannie_mae_scraping_errors`
- ✅ `fannie_mae_sitemap_urls`

### 2. HousingWire Schema Enhancements

#### Current Schema (Adequate)

**Tables:**
- ✅ `housingwire_articles` - Main articles
- ✅ `housingwire_tags` - Tags (many-to-many)
- ✅ `housingwire_article_tags` - Association
- ✅ `housingwire_categories` - Categories (unused)
- ✅ `housingwire_sitemap_urls` - Sitemap cache

**Optional Enhancement:**
```sql
-- Add metadata JSONB field for flexibility
ALTER TABLE housingwire_articles 
ADD COLUMN IF NOT EXISTS metadata JSONB;

-- Add index
CREATE INDEX IF NOT EXISTS idx_housingwire_articles_metadata 
    ON housingwire_articles USING GIN(metadata);
```

**Recommendation:** Current schema is adequate, optional metadata field for future extensibility.

### 3. Reggora Schema Enhancements

#### Current Schema (Adequate)

**Tables:**
- ✅ `reggora_resources` - Main resources
- ✅ `reggora_images` - Images
- ✅ `reggora_links` - Links
- ✅ `reggora_scraping_logs` - Logs
- ✅ `reggora_scraping_progress` - Progress tracking
- ✅ `reggora_scraping_sessions` - Sessions
- ✅ `reggora_sitemap_urls` - Sitemap cache

**Optional Enhancement:**
```sql
-- Add metadata JSONB field
ALTER TABLE reggora_resources 
ADD COLUMN IF NOT EXISTS metadata JSONB;

-- Consider normalizing tags (low priority)
-- Current JSON storage is acceptable
```

**Recommendation:** Current schema is adequate, optional metadata field for future extensibility.

## Unified Metadata Field Pattern

### Proposed: Add `metadata` JSONB to All Content Tables

**Rationale:**
- Flexible for scraper-specific data
- Easy to extend without schema changes
- Queryable with JSONB operators
- Maintains type safety for common fields

**Implementation:**
```sql
-- Add to all main content tables
ALTER TABLE fannie_mae_pages 
ADD COLUMN IF NOT EXISTS metadata JSONB;

ALTER TABLE housingwire_articles 
ADD COLUMN IF NOT EXISTS metadata JSONB;

ALTER TABLE reggora_resources 
ADD COLUMN IF NOT EXISTS metadata JSONB;

-- Add GIN indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_fannie_mae_pages_metadata 
    ON fannie_mae_pages USING GIN(metadata);
CREATE INDEX IF NOT EXISTS idx_housingwire_articles_metadata 
    ON housingwire_articles USING GIN(metadata);
CREATE INDEX IF NOT EXISTS idx_reggora_resources_metadata 
    ON reggora_resources USING GIN(metadata);
```

**Usage Example:**
```python
# Store scraper-specific metadata
metadata = {
    "social_media_links": {...},  # Fannie Mae
    "section_structure": {...},   # Reggora
    "custom_fields": {...},       # Any scraper
}

# Query with JSONB operators
SELECT * FROM fannie_mae_pages 
WHERE metadata->>'content_source' = 'Fannie Mae';
```

## Enhanced Progress Tracking (Optional)

### URL-Level Progress Tracking

**Proposed Tables:**
```sql
-- Optional: Add URL-level progress tracking
CREATE TABLE IF NOT EXISTS fannie_mae_url_progress (
    id SERIAL PRIMARY KEY,
    url VARCHAR(1000) UNIQUE NOT NULL,
    job_id INTEGER REFERENCES scraping_jobs(id),
    status VARCHAR(50) NOT NULL,  -- pending, in_progress, completed, failed
    attempt_count INTEGER DEFAULT 0,
    last_attempt TIMESTAMP WITH TIME ZONE,
    error_message TEXT,
    response_time INTEGER,  -- milliseconds
    page_id VARCHAR(36) REFERENCES fannie_mae_pages(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_fannie_mae_url_progress_url ON fannie_mae_url_progress(url);
CREATE INDEX idx_fannie_mae_url_progress_job_id ON fannie_mae_url_progress(job_id);
CREATE INDEX idx_fannie_mae_url_progress_status ON fannie_mae_url_progress(status);

-- Similar tables for other scrapers
```

**Benefits:**
- Detailed progress tracking
- Easy resume
- Error analysis
- Performance metrics

**Trade-off:**
- Additional storage
- More complex queries
- Current cursor-based approach is simpler

**Recommendation:** Optional enhancement, current cursor-based approach is adequate.

## Unified Error Tracking (Optional)

### Proposed Unified Error Table

```sql
-- Optional: Unified error tracking across all scrapers
CREATE TABLE IF NOT EXISTS scraping_errors (
    id SERIAL PRIMARY KEY,
    job_id INTEGER REFERENCES scraping_jobs(id),
    task_run_id INTEGER REFERENCES scraping_task_runs(id),
    scraper_type VARCHAR(50) NOT NULL,
    url TEXT NOT NULL,
    error_type VARCHAR(100),
    error_message TEXT,
    http_status_code INTEGER,
    attempt_count INTEGER DEFAULT 1,
    occurred_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_scraping_errors_job_id ON scraping_errors(job_id);
CREATE INDEX idx_scraping_errors_scraper_type ON scraping_errors(scraper_type);
CREATE INDEX idx_scraping_errors_error_type ON scraping_errors(error_type);
CREATE INDEX idx_scraping_errors_occurred_at ON scraping_errors(occurred_at);
```

**Benefits:**
- Unified error tracking
- Cross-scraper error analysis
- Better observability
- Centralized error monitoring

**Trade-off:**
- Additional table
- More complex error handling

**Recommendation:** Optional enhancement, current task run logs are adequate.

## Complete Schema Definition

### Unified Job Management Tables

```sql
-- Already implemented, no changes needed
-- scraping_jobs
-- scraping_task_runs
-- scraper_cursor_state
```

### Fannie Mae Tables (Enhanced)

```sql
-- Main content table (with all fields)
CREATE TABLE fannie_mae_pages (
    id VARCHAR(36) PRIMARY KEY,
    url VARCHAR(1000) UNIQUE NOT NULL,
    title TEXT,
    content TEXT,
    useful_content TEXT,
    page_type VARCHAR(50),
    section VARCHAR(100),
    scraped_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_modified TIMESTAMP WITH TIME ZONE,
    status_code INTEGER,
    content_length INTEGER,
    meta_description TEXT,
    meta_keywords TEXT,
    canonical_url TEXT,  -- ADDED
    robots_meta TEXT,  -- ADDED
    local_file_path TEXT,  -- ADDED
    file_type VARCHAR(20),  -- ADDED
    author TEXT,
    publish_date TIMESTAMP WITH TIME ZONE,
    modified_date TIMESTAMP WITH TIME ZONE,  -- ADDED
    category TEXT,
    tags JSONB,
    language VARCHAR(10) DEFAULT 'en',  -- ADDED
    word_count INTEGER,  -- ADDED
    reading_time INTEGER,  -- ADDED
    social_media_links JSONB,  -- ADDED
    related_articles JSONB,  -- ADDED
    content_source VARCHAR(100),  -- ADDED
    target_audience VARCHAR(100),  -- ADDED
    content_format VARCHAR(50),  -- ADDED
    geographic_scope VARCHAR(100),  -- ADDED
    metadata JSONB,  -- ADDED (flexible)
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- All related tables (already exist, verify)
-- fannie_mae_page_links
-- fannie_mae_page_images
-- fannie_mae_page_documents
-- fannie_mae_news_articles
-- fannie_mae_financial_data
-- fannie_mae_products_services
-- fannie_mae_contact_info
-- fannie_mae_forms
-- fannie_mae_downloaded_files
-- fannie_mae_scraping_sessions
-- fannie_mae_scraping_errors
-- fannie_mae_sitemap_urls
```

### HousingWire Tables (Current + Optional)

```sql
-- Main content table (current + optional metadata)
CREATE TABLE housingwire_articles (
    id SERIAL PRIMARY KEY,
    url VARCHAR(500) UNIQUE NOT NULL,
    title VARCHAR(500) NOT NULL,
    author VARCHAR(200),
    published_date DATE,
    category VARCHAR(100),
    content TEXT,
    summary TEXT,
    metadata JSONB,  -- ADDED (optional)
    scraped_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);

-- Tags (many-to-many - keep current structure)
-- housingwire_tags
-- housingwire_article_tags
-- housingwire_categories (unused, can remove)
-- housingwire_sitemap_urls
```

### Reggora Tables (Current + Optional)

```sql
-- Main content table (current + optional metadata)
CREATE TABLE reggora_resources (
    id SERIAL PRIMARY KEY,
    url VARCHAR(500) UNIQUE NOT NULL,
    title VARCHAR(500) NOT NULL,
    content TEXT,
    excerpt TEXT,
    author VARCHAR(200),
    publication_date TIMESTAMP WITH TIME ZONE,
    last_modified TIMESTAMP WITH TIME ZONE,
    category VARCHAR(100),
    tags JSONB,
    meta_description TEXT,
    meta_keywords TEXT,
    word_count INTEGER,
    metadata JSONB,  -- ADDED (optional)
    scraped_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- All related tables (already exist)
-- reggora_images
-- reggora_links
-- reggora_scraping_logs
-- reggora_scraping_progress
-- reggora_scraping_sessions
-- reggora_sitemap_urls
```

## Indexing Strategy

### Recommended Indexes for All Content Tables

```sql
-- Common indexes for all main content tables
CREATE INDEX idx_{scraper}_content_url ON {scraper}_content(url);
CREATE INDEX idx_{scraper}_content_scraped_at ON {scraper}_content(scraped_at);
CREATE INDEX idx_{scraper}_content_category ON {scraper}_content(category);
CREATE INDEX idx_{scraper}_content_publication_date ON {scraper}_content(publication_date);
CREATE INDEX idx_{scraper}_content_metadata ON {scraper}_content USING GIN(metadata);
CREATE INDEX idx_{scraper}_content_tags ON {scraper}_content USING GIN(tags);
```

### Sitemap Tables

```sql
-- Sitemap URL indexes
CREATE INDEX idx_{scraper}_sitemap_urls_page_url ON {scraper}_sitemap_urls(page_url);
CREATE INDEX idx_{scraper}_sitemap_urls_sitemap_url ON {scraper}_sitemap_urls(sitemap_url);
CREATE INDEX idx_{scraper}_sitemap_urls_discovered_at ON {scraper}_sitemap_urls(discovered_at);
```

### Job Management Tables

```sql
-- Job management indexes (already exist, verify)
CREATE INDEX idx_scraping_jobs_status ON scraping_jobs(status);
CREATE INDEX idx_scraping_jobs_scraper_type ON scraping_jobs(scraper_type);
CREATE INDEX idx_scraping_jobs_user_id ON scraping_jobs(user_id);
CREATE INDEX idx_scraping_task_runs_job_id ON scraping_task_runs(job_id);
CREATE INDEX idx_scraping_task_runs_status ON scraping_task_runs(status);
CREATE INDEX idx_scraper_cursor_state_job_id ON scraper_cursor_state(job_id);
```

## Data Migration Strategy

### Migration from Old Databases

#### Phase 1: Schema Migration

1. **Create new unified database**
2. **Create all tables** (job management + scraper-specific)
3. **Add missing fields** to existing tables
4. **Create indexes**

#### Phase 2: Data Migration

**Fannie Mae:**
```sql
-- Migrate pages
INSERT INTO fannie_mae_pages (
    id, url, title, content, useful_content, page_type, section,
    scraped_at, last_modified, status_code, content_length,
    meta_description, meta_keywords, canonical_url, robots_meta,
    local_file_path, file_type, author, publish_date, modified_date,
    category, tags, language, word_count, reading_time,
    social_media_links, related_articles, content_source,
    target_audience, content_format, geographic_scope
)
SELECT 
    id, url, title, content, useful_content, page_type, section,
    scraped_at, last_modified, status_code, content_length,
    meta_description, meta_keywords, canonical_url, robots_meta,
    local_file_path, file_type, author, publish_date, modified_date,
    category, tags, language, word_count, reading_time,
    social_media_links, related_articles, content_source,
    target_audience, content_format, geographic_scope
FROM old_fannie_mae.pages;

-- Migrate related tables (links, images, documents, etc.)
-- Similar INSERT statements for each related table
```

**HousingWire:**
```sql
-- Migrate articles
INSERT INTO housingwire_articles (
    url, title, author, published_date, category, content, summary
)
SELECT url, title, author, published_date, category, content, summary
FROM old_housingwire.articles;

-- Migrate tags and associations
-- Handle many-to-many relationship
```

**Reggora:**
```sql
-- Migrate resources
INSERT INTO reggora_resources (
    url, title, content, excerpt, author, publication_date,
    last_modified, category, tags, meta_description, meta_keywords, word_count
)
SELECT url, title, content, excerpt, author, publication_date,
    last_modified, category, tags, meta_description, meta_keywords, word_count
FROM old_reggora.resources;

-- Migrate related tables (images, links)
```

#### Phase 3: Validation

1. **Row count validation**: Verify all rows migrated
2. **Data integrity**: Check foreign keys
3. **Sample validation**: Spot-check data accuracy
4. **Performance testing**: Verify query performance

## Data Retention Policies

### Proposed Policies

**Content Data:**
- **Retention**: Indefinite (main data)
- **Archiving**: Optional after 2 years
- **Deletion**: Never (or on explicit request)

**Sitemap URLs:**
- **Retention**: Indefinite (reference data)
- **Cleanup**: Remove duplicates periodically
- **Deletion**: Never

**Progress Tracking:**
- **Retention**: 90 days (configurable)
- **Archiving**: Move to archive table after 90 days
- **Deletion**: After 1 year in archive

**Error Logs:**
- **Retention**: 30 days (configurable)
- **Aggregation**: Aggregate statistics for longer retention
- **Deletion**: After 30 days (keep aggregates)

**Task Runs:**
- **Retention**: 90 days (configurable)
- **Archiving**: Move to archive table after 90 days
- **Deletion**: After 1 year in archive

### Implementation

```sql
-- Cleanup function
CREATE OR REPLACE FUNCTION cleanup_old_data()
RETURNS void AS $$
BEGIN
    -- Clean old error logs (30 days)
    DELETE FROM scraping_errors 
    WHERE occurred_at < NOW() - INTERVAL '30 days';
    
    -- Archive old task runs (90 days)
    INSERT INTO scraping_task_runs_archive
    SELECT * FROM scraping_task_runs
    WHERE completed_at < NOW() - INTERVAL '90 days';
    
    DELETE FROM scraping_task_runs
    WHERE completed_at < NOW() - INTERVAL '90 days';
    
    -- Similar for other tables
END;
$$ LANGUAGE plpgsql;

-- Schedule cleanup (via cron or Celery)
-- Run daily: SELECT cleanup_old_data();
```

## Schema Validation Rules

### Data Integrity Constraints

1. **URL Uniqueness**: All content tables must have unique URLs
2. **Foreign Key Integrity**: All foreign keys must be valid
3. **Data Types**: Consistent data types across scrapers
4. **Required Fields**: url, title, scraped_at required
5. **Timestamps**: All tables should have created_at, updated_at

### Validation Queries

```sql
-- Check URL uniqueness
SELECT url, COUNT(*) 
FROM fannie_mae_pages 
GROUP BY url 
HAVING COUNT(*) > 1;

-- Check foreign key integrity
SELECT * FROM fannie_mae_page_links 
WHERE source_page_id NOT IN (SELECT id FROM fannie_mae_pages);

-- Check required fields
SELECT * FROM fannie_mae_pages 
WHERE url IS NULL OR title IS NULL OR scraped_at IS NULL;
```

## Performance Optimization

### Partitioning (Future Consideration)

**For Large Tables:**
```sql
-- Partition by scraped_at (if table grows very large)
CREATE TABLE fannie_mae_pages (
    ...
) PARTITION BY RANGE (scraped_at);

-- Create partitions
CREATE TABLE fannie_mae_pages_2024 PARTITION OF fannie_mae_pages
    FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');
```

**Recommendation:** Only if tables exceed 10M+ rows

### Query Optimization

**Common Query Patterns:**
- Filter by scraper type
- Filter by date range
- Filter by category
- Search in content/metadata

**Optimization:**
- Appropriate indexes (already defined)
- JSONB indexes for metadata queries
- GIN indexes for array fields
- Composite indexes for common filters

## Recommendations

### Immediate Actions

1. **Add Missing Fields to Fannie Mae**
   - Add all missing metadata fields
   - Ensure all related tables exist
   - Add appropriate indexes

2. **Add Metadata JSONB Fields**
   - Add to all content tables
   - Add GIN indexes
   - Document usage patterns

### Short-term Improvements

1. **Optional URL-Level Progress Tracking**
   - Add if detailed tracking needed
   - Consider performance impact
   - Current cursor-based approach is adequate

2. **Optional Unified Error Tracking**
   - Add if cross-scraper error analysis needed
   - Current task run logs are adequate

### Long-term Considerations

1. **Table Partitioning**
   - Consider if tables grow very large
   - Partition by date

2. **Data Archiving**
   - Implement archiving strategy
   - Move old data to archive tables

3. **Performance Monitoring**
   - Monitor query performance
   - Adjust indexes as needed
   - Optimize slow queries

## Conclusion

The current schema design with scraper-specific tables is sound. The main enhancements needed are:

1. **Add missing fields** to Fannie Mae pages table
2. **Add metadata JSONB fields** for flexibility
3. **Ensure all related tables exist**
4. **Add appropriate indexes**

Optional enhancements (URL-level progress, unified errors) can be added if needed, but current design is adequate for most use cases.

