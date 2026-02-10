"""
HTML parsing utilities for the phone number scraper.

Provides functions to extract phone numbers, SMS counts,
and parse time strings from HTML content.
"""

import re
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from ..utils.logger import get_logger
from ..utils.exceptions import ParsingError

logger = get_logger(__name__)


def extract_phone_numbers(soup: BeautifulSoup, base_url: str) -> List[Dict[str, str]]:
    """
    Extract phone numbers from the main listing page.

    Args:
        soup: BeautifulSoup object of the page
        base_url: Base URL for resolving relative links

    Returns:
        List of dictionaries with 'country', 'phone_number', and 'detail_url'

    Raises:
        ParsingError: If parsing fails
    """
    phone_numbers = []

    # Find all phone number boxes
    phone_boxes = soup.find_all('div', class_='number-boxes-item')

    logger.info(f"Found {len(phone_boxes)} phone number boxes")

    for box in phone_boxes:
        try:
            # Extract country
            country_tag = box.find('h5', class_='text-muted')
            country = country_tag.get_text(strip=True) if country_tag else 'Unknown'

            # Extract phone number
            phone_tag = box.find('h4', class_='text-dark')
            phone_text = phone_tag.get_text(strip=True) if phone_tag else ''
            # Remove online indicator if present
            phone_number = phone_text.replace('当前号码在线', '').strip()

            # Extract detail URL
            link_tag = box.find('a', href=True)
            detail_url = link_tag['href'] if link_tag else None

            if detail_url and phone_number:
                # Make URL absolute
                if not detail_url.startswith('http'):
                    from urllib.parse import urljoin
                    detail_url = urljoin(base_url, detail_url)

                phone_numbers.append({
                    'country': country,
                    'phone_number': phone_number,
                    'detail_url': detail_url
                })

        except Exception as e:
            logger.warning(f"Error parsing phone box: {e}")
            continue

    logger.info(f"Extracted {len(phone_numbers)} phone numbers")
    return phone_numbers


def extract_sms_count(soup: BeautifulSoup) -> int:
    """
    Extract SMS count using regex pattern "总共xx条短信".

    Args:
        soup: BeautifulSoup object of the detail page

    Returns:
        SMS count as integer

    Raises:
        ParsingError: If pattern is not found
    """
    # Regex pattern to match "总共XX条短信"
    pattern = r'总共\s*(\d+)\s*条短信'

    try:
        # Search in the entire page text
        page_text = soup.get_text()

        match = re.search(pattern, page_text)
        if match:
            count = int(match.group(1))
            logger.debug(f"Extracted SMS count: {count}")
            return count
        else:
            logger.warning("SMS count pattern not found in page")
            raise ParsingError("SMS count pattern '总共XX条短信' not found")

    except ValueError as e:
        logger.error(f"Failed to parse SMS count: {e}")
        raise ParsingError(f"Invalid SMS count format: {e}")


