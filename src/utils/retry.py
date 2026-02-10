"""
Retry decorator with configurable retry logic.

Provides a decorator for automatic retry with configurable
max retries, delay, and exponential backoff.
"""

import time
import functools
from typing import Callable, Type, Tuple, Any, Optional
from .logger import get_logger

logger = get_logger(__name__)


def retry(
    max_retries: int = 1,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    on_retry: Optional[Callable] = None
) -> Callable:
    """
    Decorator to retry a function on failure.

    Args:
        max_retries: Maximum number of retry attempts
        delay: Initial delay between retries in seconds
        backoff: Multiplier for exponential backoff
        exceptions: Tuple of exception types to catch
        on_retry: Optional callback function called on each retry

    Returns:
        Decorated function

    Example:
        @retry(max_retries=3, delay=1.0)
        def fetch_data():
            # May fail occasionally
            return requests.get(url)
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_exception = None
            current_delay = delay

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, *kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt < max_retries:
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} failed for {func.__name__}: {e}. "
                            f"Retrying in {current_delay:.2f}s..."
                        )

                        # Call on_retry callback if provided
                        if on_retry:
                            on_retry(attempt, e, *args, **kwargs)

                        # Wait before retry
                        time.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        logger.error(
                            f"All {max_retries + 1} attempts failed for {func.__name__}: {e}"
                        )

            # If we get here, all retries failed
            raise last_exception

        return wrapper
    return decorator


def simple_retry(max_retries: int = 1, delay: float = 1.0) -> Callable:
    """
    Simplified retry decorator with default settings.

    Args:
        max_retries: Maximum number of retry attempts
        delay: Delay between retries in seconds

    Returns:
        Decorated function

    Example:
        @simple_retry(max_retries=2, delay=5.0)
        def scrape_page():
            return fetch(url)
    """
    return retry(max_retries=max_retries, delay=delay)