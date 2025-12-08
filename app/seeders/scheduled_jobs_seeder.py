"""
Seeder for default scheduled scraping jobs
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging_config import get_logger
from app.models.scraping_job import JobStatus, ScheduleType, ScraperType, ScrapingJob
from app.models.user import User
from app.scheduler.scheduler import schedule_job
from app.seeders.base_seeder import BaseSeeder

logger = get_logger(__name__)


class ScheduledJobsSeeder(BaseSeeder):
    """Seeder for creating default scheduled scraping jobs"""

    def __init__(
        self,
        db: Session,
        run_immediately: bool = False,
        admin_user: Optional[User] = None,
    ):
        super().__init__(db)
        self.run_immediately = run_immediately
        self.admin_user = admin_user

    def get_name(self) -> str:
        return "Scheduled Jobs Seeder"

    def get_dependencies(self) -> list:
        """Depends on RolesAndUsersSeeder to ensure admin user exists"""
        return ["RolesAndUsersSeeder"]

    def validate(self) -> bool:
        """Ensure admin user exists"""
        if self.admin_user:
            return True

        # Try to find existing superuser
        admin = self.db.query(User).filter(User.is_superuser.is_(True)).first()
        if admin:
            self.admin_user = admin
            return True

        # Try to find user with username 'admin'
        admin = self.db.query(User).filter(User.username == "admin").first()
        if admin:
            self.admin_user = admin
            return True

        logger.warning("  ⚠ No admin user found. UserSeeder should run first.")
        return False

    def should_run(self, force: bool = False) -> bool:
        """Check if default jobs already exist"""
        if force:
            return True

        # Check if any of the default jobs exist
        default_job_names = [
            "HousingWire Hourly Scrape",
            "Reggora Hourly Scrape",
            "Fannie Mae Hourly Scrape",
        ]
        existing = self.db.query(ScrapingJob).filter(ScrapingJob.name.in_(default_job_names)).first()
        return existing is None

    def _get_or_create_admin_user(self) -> Optional[User]:
        """Get or create an admin user"""
        if self.admin_user:
            return self.admin_user

        # Try to find existing superuser
        admin = self.db.query(User).filter(User.is_superuser.is_(True)).first()
        if admin:
            logger.info(f"  → Using existing admin user: {admin.username}")
            return admin

        # Try to find user with username 'admin'
        admin = self.db.query(User).filter(User.username == "admin").first()
        if admin:
            logger.info(f"  → Using existing user: {admin.username}")
            return admin

        logger.error("  ✗ No admin user found!")
        return None

    def _calculate_next_run_at(self, schedule_type: ScheduleType, schedule_config: dict = None) -> Optional[datetime]:
        """Calculate next_run_at based on schedule type"""
        now = datetime.now(timezone.utc)

        if self.run_immediately:
            return now + timedelta(seconds=10)
        elif schedule_type == ScheduleType.HOURLY:
            return now + timedelta(hours=1)
        elif schedule_type == ScheduleType.DAILY:
            hour = schedule_config.get("hour", 2) if schedule_config else 2
            minute = schedule_config.get("minute", 0) if schedule_config else 0
            next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if next_run <= now:
                next_run += timedelta(days=1)
            return next_run
        elif schedule_type == ScheduleType.INTERVAL:
            minutes = schedule_config.get("minutes", 60) if schedule_config else 60
            return now + timedelta(minutes=minutes)
        return None

    def _create_or_update_job(
        self,
        user: User,
        name: str,
        description: str,
        scraper_type: ScraperType,
        schedule_type: ScheduleType,
        schedule_config: dict = None,
        config: dict = None,
    ) -> Optional[ScrapingJob]:
        """Create or update a scheduled job"""
        # Check if job with same name and scraper type already exists
        existing = (
            self.db.query(ScrapingJob)
            .filter(
                ScrapingJob.name == name,
                ScrapingJob.scraper_type == scraper_type,
                ScrapingJob.user_id == user.id,
            )
            .first()
        )

        # Also check for any existing job with same scraper type (to update old jobs)
        if not existing:
            existing = (
                self.db.query(ScrapingJob)
                .filter(
                    ScrapingJob.scraper_type == scraper_type,
                    ScrapingJob.user_id == user.id,
                )
                .first()
            )

        if existing:
            if self._dry_run:
                self._stats["updated"] += 1
                logger.info(f"  → Would update job '{name}' (ID: {existing.id})")
                return existing

            logger.info(f"  → Job '{existing.name}' already exists (ID: {existing.id}), updating...")
            existing.name = name
            existing.description = description
            existing.schedule_type = schedule_type
            existing.schedule_config = schedule_config or {}
            existing.config = config or {}
            existing.is_active = True
            existing.next_run_at = self._calculate_next_run_at(schedule_type, schedule_config)

            self.db.commit()
            self.db.refresh(existing)
            schedule_job(existing)
            self._stats["updated"] += 1
            logger.info(f"  ✓ Updated job '{name}' (ID: {existing.id})")
            return existing

        # Create new job
        if self._dry_run:
            self._stats["created"] += 1
            logger.info(f"  → Would create job: {name} ({scraper_type.value})")
            return None

        next_run_at = self._calculate_next_run_at(schedule_type, schedule_config)

        job = ScrapingJob(
            name=name,
            description=description,
            scraper_type=scraper_type,
            schedule_type=schedule_type,
            schedule_config=schedule_config or {},
            config=config or {},
            user_id=user.id,
            status=JobStatus.PENDING,
            is_active=True,
            next_run_at=next_run_at,
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        # Register with scheduler
        schedule_job(job)
        self._stats["created"] += 1
        logger.info(f"  ✓ Created scheduled job: {name} ({scraper_type.value}) - {schedule_type.value}")

        return job

    def seed(self) -> bool:
        """Create default scheduled jobs for all scrapers"""
        try:
            # Get admin user
            admin_user = self._get_or_create_admin_user()
            if not admin_user:
                self._stats["errors"] += 1
                return False

            # Define default jobs
            default_jobs = [
                {
                    "name": "HousingWire Hourly Scrape",
                    "description": "Automatically scrape HousingWire articles every hour, processing sitemap URLs in batches",
                    "scraper_type": ScraperType.HOUSINGWIRE,
                    "schedule_type": ScheduleType.HOURLY,
                    "schedule_config": {},
                    "config": {},
                },
                {
                    "name": "Reggora Hourly Scrape",
                    "description": "Automatically scrape Reggora resources every hour",
                    "scraper_type": ScraperType.REGGORA,
                    "schedule_type": ScheduleType.HOURLY,
                    "schedule_config": {},
                    "config": {},
                },
                {
                    "name": "Fannie Mae Hourly Scrape",
                    "description": "Automatically scrape Fannie Mae pages every hour, processing sitemap URLs in batches",
                    "scraper_type": ScraperType.FANNIE_MAE,
                    "schedule_type": ScheduleType.HOURLY,
                    "schedule_config": {},
                    "config": {},
                },
            ]

            if self.run_immediately:
                logger.info("  → Jobs will be set to run immediately (in ~10 seconds)")

            # Create or update each job
            for job_config in default_jobs:
                self._create_or_update_job(user=admin_user, **job_config)

            if self.run_immediately:
                logger.info("  ⚠ Jobs set to run immediately - ensure scheduler and workers are running!")

            return True

        except Exception as e:
            logger.error(f"Error seeding scheduled jobs: {e}", exc_info=True)
            self.db.rollback()
            self._stats["errors"] += 1
            return False
