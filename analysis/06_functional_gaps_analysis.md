# Functional Gaps Analysis

## Executive Summary

This document identifies all functional gaps between the legacy scrapers and the new FastAPI implementation. Gaps are categorized by priority (Critical, High, Medium, Low) and by scraper to help prioritize migration efforts.

## Critical Gaps (Must Fix)

### 1. File Downloads - Fannie Mae Scraper
**Status**: ❌ Completely Missing

**Old Implementation:**
- Downloads PDFs, DOC, DOCX, XLS, XLSX, PPT, PPTX, TXT, CSV files
- Organizes files by type in subdirectories
- Tracks downloads in `downloaded_files` table
- Deduplicates downloads (checks before downloading)
- Tracks file size, download date, last accessed

**New Implementation:**
- No file download functionality
- Binary files detected but not downloaded
- No local file storage
- No download tracking

**Impact:**
- Cannot download documents from Fannie Mae website
- Missing core functionality
- Data loss (documents not captured)

**Recommendation:**
- Implement file download functionality
- Add download tracking table
- Implement deduplication
- Add file organization by type

**Code References:**
- Old: `fanniemae-scraper/scraper.py:566-595, 1314-1364`
- New: `app/scrapers/fannie_mae.py` (missing)

### 2. Authentication - HousingWire Scraper
**Status**: ❌ Completely Missing

**Old Implementation:**
- Multiple authentication methods (session file, token URL, email/token)
- Session persistence
- Session validation
- Priority-based authentication (tries methods in order)

**New Implementation:**
- No authentication support
- Cannot access authenticated content

**Impact:**
- Cannot scrape authenticated content on HousingWire
- Missing core functionality for HousingWire

**Recommendation:**
- Implement authentication support
- Add session management
- Support multiple authentication methods
- Add session persistence

**Code References:**
- Old: `housingwire_scraper/housingwire_scrape/auth.py`, `main.py:9-59`
- New: `app/scrapers/housingwire.py` (missing)

## High Priority Gaps

### 3. Queue-Based Job System
**Status**: ❌ Missing

**Current Implementation:**
- APScheduler runs jobs directly (blocking)
- No job queue
- No worker pool
- No parallel execution

**Required:**
- Job queue (Celery or RQ)
- Worker pool for parallel execution
- Priority queues
- Dead letter queue for failed jobs

**Impact:**
- Cannot run multiple scrapers in parallel
- Jobs block each other
- No scalability
- No job prioritization

**Recommendation:**
- Implement Celery or RQ
- Add worker pool
- Support parallel execution
- Add priority queues

### 4. Parallel Execution
**Status**: ❌ Missing (except Fannie Mae async)

**Old Implementation:**
- Fannie Mae: Async with semaphore (5 concurrent)
- HousingWire: Sequential
- Reggora: Sequential

**New Implementation:**
- Fannie Mae: Async but sequential batch processing
- HousingWire: Sequential
- Reggora: Sequential
- No parallel execution across scrapers

**Impact:**
- Cannot run 3 scrapers simultaneously
- Slow overall execution
- Underutilized resources

**Recommendation:**
- Implement worker pool
- Support parallel scraper execution
- Add concurrency control
- Use queue system for distribution

### 5. Advanced Error Handling
**Status**: ⚠️ Simplified

**Old Implementation (Fannie Mae):**
- Exponential backoff for 403 errors
- Special handling for DNS errors
- Comprehensive error types (8+)
- Error logging to database table

**New Implementation:**
- Basic retry logic (fixed delay)
- No exponential backoff
- No special error handling
- Basic error logging

**Impact:**
- Less resilient to errors
- May overwhelm servers with retries
- Less visibility into error patterns

**Recommendation:**
- Implement exponential backoff
- Add special handling for 403 errors
- Add DNS error handling
- Enhance error logging

**Code References:**
- Old: `fanniemae-scraper/scraper.py:330-466`
- New: `app/scrapers/fannie_mae.py:235-351` (simplified)

### 6. Comprehensive Metadata Extraction - Fannie Mae
**Status**: ⚠️ Simplified

**Old Implementation:**
- 15+ metadata fields
- Social media links
- Related articles
- Content source, target audience
- Geographic scope
- Content format
- Word count, reading time

