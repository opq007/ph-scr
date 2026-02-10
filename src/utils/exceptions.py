"""
Custom exceptions for the phone number scraper.

Provides specific exception types for different error scenarios
to enable better error handling and logging.
"""


class ScraperError(Exception):
    """Base exception for scraper-related errors."""
    pass


class ScrapingError(ScraperError):
    """Raised when web scraping fails."""
    pass


class ParsingError(ScraperError):
    """Raised when HTML parsing fails."""
    pass


class NetworkError(ScraperError):
    """Raised when network request fails."""
    pass


class TimeoutError(ScraperError):
    """Raised when request times out."""
    pass


class RetryExhaustedError(ScraperError):
    """Raised when all retry attempts are exhausted."""
    pass


class FilterError(Exception):
    """Base exception for filter-related errors."""
    pass


class ValidationError(FilterError):
    """Raised when data validation fails."""
    pass


class DatabaseError(Exception):
    """Base exception for database-related errors."""
    pass


class ConnectionError(DatabaseError):
    """Raised when database connection fails."""
    pass


class QueryError(DatabaseError):
    """Raised when database query fails."""
    pass


class ConstraintError(DatabaseError):
    """Raised when database constraint is violated."""
    pass


class ConfigError(Exception):
    """Raised when configuration is invalid."""
    pass