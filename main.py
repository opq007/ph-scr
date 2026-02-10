#!/usr/bin/env python3
"""
Phone Number Scraper - Main CLI Entry Point

Collects and filters phone numbers from freereceivesms.com.
"""

import argparse
import json
import sys
import os
import random
import time
from datetime import datetime
from typing import Dict, Any, Optional

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.utils.logger import get_logger, setup_logger
from src.scraper.web_scraper import WebScraper
from src.scraper.playwright_scraper import SyncPlaywrightScraper
from src.filter.phone_filter import PhoneNumberFilter
from src.database.phone_database import PhoneDatabase
from src.database.models import PhoneNumber
from src.utils.exceptions import ScrapingError, FilterError, DatabaseError

# Global logger (will be configured in main())
logger = None


def load_config(config_path: str = None) -> Dict[str, Any]:
    """
    Load configuration from JSON file.

    Args:
        config_path: Path to config file

    Returns:
        Configuration dictionary
    """
    if config_path is None:
        config_path = 'config.json'

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        logger.info(f"Loaded configuration from {config_path}")
        return config
    except FileNotFoundError:
        logger.warning(f"Config file not found: {config_path}, using defaults")
        return {}
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in config file: {e}")
        return {}


def merge_config_with_args(config: Dict[str, Any], args: argparse.Namespace) -> Dict[str, Any]:
    """
    Merge configuration with CLI arguments.

    Args:
        config: Configuration dictionary
        args: Parsed CLI arguments

    Returns:
        Merged configuration
    """
    merged = config.copy()

    # Override scraper settings
    if args.delay is not None:
        if 'scraper' not in merged:
            merged['scraper'] = {}
        merged['scraper']['request_delay'] = args.delay

    # Override logging settings
    if args.verbose:
        if 'logging' not in merged:
            merged['logging'] = {}
        merged['logging']['level'] = 'DEBUG'

    return merged


