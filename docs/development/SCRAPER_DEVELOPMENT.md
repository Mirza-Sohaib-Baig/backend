# Scraper Development Guide

## Overview

This guide explains how to add new scrapers to the Unified Web Scraper Platform.

## Scraper Architecture

All scrapers implement the `BaseScraper` interface defined in `app/scrapers/base.py`. This ensures consistency and allows the platform to work with any scraper implementation.

## Base Scraper Interface

### Required Methods

```python
class BaseScraper(ABC):
    @abstractmethod
    def get_name(self) -> str:
        """Get scraper name"""
        pass

    @abstractmethod
    def scrape_url(self, url: str) -> ScraperResult:
        """Scrape a single URL"""
        pass

    @abstractmethod
    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        """Scrape multiple URLs"""
        pass

    @abstractmethod
    def get_initial_urls(self) -> List[str]:
        """Get initial URLs to scrape (e.g., from sitemap)"""
        pass

    def resume_from_cursor(self, cursor_state: Dict[str, Any]) -> List[str]:
        """Resume scraping from cursor state (optional override)"""
        pass
```

### ScraperResult

All scrapers return `ScraperResult` objects:

```python
@dataclass
class ScraperResult:
    url: str
    title: Optional[str] = None
    content: Optional[str] = None
    excerpt: Optional[str] = None
    author: Optional[str] = None
    publication_date: Optional[datetime] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None
    success: bool = True
    error: Optional[str] = None
```

## Creating a New Scraper

### Step 1: Create Scraper Class

Create a new file in `app/scrapers/` (e.g., `app/scrapers/example.py`):

```python
from typing import List, Dict, Any, Optional
from datetime import datetime
import requests
from bs4 import BeautifulSoup

from app.scrapers.base import BaseScraper, ScraperResult
from app.core.logging_config import get_logger

logger = get_logger(__name__)

class ExampleScraper(BaseScraper):
    """Example scraper implementation"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = "https://example.com"
        self.sitemap_url = f"{self.base_url}/sitemap.xml"
    
    def get_name(self) -> str:
        return "example"
    
    def scrape_url(self, url: str) -> ScraperResult:
        """Scrape a single URL"""
        try:
            response = requests.get(url, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract data
            title = self._extract_title(soup)
            content = self._extract_content(soup)
            excerpt = self._extract_excerpt(soup)
            author = self._extract_author(soup)
            publication_date = self._extract_date(soup)
            category = self._extract_category(soup)
            tags = self._extract_tags(soup)
            
            return ScraperResult(
                url=url,
                title=title,
                content=content,
                excerpt=excerpt,
                author=author,
                publication_date=publication_date,
                category=category,
                tags=tags,
                success=True
            )
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            return ScraperResult(
                url=url,
                success=False,
                error=str(e)
            )
    
    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        """Scrape multiple URLs"""
        results = []
        for url in urls:
            result = self.scrape_url(url)
            results.append(result)
            # Add delay between requests
            time.sleep(self.delay)
        return results
    
    def get_initial_urls(self) -> List[str]:
        """Get URLs from sitemap"""
        try:
            response = requests.get(self.sitemap_url, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'xml')
            urls = [loc.text for loc in soup.find_all('loc')]
            
            return urls
        except Exception as e:
            logger.error(f"Error fetching sitemap: {e}")
            return []
    
    # Helper methods
    def _extract_title(self, soup: BeautifulSoup) -> Optional[str]:
        # Implementation
        pass
    
    def _extract_content(self, soup: BeautifulSoup) -> Optional[str]:
        # Implementation
        pass
    
    # ... other helper methods
```

### Step 2: Register Scraper in Factory

Add to `app/scrapers/factory.py`:

```python
from app.scrapers.example import ExampleScraper

class ScraperFactory:
    _scrapers: Dict[ScraperType, Type[BaseScraper]] = {
        ScraperType.REGGORA: ReggoraScraper,
        ScraperType.FANNIE_MAE: FannieMaeScraper,
        ScraperType.HOUSINGWIRE: HousingWireScraper,
        ScraperType.EXAMPLE: ExampleScraper,  # Add new scraper
    }
```

### Step 3: Add ScraperType Enum

Update `app/models/scraping_job.py`:

```python
class ScraperType(str, enum.Enum):
    """Scraper types"""
    REGGORA = "reggora"
    FANNIE_MAE = "fannie_mae"
    HOUSINGWIRE = "housingwire"
    EXAMPLE = "example"  # Add new scraper type
```

### Step 4: Create Database Models

Create scraper-specific models in `app/models/scraper_specific.py`:

```python
class ExampleArticle(Base):
    """Example scraper articles table"""
    __tablename__ = 'example_articles'
    
    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(1000), unique=True, nullable=False, index=True)
    title = Column(String(500))
    content = Column(Text)
    # ... other fields
```

### Step 5: Create Migration

```bash
alembic revision --autogenerate -m "Add example scraper tables"
alembic upgrade head
```

### Step 6: Add Save Method

Add save method to `app/services/scraper_service.py`:

```python
@staticmethod
def _save_example_data(db: Session, result: ScraperResult, job_id: int) -> int:
    """Save example scraper data"""
    # Implementation
    pass

@staticmethod
def _save_scraper_data(
    db: Session, result: ScraperResult, scraper_type: ScraperType, job_id: int
):
    """Save scraper data to scraper-specific tables"""
    if scraper_type == ScraperType.REGGORA:
        return ScraperService._save_reggora_data(db, result, job_id)
    elif scraper_type == ScraperType.FANNIE_MAE:
        return ScraperService._save_fannie_mae_data(db, result, job_id)
    elif scraper_type == ScraperType.HOUSINGWIRE:
        return ScraperService._save_housingwire_data(db, result, job_id)
    elif scraper_type == ScraperType.EXAMPLE:  # Add new scraper
        return ScraperService._save_example_data(db, result, job_id)
```

### Step 7: Add RQ Queue

Update `app/rq_config.py`:

```python
def initialize_queues():
    # ...
    example_queue = Queue('example', connection=conn)
    QUEUE_MAP.update({
        'example': example_queue,
    })
```

### Step 8: Add Configuration Options

Update `app/core/config.py`:

```python
# Scraper-specific delays
EXAMPLE_SCRAPER_DELAY: Optional[float] = Field(default=None, env="EXAMPLE_SCRAPER_DELAY")
EXAMPLE_SCRAPER_BATCH_SIZE: Optional[int] = Field(default=None, env="EXAMPLE_SCRAPER_BATCH_SIZE")

def get_scraper_delay(self, scraper_type: str) -> float:
    delay_map = {
        "example": self.EXAMPLE_SCRAPER_DELAY,  # Add new scraper
        # ...
    }
```

## Best Practices

### 1. Error Handling

Always handle errors gracefully:

```python
def scrape_url(self, url: str) -> ScraperResult:
    try:
        # Scraping logic
        return ScraperResult(url=url, success=True, ...)
    except requests.RequestException as e:
        logger.error(f"Request error for {url}: {e}")
        return ScraperResult(url=url, success=False, error=str(e))
    except Exception as e:
        logger.error(f"Unexpected error for {url}: {e}", exc_info=True)
        return ScraperResult(url=url, success=False, error=str(e))
```

### 2. Rate Limiting

Respect rate limits:

```python
def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
    results = []
    for url in urls:
        result = self.scrape_url(url)
        results.append(result)
        time.sleep(self.delay)  # Respect delay
    return results
```

### 3. Content Validation

Validate scraped content:

```python
def _extract_content(self, soup: BeautifulSoup) -> Optional[str]:
    content = soup.find('div', class_='content')
    if not content:
        return None
    
    text = content.get_text(strip=True)
    if len(text) < 50:  # Minimum content length
        return None
    
    return text
```

