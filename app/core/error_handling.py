"""
Advanced error handling utilities for scrapers
"""

import asyncio
import time
from typing import Optional, Callable, Any, Type
from functools import wraps
import aiohttp
import requests
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class HTTP403Error(Exception):
    """HTTP 403 Forbidden error"""
    pass


class DNSError(Exception):
    """DNS resolution error"""
    pass


class TimeoutError(Exception):
    """Request timeout error"""
    pass


def exponential_backoff(
    max_retries: int = 3,
    base_delay: float = 2.0,
    max_delay: float = 600.0,
    jitter: bool = True
):
    """
    Decorator for exponential backoff retry logic
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds (will be multiplied by 2^attempt)
        max_delay: Maximum delay in seconds
        jitter: Add random jitter to delay
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            import random
            last_exception = None
            
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    
                    if attempt < max_retries - 1:
                        # Calculate delay with exponential backoff
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        
                        # Add jitter if enabled
                        if jitter:
                            jitter_amount = delay * 0.1 * random.random()
                            delay += jitter_amount
                        
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries} failed for {func.__name__}: {e}. "
                            f"Retrying in {delay:.2f}s..."
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(f"All {max_retries} attempts failed for {func.__name__}: {e}")
            
            raise last_exception
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            import random
            last_exception = None
            
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    
                    if attempt < max_retries - 1:
                        # Calculate delay with exponential backoff
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        
                        # Add jitter if enabled
                        if jitter:
                            jitter_amount = delay * 0.1 * random.random()
                            delay += jitter_amount
                        
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries} failed for {func.__name__}: {e}. "
                            f"Retrying in {delay:.2f}s..."
                        )
                        time.sleep(delay)
                    else:
                        logger.error(f"All {max_retries} attempts failed for {func.__name__}: {e}")
            
            raise last_exception
        
        # Return appropriate wrapper based on function type
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


def handle_403_with_backoff(
    max_retries: int = 5,
    base_delay: float = 2.0,
    max_delay: float = 600.0
):
    """
    Special handling for 403 errors with exponential backoff
    
    Args:
        max_retries: Maximum number of retry attempts for 403
        base_delay: Base delay in seconds
        max_delay: Maximum delay in seconds
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            last_403_url = None
            
            for attempt in range(max_retries):
                try:
                    result = await func(*args, **kwargs)
                    # Reset 403 tracking on success
                    last_403_url = None
                    return result
                except HTTP403Error as e:
                    # Special handling for 403
                    if attempt < max_retries - 1:
                        # Exponential backoff for 403
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        logger.warning(
                            f"HTTP 403 error on attempt {attempt + 1}/{max_retries}. "
                            f"Retrying in {delay:.2f}s with exponential backoff..."
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(f"HTTP 403 error after {max_retries} attempts")
                        raise
                except Exception as e:
                    # Re-raise non-403 errors
                    raise
            
            raise HTTP403Error("Max retries exceeded for 403 error")
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            last_403_url = None
            
            for attempt in range(max_retries):
                try:
                    result = func(*args, **kwargs)
                    # Reset 403 tracking on success
                    last_403_url = None
                    return result
                except HTTP403Error as e:
                    # Special handling for 403
                    if attempt < max_retries - 1:
                        # Exponential backoff for 403
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        logger.warning(
                            f"HTTP 403 error on attempt {attempt + 1}/{max_retries}. "
                            f"Retrying in {delay:.2f}s with exponential backoff..."
                        )
                        time.sleep(delay)
                    else:
                        logger.error(f"HTTP 403 error after {max_retries} attempts")
                        raise
                except Exception as e:
                    # Re-raise non-403 errors
                    raise
            
            raise HTTP403Error("Max retries exceeded for 403 error")
        
        # Return appropriate wrapper based on function type
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


def handle_dns_error(
    max_retries: int = 2,
    base_delay: float = 10.0
):
    """
    Special handling for DNS errors
    
    Args:
        max_retries: Maximum number of retry attempts for DNS errors
        base_delay: Base delay in seconds (DNS errors need longer delays)
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except (aiohttp.ClientConnectorError, aiohttp.ClientOSError) as e:
                    if "Name or service not known" in str(e) or "nodename nor servname" in str(e):
                        # DNS error
                        if attempt < max_retries - 1:
                            delay = base_delay * (2 ** attempt)
                            logger.warning(
                                f"DNS error on attempt {attempt + 1}/{max_retries}. "
                                f"Retrying in {delay:.2f}s..."
                            )
                            await asyncio.sleep(delay)
                        else:
                            logger.error(f"DNS error after {max_retries} attempts")
                            raise DNSError(f"DNS resolution failed: {e}")
                    else:
                        # Other connection error, re-raise
                        raise
                except Exception as e:
                    # Re-raise non-DNS errors
                    raise
            
            raise DNSError("Max retries exceeded for DNS error")
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                    if "Name or service not known" in str(e) or "nodename nor servname" in str(e):
                        # DNS error
                        if attempt < max_retries - 1:
                            delay = base_delay * (2 ** attempt)
                            logger.warning(
                                f"DNS error on attempt {attempt + 1}/{max_retries}. "
                                f"Retrying in {delay:.2f}s..."
                            )
                            time.sleep(delay)
                        else:
                            logger.error(f"DNS error after {max_retries} attempts")
                            raise DNSError(f"DNS resolution failed: {e}")
                    else:
                        # Other connection error, re-raise
                        raise
                except Exception as e:
                    # Re-raise non-DNS errors
                    raise
            
            raise DNSError("Max retries exceeded for DNS error")
        
        # Return appropriate wrapper based on function type
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator











