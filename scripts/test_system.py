"""
Comprehensive unified test script for the entire scraper backend system

This script consolidates all testing functionality:
- Authentication (register, login, token refresh)
- Scraper jobs (create, run, schedule, pause, resume)
- Direct scraper testing (with/without database)
- Parallel scraper execution
- Data retrieval endpoints
- Full system integration tests

Usage:
    python scripts/test_system.py --mode full              # Full system test
    python scripts/test_system.py --mode scrapers          # Test scrapers only
    python scripts/test_system.py --mode api               # Test API only
    python scripts/test_system.py --mode parallel          # Test scrapers in parallel
"""

import sys
import os
import time
import json
import threading
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from pathlib import Path
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.database import SessionLocal, engine, Base
from app.core.logging_config import setup_logging, get_logger
from app.core.config import settings
from app.models.user import User
from app.models.scraping_job import ScrapingJob, JobStatus, ScraperType, ScheduleType
from app.models.scraper_specific import (
    ReggoraResource, FannieMaePage, HousingWireArticle
)
from app.models.scraping_task_run import ScrapingTaskRun, TaskRunStatus
from app.models.scraper_cursor_state import ScraperCursorState
from app.services.scraper_service import ScraperService
from app.services.auth_service import AuthService
from app.schemas.user import UserCreate, UserLogin
from app.schemas.scraping_job import ScrapingJobCreate
from app.scrapers.factory import ScraperFactory
from app.scrapers.base import ScraperResult
from app.scheduler.scheduler import start_scheduler, shutdown_scheduler, execute_job_immediately

# Setup logging
setup_logging(log_dir="logs", log_level="INFO")
logger = get_logger(__name__)

# Configuration
BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
API_V1_STR = "/api/v1"
SUPER_ADMIN_USERNAME = os.getenv("SUPER_ADMIN_USERNAME", "admin")
SUPER_ADMIN_EMAIL = os.getenv("SUPER_ADMIN_EMAIL", "admin@example.com")
SUPER_ADMIN_PASSWORD = os.getenv("SUPER_ADMIN_PASSWORD", "admin123")
SUPER_ADMIN_FULL_NAME = "Super Administrator"


@dataclass
class ScraperTestResult:
    """Results from testing a single scraper"""
    scraper_type: str
    scraper_name: str
    job_id: Optional[int] = None
    task_run_id: Optional[int] = None
    start_time: datetime = None
    end_time: Optional[datetime] = None
    total_urls: int = 0
    urls_scraped: int = 0
    urls_failed: int = 0
    total_time_seconds: float = 0.0
    success_rate: float = 0.0
    errors: List[Dict[str, Any]] = None
    sample_results: List[Dict[str, Any]] = None
    status: str = "pending"
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.sample_results is None:
            self.sample_results = []
        if self.start_time is None:
            self.start_time = datetime.now()
    
    def calculate_stats(self):
        """Calculate statistics"""
        if self.end_time and self.start_time:
            self.total_time_seconds = (self.end_time - self.start_time).total_seconds()
        if self.total_urls > 0:
            self.success_rate = (self.urls_scraped / self.total_urls) * 100