def run_scrape_command(config: Dict[str, Any], max_numbers: Optional[int] = None, use_playwright: bool = False):
    """
    Run the scrape command.

    Args:
        config: Configuration dictionary
        max_numbers: Maximum number of phone numbers to process
        use_playwright: Use Playwright instead of requests
    """
    logger.info("Starting scrape command...")

    try:
        # Initialize components
        scraper_config = config.get('scraper', {})

        if use_playwright:
            logger.info("Using Playwright scraper")
            scraper = SyncPlaywrightScraper(scraper_config)
        else:
            logger.info("Using requests scraper")
            scraper = WebScraper(scraper_config)

        filter_config = config.get('filter', {})
        phone_filter = PhoneNumberFilter(filter_config)

        database_config = config.get('database', {})
        phone_db = PhoneDatabase(database_config)

        # Fetch phone numbers with pagination support
        logger.info("Fetching phone numbers with pagination...")
        phone_numbers = []
        page_num = 1
        numbers_per_page = 20
        target_count = max_numbers if max_numbers else float('inf')
        
        scraper_config = config.get('scraper', {})
        base_url = scraper_config.get('base_url', 'https://www.freereceivesms.com/us/')
        
        while len(phone_numbers) < target_count:
            # Construct page URL
            if page_num == 1:
                # First page: https://www.freereceivesms.com/us/
                page_url = base_url
            else:
                # Subsequent pages: https://www.freereceivesms.com/us/2/ (page 2)
                #                  https://www.freereceivesms.com/us/3/ (page 3)
                # URL page number = actual page number
                base_url_trimmed = base_url.rstrip('/')
                page_url = f"{base_url_trimmed}/{page_num}/"
            
            logger.info(f"Fetching page {page_num}: {page_url}")
            
            # Update scraper's base URL for this page
            scraper.base_url = page_url
            
            # Fetch numbers from this page
            try:
                page_numbers = scraper.fetch_phone_numbers()
                
                if not page_numbers:
                    logger.info(f"Page {page_num}: No phone numbers found, stopping pagination")
                    break
                
                phone_numbers.extend(page_numbers)
                logger.info(f"Page {page_num}: Found {len(page_numbers)} phone numbers (total: {len(phone_numbers)})")
                
                # Check if we've reached the target count
                if max_numbers and len(phone_numbers) >= max_numbers:
                    phone_numbers = phone_numbers[:max_numbers]
                    logger.info(f"Reached target count of {max_numbers} numbers")
                    break
                
                # Check if this page has fewer than 20 numbers (might be the last page)
                if len(page_numbers) < numbers_per_page:
                    logger.info(f"Page {page_num} has only {len(page_numbers)} numbers, likely the last page")
                    break
                
                # Move to next page
                page_num += 1
                
                # Add a small delay between pages to avoid triggering rate limiting
                if page_num > 1:
                    delay = random.uniform(2, 5)
                    logger.info(f"Waiting {delay:.1f} seconds before fetching next page...")
                    time.sleep(delay)
                    
            except Exception as e:
                logger.error(f"Error fetching page {page_num}: {e}")
                # Continue to next page or stop?
                # Let's continue to try the next page
                page_num += 1
        
        logger.info(f"Total phone numbers fetched: {len(phone_numbers)}")

        # Process each phone number
        # Counters for statistics
        qualified_count = 0
        unqualified_count = 0
        error_count = 0

        logger.info("=" * 60)
        logger.info("Starting detail page scraping...")
        logger.info(f"Total phone numbers to process: {len(phone_numbers)}")
        logger.info("=" * 60)

        for idx, phone_info in enumerate(phone_numbers, 1):
            try:
                # Progress logging with percentage
                progress_percent = (idx / len(phone_numbers)) * 100
                logger.info(f"\n{'═' * 60}")
                logger.info(f"[{idx}/{len(phone_numbers)}] [{progress_percent:.1f}%] Processing {phone_info['phone_number']}")
                logger.info(f"Detail URL: {phone_info['detail_url']}")
                logger.info(f"{'═' * 60}")

                # Fetch detail
                logger.info("Fetching detail page...")
                detail = scraper.fetch_phone_number_detail(phone_info['detail_url'])
                
                logger.info(f"✓ Detail fetched: SMS count = {detail['sms_count']}, "
                           f"Messages count = {len(detail.get('sms_messages', []))}")

                # Filter with detailed result
                logger.info("Running qualification checks...")
                filter_result = phone_filter.get_filter_result({
                    'sms_count': detail['sms_count'],
                    'sms_messages': detail.get('sms_messages', [])
                })
                
                is_qualified = filter_result['is_qualified']
                checks = filter_result['checks']

                if is_qualified:
                    # Store only qualified numbers
                    logger.info("")
                    logger.info("╔" + "═" * 58 + "╗")
                    logger.info("║" + " " * 10 + "✓✓✓ QUALIFIED ✓✓✓" + " " * 30 + "║")
                    logger.info("╚" + "═" * 58 + "╝")
                    logger.info("")
                    
                    phone = PhoneNumber(
                        country=phone_info['country'],
                        phone_number=phone_info['phone_number'],
                        detail_url=phone_info['detail_url'],
                        sms_count=detail['sms_count'],
                        is_qualified=True,
                        collected_at=datetime.utcnow(),
                        updated_at=datetime.utcnow()
                    )
                    phone_db.insert_or_update(phone)
                    
                    qualified_count += 1
                    logger.info(f"✓ Phone number stored to database: {phone_info['phone_number']}")
                    logger.info(f"✓ Total qualified so far: {qualified_count}")
                    
                    # Print detailed qualification info
                    logger.info("")
                    logger.info("Qualification details:")
                    logger.info(f"  • SMS count: {detail['sms_count']} "
                               f"(threshold: {checks['sms_count']['min']} < count < {checks['sms_count']['max']}) ✓")
                    
                    time_check = checks['recent_time']
                    if time_check['minutes_diff'] is not None:
                        logger.info(f"  • Recent activity: {time_check['minutes_diff']:.1f} minutes ago "
                                   f"(threshold: < {phone_filter.recent_minutes} minutes) ✓")
                    else:
                        logger.info(f"  • Recent activity: No timestamp available")
                    
                    source_check = checks['source_diversity']
                    if source_check['is_less_than_5']:
                        logger.info(f"  • Source diversity: < 5 messages (auto-pass) ✓")
                    else:
                        logger.info(f"  • Source diversity: Telegram ratio = "
                                   f"{source_check['telegram_count']}/{source_check['total_count']} ✓")
                    
                else:
                    # Print disqualification reasons without storing
                    logger.warning("")
                    logger.warning("╔" + "═" * 58 + "╗")
                    logger.warning("║" + " " * 10 + "✗✗✗ NOT QUALIFIED ✗✗✗" + " " * 24 + "║")
                    logger.warning("╚" + "═" * 58 + "╝")
                    logger.warning("")
                    
                    # Print detailed disqualification reasons
                    logger.warning("Disqualification reasons:")
                    
                    sms_count_check = checks['sms_count']
                    if not sms_count_check['passed']:
                        if detail['sms_count'] <= sms_count_check['min']:
                            logger.warning(f"  • SMS count too low: {detail['sms_count']} "
                                         f"(must be > {sms_count_check['min']}) ✗")
                        else:
                            logger.warning(f"  • SMS count too high: {detail['sms_count']} "
                                         f"(must be < {sms_count_check['max']}) ✗")
                    
                    time_check = checks['recent_time']
                    if not time_check['passed']:
                        if time_check['minutes_diff'] is not None:
                            logger.warning(f"  • No recent activity: {time_check['minutes_diff']:.1f} minutes ago "
                                         f"(must be < {phone_filter.recent_minutes} minutes) ✗")
                        else:
                            logger.warning(f"  • No recent activity: No timestamp available ✗")
                    
                    source_check = checks['source_diversity']
                    if not source_check['passed']:
                        logger.warning(f"  • Source diversity: Too many Telegram messages "
                                     f"({source_check['telegram_count']}/{source_check['total_count']}) ✗")
                    
                    unqualified_count += 1
                    logger.warning(f"✗ Phone number NOT stored: {phone_info['phone_number']}")

                # Add random delay between detail pages (3-10 seconds)
                # to avoid triggering Cloudflare rate limiting
                if idx < len(phone_numbers):
                    scraper_config = config.get('scraper', {})
                    min_delay = scraper_config.get('detail_page_min_delay', 3)
                    max_delay = scraper_config.get('detail_page_max_delay', 10)
                    
                    if min_delay > 0 and max_delay > 0:
                        delay = random.uniform(min_delay, max_delay)
                        logger.info(f"\n⏱ Waiting {delay:.1f} seconds before next detail page...")
                        time.sleep(delay)

            except Exception as e:
                error_count += 1
                logger.error("")
                logger.error("╔" + "═" * 58 + "╗")
                logger.error("║" + " " * 10 + "✗✗✗ ERROR ✗✗✗" + " " * 32 + "║")
                logger.error("╚" + "═" * 58 + "╝")
                logger.error("")
                logger.error(f"✗ Error processing {phone_info['phone_number']}: {e}")
                import traceback
                logger.error(traceback.format_exc())

        # Summary
        logger.info("\n" + "=" * 60)
        logger.info("🎉 Scraping completed! 🎉")
        logger.info("=" * 60)
        logger.info(f"📊 Total processed:     {len(phone_numbers)}")
        logger.info(f"✓ Qualified:           {qualified_count} numbers")
        logger.info(f"✗ Not qualified:       {unqualified_count} numbers")
        logger.info(f"⚠ Errors:              {error_count} numbers")
        
        if qualified_count > 0:
            success_rate = (qualified_count / len(phone_numbers)) * 100
            logger.info(f"📈 Success rate:        {success_rate:.1f}%")
        
        logger.info("=" * 60)

        # Close connections
        scraper.close()
        phone_db.close()

    except Exception as e:
        logger.error(f"Scrape command failed: {e}")
        raise