**New Implementation:**
- Basic metadata (author, date, category, tags)
- Missing 10+ fields

**Impact:**
- Less rich metadata
- Reduced data value
- Missing insights

**Recommendation:**
- Implement comprehensive metadata extraction
- Add all missing fields
- Preserve data richness

**Code References:**
- Old: `fanniemae-scraper/scraper.py:655-900`
- New: `app/scrapers/fannie_mae.py:526-611` (simplified)

## Medium Priority Gaps

### 7. Progress Management CLI
**Status**: ❌ Missing

**Old Implementation (Reggora):**
- Comprehensive CLI tool
- Show active sessions
- Show session history
- Show session details
- Show pending/failed URLs
- Resume/pause sessions
- Cleanup old sessions

**New Implementation:**
- No CLI tools
- Only API endpoints

**Impact:**
- Less convenient for operations
- No command-line management
- Reduced operational flexibility

**Recommendation:**
- Implement progress management CLI
- Add session/job management commands
- Add statistics commands

**Code References:**
- Old: `reggors-scrapper/progress_manager.py`
- New: Not implemented

### 8. Session-Based Progress Tracking
**Status**: 🔄 Different Implementation

**Old Implementation (Reggora):**
- URL-level progress tracking
- Detailed status per URL
- Attempt counting
- Error message storage
- Response time tracking

**New Implementation:**
- Job-level cursor tracking
- Less granular
- No URL-level status

**Impact:**
- Less visibility into progress
- Harder to debug issues
- Less detailed tracking

**Recommendation:**
- Add URL-level progress tracking
- Enhance cursor state with URL status
- Add attempt counting

**Code References:**
- Old: `reggors-scrapper/db_manager.py:403-449`
- New: `app/services/scraper_service.py:416-430` (simplified)

### 9. Real-Time Progress Visualization
**Status**: ❌ Missing

**Old Implementation (HousingWire):**
- Progress bars with tqdm
- Real-time article info
- Batch progress
- Color-coded output

**New Implementation:**
- No visual progress
- Only logs

**Impact:**
- Less user-friendly
- Harder to monitor progress
- Reduced visibility

**Recommendation:**
- Add progress bars
- Add real-time updates
- Enhance logging with progress info

**Code References:**
- Old: `housingwire_scraper/housingwire_scrape/article_scraper.py:101-188`
- New: Not implemented

### 10. Specialized Data Extraction - Fannie Mae
**Status**: ❌ Missing

**Old Implementation:**
- Financial data extraction
- Products/services extraction
- Contact info extraction
- Forms extraction
- News articles extraction

**New Implementation:**
- None of these extractions

**Impact:**
- Missing valuable structured data
- Reduced data completeness

**Recommendation:**
- Implement specialized extractions
- Add corresponding database tables
- Preserve data structure

**Code References:**
- Old: `fanniemae-scraper/scraper.py:1221-1301`
- New: Not implemented

### 11. Problematic URL Filtering - Fannie Mae
**Status**: ❌ Missing

**Old Implementation:**
- Hardcoded list of problematic URL patterns
- External domain filtering
- Skips known problematic URLs

**New Implementation:**
- No URL filtering
- Attempts to scrape all URLs

**Impact:**
- Wastes time on known problematic URLs
- May cause errors
- Reduced efficiency

**Recommendation:**
- Add problematic URL filtering
- Make configurable (not hardcoded)
- Add external domain filtering

**Code References:**
- Old: `fanniemae-scraper/scraper.py:71-114`
- New: Not implemented

### 12. CSV Fallback - HousingWire
**Status**: ❌ Missing

**Old Implementation:**
- CSV fallback if database fails
- Category-based CSV files
- Handles tags as semicolon-separated

**New Implementation:**
- No CSV fallback
- Database only

**Impact:**
- No fallback if database unavailable
- Data loss risk

**Recommendation:**
- Add CSV fallback option
- Implement storage abstraction
- Add fallback configuration

**Code References:**
- Old: `housingwire_scraper/housingwire_scrape/storage.py:138-189`
- New: Not implemented

### 13. Sitemap File Caching - HousingWire
**Status**: 🔄 Different Implementation

**Old Implementation:**
- File-based cache (JSON)
- Timestamp-based validation
- Force refresh flag

