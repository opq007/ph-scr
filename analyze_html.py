"""Analyze HTML structure to find phone number elements."""
import asyncio
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from playwright.async_api import async_playwright

async def analyze():
    print("Analyzing HTML structure...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        
        await page.goto('https://www.freereceivesms.com/us/', wait_until='domcontentloaded', timeout=60000)
        
        # Wait a bit for page to fully load
        await asyncio.sleep(3)
        
        # Get page HTML
        html = await page.content()
        
        # Save HTML to file for analysis
        with open('page_content.html', 'w', encoding='utf-8') as f:
            f.write(html)
        print("HTML saved to page_content.html")
        
        # Look for common patterns
        print("\n" + "=" * 60)
        print("ANALYZING HTML STRUCTURE")
        print("=" * 60)
        
        # Look for phone number patterns
        import re
        phone_patterns = re.findall(r'\+\d{1,3}\s*\d{3,}', html)
        if phone_patterns:
            print(f"\nFound phone number patterns: {phone_patterns[:10]}")
        
        # Look for table structures
        tables = await page.query_selector_all('table')
        print(f"\nFound {len(tables)} tables")
        
        # Look for div with specific classes
        divs = await page.query_selector_all('div')
        print(f"Found {len(divs)} divs")
        
        # Look for links with specific patterns
        all_links = await page.query_selector_all('a')
        print(f"Found {len(all_links)} links")
        
        # Print first 20 links to understand structure
        print("\nFirst 20 links:")
        for i, link in enumerate(all_links[:20], 1):
            href = await link.get_attribute('href')
            text = await link.text_content()
            print(f"  {i}. {text.strip()[:60]} -> {href}")
        
        # Look for specific patterns in href
        print("\nLooking for phone-specific links...")
        for link in all_links:
            href = await link.get_attribute('href')
            if href and any(x in href.lower() for x in ['phone', 'number', 'sms', 'receive', 'us/']):
                text = await link.text_content()
                print(f"  - {text.strip()[:60]} -> {href}")
        
        await browser.close()

if __name__ == '__main__':
    asyncio.run(analyze())
