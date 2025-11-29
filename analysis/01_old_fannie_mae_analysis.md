# Fannie Mae Scraper - Legacy Implementation Analysis

## Executive Summary

The legacy Fannie Mae scraper is a comprehensive async/await-based web scraper built with Python, aiohttp, and BeautifulSoup. It features sophisticated error handling, file downloading capabilities, and extensive metadata extraction. The scraper uses a dedicated PostgreSQL database with 15+ tables to store scraped content and tracking information.

## Architecture Overview

### Technology Stack
- **Language**: Python 3
- **Async Framework**: asyncio + aiohttp
- **HTML Parsing**: BeautifulSoup
- **Database**: PostgreSQL with asyncpg
- **Configuration**: Environment variables via config_loader.py

### Key Design Patterns
- Async context manager pattern (`__aenter__`, `__aexit__`)
- Connection pooling (asyncpg pool)
- Semaphore-based concurrency control
- Session-based scraping tracking
- Comprehensive error logging

## Complete Flow Analysis

### 1. Initialization Flow

```
main() → ConfigLoader.load_config() → ScrapingConfig → FannieMaeScraper.__init__()
  → FannieMaeScraper.__aenter__() → initialize()
    → Create aiohttp.ClientSession
    → Create asyncpg connection pool
    → start_scraping_session() → Create DB session record
```

**Key Components:**
- `ScrapingConfig`: Dataclass with default values (max_concurrent_requests=5, request_delay=2.0s, timeout=30s, max_retries=3)
- HTTP session with comprehensive headers to mimic real browser
- Database pool with min_size=5, max_size=20
- Session tracking via `scraping_sessions` table

### 2. Sitemap Indexing Flow

```
scrape_sitemap() → fetch_sitemap_urls()
  → Fetch main sitemap.xml
    → Parse XML with ElementTree
    → Extract sitemap index files
    → Extract individual URLs from main sitemap
  → For each sitemap file:
    → Fetch sitemap
    → Parse and extract URLs
    → Store in all_urls list
  → Return unique URLs
```

**Features:**
- Handles sitemap index (multiple sitemap files)
- Extracts lastmod, changefreq, priority metadata
- Stores URLs in `sitemap_urls` table
- Removes duplicates before returning

**Code Location**: `scraper.py:239-328`

### 3. URL Scraping Flow

```
scrape_url(url)
  → should_skip_url() - Check problematic patterns
  → is_url_already_scraped() - Check DB cache
  → fetch_page() - HTTP request with retry logic
    → Exponential backoff for 403 errors
    → Handle DNS errors
    → Handle timeouts
  → extract_page_info() - Parse HTML
    → Extract title, meta tags
    → Extract useful content
    → Extract metadata (author, dates, tags)
    → Extract links, images, documents
    → Extract contact info, forms, news articles
    → Extract financial data, products/services
  → download_file() - If downloadable
    → Check if already downloaded
    → Download to local filesystem
    → Record in downloaded_files table
  → save_page_data() - Save to database
    → Insert/update pages table
    → Save related data (links, images, documents, etc.)
```

**Key Features:**
- URL filtering for known problematic patterns
- Duplicate detection via database
- Binary file detection and handling
- Comprehensive content extraction
- File download with deduplication

**Code Location**: `scraper.py:1643-1710`

### 4. Content Extraction Flow

```
extract_page_info(url, content)
  → Parse HTML with BeautifulSoup
  → determine_page_type() - Classify page
  → determine_section() - Identify website section
  → extract_useful_content() - Clean HTML to text
  → extract_comprehensive_metadata() - Extract all metadata
  → extract_links() - All links on page
  → extract_images() - All images
  → extract_documents() - Downloadable files
  → extract_contact_info() - Phone/email extraction
  → extract_forms() - Form field extraction
  → extract_news_articles() - News content
  → extract_financial_data() - Financial tables
  → extract_products_services() - Product info
  → calculate_content_metrics() - Word count, reading time
```

**Content Extraction Details:**
- Removes script, style, nav, header, footer, aside elements
- Tries multiple content selectors (main, .main-content, article, etc.)
- Cleans text by removing navigation items, copyright notices
- Extracts metadata from meta tags and HTML elements
- Uses regex patterns for contact information

**Code Location**: `scraper.py:916-1301`

### 5. Error Handling Flow

```
fetch_page(url)
  → For each retry attempt:
    → Try HTTP request
    → If 403: Exponential backoff (2^attempt seconds)
    → If timeout: Wait and retry
    → If DNS error: Log and retry
    → If other error: Log and retry
  → If all retries fail:
    → log_error() - Save to scraping_errors table
    → Return None
```

**Error Types Handled:**
- HTTP 403 (Forbidden) - Special exponential backoff
- Timeout errors
- DNS resolution failures
- Connection errors
- Parse errors

**Code Location**: `scraper.py:330-466`

### 6. File Download Flow

