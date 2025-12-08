# Troubleshooting Guide

## Common Issues and Solutions

### Database Issues

#### Database Connection Error

**Symptoms:**
- `sqlalchemy.exc.OperationalError: could not connect to server`
- `FATAL: password authentication failed`

**Solutions:**
1. Verify PostgreSQL is running:
   ```bash
   pg_isready
   # or
   sudo systemctl status postgresql
   ```

2. Check `DATABASE_URL` in `.env`:
   ```bash
   # Format: postgresql://user:password@host:port/database
   DATABASE_URL=postgresql://scraper_user:password@localhost:5432/scraper_db
   ```

3. Test connection manually:
   ```bash
   psql -U scraper_user -d scraper_db -h localhost
   ```

4. Verify database exists:
   ```bash
   psql -U postgres -c "\l" | grep scraper_db
   ```

5. Create database if missing:
   ```bash
   createdb -U postgres scraper_db
   ```

#### Migration Errors

**Symptoms:**
- `alembic.util.exc.CommandError: Target database is not up to date`
- `alembic.util.exc.CommandError: Can't locate revision identified by`

**Solutions:**
1. Check current migration status:
   ```bash
   alembic current
   alembic history
   ```

2. Upgrade to head:
   ```bash
   alembic upgrade head
   ```

3. If stuck, check migration files in `alembic/versions/`

4. For development, you can reset (⚠️ **WARNING**: Deletes all data):
   ```bash
   # Drop and recreate database
   dropdb scraper_db
   createdb scraper_db
   alembic upgrade head
   ```

### Redis Issues

#### Redis Connection Error

**Symptoms:**
- `redis.exceptions.ConnectionError: Error connecting to Redis`
- `No module named 'redis'`

**Solutions:**
1. Verify Redis is running:
   ```bash
   redis-cli ping
   # Should return: PONG
   ```

2. Check `REDIS_URL` in `.env`:
   ```bash
   REDIS_URL=redis://localhost:6379/0
   ```

3. Start Redis:
   ```bash
   # Linux/macOS
   redis-server
   
   # Windows (WSL)
   redis-server
   
   # Systemd
   sudo systemctl start redis
   ```

4. Test connection:
   ```bash
   redis-cli -h localhost -p 6379 ping
   ```

#### Jobs Not Processing

**Symptoms:**
- Jobs enqueued but not executing
- No worker logs

**Solutions:**
1. Verify workers are running:
   ```bash
   # Check if worker process is running
   ps aux | grep "app.workers.worker"
   ```

2. Start workers:
   ```bash
   python -m app.workers.worker
   ```

3. Check worker logs for errors

4. Verify queue names match:
   - Job scraper type must match queue name
   - Check `app/rq_config.py` for queue names

5. Check Redis connection from worker:
   ```bash
   python -c "from app.rq_config import get_redis_connection; get_redis_connection().ping()"
   ```

### Authentication Issues

#### JWT Token Errors

**Symptoms:**
- `401 Unauthorized`
- `jwt.exceptions.DecodeError`

**Solutions:**
1. Verify `SECRET_KEY` is set in `.env`:
   ```bash
   # Generate new key if needed
   python scripts/generate_secret_key.py
   ```

2. Ensure `SECRET_KEY` is consistent across instances

