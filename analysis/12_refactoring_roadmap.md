# Refactoring Roadmap

## Executive Summary

This roadmap provides a prioritized, phased approach to addressing the functional gaps identified in the comparison analysis. The plan is organized into four phases over 12-16 weeks, with clear milestones, risk assessments, and testing strategies.

## Roadmap Overview

### Timeline: 12-16 Weeks

**Phase 1: Critical Fixes (Weeks 1-4)**
- File downloads (Fannie Mae)
- Authentication (HousingWire)
- Queue-based job system
- Parallel execution

**Phase 2: High Priority Enhancements (Weeks 5-8)**
- Advanced error handling
- Comprehensive metadata extraction
- Problematic URL filtering
- Specialized data extraction

**Phase 3: Medium Priority Improvements (Weeks 9-12)**
- Progress management CLI
- Enhanced progress tracking
- Real-time progress visualization
- CSV fallback option

**Phase 4: Low Priority Optimizations (Weeks 13-16)**
- Content metrics calculation
- Tag normalization (if needed)
- Performance optimizations
- Documentation

## Phase 1: Critical Fixes (Weeks 1-4)

### Week 1-2: File Downloads (Fannie Mae)

#### Tasks
1. **Implement file download functionality**
   - Add download methods to Fannie Mae scraper
   - Implement local file storage
   - Add file type detection
   - Add download path generation

2. **Add download tracking**
   - Ensure `fannie_mae_downloaded_files` table exists
   - Implement download recording
   - Add deduplication logic

3. **Update scraper service**
   - Integrate file downloads into scraping flow
   - Handle download errors
   - Update cursor state

#### Deliverables
- File download functionality in Fannie Mae scraper
- Download tracking in database
- Unit tests for download functionality
- Integration tests

#### Risk Assessment
- **Risk**: File storage permissions, disk space
- **Mitigation**: Add configuration for download directory, add disk space checks
- **Impact**: Medium (if fails, scraper continues without downloads)

#### Testing Strategy
- Unit tests for download methods
- Integration tests with test files
- Test deduplication
- Test error handling

#### Success Criteria
- ✅ Files downloaded successfully
- ✅ Downloads tracked in database
- ✅ Deduplication works
- ✅ Error handling robust

### Week 2-3: Authentication (HousingWire)

#### Tasks
1. **Implement authentication support**
   - Create authentication module
   - Support session file method
   - Support token URL method
   - Support email/token method

2. **Add session management**
   - Implement session persistence
   - Add session validation
   - Add session refresh

3. **Update HousingWire scraper**
   - Integrate authentication
   - Handle authentication errors
   - Update configuration

#### Deliverables
- Authentication module
- Session management
- Updated HousingWire scraper
- Unit tests
- Integration tests

#### Risk Assessment
- **Risk**: Authentication failures, session expiration
- **Mitigation**: Add retry logic, clear error messages
- **Impact**: High (if fails, cannot scrape authenticated content)

#### Testing Strategy
- Unit tests for authentication methods
- Integration tests with test credentials
- Test session persistence
- Test error handling

#### Success Criteria
- ✅ All authentication methods work
- ✅ Sessions persist correctly
- ✅ Error handling robust
- ✅ Scraper works with authentication

### Week 3-4: Queue-Based Job System

#### Tasks
1. **Install and configure RQ (Redis Queue)**
   - Install RQ and Redis
   - Create RQ queue configuration
   - Set up Redis connection
   - Configure queues per scraper

2. **Convert jobs to RQ job functions**
   - Create job function definitions
   - Update service layer
   - Update API endpoints
   - Add queue routing

3. **Update APScheduler to enqueue to RQ**
   - Keep APScheduler for scheduling
   - Update scheduler to enqueue jobs to RQ
   - Test periodic tasks
   - Verify job execution

#### Deliverables
- RQ configuration
- Job function definitions
- Updated service layer
- Updated API endpoints
- Updated scheduler (APScheduler + RQ)
- Migration guide

#### Risk Assessment
- **Risk**: Job failures, queue backlog, Redis failures
- **Mitigation**: Add monitoring, error handling, Redis persistence, RQ Dashboard
- **Impact**: High (if fails, no job execution)

#### Testing Strategy
- Unit tests for tasks
- Integration tests with Redis
- Test task routing
- Test periodic scheduling
- Load testing

