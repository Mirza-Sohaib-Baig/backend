# Reggora Scraper - Legacy Implementation Analysis

## Executive Summary

The legacy Reggora scraper is a synchronous Python scraper designed for extracting content from Reggora.com resources, blogs, and case studies. It features sophisticated progress tracking, session management, resume capability, and a comprehensive CLI tool for managing scraping operations. The scraper uses SQLAlchemy for database operations and includes advanced content extraction with section-based organization.

## Architecture Overview

### Technology Stack
- **Language**: Python 3
- **HTTP Client**: requests (synchronous)
- **HTML Parsing**: BeautifulSoup
- **Database**: PostgreSQL with SQLAlchemy ORM
- **CLI Tools**: argparse for progress management
- **Logging**: File and console logging with timestamps

### Key Design Patterns
- Session-based progress tracking
- Resume capability from paused sessions
- Force update mode for re-scraping
- Retry failed URLs mechanism
- Comprehensive progress management CLI
- Section-based content extraction

## Complete Flow Analysis

### 1. Initialization Flow

```
main() → setup_logging()
  → check_environment()
    → Validate required environment variables
  → Initialize components:
    → ReggoraScraper(delay)
    → DataProcessor()
    → DatabaseManager()
  → scraper.get_urls_from_sitemap()
    → Returns hardcoded list of URLs
      (resources, blogs, case studies)
  → Filter by category if specified
  → Apply limit if specified
  → Connect to database
  → create_database() - Create tables
  → Handle session:
    → Resume existing session OR
    → Create new session
      → create_scraping_session()
        → Create ScrapingSession record
        → Create ScrapingProgress entries for all URLs
```

**Key Components:**
- `ReggoraScraper`: Main scraper class
- `DatabaseManager`: Database operations
- `DataProcessor`: Data processing utilities
- `ProgressManager`: CLI tool for progress management

**Code Location**: `main.py:64-157`

### 2. Session Management Flow

```
create_scraping_session(session_name, urls, config)
  → Create ScrapingSession record
  → For each URL:
    → Check if ScrapingProgress exists
    → If exists: Update to link to new session
    → If not: Create new ScrapingProgress entry
      → Status: 'pending'
      → Session ID linked
  → Return session_id
```

**Session States:**
- `running` - Active scraping session
- `completed` - Finished successfully
- `paused` - Temporarily stopped
- `failed` - Encountered errors

**Code Location**: `db_manager.py:325-365`

### 3. URL Scraping Flow

```
scrape_with_progress(urls, db_manager, force_update)
  → For each URL:
    → db_manager.mark_url_in_progress(url)
      → Update ScrapingProgress status to 'in_progress'
    → scraper.scrape_page(url, db_manager, force_update)
      → fetch_page() - HTTP GET request
      → extract_title() - Multiple selectors
      → extract_content() - Section-based extraction
      → extract_excerpt() - Meta description
      → extract_author() - Author selectors
      → extract_publication_date() - Date parsing
      → extract_images() - Image extraction
      → extract_links() - Link extraction
      → extract_meta_data() - Meta tags
      → determine_category() - From URL
      → db_manager.save_resource() - Save to database
        → Check if exists (unless force_update)
        → Create/update Resource
        → Save images and links
      → db_manager.mark_url_completed() - Update progress
    → Sleep delay seconds
  → Update session statistics
```

**Progress Tracking:**
- Each URL has a ScrapingProgress entry
- Status transitions: pending → in_progress → completed/failed
- Tracks attempt_count, error_message, response_time
- Links to resource_id when completed

**Code Location**: `scraper.py:800-834, db_manager.py:435-445`

### 4. Content Extraction Flow

```
extract_content(soup)
  → Try Reggora-specific selectors first:
    → .rich-txt-block.w-richtext
    → .rich-txt-block
    → .w-richtext
  → If found: _extract_content_by_sections()
    → Find all h2 headings
    → Extract content between h2 sections
    → Format as: "## Section Title\n\nContent"
    → Include intro content before first h2
  → If not found: Try generic selectors
    → article .entry-content
    → .entry-content
    → article
    → main
  → Remove unwanted elements:
    → script, style, nav, header, footer, aside
    → Related links, social shares, ads
  → Return clean text
```

