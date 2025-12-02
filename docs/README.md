# Documentation Index

Welcome to the Unified Web Scraper Platform documentation. This index provides an overview of all available documentation.

## Getting Started

- **[Quick Start Guide](getting_started/QUICKSTART.md)** - Get up and running quickly
- **[Configuration Guide](configuration/CONFIGURATION.md)** - Detailed configuration options

## Architecture & Design

- **[Architecture Overview](architecture/ARCHITECTURE.md)** - System design and components
- **[Database Schema](architecture/DATABASE_SCHEMA.md)** - Complete database structure

## API Documentation

- **[API Reference](api/API_REFERENCE.md)** - Complete API endpoint documentation

## Development

- **[Development Guide](development/DEVELOPMENT.md)** - Setting up development environment
- **[Scraper Development Guide](development/SCRAPER_DEVELOPMENT.md)** - How to add new scrapers

## Deployment

- **[Deployment Guide](deployment/DEPLOYMENT.md)** - Production deployment instructions
- **[RQ Setup Guide](deployment/RQ_SETUP.md)** - Redis Queue configuration (if exists)
- **[Windows Setup](deployment/WINDOWS_SETUP.md)** - Windows-specific setup (if exists)

## Features

- **[RBAC System](features/RBAC.md)** - Role-based access control documentation
- **[Job Scheduling](features/JOB_SCHEDULING.md)** - Scheduling system details
- **[Scraper Details](features/SCRAPERS.md)** - Individual scraper documentation (if exists)

## Troubleshooting

- **[Troubleshooting Guide](troubleshooting/TROUBLESHOOTING.md)** - Common issues and solutions
- **[Logging Guide](troubleshooting/LOGGING.md)** - Understanding log files (if exists)

## Additional Resources

- **[HousingWire Scraper Improvements](../HOUSINGWIRE_SCRAPER_IMPROVEMENTS.md)** - HousingWire scraper enhancements

## Documentation Structure

```
docs/
├── getting_started/      # Quick start guides
├── architecture/         # System architecture
├── api/                  # API documentation
├── development/          # Development guides
├── deployment/           # Deployment guides
├── features/             # Feature documentation
└── troubleshooting/      # Troubleshooting guides
```

## Quick Links

- [Main README](../README.md) - Project overview
- [API Documentation](http://localhost:8000/docs) - Interactive API docs (when server is running)
- [ReDoc](http://localhost:8000/redoc) - Alternative API documentation

## Contributing to Documentation

When adding new features or making changes:

1. Update relevant documentation files
2. Add examples where appropriate
3. Update this index if adding new sections
4. Keep documentation in sync with code changes

## Getting Help

- Check [Troubleshooting Guide](troubleshooting/TROUBLESHOOTING.md) for common issues
- Review [API Reference](api/API_REFERENCE.md) for endpoint details
- Check application logs in `logs/` directory
- Review [Architecture Overview](architecture/ARCHITECTURE.md) for system understanding