def run_query_command(config: Dict[str, Any]):
    """
    Run the query command to display qualified numbers.

    Args:
        config: Configuration dictionary
    """
    logger.info("Querying qualified phone numbers...")

    try:
        database_config = config.get('database', {})
        phone_db = PhoneDatabase(database_config)

        qualified_numbers = phone_db.get_all_qualified()

        if not qualified_numbers:
            logger.info("No qualified numbers found.")
            return

        print("\n" + "=" * 80)
        print("QUALIFIED PHONE NUMBERS")
        print("=" * 80)
        print(f"{'Country':<10} {'Phone Number':<20} {'SMS Count':<10} {'Updated':<25}")
        print("-" * 80)

        for phone in qualified_numbers:
            updated_str = phone.updated_at.strftime('%Y-%m-%d %H:%M:%S')
            print(f"{phone.country:<10} {phone.phone_number:<20} {phone.sms_count:<10} {updated_str:<25}")

        print("=" * 80)
        print(f"Total: {len(qualified_numbers)} qualified numbers")
        print("=" * 80)

        phone_db.close()

    except Exception as e:
        logger.error(f"Query command failed: {e}")
        raise


def run_stats_command(config: Dict[str, Any]):
    """
    Run the stats command to display statistics.

    Args:
        config: Configuration dictionary
    """
    logger.info("Getting database statistics...")

    try:
        database_config = config.get('database', {})
        phone_db = PhoneDatabase(database_config)

        stats = phone_db.get_statistics()

        print("\n" + "=" * 50)
        print("DATABASE STATISTICS")
        print("=" * 50)
        print(f"Total records: {stats['total_count']}")
        print(f"Qualified: {stats['qualified_count']}")
        print(f"Not qualified: {stats['unqualified_count']}")
        print(f"Average SMS count: {stats['avg_sms_count']}")
        print(f"Latest update: {stats['latest_update'] or 'N/A'}")
        print("=" * 50)

        phone_db.close()

    except Exception as e:
        logger.error(f"Stats command failed: {e}")
        raise


def run_cleanup_command(config: Dict[str, Any], days: int):
    """
    Run the cleanup command to delete old records.

    Args:
        config: Configuration dictionary
        days: Number of days threshold
    """
    logger.info(f"Cleaning up records older than {days} days...")

    try:
        database_config = config.get('database', {})
        phone_db = PhoneDatabase(database_config)

        deleted_count = phone_db.delete_old_records(days)
        logger.info(f"Deleted {deleted_count} old records")

        phone_db.close()

    except Exception as e:
        logger.error(f"Cleanup command failed: {e}")
        raise


def parse_arguments() -> argparse.Namespace:
    """
    Parse command line arguments.

    Returns:
        Parsed arguments
    """
    parser = argparse.ArgumentParser(
        description='Phone Number Scraper - Collect and filter phone numbers',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                           # Run with default config
  python main.py --config custom.json       # Use custom config
  python main.py --delay 3.0               # Set request delay to 3 seconds
  python main.py --query-qualified         # Query qualified numbers
  python main.py --stats                   # Show statistics
  python main.py --cleanup 30              # Delete records older than 30 days
        """
    )

    # General options
    parser.add_argument('--config', '-c', type=str, default='config.json',
                        help='Path to configuration file (default: config.json)')
    parser.add_argument('--delay', '-d', type=float,
                        help='Request delay in seconds (overrides config)')
    parser.add_argument('--max-numbers', '-m', type=int,
                        help='Maximum number of phone numbers to process')
    parser.add_argument('--playwright', '-p', action='store_true',
                        help='Use Playwright instead of requests (bypasses anti-scraping)')
    parser.add_argument('--verbose', '-v', action='store_true',
                        help='Enable verbose logging')

    # Commands
    parser.add_argument('--query-qualified', '-q', action='store_true',
                        help='Query and display qualified phone numbers')
    parser.add_argument('--stats', '-s', action='store_true',
                        help='Display database statistics')
    parser.add_argument('--cleanup', type=int, metavar='DAYS',
                        help='Delete records older than N days')

    return parser.parse_args()


def main():
    """Main entry point."""
    global logger
    try:
        # Parse arguments
        args = parse_arguments()

        # Setup basic logger first (before loading config)
        logger = setup_logger(
            name="phone_scraper",
            level="INFO",
            log_format="[%(asctime)s] [%(levelname)s] %(message)s",
            log_file=None
        )

        # Load and merge configuration
        config = load_config(args.config)
        config = merge_config_with_args(config, args)

        # Reconfigure logger with merged config
        logging_config = config.get('logging', {})
        logger = setup_logger(
            name="phone_scraper",
            level=logging_config.get('level', 'INFO'),
            log_format=logging_config.get('format', '[%(asctime)s] [%(levelname)s] %(message)s'),
            log_file=logging_config.get('file')
        )

        # Execute command
        if args.cleanup is not None:
            run_cleanup_command(config, args.cleanup)
        elif args.query_qualified:
            run_query_command(config)
        elif args.stats:
            run_stats_command(config)
        else:
            run_scrape_command(config, args.max_numbers, args.playwright)

    except KeyboardInterrupt:
        logger.info("\nOperation cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()