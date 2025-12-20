"""
Excel loader utility for parsing keyword mapping Excel file.
This service is used by the seeder to parse Excel data and prepare it for database insertion.
"""

from decimal import Decimal
from typing import Dict, List

from openpyxl import load_workbook  # type: ignore

from app.core.logging_config import get_logger

logger = get_logger(__name__)


class KeywordLoaderService:
    """Service to load and parse keyword mapping Excel file"""

    @staticmethod
    def load_config_from_excel(file_path: str) -> Dict:  # type: ignore
        """
        Load configuration from Config sheet

        Args:
            file_path: Path to Excel file

        Returns:
            Dict with 'priority', 'relevance', and 'match_type' configs
        """
        wb = load_workbook(file_path, data_only=True)
        ws = wb["Config"]

        config = {
            "priority": {},
            "relevance": {},
            "match_type": {},
        }

        # Read rows starting from row 2 (skip header)
        for row in ws.iter_rows(min_row=2, values_only=True):
            priority = row[0]  # Priority column
            base_weight = row[1]  # BaseWeight column
            relevance = row[3]  # Relevance column
            modifier = row[4]  # Modifier column
            match_type = row[6]  # Match Type column
            multiplier = row[7]  # Multiplier column

            # Process Priority
            if priority and isinstance(priority, str) and base_weight is not None:
                try:
                    config["priority"][priority] = {
                        "base_weight": Decimal(str(base_weight)),
                    }
                except (ValueError, TypeError) as e:
                    logger.warning(f"Invalid priority config: {priority}={base_weight}, error: {e}")

            # Process Relevance
            if relevance and isinstance(relevance, str) and modifier is not None:
                try:
                    config["relevance"][relevance] = {
                        "modifier": Decimal(str(modifier)),
                    }
                except (ValueError, TypeError) as e:
                    logger.warning(f"Invalid relevance config: {relevance}={modifier}, error: {e}")

            # Process Match Type
            if match_type and isinstance(match_type, str) and multiplier is not None:
                try:
                    config["match_type"][match_type] = {
                        "multiplier": Decimal(str(multiplier)),
                    }
                except (ValueError, TypeError) as e:
                    logger.warning(f"Invalid match_type config: {match_type}={multiplier}, error: {e}")

        wb.close()
        logger.info(
            f"Loaded config: {len(config['priority'])} priorities, {len(config['relevance'])} relevances, {len(config['match_type'])} match types"
        )
        return config

    @staticmethod
    def load_taxonomy_from_excel(file_path: str) -> List[Dict]:
        """
        Load taxonomy from Taxonomy sheet

        Args:
            file_path: Path to Excel file

        Returns:
            List of taxonomy entries with main_category, subcategory, variants, and notes
        """
        wb = load_workbook(file_path, data_only=True)
        ws = wb["Taxonomy"]

        taxonomy = []

        # Read rows starting from row 2 (skip header)
        for row in ws.iter_rows(min_row=2, values_only=True):
            main_category = row[0]
            subcategory = row[1]
            subcategory_variants = row[2]
            notes = row[3] if len(row) > 3 else None

            if main_category and subcategory:
                taxonomy.append(
                    {
                        "main_category": str(main_category).strip(),
                        "subcategory": str(subcategory).strip(),
                        "subcategory_variants": str(subcategory_variants).strip() if subcategory_variants else "",
                        "notes": str(notes).strip() if notes else None,
                    }
                )

        wb.close()
        logger.info(f"Loaded {len(taxonomy)} taxonomy entries")
        return taxonomy

    @staticmethod
    def load_keyword_mappings_from_excel(file_path: str) -> List[Dict]:
        """
        Load keyword mappings from Keyword Mapping sheet

        Args:
            file_path: Path to Excel file

        Returns:
            List of keyword mapping dictionaries
        """
        wb = load_workbook(file_path, data_only=True)
        ws = wb["Keyword Mapping"]

        mappings = []

        # Read rows starting from row 2 (skip header)
        for row in ws.iter_rows(min_row=2, values_only=True):
            main_category = row[0]
            subcategory = row[1]
            subcategory_variants = row[2]
            keyword_phrase = row[3]
            priority = row[4]
            relevance = row[5]
            match_type = row[6]
            polarity = row[7] if len(row) > 7 else "Include"

            # Skip empty rows
            if not main_category or not subcategory or not keyword_phrase:
                continue

            mappings.append(
                {
                    "main_category": str(main_category).strip(),
                    "subcategory": str(subcategory).strip(),
                    "subcategory_variants": str(subcategory_variants).strip() if subcategory_variants else "",
                    "keyword_phrase": str(keyword_phrase).strip(),
                    "priority": str(priority).strip() if priority else "Medium",
                    "relevance": str(relevance).strip() if relevance else "Direct",
                    "match_type": str(match_type).strip() if match_type else "TERM",
                    "polarity": str(polarity).strip() if polarity else "Include",
                }
            )

        wb.close()
        logger.info(f"Loaded {len(mappings)} keyword mappings")
        return mappings

    @staticmethod
    def calculate_keyword_scores(mappings: List[Dict], config: Dict) -> List[Dict]:
        """
        Pre-calculate scores for keyword mappings based on config

        Args:
            mappings: List of keyword mapping dictionaries
            config: Configuration dict from load_config_from_excel

        Returns:
            List of mappings with calculated base_weight, modifier, and multiplier
        """
        result = []

        for mapping in mappings:
            priority = mapping.get("priority", "Medium")
            relevance = mapping.get("relevance", "Direct")
            match_type = mapping.get("match_type", "TERM")

            # Get base_weight from priority config
            base_weight = Decimal("3.0")  # Default Medium
            if priority in config.get("priority", {}):
                base_weight = config["priority"][priority].get("base_weight", Decimal("3.0"))

            # Get modifier from relevance config
            modifier = Decimal("1.0")  # Default Direct
            if relevance in config.get("relevance", {}):
                modifier = config["relevance"][relevance].get("modifier", Decimal("1.0"))

            # Get multiplier from match_type config
            multiplier = Decimal("1.0")  # Default TERM
            if match_type in config.get("match_type", {}):
                multiplier = config["match_type"][match_type].get("multiplier", Decimal("1.0"))

            mapping["base_weight"] = base_weight
            mapping["modifier"] = modifier
            mapping["multiplier"] = multiplier

            result.append(mapping)

        logger.info(f"Calculated scores for {len(result)} keyword mappings")
        return result