### 4. Logging

Use structured logging:

```python
from app.core.logging_config import get_logger

logger = get_logger(__name__)

logger.info(f"Starting to scrape {len(urls)} URLs")
logger.debug(f"Scraping URL: {url}")
logger.warning(f"Content too short for {url}")
logger.error(f"Error scraping {url}: {e}")
```

### 5. Metadata Extraction

Extract additional metadata:

```python
def scrape_url(self, url: str) -> ScraperResult:
    # ... extract basic fields
    
    metadata = {
        "images": self._extract_images(soup),
        "links": self._extract_links(soup),
        "word_count": len(content.split()) if content else 0,
    }
    
    return ScraperResult(
        url=url,
        # ... other fields
        metadata=metadata
    )
```

### 6. Resume Functionality

Implement resume support:

```python
def resume_from_cursor(self, cursor_state: Dict[str, Any]) -> List[str]:
    """Resume from last position"""
    all_urls = self.get_initial_urls()
    last_url = cursor_state.get("last_url")
    
    if last_url and last_url in all_urls:
        last_index = all_urls.index(last_url)
        return all_urls[last_index + 1:]
    
    return all_urls
```

## Advanced Features

### Authentication

If scraper requires authentication:

```python
class AuthenticatedScraper(BaseScraper):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.session = requests.Session()
        self._authenticate()
    
    def _authenticate(self):
        """Authenticate with the website"""
        login_url = "https://example.com/login"
        response = self.session.post(login_url, data={
            "username": self.config.get("username"),
            "password": self.config.get("password")
        })
        response.raise_for_status()
```

### Async Scraping

For async scrapers:

```python
import aiohttp
import asyncio

class AsyncScraper(BaseScraper):
    async def scrape_url_async(self, url: str) -> ScraperResult:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                content = await response.text()
                # Process content
                return ScraperResult(...)
    
    def scrape_batch(self, urls: List[str]) -> List[ScraperResult]:
        loop = asyncio.get_event_loop()
        tasks = [self.scrape_url_async(url) for url in urls]
        return loop.run_until_complete(asyncio.gather(*tasks))
```

### File Downloads

For scrapers that download files:

```python
def scrape_url(self, url: str) -> ScraperResult:
    response = requests.get(url, stream=True)
    
    if response.headers.get('content-type', '').startswith('application/'):
        # Download file
        file_path = self._download_file(url, response)
        metadata = {
            "local_file_path": file_path,
            "file_type": response.headers.get('content-type'),
            "is_binary": True
        }
        return ScraperResult(url=url, metadata=metadata, success=True)
    
    # Regular HTML scraping
    # ...
```

## Testing

### Unit Tests

Create tests in `tests/test_scrapers/`:

```python
import pytest
from app.scrapers.example import ExampleScraper

def test_example_scraper_get_name():
    scraper = ExampleScraper()
    assert scraper.get_name() == "example"

def test_example_scraper_scrape_url():
    scraper = ExampleScraper()
    result = scraper.scrape_url("https://example.com/article")
    assert result.success
    assert result.title is not None
    assert result.content is not None
```

### Integration Tests

Test with real URLs (use test fixtures):

```python
@pytest.fixture
def test_urls():
    return [
        "https://example.com/article1",
        "https://example.com/article2"
    ]

def test_example_scraper_batch(test_urls):
    scraper = ExampleScraper()
    results = scraper.scrape_batch(test_urls)
    assert len(results) == len(test_urls)
    assert all(r.success for r in results)
```

## Documentation

Document your scraper:

1. Add docstring to scraper class
2. Document configuration options
3. Document any special requirements
4. Add examples to documentation

## Example: Complete Scraper

See existing scrapers for complete examples:
- `app/scrapers/reggora.py` - Standard HTTP scraper
- `app/scrapers/fannie_mae.py` - Async scraper with file downloads
- `app/scrapers/housingwire.py` - Authenticated scraper with enhanced metadata