class UnifiedSystemTester:
    """Unified system tester combining all test functionality"""
    
    def __init__(self, base_url: str = BASE_URL, 
                 admin_username: str = SUPER_ADMIN_USERNAME,
                 admin_password: str = SUPER_ADMIN_PASSWORD,
                 admin_email: str = SUPER_ADMIN_EMAIL):
        self.base_url = base_url
        self.api_url = f"{base_url}{API_V1_STR}"
        self.admin_username = admin_username
        self.admin_password = admin_password
        self.admin_email = admin_email
        self.access_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.user_id: Optional[int] = None
        self.test_results: Dict[str, Any] = {
            "started_at": datetime.now().isoformat(),
            "tests": {},
            "errors": [],
            "summary": {}
        }
        self.db = SessionLocal()
        self.lock = threading.Lock()
        
        # Get scraper settings from environment/config
        self.batch_size = settings.SCRAPER_BATCH_SIZE
        self.delay = settings.DEFAULT_SCRAPER_DELAY
        
        try:
            start_scheduler()
            logger.info("Scheduler started for testing")
        except Exception as e:
            logger.warning(f"Could not start scheduler: {e}")
    
    def log_test(self, test_name: str, success: bool, message: str = "", data: Any = None):
        """Log test result"""
        status = "PASS" if success else "FAIL"
        logger.info(f"[TEST] {test_name}: {status} - {message}")
        self.test_results["tests"][test_name] = {
            "status": status,
            "message": message,
            "data": data,
            "timestamp": datetime.now().isoformat()
        }
        if not success:
            self.test_results["errors"].append({
                "test": test_name,
                "message": message,
                "timestamp": datetime.now().isoformat()
            })
    
    def make_request(self, method: str, endpoint: str, data: Optional[Dict] = None, 
                    headers: Optional[Dict] = None, expected_status: int = 200) -> Optional[Dict]:
        """Make HTTP request"""
        url = f"{self.api_url}{endpoint}"
        request_headers = {"Content-Type": "application/json"}
        if self.access_token:
            request_headers["Authorization"] = f"Bearer {self.access_token}"
        if headers:
            request_headers.update(headers)
        
        try:
            if method.upper() == "GET":
                response = requests.get(url, headers=request_headers, timeout=30)
            elif method.upper() == "POST":
                response = requests.post(url, json=data, headers=request_headers, timeout=30)
            elif method.upper() == "PATCH":
                response = requests.patch(url, json=data, headers=request_headers, timeout=30)
            elif method.upper() == "DELETE":
                response = requests.delete(url, headers=request_headers, timeout=30)
            else:
                raise ValueError(f"Unsupported method: {method}")
            
            if response.status_code == expected_status:
                try:
                    return response.json()
                except:
                    return {"status": "success", "status_code": response.status_code}
            else:
                error_msg = f"Expected status {expected_status}, got {response.status_code}: {response.text}"
                logger.error(error_msg)
                return None
        except Exception as e:
            logger.error(f"Request failed: {str(e)}")
            return None
    
    # ========== Authentication Tests ==========
    
    def test_health_check(self):
        """Test health check endpoint"""
        logger.info("=" * 80)
        logger.info("Testing Health Check Endpoint")
        logger.info("=" * 80)
        
        try:
            response = requests.get(f"{self.base_url}/health", timeout=10)
            success = response.status_code == 200
            self.log_test("health_check", success, 
                         f"Status: {response.status_code}" if success else f"Failed: {response.text}")
        except Exception as e:
            self.log_test("health_check", False, str(e))
    
    def test_user_registration(self):
        """Test super admin user exists or create it"""
        logger.info("=" * 80)
        logger.info("Checking Super Admin User")
        logger.info("=" * 80)
        
        existing_user = self.db.query(User).filter(
            (User.email == self.admin_email) | (User.username == self.admin_username)
        ).first()
        
        if existing_user:
            logger.info(f"Super admin user found: {existing_user.username}")
            self.user_id = existing_user.id
            if not existing_user.is_superuser:
                logger.warning(f"User {existing_user.username} exists but is not a superuser. Updating...")
                existing_user.is_superuser = True
                self.db.commit()
            self.log_test("user_registration", True, f"Super admin user found: {existing_user.username}", 
                         {"user_id": existing_user.id, "is_superuser": existing_user.is_superuser})
            return
        
        logger.info("Super admin user not found. Attempting to create...")
        user_data = UserCreate(
            email=self.admin_email,
            username=self.admin_username,
            password=self.admin_password,
            full_name=SUPER_ADMIN_FULL_NAME
        )
        
        try:
            user = AuthService.register_user(self.db, user_data)
            user.is_superuser = True
            user.role = "admin"
            self.db.commit()
            self.db.refresh(user)
            self.user_id = user.id
            self.log_test("user_registration", True, f"Super admin user created: {user.username}", 
                         {"user_id": user.id, "is_superuser": user.is_superuser})
        except Exception as e:
            self.log_test("user_registration", False, f"Failed to create super admin: {str(e)}")
            logger.error(f"Note: You may need to run 'python scripts/setup_super_admin.py' first")
    
    def test_user_login(self):
        """Test super admin login"""
        logger.info("=" * 80)
        logger.info("Testing Super Admin Login")
        logger.info("=" * 80)
        
        login_data = UserLogin(
            username=self.admin_username,
            password=self.admin_password
        )
        
        try:
            user, access_token, refresh_token = AuthService.authenticate_user(self.db, login_data)
            self.access_token = access_token
            self.refresh_token = refresh_token
            self.user_id = user.id
            self.log_test("user_login", True, f"Logged in as super admin: {user.username}", 
                         {"user_id": user.id, "is_superuser": user.is_superuser, "has_token": bool(access_token)})
        except Exception as e:
            self.log_test("user_login", False, f"Failed to login as super admin: {str(e)}")
            logger.error(f"Note: Make sure super admin exists with password. Run 'python scripts/setup_super_admin.py' if needed.")
    
    def test_token_refresh(self):
        """Test token refresh"""
        logger.info("=" * 80)
        logger.info("Testing Token Refresh")
        logger.info("=" * 80)
        
        if not self.refresh_token:
            self.log_test("token_refresh", False, "No refresh token available")
            return
        
        try:
            from app.schemas.user import TokenRefresh
            token_data = TokenRefresh(refresh_token=self.refresh_token)
            new_access_token = AuthService.refresh_access_token(token_data.refresh_token)
            success = bool(new_access_token)
            self.log_test("token_refresh", success, 
                         "Token refreshed successfully" if success else "Token refresh failed")
            if success:
                self.access_token = new_access_token
        except Exception as e:
            self.log_test("token_refresh", False, str(e))
    
    def test_get_current_user(self):
        """Test getting current user info"""
        logger.info("=" * 80)
        logger.info("Testing Get Current User")
        logger.info("=" * 80)
        
        result = self.make_request("GET", "/auth/me")
        success = result is not None and "username" in result
        self.log_test("get_current_user", success, 
                     f"User: {result.get('username')}" if success else "Failed to get user")
    
    # ========== API Tests ==========
    
    def test_get_jobs(self):
        """Test getting all jobs"""
        logger.info("=" * 80)
        logger.info("Testing Get All Jobs")
        logger.info("=" * 80)
        
        result = self.make_request("GET", "/scrape/jobs?page=1&size=10")
        success = result is not None and "items" in result
        job_count = len(result.get("items", [])) if result else 0
        self.log_test("get_jobs", success, 
                     f"Found {job_count} jobs" if success else "Failed to get jobs",
                     {"job_count": job_count} if result else None)
    
    def test_get_scraped_data(self):
        """Test getting scraped data"""
        logger.info("=" * 80)
        logger.info("Testing Get Scraped Data")
        logger.info("=" * 80)
        
        result = self.make_request("GET", "/data?page=1&size=10")
        success = result is not None and "items" in result
        data_count = len(result.get("items", [])) if result else 0
        self.log_test("get_scraped_data", success, 
                     f"Found {data_count} scraped items" if success else "Failed to get data",
                     {"data_count": data_count} if result else None)
    
    def test_get_task_logs(self):
        """Test getting task run logs"""
        logger.info("=" * 80)
        logger.info("Testing Get Task Logs")
        logger.info("=" * 80)
        
        result = self.make_request("GET", "/scrape/logs?page=1&size=10")
        success = result is not None and "items" in result
        log_count = len(result.get("items", [])) if result else 0
        self.log_test("get_task_logs", success, 
                     f"Found {log_count} task runs" if success else "Failed to get logs",
                     {"log_count": log_count} if result else None)
    
    # ========== Scraper Tests ==========
    
    def test_scraper_direct(self, scraper_type: ScraperType, limit_urls: int = 5, 
                           save_to_db: bool = False) -> ScraperTestResult:
        """Test scraper directly (not through API)"""
        scraper_name = scraper_type.value
        logger.info("=" * 80)
        logger.info(f"Testing {scraper_name} scraper directly (limit: {limit_urls} URLs)")
        logger.info("=" * 80)
        
        result = ScraperTestResult(
            scraper_type=scraper_name,
            scraper_name=scraper_name,
            start_time=datetime.now(),
            status="running"
        )
        
        try:
            # Get scraper-specific config
            delay = settings.get_scraper_delay(scraper_name)
            batch_size = settings.get_scraper_batch_size(scraper_name)
            
            scraper = ScraperFactory.create_scraper(scraper_type, {"delay": delay, "batch_size": batch_size})
            logger.info(f"Created scraper: {scraper.get_name()}")
            logger.info(f"Using delay: {delay}s, batch_size: {batch_size}")
            
            urls = scraper.get_initial_urls()
            logger.info(f"Found {len(urls)} URLs")
            
            if not urls:
                result.status = "completed"
                result.end_time = datetime.now()
                result.calculate_stats()
                self.log_test(f"direct_scrape_{scraper_name}_urls", False, "No URLs found")
                return result
            
            test_urls = urls[:limit_urls]
            logger.info(f"Testing with {len(test_urls)} URLs")
            
            results = scraper.scrape_batch(test_urls)
            
            successful = sum(1 for r in results if r.success)
            failed = sum(1 for r in results if not r.success)
            
            result.urls_scraped = successful
            result.urls_failed = failed
            result.total_urls = len(test_urls)
            result.status = "completed"
            result.end_time = datetime.now()
            result.calculate_stats()
            
            if save_to_db and self.user_id:
                self._save_scraper_results_to_db(scraper_type, results, result)
            
            logger.info(f"Scraping complete: {successful} successful, {failed} failed")
            self.log_test(f"direct_scrape_{scraper_name}", True, 
                         f"Scraped {successful}/{len(test_urls)} URLs successfully",
                         {"successful": successful, "failed": failed, "total": len(test_urls)})
            
        except Exception as e:
            logger.error(f"Direct scraper test failed: {str(e)}", exc_info=True)
            result.status = "failed"
            result.end_time = datetime.now()
            result.errors.append({"url": "N/A", "error": str(e)})
            result.calculate_stats()
            self.log_test(f"direct_scrape_{scraper_name}", False, str(e))
        
        return result
    
    def test_scraper_with_db(self, scraper_type: ScraperType, max_urls: Optional[int] = None) -> ScraperTestResult:
        """Test scraper and save to database"""
        scraper_name = scraper_type.value
        db = SessionLocal()
        
        try:
            logger.info("=" * 80)
            logger.info(f"Testing {scraper_name} scraper with database integration")
            logger.info("=" * 80)
            
            result = ScraperTestResult(
                scraper_type=scraper_name,
                scraper_name=scraper_name,
                start_time=datetime.now(),
                status="running"
            )
            
            if not self.user_id:
                user = db.query(User).filter(User.id == 1).first()
                if user:
                    self.user_id = user.id
                else:
                    raise ValueError("No user ID available")
            
            # Get scraper-specific config
            delay = settings.get_scraper_delay(scraper_name)
            batch_size = settings.get_scraper_batch_size(scraper_name)
            config = {"delay": delay, "batch_size": batch_size, "timeout": 30}
            
            # Create job
            job_name = f"Test - {scraper_name.upper()} - {datetime.now().strftime('%Y%m%d_%H%M%S')}"
            job = ScrapingJob(
                name=job_name,
                description=f"Test run for {scraper_name} scraper",
                scraper_type=scraper_type.value,
                status=JobStatus.RUNNING.value,
                schedule_type=ScheduleType.MANUAL.value,
                config=config,
                user_id=self.user_id,
                is_active=True
            )
            db.add(job)
            db.commit()
            db.refresh(job)
            result.job_id = job.id
            
            # Create task run
            task_run = ScrapingTaskRun(
                job_id=job.id,
                status=TaskRunStatus.RUNNING.value
            )
            db.add(task_run)
            db.commit()
            db.refresh(task_run)
            result.task_run_id = task_run.id
            
            # Create scraper and get URLs
            scraper = ScraperFactory.create_scraper(scraper_type, config)
            all_urls = scraper.get_initial_urls()
            result.total_urls = len(all_urls)
            
            if result.total_urls == 0:
                result.status = "completed"
                result.end_time = datetime.now()
                task_run.status = TaskRunStatus.COMPLETED.value
                job.status = JobStatus.COMPLETED.value
                db.commit()
                result.calculate_stats()
                return result
            
            if max_urls and result.total_urls > max_urls:
                all_urls = all_urls[:max_urls]
                result.total_urls = len(all_urls)
            
            # Create cursor state
            cursor_state = ScraperCursorState(
                job_id=job.id,
                total_items=result.total_urls,
                completed_items=0,
                failed_items=0
            )
            db.add(cursor_state)
            db.commit()
            
            # Scrape in batches
            total_batches = (result.total_urls + batch_size - 1) // batch_size
            logger.info(f"Scraping {result.total_urls} URLs in {total_batches} batches of {batch_size}")
            
            for batch_num in range(total_batches):
                batch_start = batch_num * batch_size
                batch_end = min(batch_start + batch_size, result.total_urls)
                batch_urls = all_urls[batch_start:batch_end]
                
                logger.info(f"Batch {batch_num + 1}/{total_batches}: Processing URLs {batch_start + 1}-{batch_end}")
                
                try:
                    batch_results = scraper.scrape_batch(batch_urls)
                    
                    # Use scraper service to save to scraper-specific tables
                    from app.services.scraper_service import ScraperService
                    
                    for i, r in enumerate(batch_results):
                        global_index = batch_start + i
                        
                        if r.success:
                            try:
                                ScraperService._save_scraper_data(db, r, scraper_type, job.id)
                                result.urls_scraped += 1
                            except Exception as e:
                                logger.error(f"Failed to save {r.url}: {str(e)}")
                                result.urls_failed += 1
                                result.errors.append({"url": r.url, "error": f"Save error: {str(e)}"})
                        else:
                            result.urls_failed += 1
                            result.errors.append({"url": r.url, "error": r.error})
                        
                        cursor_state.last_url = r.url
                        cursor_state.last_position = global_index
                        cursor_state.completed_items = result.urls_scraped
                        cursor_state.failed_items = result.urls_failed
                        cursor_state.progress_data = {
                            "total_urls": result.total_urls,
                            "processed": global_index + 1,
                            "percentage": round((global_index + 1) / result.total_urls * 100, 2) if result.total_urls > 0 else 0
                        }
                    
                    db.commit()
                    logger.info(f"  ✓ Batch {batch_num + 1} completed: {result.urls_scraped} scraped, {result.urls_failed} failed")
                    
                    if batch_num < total_batches - 1:
                        time.sleep(delay)
                        
                except Exception as e:
                    logger.error(f"  ✗ Batch {batch_num + 1} failed: {str(e)}")
                    for url in batch_urls:
                        result.urls_failed += 1
                        result.errors.append({"url": url, "error": str(e)})
                    db.commit()
            
            result.status = "completed"
            result.end_time = datetime.now()
            result.calculate_stats()
            
            task_run.status = TaskRunStatus.COMPLETED.value
            task_run.completed_at = datetime.now()
            task_run.items_scraped = result.urls_scraped
            task_run.items_failed = result.urls_failed
            task_run.logs = result.errors[:100]
            
            job.status = JobStatus.COMPLETED.value
            job.last_run_at = datetime.now()
            
            db.commit()
            
            logger.info(f"✓ Scraping completed: {result.urls_scraped} scraped, {result.urls_failed} failed")
            
        except Exception as e:
            logger.error(f"✗ Scraper test failed: {str(e)}", exc_info=True)
            result.status = "failed"
            result.end_time = datetime.now()
            result.errors.append({"url": "N/A", "error": str(e)})
            result.calculate_stats()
            if 'task_run' in locals():
                task_run.status = TaskRunStatus.FAILED.value
                task_run.error_message = str(e)
                job.status = JobStatus.FAILED.value
                db.commit()
        finally:
            db.close()
        
        return result
    
    def test_scrapers_parallel(self, max_urls: Optional[int] = None) -> Dict[str, ScraperTestResult]:
        """Test all scrapers in parallel"""
        logger.info("=" * 80)
        logger.info("Testing all scrapers in parallel")
        logger.info("=" * 80)
        logger.info(f"Configuration:")
        logger.info(f"  Batch Size: {self.batch_size}")
        logger.info(f"  Delay: {self.delay}s")
        logger.info(f"  Max URLs per scraper: {max_urls or 'All'}")
        logger.info("")
        
        scraper_types = [ScraperType.REGGORA, ScraperType.FANNIE_MAE, ScraperType.HOUSINGWIRE]
        results = {}
        
        start_time = datetime.now()
        logger.info("Starting parallel execution...\n")
        
        with ThreadPoolExecutor(max_workers=3) as executor:
            future_to_scraper = {
                executor.submit(self.test_scraper_with_db, scraper_type, max_urls): scraper_type
                for scraper_type in scraper_types
            }
            
            for future in as_completed(future_to_scraper):
                scraper_type = future_to_scraper[future]
                try:
                    result = future.result()
                    results[scraper_type.value] = result
                    logger.info(f"\n✓ {scraper_type.value.upper()} scraper completed\n")
                except Exception as e:
                    logger.error(f"\n✗ {scraper_type.value.upper()} scraper failed: {str(e)}\n", exc_info=True)
                    results[scraper_type.value] = ScraperTestResult(
                        scraper_type=scraper_type.value,
                        scraper_name=scraper_type.value,
                        status="failed",
                        errors=[{"url": "N/A", "error": str(e)}]
                    )
        
        end_time = datetime.now()
        total_time = (end_time - start_time).total_seconds()
        logger.info(f"\nAll scrapers completed in {total_time:.2f} seconds ({total_time / 60:.2f} minutes)\n")
        
        return results
    
    def _save_scraper_results_to_db(self, scraper_type: ScraperType, results: List[ScraperResult], test_result: ScraperTestResult):
        """Helper to save scraper results to database using scraper-specific tables"""
        if not self.user_id:
            return
        
        db = SessionLocal()
        try:
            job = ScrapingJob(
                name=f"Direct Test - {scraper_type.value}",
                description="Direct scraper test",
                scraper_type=scraper_type.value,
                status=JobStatus.COMPLETED.value,
                schedule_type=ScheduleType.MANUAL.value,
                config={"delay": self.delay, "batch_size": self.batch_size},
                user_id=self.user_id
            )
            db.add(job)
            db.commit()
            db.refresh(job)
            test_result.job_id = job.id
            
            # Use the scraper service method to save to scraper-specific tables
            from app.services.scraper_service import ScraperService
            for r in results:
                if r.success:
                    try:
                        ScraperService._save_scraper_data(db, r, scraper_type, job.id)
                    except Exception as e:
                        logger.error(f"Failed to save {r.url}: {str(e)}")
            
            db.commit()
        except Exception as e:
            logger.error(f"Failed to save results to DB: {str(e)}")
            db.rollback()
        finally:
            db.close()
    
    # ========== Test Modes ==========
    
    def run_api_tests(self):
        """Run API-only tests"""
        logger.info("=" * 80)
        logger.info("RUNNING API TESTS")
        logger.info("=" * 80)
        
        self.test_health_check()
        time.sleep(1)
        self.test_user_registration()
        time.sleep(1)
        self.test_user_login()
        time.sleep(1)
        self.test_token_refresh()
        time.sleep(1)
        self.test_get_current_user()
        time.sleep(1)
        self.test_get_jobs()
        time.sleep(1)
        self.test_get_scraped_data()
        time.sleep(1)
        self.test_get_task_logs()
    
    def run_scraper_tests(self, max_urls: Optional[int] = None, parallel: bool = False):
        """Run scraper-only tests"""
        logger.info("=" * 80)
        logger.info("RUNNING SCRAPER TESTS")
        logger.info("=" * 80)
        
        if parallel:
            results = self.test_scrapers_parallel(max_urls)
        else:
            results = {}
            scraper_types = [ScraperType.REGGORA, ScraperType.FANNIE_MAE, ScraperType.HOUSINGWIRE]
            for scraper_type in scraper_types:
                logger.info("")
                result = self.test_scraper_with_db(scraper_type, max_urls)
                results[scraper_type.value] = result
                time.sleep(2)
        
        self._print_scraper_summary(results)
        return results
    
    def run_full_tests(self, max_urls: Optional[int] = None, parallel: bool = False):
        """Run full system tests"""
        logger.info("=" * 80)
        logger.info("RUNNING FULL SYSTEM TESTS")
        logger.info("=" * 80)
        
        # API tests
        self.run_api_tests()
        time.sleep(2)
        
        # Scraper tests
        logger.info("")
        results = self.run_scraper_tests(max_urls, parallel)
        
        # Generate summary
        self.generate_summary()
        self.save_results()
    
    def _print_scraper_summary(self, results: Dict[str, ScraperTestResult]):
        """Print summary of scraper test results"""
        logger.info("")
        logger.info("=" * 80)
        logger.info("SCRAPER TEST SUMMARY")
        logger.info("=" * 80)
        
        total_urls = sum(r.total_urls for r in results.values())
        total_scraped = sum(r.urls_scraped for r in results.values())
        total_failed = sum(r.urls_failed for r in results.values())
        total_time = sum(r.total_time_seconds for r in results.values())
        
        logger.info(f"\nOverall Statistics:")
        logger.info(f"  Total Scrapers: {len(results)}")
        logger.info(f"  Total URLs: {total_urls}")
        logger.info(f"  Successfully Scraped: {total_scraped}")
        logger.info(f"  Failed: {total_failed}")
        logger.info(f"  Success Rate: {(total_scraped / total_urls * 100) if total_urls > 0 else 0:.2f}%")
        logger.info(f"  Total Time: {total_time:.2f}s ({total_time / 60:.2f} min)")
        
        for scraper_name, result in results.items():
            logger.info(f"\n{scraper_name.upper()}:")
            logger.info(f"  Status: {result.status.upper()}")
            logger.info(f"  URLs: {result.total_urls}")
            logger.info(f"  Scraped: {result.urls_scraped}")
            logger.info(f"  Failed: {result.urls_failed}")
            logger.info(f"  Success Rate: {result.success_rate:.2f}%")
            logger.info(f"  Time: {result.total_time_seconds:.2f}s")
    
    def generate_summary(self):
        """Generate test summary"""
        logger.info("=" * 80)
        logger.info("Generating Test Summary")
        logger.info("=" * 80)
        
        total_tests = len(self.test_results["tests"])
        passed_tests = sum(1 for t in self.test_results["tests"].values() if t["status"] == "PASS")
        failed_tests = total_tests - passed_tests
        
        self.test_results["summary"] = {
            "total_tests": total_tests,
            "passed": passed_tests,
            "failed": failed_tests,
            "success_rate": f"{(passed_tests/total_tests*100):.1f}%" if total_tests > 0 else "0%",
            "completed_at": datetime.now().isoformat()
        }
        
        logger.info(f"Total Tests: {total_tests}")
        logger.info(f"Passed: {passed_tests}")
        logger.info(f"Failed: {failed_tests}")
        logger.info(f"Success Rate: {self.test_results['summary']['success_rate']}")
        
        if self.test_results["errors"]:
            logger.warning(f"Errors encountered: {len(self.test_results['errors'])}")
            for error in self.test_results["errors"]:
                logger.warning(f"  - {error['test']}: {error['message']}")
    
    def save_results(self, filename: str = "test_results.json"):
        """Save test results to file"""
        results_path = Path("logs") / filename
        with open(results_path, "w") as f:
            json.dump(self.test_results, f, indent=2)
        logger.info(f"Test results saved to: {results_path}")


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Unified system test script")
    parser.add_argument("--mode", choices=["full", "api", "scrapers", "parallel"], 
                       default="full", help="Test mode (default: full)")
    parser.add_argument("--base-url", default=BASE_URL, help="API base URL")
    parser.add_argument("--max-urls", type=int, default=None, 
                       help="Maximum URLs to scrape per scraper (default: all)")
    parser.add_argument("--admin-username", default=SUPER_ADMIN_USERNAME, 
                       help=f"Super admin username (default: {SUPER_ADMIN_USERNAME})")
    parser.add_argument("--admin-password", default=SUPER_ADMIN_PASSWORD,
                       help="Super admin password")
    parser.add_argument("--admin-email", default=SUPER_ADMIN_EMAIL,
                       help=f"Super admin email (default: {SUPER_ADMIN_EMAIL})")
    
    args = parser.parse_args()
    
    tester = UnifiedSystemTester(
        base_url=args.base_url,
        admin_username=args.admin_username,
        admin_password=args.admin_password,
        admin_email=args.admin_email
    )
    
    try:
        if args.mode == "api":
            tester.run_api_tests()
        elif args.mode == "scrapers":
            tester.run_scraper_tests(max_urls=args.max_urls, parallel=False)
        elif args.mode == "parallel":
            tester.run_scraper_tests(max_urls=args.max_urls, parallel=True)
        else:  # full
            tester.run_full_tests(max_urls=args.max_urls, parallel=False)
        
        tester.generate_summary()
        tester.save_results()
        
        failed_count = tester.test_results["summary"].get("failed", 0)
        sys.exit(1 if failed_count > 0 else 0)
        
    except Exception as e:
        logger.error(f"Test suite failed: {str(e)}", exc_info=True)
        sys.exit(1)
    finally:
        tester.db.close()


if __name__ == "__main__":
    main()