**Section-Based Extraction:**
- Organizes content by h2 headings
- Preserves structure with markdown-style headers
- Extracts intro content before first section
- Handles nested content structures

**Code Location**: `scraper.py:231-531`

### 5. Section-Based Content Extraction

```
_extract_content_by_sections(content_elem)
  → Clean unwanted elements
  → Find all h2 headings (recursive=False first, then recursive)
  → Filter out unwanted h2 headings (privacy, cookies, etc.)
  → For each h2:
    → Extract section title
    → Get all siblings until next h2
    → Collect text content
    → Format as: "## Section Title\n\nContent"
  → Extract intro content (before first h2)
  → Combine intro + sections
  → Return formatted content
```

**Special Handling:**
- Filters out privacy preference sections
- Handles missing h2 headings gracefully
- Preserves content structure
- Removes very short fragments

**Code Location**: `scraper.py:231-352`

### 6. Resume Capability Flow

```
main() with --resume flag
  → db_manager.get_active_session()
    → Find session with status='running'
  → If found:
    → Get session progress
    → Get pending URLs
    → Get failed URLs (if --retry-failed)
    → Continue scraping from where it left off
  → If not found:
    → Create new session
```

**Resume Features:**
- Can resume from paused sessions
- Tracks last processed URL
- Can retry failed URLs
- Maintains session context

**Code Location**: `main.py:131-141, db_manager.py:538-546`

### 7. Force Update Flow

```
main() with --force flag
  → db_manager.reset_urls_to_pending(session_id, urls)
    → For each URL:
      → Find ScrapingProgress entry
      → Reset status to 'pending'
      → Reset attempt_count to 0
      → Clear error_message
  → Scrape all URLs again
  → Update existing resources
```

**Force Update Features:**
- Re-scrapes all URLs regardless of status
- Updates existing resources
- Resets progress tracking
- Useful for content updates

**Code Location**: `main.py:163-170, db_manager.py:506-536`

### 8. Retry Failed URLs Flow

```
main() with --retry-failed flag
  → db_manager.get_failed_urls(session_id, max_retries)
    → Query ScrapingProgress:
      → status='failed'
      → attempt_count < max_retries
  → Add to URLs to scrape
  → Scrape with existing retry logic
```

**Retry Logic:**
- Only retries URLs with attempt_count < max_retries
- Increments attempt_count on each retry
- Tracks error messages
- Can be run multiple times

**Code Location**: `main.py:173-177, db_manager.py:385-401`

## Database Schema Analysis

### Core Tables

#### 1. `resources` (Main Content Table)
- **Primary Key**: id (Integer)
- **Unique Constraint**: url
- **Key Fields**:
  - url, title, content, excerpt
  - author, publication_date, last_modified
  - category (resource/blog/case_study)
  - tags (JSON string)
  - meta_description, meta_keywords
  - word_count
  - scraped_at, is_active
- **Relationships**:
  - One-to-many with `images`
  - One-to-many with `links`
  - One-to-many with `scraping_progress`

#### 2. `images`
- **Primary Key**: id (Integer)
- **Foreign Key**: resource_id → resources.id
- **Fields**: resource_id, url, alt_text, caption, file_size, width, height, scraped_at

#### 3. `links`
- **Primary Key**: id (Integer)
- **Foreign Key**: resource_id → resources.id
- **Fields**: resource_id, url, text, is_internal, is_external, scraped_at

#### 4. `scraping_logs`
- **Primary Key**: id (Integer)
- **Fields**: url, status (success/error/skipped), error_message, response_time, scraped_at
- **Purpose**: General logging of scraping operations

#### 5. `scraping_progress`
- **Primary Key**: id (Integer)
- **Unique Constraint**: url
- **Foreign Keys**: resource_id → resources.id, session_id → scraping_sessions.id
- **Key Fields**:
  - url, status (pending/in_progress/completed/failed/skipped)
  - attempt_count, last_attempt
  - error_message, response_time
  - resource_id, session_id
  - created_at, updated_at

