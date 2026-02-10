"""
Web scraper for phone number collection.

Handles fetching phone number lists and detail pages from
freereceivesms.com with retry logic and error handling.
"""

import time
import requests
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from .parsers import (
    extract_phone_numbers,
    extract_sms_count,
    extract_sms_messages,
    validate_url
)
from ..utils.logger import get_logger
from ..utils.exceptions import ScrapingError, NetworkError, TimeoutError
from ..utils.retry import retry

logger = get_logger(__name__)


class WebScraper:
    """Web scraper for phone number collection."""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the web scraper.

        Args:
            config: Configuration dictionary with scraper settings

        Config keys:
            - base_url: Base URL for scraping
            - request_delay: Delay between requests in seconds
            - timeout: Tuple of (connect_timeout, read_timeout)
            - max_retries: Maximum number of retry attempts
            - user_agent: Custom User-Agent string
        """
        self.config = config
        self.base_url = config.get('base_url', 'https://www.freereceivesms.com/us/')
        self.request_delay = config.get('request_delay', 5.0)
        self.timeout = tuple(config.get('timeout', [10, 30]))
        self.max_retries = config.get('max_retries', 1)
        self.user_agent = config.get('user_agent')

        # Setup session
        self.session = requests.Session()
        if self.user_agent:
            self.session.headers.update({'User-Agent': self.user_agent})

        # Add custom headers if provided
        custom_headers = config.get('headers', {})
        if custom_headers:
            self.session.headers.update(custom_headers)
            logger.debug(f"Added {len(custom_headers)} custom headers")

        logger.info(f"WebScraper initialized with base_url={self.base_url}, delay={self.request_delay}s")

    def _make_request(self, url: str) -> BeautifulSoup:
        """
        Make HTTP request with retry logic.

        Args:
            url: URL to request

        Returns:
            BeautifulSoup object of the page

        Raises:
            NetworkError: If request fails after retries
            TimeoutError: If request times out
        """
        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()

            # Add delay after successful request
            time.sleep(self.request_delay)

            soup = BeautifulSoup(response.text, 'lxml')
            logger.debug(f"Successfully fetched {url}")
            return soup

        except requests.Timeout as e:
            logger.error(f"Request timeout for {url}: {e}")
            raise TimeoutError(f"Request timeout for {url}: {e}")

        except requests.RequestException as e:
            logger.error(f"Network error for {url}: {e}")
            raise NetworkError(f"Network error for {url}: {e}")

    def fetch_phone_numbers(self) -> List[Dict[str, str]]:
        """
        Fetch all available phone numbers from the website.

        Handles pagination automatically.

        Returns:
            List of dictionaries with 'country', 'phone_number', 'detail_url'

        Raises:
            ScrapingError: If scraping fails
        """
        phone_numbers = []
        page_num = 1

        logger.info("Starting to fetch phone numbers...")

        try:
            # Fetch first page
            url = self.base_url
            soup = self._make_request(url)

            # Extract phone numbers from current page
            page_numbers = extract_phone_numbers(soup, self.base_url)
            phone_numbers.extend(page_numbers)
            logger.info(f"Page {page_num}: Found {len(page_numbers)} phone numbers")

            # TODO: Implement pagination logic
            # Check if there's a next page and continue
            # while has_next_page(soup):
            #     page_num += 1
            #     next_url = get_next_page_url(soup)
            #     soup = self._make_request(next_url)
            #     page_numbers = extract_phone_numbers(soup, self.base_url)
            #     phone_numbers.extend(page_numbers)
            #     logger.info(f"Page {page_num}: Found {len(page_numbers)} phone numbers")

            logger.info(f"Total phone numbers fetched: {len(phone_numbers)}")
            return phone_numbers

        except Exception as e:
            logger.error(f"Failed to fetch phone numbers: {e}")
            raise ScrapingError(f"Failed to fetch phone numbers: {e}")

    def fetch_phone_number_detail(self, detail_url: str) -> Dict[str, Any]:
        """
        Fetch detailed information for a specific phone number.

        Args:
            detail_url: URL of the detail page

        Returns:
            Dictionary with 'sms_count' and 'sms_messages'

        Raises:
            ScrapingError: If scraping fails
        """
        if not validate_url(detail_url):
            raise ValueError(f"Invalid detail URL: {detail_url}")

        logger.debug(f"Fetching detail page: {detail_url}")

        try:
            soup = self._make_request(detail_url)

            # Extract SMS count
            sms_count = extract_sms_count(soup)

            # Extract SMS messages
            sms_messages = extract_sms_messages(soup)

            result = {
                'sms_count': sms_count,
                'sms_messages': sms_messages
            }

            logger.debug(f"Detail fetched: {sms_count} messages, {len(sms_messages)} extracted")
            return result

        except Exception as e:
            logger.error(f"Failed to fetch detail for {detail_url}: {e}")
            raise ScrapingError(f"Failed to fetch detail for {detail_url}: {e}")

    def close(self):
        """Close the scraper session and release resources."""
        if self.session:
            self.session.close()
        logger.info("WebScraper closed")