3. Check token expiration:
   - Access tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES`
   - Use refresh token to get new access token

4. Verify token format:
   ```bash
   # Token should be in Authorization header:
   Authorization: Bearer <token>
   ```

#### Permission Denied

**Symptoms:**
- `403 Forbidden`
- `Permission denied: job:create`

**Solutions:**
1. Check user roles:
   ```bash
   # Via API
   GET /api/v1/permissions/users/{user_id}/roles
   ```

2. Verify user has required permissions

3. Assign roles to user:
   ```bash
   POST /api/v1/permissions/users/{user_id}/roles
   {
     "role_ids": [1, 2]
   }
   ```

### Scraper Issues

#### Scraper Not Found

**Symptoms:**
- `ValueError: Unknown scraper type: example`
- `No queue found for scraper type`

**Solutions:**
1. Verify scraper type is registered in `app/scrapers/factory.py`

2. Check `ScraperType` enum in `app/models/scraping_job.py`

3. Ensure queue exists in `app/rq_config.py`

#### Scraping Errors

**Symptoms:**
- Jobs failing with scraping errors
- Empty content in results

**Solutions:**
1. Check scraper logs:
   ```bash
   tail -f logs/reggora.log
   tail -f logs/housingwire.log
   tail -f logs/fannie_mae.log
   ```

2. Verify scraper configuration:
   - Check delays are appropriate
   - Verify timeout settings
   - Check batch sizes

3. Test scraper manually:
   ```python
   from app.scrapers.factory import ScraperFactory
   from app.models.scraping_job import ScraperType
   
   scraper = ScraperFactory.create_scraper(ScraperType.REGGORA)
   result = scraper.scrape_url("https://example.com")
   print(result)
   ```

4. Check network connectivity:
   ```bash
   curl -I https://example.com
   ```

#### Rate Limiting

**Symptoms:**
- `429 Too Many Requests`
- Jobs failing with rate limit errors

**Solutions:**
1. Increase delays in scraper configuration:
   ```json
   {
     "delay": 2.0
   }
   ```

2. Configure scraper-specific delays in `.env`:
   ```bash
   REGGORA_SCRAPER_DELAY=2.0
   HOUSINGWIRE_SCRAPER_DELAY=3.0
   ```

3. Reduce batch sizes:
   ```json
   {
     "batch_size": 25
   }
   ```

### Logging Issues

#### Logs Not Appearing

**Symptoms:**
- No log files created
- Empty log files

**Solutions:**
1. Check `logs/` directory exists:
   ```bash
   mkdir -p logs
   ```

2. Verify write permissions:
   ```bash
   chmod 755 logs
   ```

3. Check logging configuration in `app/core/logging_config.py`

4. Verify log level in `.env`:
   ```bash
   DEBUG=True  # For more verbose logging
   ```

#### Log Rotation Issues

**Symptoms:**
- Log files growing too large
- Rotation not working

**Solutions:**
1. Check log rotation configuration in `app/core/logging_config.py`

2. Manually rotate logs if needed:
   ```bash
   mv logs/app.log logs/app.log.old
   touch logs/app.log
   ```

3. Verify file permissions allow rotation

### Performance Issues

#### Slow Scraping

**Symptoms:**
- Jobs taking too long
- Timeout errors

**Solutions:**
1. Increase timeout:
   ```json
   {
     "timeout": 60
   }
   ```

2. Reduce batch sizes

3. Check network latency

4. Optimize scraper code

#### High Memory Usage

**Symptoms:**
- Out of memory errors
- System slowdown

**Solutions:**
1. Reduce number of workers

2. Reduce batch sizes

3. Process URLs in smaller batches

4. Monitor memory usage:
   ```bash
   top
   # or
   htop
   ```

#### Database Performance

**Symptoms:**
- Slow queries
- Connection timeouts

**Solutions:**
1. Add database indexes (see migrations)

2. Increase connection pool size:
   ```python
   # app/core/database.py
   pool_size=20,
   max_overflow=40,
   ```

3. Optimize queries (use eager loading, avoid N+1)

4. Monitor slow queries in PostgreSQL logs

### Windows-Specific Issues

#### Worker Issues on Windows

**Symptoms:**
- Workers not starting
- Fork errors

**Solutions:**
1. Workers automatically use `SimpleWorker` on Windows
2. Verify `sys.platform == 'win32'` detection
3. Check worker logs for specific errors

#### File Locking Issues

**Symptoms:**
- Log rotation errors
- Permission denied errors

**Solutions:**
1. Log rotation handles Windows file locking automatically
2. Ensure files are not open in other applications
3. Check file permissions

## Getting More Help

### Check Logs

Always check logs first:
```bash
# Application logs
tail -f logs/app.log

# Error logs
tail -f logs/error.log

# Scraper-specific logs
tail -f logs/reggora.log
```

### Enable Debug Mode

Enable debug mode for more verbose logging:
```bash
# In .env
DEBUG=True
DB_ECHO=True
```

### Check System Resources

```bash
# CPU and memory
top

# Disk space
df -h

# Network
netstat -an | grep LISTEN
```

### Verify Services

```bash
# PostgreSQL
pg_isready

# Redis
redis-cli ping

# Check ports
netstat -tuln | grep -E '5432|6379|8000'
```

## Reporting Issues

When reporting issues, include:

1. Error messages and stack traces
2. Relevant log entries
3. Configuration (sanitized, no secrets)
4. Steps to reproduce
5. Environment details (OS, Python version, etc.)