#### Success Criteria
- ✅ Tasks execute successfully
- ✅ Periodic tasks work
- ✅ Task routing correct
- ✅ Error handling robust
- ✅ Monitoring in place

### Week 4: Parallel Execution

#### Tasks
1. **Set up worker pools**
   - Configure worker queues
   - Set up multiple workers
   - Configure concurrency
   - Test worker distribution

2. **Enable parallel execution**
   - Test parallel scraper execution
   - Verify resource isolation
   - Monitor performance
   - Tune worker configuration

3. **Add monitoring**
   - Set up RQ Dashboard
   - Add Prometheus metrics
   - Monitor worker status
   - Monitor queue lengths

#### Deliverables
- Worker pool configuration
- Parallel execution working
- Monitoring setup
- Performance benchmarks

#### Risk Assessment
- **Risk**: Resource contention, worker failures
- **Mitigation**: Resource limits, worker health checks
- **Impact**: Medium (if fails, sequential execution still works)

#### Testing Strategy
- Test parallel execution
- Load testing
- Resource usage monitoring
- Worker failure recovery

#### Success Criteria
- ✅ 3 scrapers run in parallel
- ✅ No resource contention
- ✅ Worker failures handled
- ✅ Performance improved

## Phase 2: High Priority Enhancements (Weeks 5-8)

### Week 5: Advanced Error Handling

#### Tasks
1. **Implement exponential backoff**
   - Add exponential backoff logic
   - Configure per-error-type backoff
   - Add jitter to backoff
   - Test backoff behavior

2. **Add special 403 handling**
   - Implement 403-specific logic
   - Add exponential backoff for 403
   - Track 403 occurrences
   - Test 403 handling

3. **Add DNS error handling**
   - Detect DNS errors
   - Add retry logic for DNS errors
   - Add DNS error logging
   - Test DNS error handling

#### Deliverables
- Exponential backoff implementation
- Special 403 handling
- DNS error handling
- Enhanced error logging
- Unit tests

#### Risk Assessment
- **Risk**: Over-retrying, server overload
- **Mitigation**: Max retry limits, backoff caps
- **Impact**: Medium (if fails, basic retry still works)

#### Testing Strategy
- Unit tests for backoff logic
- Integration tests with error scenarios
- Test retry limits
- Test error recovery

#### Success Criteria
- ✅ Exponential backoff works
- ✅ 403 errors handled specially
- ✅ DNS errors handled
- ✅ Error logging comprehensive

### Week 6: Comprehensive Metadata Extraction

#### Tasks
1. **Add missing metadata fields**
   - Add all missing fields to Fannie Mae scraper
   - Update database schema
   - Update extraction logic
   - Test field extraction

2. **Enhance extraction logic**
   - Improve selector patterns
   - Add fallback selectors
   - Add regex patterns
   - Test extraction accuracy

3. **Update database models**
   - Add missing columns
   - Update migrations
   - Test data persistence
   - Validate data integrity

#### Deliverables
- Enhanced metadata extraction
- Updated database schema
- Updated models
- Unit tests
- Integration tests

#### Risk Assessment
- **Risk**: Data quality, extraction accuracy
- **Mitigation**: Comprehensive testing, validation
- **Impact**: Low (if fails, basic metadata still works)

#### Testing Strategy
- Unit tests for extraction
- Integration tests with real pages
- Validate extracted data
- Test edge cases

#### Success Criteria
- ✅ All metadata fields extracted
- ✅ Extraction accuracy high
- ✅ Data persisted correctly
- ✅ Edge cases handled

### Week 7: Problematic URL Filtering

#### Tasks
1. **Implement URL filtering**
   - Create URL filter module
   - Add problematic pattern detection
   - Add external domain filtering
   - Make configurable (not hardcoded)

2. **Add configuration**
   - Add filter patterns to config
   - Add external domains to config
   - Add enable/disable flag
   - Test configuration

3. **Integrate with scrapers**
   - Add filtering to Fannie Mae scraper
   - Add filtering to other scrapers (if needed)
   - Test filtering behavior
   - Monitor filtering effectiveness

#### Deliverables
- URL filter module
- Configuration support
- Integration with scrapers
- Unit tests
- Documentation

#### Risk Assessment
- **Risk**: Over-filtering, missing valid URLs
- **Mitigation**: Careful pattern design, monitoring
- **Impact**: Low (if fails, all URLs still scraped)

#### Testing Strategy
- Unit tests for filtering
- Integration tests with test URLs
- Test pattern matching
- Test configuration

