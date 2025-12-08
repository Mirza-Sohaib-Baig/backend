# Deployment Guide

## Overview

This guide covers deploying the Unified Web Scraper Platform to production environments.

## Prerequisites

- Python 3.9+
- PostgreSQL 12+
- Redis (for RQ queue system)
- Systemd or similar process manager (Linux)
- Reverse proxy (Nginx, Apache, etc.)

## Pre-Deployment Checklist

- [ ] Set `DEBUG=False` in `.env`
- [ ] Generate strong `SECRET_KEY`
- [ ] Configure proper `CORS_ORIGINS`
- [ ] Set up PostgreSQL database
- [ ] Configure Redis with persistence
- [ ] Set up SSL/TLS certificates
- [ ] Configure firewall rules
- [ ] Set up monitoring and logging
- [ ] Configure backup strategy

## Database Setup

### PostgreSQL Configuration

1. **Create Database:**
```bash
sudo -u postgres psql
CREATE DATABASE scraper_db;
CREATE USER scraper_user WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE scraper_db TO scraper_user;
\q
```

2. **Run Migrations:**
```bash
alembic upgrade head
```

3. **Initialize Database:**
```bash
python scripts/setup_db.py
```

### Database Connection Pooling

Configure PostgreSQL connection pooling in `app/core/database.py`:

```python
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=20,
    max_overflow=40,
    pool_pre_ping=True,
)
```

## Redis Setup

### Install Redis

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install redis-server
```

**CentOS/RHEL:**
```bash
sudo yum install redis
```

### Configure Redis

Edit `/etc/redis/redis.conf`:

```conf
# Enable persistence
save 900 1
save 300 10
save 60 10000

# Set password (recommended)
requirepass your_redis_password

# Bind to localhost or specific IP
bind 127.0.0.1
```

### Start Redis

```bash
sudo systemctl start redis
sudo systemctl enable redis
```

### Test Redis Connection

```bash
redis-cli ping
# Should return: PONG
```

## Application Deployment

### 1. Clone Repository

```bash
git clone <repository-url>
cd backend
```

### 2. Create Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
cp env.example .env
# Edit .env with production values
```

### 5. Run Migrations

```bash
alembic upgrade head
```

### 6. Initialize Database

```bash
python scripts/setup_db.py
```

## Running with Gunicorn

### Install Gunicorn

```bash
pip install gunicorn
```

### Run with Gunicorn

```bash
gunicorn app.main:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --access-logfile - \
    --error-logfile -
```

### Gunicorn Configuration File

Create `gunicorn.conf.py`:

```python
import multiprocessing

bind = "0.0.0.0:8000"
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
timeout = 30
keepalive = 2
max_requests = 1000
max_requests_jitter = 50
accesslog = "-"
errorlog = "-"
loglevel = "info"
```

Run with config file:
```bash
gunicorn app.main:app -c gunicorn.conf.py
```

## Systemd Service

### Create Service File

Create `/etc/systemd/system/scraper-api.service`:

```ini
[Unit]
Description=Unified Web Scraper Platform API
After=network.target postgresql.service redis.service

[Service]
Type=notify
User=www-data
Group=www-data
WorkingDirectory=/path/to/backend
Environment="PATH=/path/to/backend/venv/bin"
ExecStart=/path/to/backend/venv/bin/gunicorn app.main:app -c gunicorn.conf.py
ExecReload=/bin/kill -s HUP $MAINPID
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Enable and Start Service

```bash
sudo systemctl daemon-reload
sudo systemctl enable scraper-api
sudo systemctl start scraper-api
sudo systemctl status scraper-api
```

## RQ Workers

### Create Worker Service File

Create `/etc/systemd/system/scraper-worker.service`:

```ini
[Unit]
Description=Unified Web Scraper Platform RQ Worker
After=network.target redis.service

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/path/to/backend
Environment="PATH=/path/to/backend/venv/bin"
ExecStart=/path/to/backend/venv/bin/python -m app.workers.worker
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Enable and Start Worker

```bash
sudo systemctl daemon-reload
sudo systemctl enable scraper-worker
sudo systemctl start scraper-worker
```

### Multiple Workers

For production, run multiple workers for different queues:

```ini
# scraper-worker-fannie-mae.service
ExecStart=/path/to/backend/venv/bin/python -m app.workers.worker fannie_mae

# scraper-worker-housingwire.service
ExecStart=/path/to/backend/venv/bin/python -m app.workers.worker housingwire

# scraper-worker-reggora.service
ExecStart=/path/to/backend/venv/bin/python -m app.workers.worker reggora
```

## Nginx Configuration

