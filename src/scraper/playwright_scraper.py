"""
Playwright-based web scraper for phone number collection.

Uses Playwright with CDP to connect to existing Chrome browser
for better anti-scraping bypass.
"""

import asyncio
import random
import re
import time
from typing import List, Dict, Any, Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from bs4 import BeautifulSoup

from ..utils.logger import get_logger
from ..utils.exceptions import ScrapingError
from .parsers import extract_phone_numbers, extract_sms_count, extract_sms_messages, parse_time

logger = get_logger(__name__)


class PlaywrightScraper:
    """Playwright-based web scraper with CDP support for existing browser."""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the Playwright scraper.

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.base_url = config.get('base_url', 'https://www.freceivesms.com/us/')
        self.request_delay = config.get('request_delay', 5.0)
        self.timeout = config.get('timeout', 30000)
        self.headless = config.get('headless', True)
        self.user_agent = config.get('user_agent')
        self.manual_verification_wait = config.get('manual_verification_wait', 15)
        self.use_cdp = config.get('use_cdp', True)
        self.cdp_endpoint = config.get('cdp_endpoint', 'http://localhost:9222')
        
        # Detail page specific settings
        self.detail_page_min_delay = config.get('detail_page_min_delay', 3)  # Minimum delay between detail pages (seconds)
        self.detail_page_max_delay = config.get('detail_page_max_delay', 10)  # Maximum delay between detail pages (seconds)
        self.detail_page_cf_wait = config.get('detail_page_cf_wait', 30)  # Wait time for Cloudflare on detail pages (seconds)

        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

    async def _initialize(self):
        """Initialize Playwright browser and context."""
        if self.browser is not None:
            return

        self.playwright = await async_playwright().start()

        # Try to connect to existing Chrome via CDP
        if self.use_cdp:
            try:
                logger.info(f"Attempting to connect to Chrome via CDP at {self.cdp_endpoint}")
                self.browser = await self.playwright.chromium.connect_over_cdp(self.cdp_endpoint)
                logger.info("Successfully connected to existing Chrome browser via CDP")
                
                # Get existing contexts
                contexts = self.browser.contexts
                if contexts:
                    # Use the first existing context to share cookies and session
                    self.context = contexts[0]
                    logger.info("Using existing browser context (shares cookies and session)")
                else:
                    # Fallback: create new context with minimal changes
                    self.context = await self.browser.new_context()
                    logger.info("Created new context in connected browser")
                
                # Get existing pages or create new one
                pages = self.context.pages
                if pages:
                    # Try to find a suitable page (not an extension page)
                    suitable_page = None
                    for page in pages:
                        try:
                            url = page.url
                            # Skip extension pages and offscreen pages
                            if not url.startswith('chrome-extension://') and 'offscreen' not in url:
                                suitable_page = page
                                logger.info(f"Using existing page: {url}")
                                break
                        except:
                            continue
                    
                    if suitable_page:
                        self.page = suitable_page
                    else:
                        # All existing pages are extension pages, create new one
                        self.page = await self.context.new_page()
                        logger.info("Created new page (all existing pages were extensions)")
                else:
                    # Create new page in existing context
                    self.page = await self.context.new_page()
                    logger.info("Created new page in existing context")
                
                # Add stealth scripts only if needed
                await self.page.add_init_script("""
                    // Minimal stealth script to avoid detection
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });
                """)
                
                self.page.set_default_timeout(self.timeout)
                logger.info("Playwright CDP browser initialized successfully")
                return
            except Exception as e:
                logger.warning(f"Failed to connect via CDP: {e}")
                logger.info("Falling back to launching new browser")

        # Fallback: Launch new browser
        logger.info("Launching new Chrome browser")
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-dev-shm-usage',
                '--disable-blink-features=AutomationControlled',
                '--disable-infobars',
                '--disable-extensions',
                '--disable-gpu',
                '--no-first-run',
                '--no-default-browser-check'
            ]
        )

        # Create context with realistic settings
        context_options = {
            'viewport': {'width': 1920, 'height': 1080},
            'locale': 'en-US',
            'timezone_id': 'America/New_York',
            'user_agent': self.user_agent or (
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                '(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36'
            ),
            'java_script_enabled': True
        }

        self.context = await self.browser.new_context(**context_options)

        # Hide WebDriver indicators
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            Object.defineProperty(navigator, 'languages', {
                get: () => ['en-US', 'en']
            });
            window.chrome = {
                runtime: {}
            };
        """)

        # Create page
        self.page = await self.context.new_page()
        self.page.set_default_timeout(self.timeout)

        logger.info("Playwright browser initialized (new launch)")

    async def _wait_for_delay(self):
        """Wait for the configured delay."""
        if self.request_delay > 0:
            await asyncio.sleep(self.request_delay)

    async def _random_delay(self, min_seconds: int = 3, max_seconds: int = 10):
        """
        Wait for a random amount of time between detail page accesses.
        
        Args:
            min_seconds: Minimum delay in seconds
            max_seconds: Maximum delay in seconds
        """
        delay = random.uniform(min_seconds, max_seconds)
        logger.debug(f"Random delay: {delay:.2f} seconds")
        await asyncio.sleep(delay)

    async def fetch_phone_numbers(self) -> List[Dict[str, str]]:
        """
        Fetch phone numbers from the base URL.

        Returns:
            List of phone number dictionaries with keys: country, phone_number, detail_url
        """
        await self._initialize()

        try:
            logger.info(f"Navigating to {self.base_url}")
            logger.debug(f"Scraper base_url before navigation: {self.base_url}")

            # Try multiple navigation strategies
            nav_success = False
            max_attempts = 3
            
            for attempt in range(max_attempts):
                try:
                    if attempt == 0:
                        # First attempt: domcontentloaded
                        logger.info(f"Attempt {attempt + 1}: Using domcontentloaded wait strategy")
                        await self.page.goto(
                            self.base_url,
                            wait_until='domcontentloaded',
                            timeout=self.timeout
                        )
                    elif attempt == 1:
                        # Second attempt: load
                        logger.info(f"Attempt {attempt + 1}: Using load wait strategy")
                        await self.page.goto(
                            self.base_url,
                            wait_until='load',
                            timeout=self.timeout
                        )
                    else:
                        # Third attempt: no wait
                        logger.info(f"Attempt {attempt + 1}: Using no wait strategy")
                        await self.page.goto(
                            self.base_url,
                            timeout=self.timeout
                        )
                    
                    # If we got here, navigation succeeded
                    nav_success = True
                    logger.info("Navigation successful")
                    logger.debug(f"Current URL after navigation: {self.page.url}")
                    break
                    
                except Exception as e:
                    logger.warning(f"Navigation attempt {attempt + 1} failed: {e}")
                    if attempt < max_attempts - 1:
                        # Wait a bit before retrying
                        await asyncio.sleep(2)
                        # Try to reload or navigate again
                        try:
                            await self.page.reload(wait_until='domcontentloaded', timeout=10000)
                        except:
                            pass
                    else:
                        raise

            if not nav_success:
                raise ScrapingError("All navigation attempts failed")

            # Wait a bit for page to stabilize
            await asyncio.sleep(2)

            # Check if page is still valid
            try:
                page_content = await self.page.content()
                page_title = await self.page.title()
                logger.info(f"Page title: {page_title}")
                logger.info(f"Current URL: {self.page.url}")
            except Exception as e:
                logger.error(f"Failed to get page content after navigation: {e}")
                raise ScrapingError(f"Page became invalid after navigation: {e}")

            # Check for Cloudflare challenge page
            if "Just a moment" in page_title or "__cf_chl_rt_tk" in str(self.page.url):
                logger.warning("=" * 60)
                logger.warning("CLOUDFLARE CHALLENGE DETECTED")
                logger.warning("=" * 60)
                logger.warning(f"Browser will wait {self.manual_verification_wait} seconds for manual verification")
                logger.warning("Please complete the Cloudflare verification in the browser window")
                logger.warning("=" * 60)

                # Wait for manual verification
                await self.page.wait_for_timeout(self.manual_verification_wait * 1000)

                # Check if challenge is resolved
                try:
                    page_title = await self.page.title()
                    page_content = await self.page.content()
                except Exception as e:
                    logger.error(f"Failed to check challenge resolution: {e}")
                    raise ScrapingError(f"Failed to check Cloudflare challenge: {e}")

                if "Just a moment" in page_title:
                    logger.warning("Cloudflare challenge still present after wait")
                    logger.warning("Trying to continue anyway...")
                else:
                    logger.info("Cloudflare challenge appears to be resolved!")
                    logger.info(f"New page title: {page_title}")

            # Additional wait for page stability
            await asyncio.sleep(3)

            # Get HTML content and parse
            try:
                html = await self.page.content()
            except Exception as e:
                logger.error(f"Failed to get HTML content: {e}")
                raise ScrapingError(f"Failed to get page HTML: {e}")
            
            if len(html) < 1000:
                logger.warning(f"HTML content too short ({len(html)} bytes), page may not have loaded properly")
                logger.debug(f"HTML preview: {html[:500]}")

            soup = BeautifulSoup(html, 'lxml')

            # Extract phone numbers from current page
            page_numbers = extract_phone_numbers(soup, self.base_url)
            phone_numbers = list(page_numbers)

            logger.info(f"Total phone numbers fetched: {len(phone_numbers)}")
            return phone_numbers

        except Exception as e:
            logger.error(f"Failed to fetch phone numbers: {e}")
            raise ScrapingError(f"Failed to fetch phone numbers: {e}")
    async def fetch_phone_number_detail(self, detail_url: str) -> Dict[str, Any]:
        """
        Fetch detailed information for a specific phone number.

        Args:
            detail_url: URL of the detail page

        Returns:
            Dictionary with 'sms_count' and 'sms_messages'

        Raises:
            ScrapingError: If scraping fails
        """
        await self._initialize()

        if not detail_url.startswith('http'):
            detail_url = f"https://www.freereceivesms.com{detail_url}"

        logger.info(f"Fetching detail page: {detail_url}")

        # Try to use existing page, but be prepared to create new one
        page_to_use = None
        try:
            # Check if existing page is still usable
            if self.page:
                try:
                    # Quick test - try to get the URL
                    _ = self.page.url
                    page_to_use = self.page
                except:
                    logger.warning("Existing page is not usable, creating new page")
                    self.page = None
        except:
            self.page = None
        
        # Create new page if needed
        if not self.page:
            logger.info("Creating new page for detail fetching")
            try:
                self.page = await self.context.new_page()
                self.page.set_default_timeout(self.timeout)
            except Exception as e:
                logger.error(f"Failed to create new page: {e}")
                # Try to create new context
                self.context = await self.browser.new_context(
                    viewport={'width': 1920, 'height': 1080},
                    locale='en-US',
                    timezone_id='America/New_York'
                )
                self.page = await self.context.new_page()
                self.page.set_default_timeout(self.timeout)
        
        page_to_use = self.page

        try:
            # Navigate to detail page
            logger.info(f"Navigating to detail page: {detail_url}")
            
            # Use more robust wait strategy with multiple attempts
            nav_success = False
            max_nav_attempts = 3
            
            for attempt in range(max_nav_attempts):
                try:
                    if attempt == 0:
                        logger.info(f"Navigation attempt {attempt + 1}: Using domcontentloaded")
                        await page_to_use.goto(detail_url, wait_until='domcontentloaded', timeout=self.timeout)
                    elif attempt == 1:
                        logger.info(f"Navigation attempt {attempt + 1}: Using load")
                        await page_to_use.goto(detail_url, wait_until='load', timeout=self.timeout)
                    else:
                        logger.info(f"Navigation attempt {attempt + 1}: Using no wait")
                        await page_to_use.goto(detail_url, timeout=self.timeout)
                    
                    nav_success = True
                    logger.info("Navigation successful")
                    break
                    
                except Exception as e:
                    logger.warning(f"Navigation attempt {attempt + 1} failed: {e}")
                    if attempt < max_nav_attempts - 1:
                        await asyncio.sleep(2)
                    else:
                        raise

            if not nav_success:
                raise ScrapingError("All navigation attempts failed")

            # Wait for page to load
            await asyncio.sleep(2)

            # Check for Cloudflare challenge
            page_title = await page_to_use.title()
            logger.info(f"Page title: {page_title}")
            logger.info(f"Current URL: {page_to_use.url}")

            # Cloudflare detection with longer wait for detail pages
            if "Just a moment" in page_title or "__cf_chl_rt_tk" in str(page_to_use.url):
                logger.warning("=" * 60)
                logger.warning("CLOUDFLARE CHALLENGE DETECTED ON DETAIL PAGE")
                logger.warning("=" * 60)
                logger.warning(f"Waiting {self.detail_page_cf_wait} seconds for manual verification")
                logger.warning("Please complete the Cloudflare verification in the browser window")
                logger.warning("=" * 60)
                
                # Wait for manual verification (longer wait for detail pages)
                logger.info(f"Waiting for Cloudflare verification (up to {self.detail_page_cf_wait} seconds)...")
                await page_to_use.wait_for_timeout(self.detail_page_cf_wait * 1000)
                
                # Check if challenge is resolved
                try:
                    page_title = await page_to_use.title()
                    page_content = await page_to_use.content()
                    
                    if "Just a moment" in page_title:
                        logger.warning("Cloudflare challenge still present after wait")
                        logger.warning("Page may not have loaded properly, but trying to continue...")
                    else:
                        logger.info("Cloudflare challenge appears to be resolved!")
                        logger.info(f"New page title: {page_title}")
                except Exception as e:
                    logger.error(f"Failed to check challenge resolution: {e}")
            
            # Additional wait for page stability
            await asyncio.sleep(3)

            # Get HTML content
            html = await page_to_use.content()
            logger.debug(f"Detail page HTML length: {len(html)}")

            # Check if page contains expected content
            if "总共" not in html:
                logger.warning("Detail page does not contain expected '总共' pattern")
                if "短信" in html:
                    logger.info("Page contains '短信' but not '总共'")
                else:
                    logger.warning("Page may not have loaded properly")
            
            soup = BeautifulSoup(html, 'lxml')

            # Extract SMS count
            try:
                sms_count = extract_sms_count(soup)
                logger.info(f"SMS count: {sms_count}")
            except Exception as e:
                logger.warning(f"Failed to extract SMS count: {e}")
                sms_count = 0

            # Extract SMS messages
            try:
                sms_messages = extract_sms_messages(soup)
                logger.info(f"SMS messages: {len(sms_messages)}")
            except Exception as e:
                logger.warning(f"Failed to extract SMS messages: {e}")
                sms_messages = []

            return {
                'sms_count': sms_count,
                'sms_messages': sms_messages
            }

        except Exception as e:
            logger.error(f"Failed to fetch phone number detail: {e}")
            raise ScrapingError(f"Failed to fetch phone number detail: {e}")

    async def close(self):
        """Close the browser and release resources."""
        logger.info("Closing PlaywrightScraper...")
        
        try:
            if self.page:
                if self.use_cdp:
                    # For CDP, just navigate to blank, don't close
                    try:
                        await self.page.goto('about:blank', timeout=5000)
                    except:
                        pass
                else:
                    await self.page.close()
                self.page = None
        except Exception as e:
            logger.warning(f"Error closing page: {e}")

        try:
            if self.context:
                if not self.use_cdp:
                    await self.context.close()
                self.context = None
        except Exception as e:
            logger.warning(f"Error closing context: {e}")

        try:
            if self.browser:
                if not self.use_cdp:
                    await self.browser.close()
                self.browser = None
        except Exception as e:
            logger.warning(f"Error closing browser: {e}")

        try:
            if self.playwright:
                await self.playwright.stop()
                self.playwright = None
        except Exception as e:
            logger.warning(f"Error stopping playwright: {e}")

        logger.info("PlaywrightScraper closed")


class SyncPlaywrightScraper:
    """Synchronous wrapper for PlaywrightScraper."""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the synchronous wrapper.

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self._async_scraper = PlaywrightScraper(config)
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)

    def _run_async(self, coro):
        """Run async coroutine in the event loop."""
        return self._loop.run_until_complete(coro)

    @property
    def base_url(self) -> str:
        """Get the base URL."""
        return self._async_scraper.base_url

    @base_url.setter
    def base_url(self, value: str):
        """Set the base URL."""
        self._async_scraper.base_url = value

    def fetch_phone_numbers(self) -> List[Dict[str, str]]:
        """
        Fetch phone numbers (synchronous).

        Returns:
            List of phone number dictionaries
        """
        return self._run_async(self._async_scraper.fetch_phone_numbers())

    def fetch_phone_number_detail(self, detail_url: str) -> Dict[str, Any]:
        """
        Fetch phone number detail (synchronous).

        Args:
            detail_url: Detail page URL

        Returns:
            Dictionary with SMS count and messages
        """
        return self._run_async(self._async_scraper.fetch_phone_number_detail(detail_url))

    def close(self):
        """Close the scraper (synchronous)."""
        try:
            self._run_async(self._async_scraper.close())
        except Exception as e:
            logger.error(f"Error closing scraper: {e}")
        finally:
            try:
                # Clean up any remaining tasks
                pending = asyncio.all_tasks(self._loop)
                for task in pending:
                    task.cancel()
                if pending:
                    self._loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception as e:
                logger.error(f"Error cleaning up tasks: {e}")
            finally:
                try:
                    self._loop.close()
                except:
                    pass
                asyncio.set_event_loop(None)