#### Success Criteria
- ✅ Problematic URLs filtered
- ✅ Valid URLs not filtered
- ✅ Configuration works
- ✅ Performance impact minimal

### Week 8: Specialized Data Extraction

#### Tasks
1. **Implement financial data extraction**
   - Add financial data extraction logic
   - Update database schema
   - Test extraction
   - Validate data

2. **Implement products/services extraction**
   - Add extraction logic
   - Update database schema
   - Test extraction
   - Validate data

3. **Implement contact info extraction**
   - Add extraction logic
   - Update database schema
   - Test extraction
   - Validate data

4. **Implement forms extraction**
   - Add extraction logic
   - Update database schema
   - Test extraction
   - Validate data

#### Deliverables
- Specialized extraction modules
- Updated database schema
- Updated models
- Unit tests
- Integration tests

#### Risk Assessment
- **Risk**: Extraction accuracy, data quality
- **Mitigation**: Comprehensive testing, validation
- **Impact**: Low (if fails, basic content still extracted)

#### Testing Strategy
- Unit tests for extraction
- Integration tests with real pages
- Validate extracted data
- Test edge cases

#### Success Criteria
- ✅ All specialized data extracted
- ✅ Extraction accuracy high
- ✅ Data persisted correctly
- ✅ Edge cases handled

## Phase 3: Medium Priority Improvements (Weeks 9-12)

### Week 9: Progress Management CLI

#### Tasks
1. **Create CLI framework**
   - Set up CLI tool structure
   - Add command parsing
   - Add output formatting
   - Test CLI framework

2. **Implement commands**
   - Add job list command
   - Add job status command
   - Add job pause/resume commands
   - Add statistics command

3. **Add documentation**
   - Write CLI documentation
   - Add help text
   - Add examples
   - Test documentation

#### Deliverables
- CLI tool
- Command implementations
- Documentation
- Unit tests

#### Risk Assessment
- **Risk**: CLI complexity, maintenance
- **Mitigation**: Keep simple, good documentation
- **Impact**: Low (if fails, API still works)

#### Testing Strategy
- Unit tests for commands
- Integration tests with real data
- Test error handling
- Test output formatting

#### Success Criteria
- ✅ All commands work
- ✅ Output clear and useful
- ✅ Error handling robust
- ✅ Documentation complete

### Week 10: Enhanced Progress Tracking

#### Tasks
1. **Add URL-level progress tracking**
   - Create progress tracking tables
   - Add progress update logic
   - Integrate with scrapers
   - Test tracking

2. **Enhance cursor state**
   - Add more details to cursor state
   - Add progress percentage
   - Add ETA calculation
   - Test enhancements

3. **Add progress API endpoints**
   - Add progress query endpoints
   - Add statistics endpoints
   - Test endpoints
   - Document endpoints

#### Deliverables
- URL-level progress tracking
- Enhanced cursor state
- Progress API endpoints
- Unit tests
- Documentation

#### Risk Assessment
- **Risk**: Performance impact, storage overhead
- **Mitigation**: Efficient queries, optional feature
- **Impact**: Low (if fails, cursor-based tracking still works)

#### Testing Strategy
- Unit tests for tracking
- Integration tests with real jobs
- Test performance impact
- Test query efficiency

#### Success Criteria
- ✅ URL-level tracking works
- ✅ Performance impact minimal
- ✅ API endpoints work
- ✅ Statistics accurate

### Week 11: Real-Time Progress Visualization

#### Tasks
1. **Add progress bars**
   - Integrate progress bar library
   - Add progress updates
   - Test progress bars
   - Optimize updates

2. **Add real-time updates**
   - Implement WebSocket or SSE
   - Add progress streaming
   - Test real-time updates
   - Optimize performance

3. **Add UI components**
   - Create progress display components
   - Add job status display
   - Test UI components
   - Optimize rendering

#### Deliverables
- Progress bars
- Real-time updates
- UI components
- Unit tests
- Documentation

#### Risk Assessment
- **Risk**: Performance impact, complexity
- **Mitigation**: Efficient updates, optional feature
- **Impact**: Low (if fails, basic progress still works)

#### Testing Strategy
- Unit tests for progress bars
- Integration tests with real jobs
- Test performance impact
- Test real-time updates

#### Success Criteria
- ✅ Progress bars display correctly
- ✅ Real-time updates work
- ✅ Performance impact minimal
- ✅ UI responsive