def extract_sms_messages(soup: BeautifulSoup) -> List[Dict[str, Any]]:
    """
    Extract SMS messages from detail page.

    Args:
        soup: BeautifulSoup object of the detail page

    Returns:
        List of SMS message dictionaries with 'source', 'time', 'content'

    Raises:
        ParsingError: If parsing fails
    """
    sms_messages = []

    try:
        # Find all message rows (they have class 'row' and 'border-bottom')
        message_rows = soup.find_all('div', class_=lambda x: x and 'row' in x.split() and 'border-bottom' in x)
        
        logger.debug(f"Found {len(message_rows)} potential message rows")

        for row in message_rows:
            try:
                # Skip rows that are actually ads (check if they contain adsbygoogle class)
                if row.find(class_='adsbygoogle'):
                    continue

                # Find all col-lg-2 divs in this row
                col_lg_2_divs = row.find_all('div', class_=lambda x: x and 'col-lg-2' in x.split())
                
                if len(col_lg_2_divs) < 2:
                    continue

                # Extract source from first div (d-flex)
                source_div = col_lg_2_divs[0]
                source_span = source_div.find('span', class_='font-weight-bold')
                source = source_span.text.strip() if source_span else 'Unknown'

                # Extract time from second div (d-none d-lg-block)
                time_div = col_lg_2_divs[1]
                time_span = time_div.find('span')
                time_str = time_span.text.strip() if time_span else ''
                
                # Parse time to datetime
                parsed_time = None
                if time_str:
                    try:
                        parsed_time = parse_time(time_str)
                    except Exception as e:
                        logger.warning(f"Failed to parse time '{time_str}': {e}")
                        # Continue even if time parsing fails

                # Extract content (from col-lg-8 div)
                content_div = row.find('div', class_='col-lg-8')
                content = ''
                if content_div:
                    # Find the inner div with style containing 'color'
                    inner_div = content_div.find('div', style=lambda x: x and 'color' in x)
                    if inner_div:
                        content = inner_div.get_text(strip=True)

                # Only add if we have meaningful source
                if source:
                    sms_messages.append({
                        'source': source,
                        'time': parsed_time,
                        'content': content
                    })

            except Exception as e:
                logger.warning(f"Error parsing message row: {e}")
                continue

        logger.debug(f"Extracted {len(sms_messages)} SMS messages")
        return sms_messages

    except Exception as e:
        logger.error(f"Failed to extract SMS messages: {e}")
        raise ParsingError(f"Failed to extract SMS messages: {e}")


def parse_time(time_str: str) -> datetime:
    """
    Parse time string to datetime object.

    Supports multiple formats:
    - ISO 8601: "2026-02-10T09:30:00"
    - Relative: "X minutes ago", "X hours ago"
    - Chinese: "X分钟前", "X小时前", "X天前"

    Args:
        time_str: Time string to parse

    Returns:
        Datetime object (UTC)

    Raises:
        ParsingError: If time format is not recognized
    """
    time_str = time_str.strip()
    now = datetime.utcnow()

    try:
        # Try ISO 8601 format
        if 'T' in time_str or time_str.count('-') >= 2:
            return datetime.fromisoformat(time_str)

        # Try relative time format "X minutes ago"
        minutes_match = re.match(r'(\d+)\s*minutes?\s*ago', time_str, re.IGNORECASE)
        if minutes_match:
            minutes = int(minutes_match.group(1))
            return now - timedelta(minutes=minutes)

        # Try relative time format "X hours ago"
        hours_match = re.match(r'(\d+)\s*hours?\s*ago', time_str, re.IGNORECASE)
        if hours_match:
            hours = int(hours_match.group(1))
            return now - timedelta(hours=hours)

        # Try relative time format "X days ago"
        days_match = re.match(r'(\d+)\s*days?\s*ago', time_str, re.IGNORECASE)
        if days_match:
            days = int(days_match.group(1))
            return now - timedelta(days=days)

        # Try Chinese format "X分钟前" (minutes ago)
        chinese_minutes = re.match(r'(\d+)\s*分钟前', time_str)
        if chinese_minutes:
            minutes = int(chinese_minutes.group(1))
            return now - timedelta(minutes=minutes)

        # Try Chinese format "X小时前" (hours ago)
        chinese_hours = re.match(r'(\d+)\s*小时前', time_str)
        if chinese_hours:
            hours = int(chinese_hours.group(1))
            return now - timedelta(hours=hours)

        # Try Chinese format "X天前" (days ago)
        chinese_days = re.match(r'(\d+)\s*天前', time_str)
        if chinese_days:
            days = int(chinese_days.group(1))
            return now - timedelta(days=days)

        # If no format matches, raise error
        logger.warning(f"Unrecognized time format: {time_str}")
        raise ParsingError(f"Unrecognized time format: {time_str}")

    except ValueError as e:
        logger.error(f"Failed to parse time '{time_str}': {e}")
        raise ParsingError(f"Failed to parse time '{time_str}': {e}")


def validate_url(url: str) -> bool:
    """
    Validate URL format.

    Args:
        url: URL string to validate

    Returns:
        True if URL is valid, False otherwise
    """
    if not url:
        return False

    # Basic URL validation
    if not (url.startswith('http://') or url.startswith('https://')):
        return False

    # Additional validation could be added here
    return True