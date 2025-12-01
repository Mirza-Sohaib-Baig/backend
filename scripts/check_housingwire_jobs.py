"""
Diagnostic script to check HousingWire job status
Usage: python scripts/check_housingwire_jobs.py
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.scraping_job import ScrapingJob, ScraperType, JobStatus, ScheduleType
from app.rq_config import get_queue_map
from app.core.logging_config import get_logger

logger = get_logger(__name__)


def check_housingwire_jobs():
    """Check for HousingWire jobs in database and queue status"""
    db: Session = SessionLocal()
    
    try:
        print("=" * 60)
        print("HousingWire Job Diagnostic")
        print("=" * 60)
        print()
        
        # Check database for HousingWire jobs
        print("1. Checking database for HousingWire jobs...")
        jobs = db.query(ScrapingJob).filter(
            ScrapingJob.scraper_type == ScraperType.HOUSINGWIRE
        ).all()
        
        if not jobs:
            print("   ❌ No HousingWire jobs found in database")
            print("   💡 Create a job via API: POST /api/v1/scrapers/run-now")
            print("      or POST /api/v1/scrapers/schedule")
        else:
            print(f"   ✅ Found {len(jobs)} HousingWire job(s):")
            for job in jobs:
                print(f"      - Job ID: {job.id}")
                print(f"        Name: {job.name}")
                print(f"        Status: {job.status.value}")
                print(f"        Schedule Type: {job.schedule_type.value}")
                print(f"        Is Active: {job.is_active}")
                print(f"        Created: {job.created_at}")
                if job.last_run_at:
                    print(f"        Last Run: {job.last_run_at}")
                if job.next_run_at:
                    print(f"        Next Run: {job.next_run_at}")
                print()
        
        # Check active scheduled jobs
        print("2. Checking active scheduled HousingWire jobs...")
        active_jobs = db.query(ScrapingJob).filter(
            ScrapingJob.scraper_type == ScraperType.HOUSINGWIRE,
            ScrapingJob.is_active == True,
            ScrapingJob.schedule_type != ScheduleType.MANUAL
        ).all()
        
        if not active_jobs:
            print("   ⚠️  No active scheduled HousingWire jobs")
            print("   💡 Jobs with schedule_type='manual' won't be auto-scheduled")
        else:
            print(f"   ✅ Found {len(active_jobs)} active scheduled job(s)")
            for job in active_jobs:
                print(f"      - Job ID: {job.id}: {job.name} ({job.schedule_type.value})")
        
        print()
        
        # Check queue status
        print("3. Checking RQ queue status...")
        try:
            # Ensure queues are initialized
            queue_map = get_queue_map()
            queue = queue_map.get('housingwire')
            if not queue:
                print("   ❌ HousingWire queue not found in queue map")
                print(f"   Available queues: {list(queue_map.keys())}")
            else:
                print(f"   ✅ HousingWire queue found")
                queue_length = len(queue)
                print(f"      Queue length: {queue_length} jobs")
                
                if queue_length > 0:
                    print(f"      Jobs in queue:")
                    for job in queue.jobs:
                        print(f"        - {job.id}: {job.func_name} (Status: {job.get_status()})")
                else:
                    print("      Queue is empty")
        except Exception as e:
            print(f"   ❌ Error checking queue: {e}")
        
        print()
        
        # Check worker status (can't directly check, but provide guidance)
        print("4. Worker status...")
        print("   💡 To check if workers are running:")
        print("      - Windows: Check Task Manager or PowerShell: Get-Process python")
        print("      - Linux/Mac: ps aux | grep 'app.workers.worker'")
        print("   💡 To start workers: python scripts/start_workers.ps1 (Windows)")
        print("                      or python scripts/start_workers.sh (Linux/Mac)")
        
        print()
        print("=" * 60)
        print("Summary")
        print("=" * 60)
        
        if not jobs:
            print("❌ No HousingWire jobs exist. Create one via API first.")
        elif not active_jobs:
            print("⚠️  HousingWire jobs exist but none are scheduled.")
            print("   Either create a scheduled job or run manually via API.")
        else:
            print("✅ HousingWire jobs exist and are scheduled.")
            print("   If jobs aren't executing, check:")
            print("   1. Workers are running (see step 4)")
            print("   2. Redis is running")
            print("   3. Check logs/app.log for scheduler activity")
            print("   4. Check logs/scraper.log for job execution")
        
    finally:
        db.close()


if __name__ == "__main__":
    check_housingwire_jobs()