### Week 12: CSV Fallback Option

#### Tasks
1. **Implement CSV storage**
   - Create CSV storage module
   - Add CSV writing logic
   - Add CSV reading logic
   - Test CSV operations

2. **Add storage abstraction**
   - Create storage interface
   - Implement database storage
   - Implement CSV storage
   - Add fallback logic

3. **Add configuration**
   - Add CSV fallback flag
   - Add CSV directory config
   - Test configuration
   - Document configuration

#### Deliverables
- CSV storage module
- Storage abstraction
- Configuration support
- Unit tests
- Documentation

#### Risk Assessment
- **Risk**: File I/O errors, disk space
- **Mitigation**: Error handling, disk space checks
- **Impact**: Low (if fails, database still works)

#### Testing Strategy
- Unit tests for CSV operations
- Integration tests with real data
- Test fallback behavior
- Test error handling

#### Success Criteria
- ✅ CSV storage works
- ✅ Fallback works correctly
- ✅ Error handling robust
- ✅ Configuration works

## Phase 4: Low Priority Optimizations (Weeks 13-16)

### Week 13: Content Metrics Calculation

#### Tasks
1. **Implement word count**
   - Add word count calculation
   - Test calculation accuracy
   - Optimize performance
   - Add to metadata

2. **Implement reading time**
   - Add reading time estimation
   - Test estimation accuracy
   - Add to metadata
   - Document calculation

#### Deliverables
- Word count calculation
- Reading time estimation
- Unit tests
- Documentation

#### Risk Assessment
- **Risk**: Calculation accuracy, performance
- **Mitigation**: Test accuracy, optimize performance
- **Impact**: Very Low (nice-to-have feature)

#### Testing Strategy
- Unit tests for calculations
- Test accuracy with known content
- Test performance
- Test edge cases

#### Success Criteria
- ✅ Word count accurate
- ✅ Reading time reasonable
- ✅ Performance acceptable
- ✅ Edge cases handled

### Week 14: Tag Normalization (If Needed)

#### Tasks
1. **Analyze tag usage**
   - Review tag query patterns
   - Measure performance impact
   - Decide if normalization needed
   - Design normalized schema

2. **Implement normalization (if needed)**
   - Create tags table
   - Create association table
   - Migrate data
   - Update queries

#### Deliverables
- Analysis report
- Normalized schema (if needed)
- Migration script (if needed)
- Updated queries (if needed)

#### Risk Assessment
- **Risk**: Migration complexity, query changes
- **Mitigation**: Careful migration, test queries
- **Impact**: Very Low (current JSON storage acceptable)

#### Testing Strategy
- Performance comparison
- Query testing
- Migration testing (if needed)
- Data validation

#### Success Criteria
- ✅ Decision made (normalize or not)
- ✅ If normalized, migration successful
- ✅ Performance improved (if normalized)
- ✅ Queries work correctly

### Week 15: Performance Optimizations

#### Tasks
1. **Profile performance**
   - Identify bottlenecks
   - Measure query performance
   - Measure scraper performance
   - Document findings

2. **Optimize bottlenecks**
   - Optimize slow queries
   - Optimize scraper code
   - Add caching where appropriate
   - Test optimizations

3. **Add performance monitoring**
   - Add performance metrics
   - Add profiling tools
   - Monitor performance
   - Document monitoring

#### Deliverables
- Performance analysis
- Optimizations
- Performance monitoring
- Documentation

#### Risk Assessment
- **Risk**: Optimization complexity, regressions
- **Mitigation**: Careful testing, gradual optimization
- **Impact**: Medium (improves user experience)

#### Testing Strategy
- Performance benchmarks
- Load testing
- Regression testing
- Monitor performance

#### Success Criteria
- ✅ Performance improved
- ✅ No regressions
- ✅ Monitoring in place
- ✅ Documentation complete

### Week 16: Documentation and Finalization

#### Tasks
1. **Update documentation**
   - Update API documentation
   - Update architecture documentation
   - Update deployment guide
   - Update user guide

2. **Final testing**
   - End-to-end testing
   - Integration testing
   - Performance testing
   - Security testing

3. **Code review**
   - Review all changes
   - Fix issues
   - Optimize code
   - Finalize code

#### Deliverables
- Complete documentation
- Test results
- Code review report
- Final release

#### Risk Assessment
- **Risk**: Documentation gaps, missed issues
- **Mitigation**: Comprehensive review, testing
- **Impact**: Medium (affects maintainability)