#### 6. `scraping_sessions`
- **Primary Key**: id (Integer)
- **Key Fields**:
  - session_name, total_urls
  - completed_urls, failed_urls, skipped_urls
  - status (running/completed/paused/failed)
  - started_at, completed_at, last_activity
  - config (JSON string)

### Indexes
- Index on resources.url (unique)
- Index on scraping_progress.url (unique)
- Index on scraping_progress.status
- Index on scraping_progress.session_id
- Index on scraping_logs.url
- Index on scraping_logs.scraped_at

### Relationships
- **Resources ↔ Images**: One-to-many
- **Resources ↔ Links**: One-to-many
- **Resources ↔ ScrapingProgress**: One-to-many
- **ScrapingSessions ↔ ScrapingProgress**: One-to-many

## Unique Behaviors & Special Cases

### 1. Hardcoded URL List
The scraper uses a hardcoded list of URLs instead of sitemap parsing:
- 35+ resource URLs
- 100+ blog URLs
- 7 case study URLs
- Organized by category in code

**Rationale**: Reggora may not have a public sitemap, or URLs are manually curated.

**Code Location**: `scraper.py:38-194`

### 2. Section-Based Content Extraction
Content is organized by h2 headings:
- Extracts section titles
- Groups content under sections
- Formats as markdown-style headers
- Preserves document structure

**Benefits**: Better content organization, easier to read, maintains hierarchy.

**Code Location**: `scraper.py:231-352`

### 3. Comprehensive Progress Tracking
Each URL has detailed progress tracking:
- Status tracking (pending → in_progress → completed/failed)
- Attempt counting
- Error message storage
- Response time tracking
- Resource linking

**Benefits**: Full visibility into scraping progress, easy resume, error analysis.

**Code Location**: `db_manager.py:403-449`

### 4. Session Management
Sessions track overall scraping progress:
- Total URLs in session
- Completed/failed/skipped counts
- Status tracking
- Configuration storage
- Activity timestamps

**Benefits**: Multiple sessions, progress monitoring, configuration tracking.

**Code Location**: `db_manager.py:325-365, 451-504`

### 5. Progress Management CLI
Comprehensive CLI tool for managing scraping:
- Show active sessions
- Show session history
- Show session details
- Show pending URLs
- Show failed URLs
- Resume sessions
- Pause sessions
- Cleanup old sessions

**Benefits**: Easy management, monitoring, debugging.

**Code Location**: `progress_manager.py`

### 6. Force Update Mode
Can force re-scraping of all URLs:
- Resets progress status
- Updates existing resources
- Useful for content updates
- Maintains session context

**Code Location**: `main.py:163-170, db_manager.py:506-536`

### 7. Retry Failed URLs
Can retry only failed URLs:
- Filters by attempt_count
- Respects max_retries limit
- Can be run multiple times
- Tracks retry attempts

**Code Location**: `main.py:173-177, db_manager.py:385-401`

## Configuration Management

### Environment Variables
- **Database**: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
- **Scraping**: Delay (command-line argument, default: 1.0s)

### Command-Line Arguments
- `--delay`: Delay between requests (default: 1.0)
- `--log-level`: Logging level (DEBUG/INFO/WARNING/ERROR)
- `--dry-run`: Run without saving to database
- `--category`: Filter by category (resource/blog/case_study/all)
- `--limit`: Limit number of URLs to scrape
- `--resume`: Resume from last session
- `--session-name`: Name for scraping session
- `--retry-failed`: Retry failed URLs
- `--max-retries`: Maximum retry attempts
- `--force`: Force re-scraping

**Code Location**: `main.py:66-77`

## Error Handling & Retry Logic

### Retry Strategy
- **Max Retries**: 3 attempts (configurable via --max-retries)
- **Retry Delay**: Fixed delay (same as request delay)
- **Error Handling**: Marks URL as failed, logs error

### Error Tracking
- Errors stored in ScrapingProgress.error_message
- Error type stored in ScrapingLog.status
- Response time tracked
- Attempt count incremented