### Install Nginx

```bash
sudo apt-get install nginx
```

### Configure Nginx

Create `/etc/nginx/sites-available/scraper-api`:

```nginx
upstream scraper_api {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name api.example.com;

    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name api.example.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    # SSL configuration
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;

    # Logging
    access_log /var/log/nginx/scraper-api-access.log;
    error_log /var/log/nginx/scraper-api-error.log;

    # Client body size
    client_max_body_size 10M;

    location / {
        proxy_pass http://scraper_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
    }

    # WebSocket support (if needed)
    location /ws {
        proxy_pass http://scraper_api;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

### Enable Site

```bash
sudo ln -s /etc/nginx/sites-available/scraper-api /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

## RQ Dashboard

### Install RQ Dashboard

```bash
pip install rq-dashboard
```

### Run RQ Dashboard

```bash
rq-dashboard --redis-url redis://localhost:6379/0
```

### Systemd Service for RQ Dashboard

Create `/etc/systemd/system/rq-dashboard.service`:

```ini
[Unit]
Description=RQ Dashboard
After=network.target redis.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/path/to/backend
Environment="PATH=/path/to/backend/venv/bin"
ExecStart=/path/to/backend/venv/bin/rq-dashboard --redis-url redis://localhost:6379/0
Restart=always

[Install]
WantedBy=multi-user.target
```

## Monitoring

### Log Monitoring

Monitor application logs:
```bash
tail -f logs/app.log
tail -f logs/error.log
```

### System Monitoring

Use monitoring tools like:
- **Prometheus** + **Grafana**
- **Datadog**
- **New Relic**
- **Sentry** (error tracking)

### Health Checks

The application provides a health check endpoint:
```bash
curl http://localhost:8000/health
```

## Backup Strategy

### Database Backups

**Automated PostgreSQL Backup:**
```bash
# Create backup script
cat > /usr/local/bin/backup-db.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/backups/postgresql"
DATE=$(date +%Y%m%d_%H%M%S)
pg_dump -U scraper_user scraper_db > "$BACKUP_DIR/scraper_db_$DATE.sql"
# Keep only last 7 days
find $BACKUP_DIR -name "*.sql" -mtime +7 -delete
EOF

chmod +x /usr/local/bin/backup-db.sh

# Add to crontab
0 2 * * * /usr/local/bin/backup-db.sh
```

### Redis Backups

Redis persistence is configured in `redis.conf`. For additional backups:

```bash
# Create backup script
cat > /usr/local/bin/backup-redis.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/backups/redis"
DATE=$(date +%Y%m%d_%H%M%S)
redis-cli --rdb "$BACKUP_DIR/dump_$DATE.rdb"
find $BACKUP_DIR -name "*.rdb" -mtime +7 -delete
EOF

chmod +x /usr/local/bin/backup-redis.sh
```

## Security Considerations

1. **Firewall Configuration**
   - Only expose necessary ports (80, 443)
   - Restrict database and Redis access

2. **SSL/TLS**
   - Use Let's Encrypt for free SSL certificates
   - Configure strong SSL ciphers

3. **Secrets Management**
   - Never commit `.env` files
   - Use secret management tools (HashiCorp Vault, AWS Secrets Manager)

4. **Rate Limiting**
   - Consider implementing rate limiting
   - Use Nginx rate limiting or application-level rate limiting

5. **Input Validation**
   - All inputs are validated via Pydantic schemas
   - SQL injection prevented via SQLAlchemy ORM

## Windows Deployment

For Windows deployments:

1. Use **NSSM** (Non-Sucking Service Manager) to run as Windows services
2. Use **IIS** with **HttpPlatformHandler** as reverse proxy
3. Workers automatically use `SimpleWorker` on Windows
4. See [Windows Setup](WINDOWS_SETUP.md) for details

## Troubleshooting

### Service Won't Start

1. Check logs: `sudo journalctl -u scraper-api -n 50`
2. Verify environment variables
3. Check database connection
4. Verify Redis connection

### Workers Not Processing Jobs

1. Check worker logs
2. Verify Redis connection
3. Check queue names match
4. Verify workers are listening to correct queues

### High Memory Usage

1. Reduce number of workers
2. Reduce batch sizes
3. Increase worker timeout
4. Monitor for memory leaks

## Scaling

### Horizontal Scaling

1. Run multiple API instances behind load balancer
2. Use shared Redis for job queues
3. Use shared PostgreSQL database
4. Configure sticky sessions if needed

### Vertical Scaling

1. Increase worker count
2. Increase database connection pool
3. Increase Redis memory
4. Optimize database queries