#### Testing Strategy
- Comprehensive testing
- Documentation review
- Code review
- Final validation

#### Success Criteria
- ✅ Documentation complete
- ✅ All tests pass
- ✅ Code reviewed
- ✅ Ready for production

## Risk Assessment Summary

### High Risk Items

1. **Queue-Based Job System**
   - Risk: Task failures, queue backlog
   - Mitigation: Monitoring, error handling, Redis persistence
   - Contingency: Keep APScheduler as fallback initially

2. **Authentication (HousingWire)**
   - Risk: Authentication failures
   - Mitigation: Retry logic, clear error messages
   - Contingency: Manual authentication fallback

### Medium Risk Items

1. **File Downloads**
   - Risk: Storage permissions, disk space
   - Mitigation: Configuration, disk space checks
   - Contingency: Skip downloads if storage unavailable

2. **Parallel Execution**
   - Risk: Resource contention
   - Mitigation: Resource limits, monitoring
   - Contingency: Sequential execution fallback

### Low Risk Items

1. **Metadata Extraction**
   - Risk: Data quality
   - Mitigation: Testing, validation
   - Contingency: Basic metadata still works

2. **Progress CLI**
   - Risk: Complexity
   - Mitigation: Keep simple, good docs
   - Contingency: API still works

## Testing Strategy

### Unit Testing
- **Coverage Target**: 80%+
- **Tools**: pytest, pytest-cov
- **Focus**: Individual functions, error handling

### Integration Testing
- **Coverage Target**: Critical paths
- **Tools**: pytest, testcontainers
- **Focus**: End-to-end flows, database interactions

### Load Testing
- **Tools**: Locust, k6
- **Focus**: API endpoints, worker performance
- **Targets**: 100 concurrent requests, 3 parallel scrapers

### Performance Testing
- **Tools**: pytest-benchmark, profiling tools
- **Focus**: Query performance, scraper performance
- **Targets**: <100ms API response, <2s per URL scrape

## Success Metrics

### Phase 1 Success Criteria
- ✅ File downloads working
- ✅ Authentication working
- ✅ Queue system operational
- ✅ Parallel execution working
- ✅ 3 scrapers run simultaneously

### Phase 2 Success Criteria
- ✅ Advanced error handling implemented
- ✅ Comprehensive metadata extracted
- ✅ URL filtering working
- ✅ Specialized extraction working

### Phase 3 Success Criteria
- ✅ CLI tools available
- ✅ Enhanced progress tracking
- ✅ Real-time visualization
- ✅ CSV fallback working

### Phase 4 Success Criteria
- ✅ Content metrics calculated
- ✅ Performance optimized
- ✅ Documentation complete
- ✅ Production ready

## Timeline Summary

| Phase | Duration | Key Deliverables |
|-------|----------|-----------------|
| Phase 1 | Weeks 1-4 | File downloads, Authentication, Queue system, Parallel execution |
| Phase 2 | Weeks 5-8 | Error handling, Metadata, URL filtering, Specialized extraction |
| Phase 3 | Weeks 9-12 | CLI, Progress tracking, Visualization, CSV fallback |
| Phase 4 | Weeks 13-16 | Metrics, Normalization, Performance, Documentation |

**Total Duration**: 12-16 weeks

## Dependencies

### External Dependencies
- Redis (for RQ queue and results)
- PostgreSQL (database)
- Python packages (RQ, Redis, etc.)

### Internal Dependencies
- Phase 1 must complete before Phase 2 (queue system needed)
- Phase 2 can run in parallel with Phase 3
- Phase 4 depends on all previous phases

## Resource Requirements

### Development Team
- 1-2 Backend developers
- 1 DevOps engineer (for deployment)
- 1 QA engineer (for testing)

### Infrastructure
- Development environment
- Staging environment
- Production environment
- Redis instance
- PostgreSQL instance

## Conclusion

This roadmap provides a structured approach to addressing all identified gaps and enhancing the scraper platform. The phased approach allows for incremental delivery of value while managing risk. Critical fixes are prioritized in Phase 1, followed by high-priority enhancements, medium-priority improvements, and low-priority optimizations.

Success depends on:
- ✅ Clear prioritization
- ✅ Comprehensive testing
- ✅ Risk mitigation
- ✅ Regular progress reviews
- ✅ Flexibility to adjust based on findings