```
download_file(url)
  → is_downloadable_file() - Check URL patterns
  → get_file_type() - Determine file type
  → get_download_path() - Generate local path
  → Check if already downloaded (is_file_already_downloaded)
  → If not downloaded:
    → Create directory structure
    → Download file with aiohttp
    → Save to local filesystem
    → record_downloaded_file() - Save metadata to DB
```

**File Types Supported:**
- PDF, DOC, DOCX, XLS, XLSX, PPT, PPTX, TXT, CSV
- Organized by type in subdirectories (pdf/, document/, excel/, etc.)

**Code Location**: `scraper.py:566-595, 1314-1364`

## Database Schema Analysis

### Core Tables

#### 1. `pages` (Main Content Table)
- **Primary Key**: id (UUID)
- **Unique Constraint**: url
- **Key Fields**:
  - url, title, content, useful_content
  - page_type, section
  - scraped_at, last_modified, status_code
  - meta_description, meta_keywords, canonical_url
  - local_file_path, file_type
  - **Enhanced metadata**: author, publish_date, modified_date, category, tags[], language, word_count, reading_time, social_media_links (JSONB), related_articles[], content_rating, content_source, content_license, geographic_scope, target_audience, content_format

#### 2. `page_links`
- Links found on pages
- Fields: source_page_id, target_url, link_text, link_type, anchor_text, rel_attributes

#### 3. `page_images`
- Images found on pages
- Fields: page_id, image_url, alt_text, title, width, height, file_size, file_type

#### 4. `page_documents`
- Downloadable documents
- Fields: page_id, document_url, document_name, file_type, file_size, download_path

#### 5. `news_articles`
- Extracted news articles
- Fields: page_id, headline, summary, author, publish_date, article_type, tags[], featured_image_url

#### 6. `financial_data`
- Financial data and reports
- Fields: page_id, data_type, report_period, data_category, file_url, file_type, data_points (JSONB)

#### 7. `products_services`
- Product/service information
- Fields: page_id, name, description, category, target_audience, features[], pricing_info, availability_status

#### 8. `contact_info`
- Contact information
- Fields: page_id, contact_type, contact_value, department, purpose

#### 9. `forms`
- Form information
- Fields: page_id, form_name, form_action, form_method, form_fields (JSONB), purpose

#### 10. `scraping_sessions`
- Session tracking
- Fields: id, session_name, start_time, end_time, total_pages, successful_pages, failed_pages, status, error_log

#### 11. `scraping_errors`
- Error logging
- Fields: id, session_id, url, error_type, error_message, http_status_code, occurred_at

#### 12. `sitemap_urls`
- Sitemap URL cache
- Fields: id, sitemap_url, page_url, last_modified, change_frequency, priority, discovered_at

#### 13. `downloaded_files`
- File download tracking
- Fields: id, original_url (UNIQUE), local_file_path, file_type, file_size, download_date, last_accessed, download_successful

### Indexes
- Comprehensive indexing on url, page_type, section, scraped_at, created_at
- GIN indexes on JSONB arrays (tags, related_articles)
- Indexes on foreign keys and frequently queried fields

### Views
- `recent_pages` - Pages scraped in last 7 days
- `page_statistics` - Statistics by page_type and section
- `news_summary` - News articles summary

### Functions
- `update_updated_at_column()` - Trigger function for auto-updating timestamps
- `get_filtered_pages()` - Filter pages by various criteria
- `clean_old_data()` - Maintenance function for old data cleanup

## Unique Behaviors & Special Cases

### 1. Problematic URL Filtering
The scraper maintains a hardcoded list of problematic URL patterns and external domains that should be skipped:
- Specific PDF paths that return 403
- External domains with DNS issues (duvalidationcenter.com)
- **Location**: `scraper.py:71-99`

### 2. 403 Error Handling
Special exponential backoff for 403 errors:
- Tracks last 403 URL
- Uses exponential backoff: delay * (2^attempt)
- Regular delays for other errors
- **Location**: `scraper.py:331-420`

### 3. Binary File Detection
Detects binary files before attempting HTML parsing:
- Checks file extensions (.pdf, .doc, etc.)
- Checks URL path patterns (/pdf/, /document/, /media/document/)
- Returns placeholder content for binary files
- **Location**: `scraper.py:497-548`

### 4. Content Cleaning
Sophisticated content cleaning:
- Removes navigation items
- Filters out copyright notices
- Skips very short lines (< 10 chars)
- Removes common non-content elements
- **Location**: `scraper.py:596-653`

### 5. Metadata Extraction
Comprehensive metadata extraction with multiple fallback selectors:
- Author: 7 different selectors
- Dates: 12+ selectors including regex patterns
- Category: 6 selectors
- Tags: Multiple selectors with comma-splitting
- **Location**: `scraper.py:655-900`

### 6. Session Management
Each scraping run creates a session:
- Tracks total, successful, and failed pages
- Records start/end times
- Stores error logs
- **Location**: `scraper.py:184-215`

## Configuration Management