**New Implementation:**
- Database-based cache
- More persistent
- No file cache

**Impact:**
- Different caching strategy
- May be slower for large sitemaps
- More persistent (benefit)

**Recommendation:**
- Consider hybrid approach
- Keep database cache (better)
- Add file cache as optional

**Code References:**
- Old: `housingwire_scraper/housingwire_scrape/sitemap_cache.py`
- New: `app/scrapers/housingwire.py:88-175` (database cache)

## Low Priority Gaps

### 14. Content Metrics Calculation
**Status**: ❌ Missing

**Old Implementation (Fannie Mae):**
- Word count calculation
- Reading time estimation

**New Implementation:**
- Not calculated

**Impact:**
- Missing useful metadata
- Low impact

**Recommendation:**
- Add content metrics calculation
- Store in metadata

### 15. Tag Many-to-Many Relationship - HousingWire
**Status**: 🔄 Different Implementation

**Old Implementation:**
- Tags table with many-to-many relationship
- Junction table (article_tags)
- Normalized structure

**New Implementation:**
- Tags stored as JSON array
- Denormalized

**Impact:**
- Less efficient queries
- Less flexible
- Acceptable trade-off

**Recommendation:**
- Consider normalizing if needed
- Current implementation acceptable

### 16. Category Table - HousingWire
**Status**: ⚠️ Unused

**Old Implementation:**
- Categories table defined
- Not actively used (articles use string category)

**New Implementation:**
- Categories table exists
- Not used

**Impact:**
- Unused table
- No impact

**Recommendation:**
- Remove if not needed
- Or implement proper usage

## Summary by Scraper

### Fannie Mae Gaps
**Critical:**
1. File downloads ❌

**High Priority:**
2. Advanced error handling ⚠️
3. Comprehensive metadata extraction ⚠️
4. Specialized data extraction ❌
5. Problematic URL filtering ❌

**Medium Priority:**
6. Content metrics ❌

### HousingWire Gaps
**Critical:**
1. Authentication ❌

**Medium Priority:**
2. CSV fallback ❌
3. Real-time progress visualization ❌
4. Sitemap file caching 🔄

**Low Priority:**
5. Tag many-to-many relationship 🔄
6. Category table ⚠️

### Reggora Gaps
**Medium Priority:**
1. Progress management CLI ❌
2. Session-based progress tracking 🔄
3. URL-level progress tracking ❌

### System-Wide Gaps
**High Priority:**
1. Queue-based job system ❌
2. Parallel execution ❌
3. Advanced error handling ⚠️

**Medium Priority:**
4. Real-time progress visualization ❌
5. Monitoring and alerting ❌

## Gap Prioritization Matrix

| Gap | Priority | Impact | Effort | Scraper |
|-----|----------|--------|--------|---------|
| File downloads | Critical | High | Medium | Fannie Mae |
| Authentication | Critical | High | Medium | HousingWire |
| Queue system | High | High | High | All |
| Parallel execution | High | High | High | All |
| Advanced error handling | High | Medium | Low | Fannie Mae |
| Comprehensive metadata | High | Medium | Medium | Fannie Mae |
| Progress CLI | Medium | Low | Medium | Reggora |
| Session tracking | Medium | Low | Medium | Reggora |
| Specialized extraction | Medium | Low | High | Fannie Mae |
| CSV fallback | Medium | Low | Low | HousingWire |
| Content metrics | Low | Low | Low | Fannie Mae |

## Migration Recommendations

### Phase 1: Critical Fixes (Immediate)
1. Implement file downloads for Fannie Mae
2. Implement authentication for HousingWire
3. Implement queue-based job system
4. Add parallel execution support

### Phase 2: High Priority (Short-term)
1. Enhance error handling with exponential backoff
2. Implement comprehensive metadata extraction
3. Add problematic URL filtering
4. Add specialized data extraction

### Phase 3: Medium Priority (Medium-term)
1. Implement progress management CLI
2. Enhance progress tracking
3. Add real-time progress visualization
4. Add CSV fallback option

### Phase 4: Low Priority (Long-term)
1. Add content metrics calculation
2. Normalize tag relationships (if needed)
3. Clean up unused tables
4. Performance optimizations