### Error Types
- HTTP errors (4xx, 5xx)
- Network errors
- Parsing errors
- Timeout errors
- Database errors

**Code Location**: `scraper.py:196-210, db_manager.py:443-445`

## Throttling & Rate Limiting

### Current Implementation
- **Fixed Delay**: Configurable delay between requests (default: 1.0s)
- **No Concurrency**: Sequential scraping (one URL at a time)
- **No Global Rate Limiting**: Only per-request delays
- **Respectful Scraping**: Delay applied between all requests

### Configuration
- `delay`: Fixed delay in seconds (command-line argument)
- Applied after each URL scrape
- No delay after last URL

**Code Location**: `scraper.py:30, main.py:831`

## Progress Management CLI

### Available Commands

#### 1. `active` - Show Active Sessions
```bash
python progress_manager.py active
```
Shows currently running scraping sessions with progress statistics.

#### 2. `history` - Show Session History
```bash
python progress_manager.py history --limit 10
```
Shows last N scraping sessions with summary statistics.

#### 3. `details` - Show Session Details
```bash
python progress_manager.py details --session-id 1
```
Shows detailed information about a specific session, including failed URLs.

#### 4. `pending` - Show Pending URLs
```bash
python progress_manager.py pending --session-id 1 --limit 20
```
Shows URLs that are pending scraping.

#### 5. `failed` - Show Failed URLs
```bash
python progress_manager.py failed --session-id 1 --max-attempts 3
```
Shows URLs that failed and can be retried.

#### 6. `resume` - Resume Session
```bash
python progress_manager.py resume --session-id 1
```
Resumes a paused scraping session.

#### 7. `pause` - Pause Session
```bash
python progress_manager.py pause --session-id 1
```
Pauses a running scraping session.

#### 8. `cleanup` - Cleanup Old Sessions
```bash
python progress_manager.py cleanup --days-old 30
```
Cleans up old completed sessions.

**Code Location**: `progress_manager.py`

## Statistics & Monitoring

### Available Statistics
- Session progress (completed/failed/pending URLs)
- Progress percentage
- Failed URLs with error messages
- Attempt counts
- Response times
- Session history

### Methods
- `get_session_progress()` - Detailed session statistics
- `get_scraping_stats()` - Overall statistics
- `get_scraping_history()` - Historical data

**Code Location**: `db_manager.py:451-504, 233-258`

## Comparison with New Implementation

### Features Present in Old, Missing in New
1. **Progress Management CLI** - Not available in new
2. **Session-based progress tracking** - New uses cursor-based
3. **Force update mode** - Not explicitly supported
4. **Retry failed URLs command** - Not available
5. **Section-based content extraction** - New has basic extraction
6. **Comprehensive progress tracking** - New is simplified
7. **Session pause/resume** - New has job pause/resume
8. **Progress statistics CLI** - Not available

### Features Present in New, Not in Old
1. **Unified BaseScraper interface** - Architecture improvement
2. **Job-based execution** - Better for scheduling
3. **Cursor state for resume** - More flexible
4. **Task run tracking** - Better observability
5. **Sitemap URL database caching** - More persistent

## Code Quality Observations

### Strengths
- Comprehensive progress tracking
- Excellent CLI tooling
- Good session management
- Section-based content extraction
- Flexible resume capability
- Force update support

### Areas for Improvement
- Hardcoded URL list (should use sitemap)
- Synchronous requests (could be async)
- Limited error recovery
- No advanced metadata extraction
- Tags stored as JSON string (not normalized)

## Recommendations for Migration

### High Priority
1. Implement progress management CLI
2. Add section-based content extraction
3. Implement force update mode
4. Add retry failed URLs functionality
5. Enhance progress tracking granularity

### Medium Priority
1. Add session-based statistics
2. Implement pause/resume at URL level
3. Add comprehensive error tracking
4. Enhance content extraction

### Low Priority
1. Convert to async (if needed)
2. Normalize tags table
3. Add sitemap parsing (if available)
4. Advanced metadata extraction