### Environment Variables (via config_loader.py)
- Database: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
- Scraping: SCRAPER_BASE_URL, SCRAPER_MAX_CONCURRENT_REQUESTS, SCRAPER_REQUEST_DELAY, SCRAPER_TIMEOUT, SCRAPER_MAX_RETRIES, SCRAPER_MAX_PAGES_PER_SESSION
- Rate limiting: RATE_LIMIT_ENABLED, RATE_LIMIT_REQUESTS_PER_MINUTE, RATE_LIMIT_BURST_SIZE
- Data processing: EXTRACT_IMAGES, EXTRACT_DOCUMENTS, EXTRACT_FORMS, etc.
- Security: VERIFY_SSL, SSL_CONTEXT, custom headers
- Monitoring: HEALTH_CHECK_INTERVAL, MAX_FAILURE_RATE, ALERT_ON_HIGH_FAILURE_RATE
- Data retention: KEEP_SCRAPING_LOGS_DAYS, KEEP_ERROR_LOGS_DAYS, ARCHIVE_OLD_DATA

### Default Configuration
```python
ScrapingConfig(
    base_url="https://www.fanniemae.com",
    max_concurrent_requests=5,
    request_delay=2.0,
    timeout=30,
    max_retries=3,
    max_pages_per_session=1000,
    download_files=True,
    downloads_dir="downloads"
)
```

## Error Handling & Retry Logic

### Retry Strategy
- **Max Retries**: 3 attempts (configurable)
- **403 Errors**: Exponential backoff (2, 4, 8 seconds)
- **Other Errors**: Fixed delay (request_delay)
- **Timeout**: 2 second delay between retries

### Error Logging
- All errors logged to `scraping_errors` table
- Includes: error_type, error_message, http_status_code, occurred_at
- Linked to scraping session

### Error Types
- `sitemap_error` - Sitemap parsing/fetching errors
- `http_403_forbidden` - Access forbidden
- `http_error` - Other HTTP errors
- `timeout_error` - Request timeout
- `dns_resolution_error` - DNS failures
- `connection_error` - Connection failures
- `fetch_error` - General fetch errors
- `save_error` - Database save errors

## Throttling & Rate Limiting

### Current Implementation
- **Semaphore-based concurrency**: Limits concurrent requests (default: 5)
- **Request delay**: Fixed delay between requests (default: 2.0s)
- **No global rate limiting**: Only per-request delays
- **No per-domain rate limiting**: Same delay for all requests

### Configuration
- `max_concurrent_requests`: Controls semaphore size
- `request_delay`: Fixed delay in seconds
- Rate limit config exists but not actively used in scraper code

## File Download Management

### Download Process
1. Check if file is downloadable (`is_downloadable_file()`)
2. Check if already downloaded (`is_file_already_downloaded()`)
3. Generate local path (`get_download_path()`)
4. Create directory structure
5. Download file with aiohttp
6. Record in `downloaded_files` table

### File Organization
- Organized by type: pdf/, document/, excel/, images/, other/
- Unique filename generation (handles duplicates)
- Tracks file size, download date, last accessed

### Deduplication
- Checks `downloaded_files` table before downloading
- Verifies file exists on disk
- Updates last_accessed timestamp on reuse

## Statistics & Monitoring

### Available Statistics
- Page statistics: total, with files, with content, with dates, with authors
- File statistics: total downloads, successful/failed, total size, unique file types
- File type breakdown: count and size per type

### Methods
- `get_scraping_stats()` - Comprehensive statistics
- Database views for common queries
- Session tracking for run statistics

## Comparison with New Implementation

### Features Present in Old, Missing in New
1. **File downloads** - Not implemented in new Fannie Mae scraper
2. **Comprehensive metadata extraction** - New implementation is simplified
3. **Problematic URL filtering** - Not present in new
4. **Exponential backoff for 403** - New has basic retry only
5. **Session-based tracking** - New uses job-based tracking instead
6. **Downloaded files table** - Not present in new
7. **Financial data extraction** - Not in new
8. **Products/services extraction** - Not in new
9. **Contact info extraction** - Not in new
10. **Forms extraction** - Not in new
11. **News articles extraction** - Not in new
12. **Content metrics calculation** - Simplified in new

### Features Present in New, Not in Old
1. **Unified BaseScraper interface** - Architecture improvement
2. **Job-based execution** - Better for scheduling
3. **Cursor state for resume** - More flexible than session-based
4. **Task run tracking** - Better observability

## Code Quality Observations

### Strengths
- Comprehensive error handling
- Well-structured async code
- Good separation of concerns
- Extensive logging
- Database connection pooling
- Proper resource cleanup

### Areas for Improvement
- Hardcoded problematic URLs (should be configurable)
- Large monolithic scraper class (could be split)
- Some code duplication in extraction methods
- Limited testability (tightly coupled)

## Recommendations for Migration

### High Priority
1. Implement file download functionality
2. Add problematic URL filtering (make configurable)
3. Implement exponential backoff for 403 errors
4. Add comprehensive metadata extraction

### Medium Priority
1. Add financial data extraction
2. Add products/services extraction
3. Add contact info extraction
4. Add forms extraction
5. Add news articles extraction

### Low Priority
1. Content metrics calculation
2. Advanced content cleaning
3. Session statistics

