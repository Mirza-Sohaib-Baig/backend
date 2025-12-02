"""
Logging configuration for the application
"""

import logging
import logging.handlers
import os
import sys
import shutil
import time
from pathlib import Path
from typing import Optional

try:
    import colorama
    from colorama import Fore, Style, init
    init(autoreset=True)
    COLORAMA_AVAILABLE = True
except ImportError:
    COLORAMA_AVAILABLE = False


class WindowsCompatibleTimedRotatingFileHandler(logging.handlers.TimedRotatingFileHandler):
    """
    Windows-compatible TimedRotatingFileHandler that handles file locking issues.
    
    On Windows, file rotation can fail if the file is locked by another process.
    This handler closes the file stream before rotation and uses shutil.move()
    with retry logic to handle file locking gracefully.
    """
    
    # Class variable to track last rotation warning time per file
    _last_warning_time = {}
    
    def doRollover(self):
        """
        Do a rollover, as described in __init__.doc.
        Windows-compatible version that handles file locking.
        """
        if self.stream:
            self.stream.close()
            self.stream = None
        
        # Get the time that this sequence started at and make it a TimeTuple
        currentTime = int(time.time())
        dstNow = time.localtime(currentTime)[-1]
        t = self.rolloverAt - self.interval
        if self.utc:
            timeTuple = time.gmtime(t)
        else:
            timeTuple = time.localtime(t)
            dstThen = timeTuple[-1]
            if dstNow != dstThen:
                if dstNow:
                    addend = 3600
                else:
                    addend = -3600
                timeTuple = time.localtime(t + addend)
        
        dfn = self.rotation_filename(self.baseFilename + "." + time.strftime(self.suffix, timeTuple))
        
        if os.path.exists(self.baseFilename):
            # Try to rotate the file with retry logic for Windows
            max_retries = 5
            retry_delay = 0.1
            
            for attempt in range(max_retries):
                try:
                    # Use shutil.move instead of os.rename for better Windows compatibility
                    if os.path.exists(dfn):
                        os.remove(dfn)
                    shutil.move(self.baseFilename, dfn)
                    break
                except (OSError, PermissionError) as e:
                    if attempt < max_retries - 1:
                        time.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                    else:
                        # If rotation fails, only log once per hour per file to avoid spam
                        # This prevents the entire logging system from breaking
                        current_time = time.time()
                        last_warning = self._last_warning_time.get(self.baseFilename, 0)
                        
                        # Only log warning if it's been more than 1 hour since last warning for this file
                        if current_time - last_warning > 3600:
                            self._last_warning_time[self.baseFilename] = current_time
                            try:
                                # Try to log the error using the root logger at DEBUG level
                                # This way it won't spam but can be enabled if needed
                                root_logger = logging.getLogger()
                                if root_logger.handlers:
                                    # Use DEBUG level to reduce noise - can be enabled if needed
                                    root_logger.debug(
                                        f"Failed to rotate log file {self.baseFilename} after {max_retries} attempts: {e}. "
                                        "Continuing with current log file. (This warning is throttled to once per hour)"
                                    )
                            except Exception:
                                # Silently ignore if logging fails - rotation failure is non-critical
                                pass
        
        if self.backupCount > 0:
            for s in self.getFilesToDelete():
                try:
                    os.remove(s)
                except (OSError, PermissionError):
                    # Silently ignore deletion errors
                    pass
        
        if not self.delay:
            self.stream = self._open()
        
        newRolloverAt = self.computeRollover(currentTime)
        while newRolloverAt <= currentTime:
            newRolloverAt = newRolloverAt + self.interval
        # If DST changes and midnight or weekly rollover, adjust for this.
        if (self.when == 'MIDNIGHT' or self.when.startswith('W')) and not self.utc:
            dstAtRollover = time.localtime(newRolloverAt)[-1]
            dstNow = time.localtime(currentTime)[-1]
            if dstNow != dstAtRollover:
                if not dstNow:  # DST kicks in before next rollover, so we need to deduct an hour
                    addend = -3600
                else:  # DST bows out before next rollover, so we need to add an hour
                    addend = 3600
                newRolloverAt += addend
        self.rolloverAt = newRolloverAt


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
    app_handler = WindowsCompatibleTimedRotatingFileHandler(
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
    error_handler = WindowsCompatibleTimedRotatingFileHandler(
        filename=str(error_log_file),
        when=log_rotation,
        interval=1,
        backupCount=backup_count,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(file_formatter)
    root_logger.addHandler(error_handler)
    
    # Individual scraper-specific loggers (no unified scraper.log to avoid confusion)
    scrapers = ["housingwire", "fannie_mae", "reggora"]
    for scraper_name in scrapers:
        scraper_specific_logger = logging.getLogger(f"app.scrapers.{scraper_name}")
        # Clear existing handlers to avoid duplicates if setup_logging is called multiple times
        scraper_specific_logger.handlers.clear()
        scraper_specific_log_file = log_path / f"{scraper_name}.log"
        scraper_specific_handler = WindowsCompatibleTimedRotatingFileHandler(
            filename=str(scraper_specific_log_file),
            when=log_rotation,
            interval=1,
            backupCount=backup_count,
            encoding='utf-8'
        )
        scraper_specific_handler.setLevel(numeric_level)
        scraper_specific_handler.setFormatter(file_formatter)
        scraper_specific_logger.addHandler(scraper_specific_handler)
        scraper_specific_logger.setLevel(numeric_level)
        scraper_specific_logger.propagate = False  # Don't propagate - each scraper has its own log file
    
    # API-specific logger
    api_logger = logging.getLogger("app.api")
    # Clear existing handlers to avoid duplicates if setup_logging is called multiple times
    api_logger.handlers.clear()
    api_log_file = log_path / "api.log"
    api_handler = WindowsCompatibleTimedRotatingFileHandler(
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


