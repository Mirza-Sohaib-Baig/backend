"""
Logging configuration for the application
"""

import logging
import logging.handlers
import os
import sys
from pathlib import Path
from typing import Optional

try:
    import colorama
    from colorama import Fore, Style, init
    init(autoreset=True)
    COLORAMA_AVAILABLE = True
except ImportError:
    COLORAMA_AVAILABLE = False


def setup_logging(
    log_dir: str = "logs",
    log_level: str = "INFO",
    log_rotation: str = "midnight",
    backup_count: int = 3,
) -> None:
    """
    Setup logging configuration with file rotation
    
    Args:
        log_dir: Directory to store log files
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_rotation: When to rotate logs ('midnight', 'W0' for weekly, etc.)
        backup_count: Number of backup log files to keep
    """
    # Create logs directory if it doesn't exist
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    
    # Convert log level string to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Create formatter for file handlers (no colors)
    file_formatter = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Create colored formatter for console
    class ColoredFormatter(logging.Formatter):
        """Colored formatter for console output"""
        
        COLORS = {
            'DEBUG': Fore.CYAN,
            'INFO': Fore.GREEN,
            'WARNING': Fore.YELLOW,
            'ERROR': Fore.RED,
            'CRITICAL': Fore.RED + Style.BRIGHT,
        }
        
        def format(self, record):
            if COLORAMA_AVAILABLE and sys.stdout.isatty():
                # Add color to levelname
                levelname = record.levelname
                color = self.COLORS.get(levelname, '')
                record.levelname = f"{color}{levelname}{Style.RESET_ALL}"
                # Add color to name (module)
                record.name = f"{Fore.BLUE}{record.name}{Style.RESET_ALL}"
            
            return super().format(record)
    
    console_formatter = ColoredFormatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    # Remove existing handlers to avoid duplicates
    root_logger.handlers.clear()
    
    # Console handler with colored output
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)
    
    # File handler for general app logs with rotation
    app_log_file = log_path / "app.log"
    app_handler = logging.handlers.TimedRotatingFileHandler(
        filename=str(app_log_file),
        when=log_rotation,
        interval=1,
        backupCount=backup_count,
        encoding='utf-8'
    )
    app_handler.setLevel(numeric_level)
    app_handler.setFormatter(file_formatter)
    root_logger.addHandler(app_handler)
    
    # File handler for error logs only
    error_log_file = log_path / "error.log"
    error_handler = logging.handlers.TimedRotatingFileHandler(
        filename=str(error_log_file),
        when=log_rotation,
        interval=1,
        backupCount=backup_count,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(file_formatter)
    root_logger.addHandler(error_handler)
    
    # Scraper-specific logger
    scraper_logger = logging.getLogger("app.scrapers")
    scraper_log_file = log_path / "scraper.log"
    scraper_handler = logging.handlers.TimedRotatingFileHandler(
        filename=str(scraper_log_file),
        when=log_rotation,
        interval=1,
        backupCount=backup_count,
        encoding='utf-8'
    )
    scraper_handler.setLevel(numeric_level)
    scraper_handler.setFormatter(file_formatter)
    scraper_logger.addHandler(scraper_handler)
    scraper_logger.setLevel(numeric_level)
    scraper_logger.propagate = False
    
    # API-specific logger
    api_logger = logging.getLogger("app.api")
    api_log_file = log_path / "api.log"
    api_handler = logging.handlers.TimedRotatingFileHandler(
        filename=str(api_log_file),
        when=log_rotation,
        interval=1,
        backupCount=backup_count,
        encoding='utf-8'
    )
    api_handler.setLevel(numeric_level)
    api_handler.setFormatter(file_formatter)
    api_logger.addHandler(api_handler)
    api_logger.setLevel(numeric_level)
    api_logger.propagate = False
    
    # Log the configuration
    logger = logging.getLogger(__name__)
    logger.info(f"Logging configured. Logs directory: {log_path.absolute()}")
    logger.info(f"Log level: {log_level}")
    logger.info(f"Log rotation: Daily at midnight, keeping {backup_count} days of history")


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for the given name
    
    Args:
        name: Logger name (typically __name__)
        
    Returns:
        Logger instance
    """
    return logging.getLogger(name)


