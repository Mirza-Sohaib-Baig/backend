"""
Seeder for HousingWire keyword mappings
Loads keyword mappings, taxonomy, and configuration from Excel file into database
"""

import os
from pathlib import Path
from typing import Optional

from sqlalchemy.sql import func

from app.core.logging_config import get_logger
from app.models.scraper_specific import HousingWireClassificationConfig, HousingWireKeywordMapping
from app.seeders.base_seeder import BaseSeeder
from app.services.keyword_loader_service import KeywordLoaderService

logger = get_logger(__name__)


class HousingWireKeywordMappingsSeeder(BaseSeeder):
    """Seeder for HousingWire keyword mappings and classification config"""

    def __init__(self, db, excel_file_path: Optional[str] = None):
        """
        Initialize seeder

        Args:
            db: Database session
            excel_file_path: Optional path to Excel file. If None, uses default location.
        """
        super().__init__(db)
        if excel_file_path:
            self.excel_file_path = excel_file_path
        else:
            # Default to project root
            project_root = Path(__file__).parent.parent.parent
            self.excel_file_path = str(project_root / "Updated_Sieve_Keyword_Mapping.xlsx")

    def get_name(self) -> str:
        """Get the name of this seeder"""
        return "HousingWireKeywordMappingsSeeder"

    def get_dependencies(self) -> list:
        """Get list of seeder names that must run before this seeder"""
        # Use the registry key name, not the display name
        return ["DatabaseSeeder"]

    def validate(self) -> bool:
        """Validate prerequisites before seeding"""
        if not os.path.exists(self.excel_file_path):
            logger.error(f"Excel file not found: {self.excel_file_path}")
            return False
        if not os.path.isfile(self.excel_file_path):
            logger.error(f"Path is not a file: {self.excel_file_path}")
            return False
        return True

    def should_run(self, force: bool = False) -> bool:
        """Check if seeder should run"""
        if force:
            return True
        # Check if keyword mappings already exist
        count = self.db.query(HousingWireKeywordMapping).count()
        return count == 0

    def seed(self) -> bool:
        """Execute the seeder logic"""
        try:
            logger.info(f"Loading keyword mappings from: {self.excel_file_path}")

            # Load data from Excel
            loader = KeywordLoaderService()
            config_data = loader.load_config_from_excel(self.excel_file_path)
            taxonomy_data = loader.load_taxonomy_from_excel(self.excel_file_path)
            mappings_data = loader.load_keyword_mappings_from_excel(self.excel_file_path)

            # Calculate scores for mappings
            mappings_data = loader.calculate_keyword_scores(mappings_data, config_data)

            # Seed configuration
            self._seed_config(config_data)

            # Seed keyword mappings
            self._seed_keyword_mappings(mappings_data)

            # Commit changes
            if not self._dry_run:
                self.db.commit()
                logger.info("Successfully committed keyword mappings to database")
            else:
                logger.info("[DRY RUN] Would commit keyword mappings to database")

            return True

        except Exception as e:
            logger.error(f"Error seeding keyword mappings: {e}", exc_info=True)
            if not self._dry_run:
                self.db.rollback()
            self._stats["errors"] += 1
            return False

    def _seed_config(self, config_data: dict):
        """Seed classification configuration"""
        logger.info("Seeding classification configuration...")

        # Seed priority configs
        for priority, config in config_data.get("priority", {}).items():
            existing = (
                self.db.query(HousingWireClassificationConfig)
                .filter(
                    HousingWireClassificationConfig.config_type == "priority",
                    HousingWireClassificationConfig.config_key == priority,
                )
                .first()
            )

            if existing:
                if not self._dry_run:
                    existing.base_weight = config["base_weight"]
                    existing.updated_at = func.now()
                self._stats["updated"] += 1
            else:
                if not self._dry_run:
                    new_config = HousingWireClassificationConfig(
                        config_type="priority",
                        config_key=priority,
                        base_weight=config["base_weight"],
                    )
                    self.db.add(new_config)
                self._stats["created"] += 1

        # Seed relevance configs
        for relevance, config in config_data.get("relevance", {}).items():
            existing = (
                self.db.query(HousingWireClassificationConfig)
                .filter(
                    HousingWireClassificationConfig.config_type == "relevance",
                    HousingWireClassificationConfig.config_key == relevance,
                )
                .first()
            )

            if existing:
                if not self._dry_run:
                    existing.modifier = config["modifier"]
                    existing.updated_at = func.now()
                self._stats["updated"] += 1
            else:
                if not self._dry_run:
                    new_config = HousingWireClassificationConfig(
                        config_type="relevance",
                        config_key=relevance,
                        modifier=config["modifier"],
                    )
                    self.db.add(new_config)
                self._stats["created"] += 1

        # Seed match_type configs
        for match_type, config in config_data.get("match_type", {}).items():
            existing = (
                self.db.query(HousingWireClassificationConfig)
                .filter(
                    HousingWireClassificationConfig.config_type == "match_type",
                    HousingWireClassificationConfig.config_key == match_type,
                )
                .first()
            )

            if existing:
                if not self._dry_run:
                    existing.multiplier = config["multiplier"]
                    existing.updated_at = func.now()
                self._stats["updated"] += 1
            else:
                if not self._dry_run:
                    new_config = HousingWireClassificationConfig(
                        config_type="match_type",
                        config_key=match_type,
                        multiplier=config["multiplier"],
                    )
                    self.db.add(new_config)
                self._stats["created"] += 1

        if not self._dry_run:
            self.db.flush()

    def _seed_keyword_mappings(self, mappings_data: list):
        """Seed keyword mappings"""
        logger.info(f"Seeding {len(mappings_data)} keyword mappings...")

        for mapping_data in mappings_data:
            # Check if mapping already exists (by keyword_phrase, main_category, subcategory)
            existing = (
                self.db.query(HousingWireKeywordMapping)
                .filter(
                    HousingWireKeywordMapping.keyword_phrase == mapping_data["keyword_phrase"],
                    HousingWireKeywordMapping.main_category == mapping_data["main_category"],
                    HousingWireKeywordMapping.subcategory == mapping_data["subcategory"],
                )
                .first()
            )

            if existing:
                # Update existing mapping
                if not self._dry_run:
                    existing.priority = mapping_data["priority"]
                    existing.relevance = mapping_data["relevance"]
                    existing.match_type = mapping_data["match_type"]
                    existing.polarity = mapping_data["polarity"]
                    existing.base_weight = mapping_data["base_weight"]
                    existing.modifier = mapping_data["modifier"]
                    existing.multiplier = mapping_data["multiplier"]
                    existing.subcategory_variants = mapping_data.get("subcategory_variants", "")
                self._stats["updated"] += 1
            else:
                # Create new mapping
                if not self._dry_run:
                    new_mapping = HousingWireKeywordMapping(
                        main_category=mapping_data["main_category"],
                        subcategory=mapping_data["subcategory"],
                        subcategory_variants=mapping_data.get("subcategory_variants", ""),
                        keyword_phrase=mapping_data["keyword_phrase"],
                        priority=mapping_data["priority"],
                        relevance=mapping_data["relevance"],
                        match_type=mapping_data["match_type"],
                        polarity=mapping_data["polarity"],
                        base_weight=mapping_data["base_weight"],
                        modifier=mapping_data["modifier"],
                        multiplier=mapping_data["multiplier"],
                    )
                    self.db.add(new_mapping)
                self._stats["created"] += 1

        if not self._dry_run:
            self.db.flush()
