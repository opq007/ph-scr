"""Diagnose browser state and CDP connection."""
import asyncio
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from playwright.async_api import async_playwright

async def diagnose():
    """Diagnose browser state."""
    print("=" * 60)
    print("Browser State Diagnostics")
    print("=" * 60)
    
    cdp_endpoint = "http://localhost:9222"
    
    async with async_playwright() as p:
        print("\n1. Connecting to Chrome...")
        try:
            browser = await p.chromium.connect_over_cdp(cdp_endpoint)
            print("   ✓ Connected")
        except Exception as e:
            print(f"   ✗ Failed: {e}")
            return
        
        print("\n2. Checking browser contexts...")
        contexts = browser.contexts
        print(f"   - Contexts: {len(contexts)}")
        
        if contexts:
            context = contexts[0]
            print(f"\n3. Checking pages in context...")
            pages = context.pages
            print(f"   - Pages: {len(pages)}")
            
            for i, page in enumerate(pages, 1):
                try:
                    url = page.url
                    title = await page.title()
                    print(f"\n   Page {i}:")
                    print(f"   - URL: {url}")
                    print(f"   - Title: {title}")
                    
                    # Check if page is still responsive
                    try:
                        await page.evaluate("1 + 1")
                        print(f"   - Status: Responsive ✓")
                    except Exception as e:
                        print(f"   - Status: Not responsive ✗ ({e})")
                        
                except Exception as e:
                    print(f"   Page {i}: Error - {e}")
            
            print("\n4. Testing navigation on first page...")
            if pages:
                test_page = pages[0]
                try:
                    print(f"   - Current URL: {test_page.url}")
                    print("   - Attempting navigation...")
                    
                    # Try simple navigation without wait
                    await test_page.goto('https://www.freereivesms.com/us/', timeout=10000)
                    print(f"   - Navigation result: SUCCESS ✓")
                    print(f"   - New URL: {test_page.url}")
                    
                except Exception as e:
                    print(f"   - Navigation result: FAILED ✗")
                    print(f"   - Error: {e}")
                    
                    # Try alternative: create new page
                    print("\n5. Trying to create a new page...")
                    try:
                        new_page = await context.new_page()
                        await new_page.goto('https://www.freereivesms.com/us/', timeout=10000)
                        print(f"   - New page navigation: SUCCESS ✓")
                        print(f"   - URL: {new_page.url}")
                    except Exception as e2:
                        print(f"   - New page navigation: FAILED ✗")
                        print(f"   - Error: {e2}")
        
        print("\n" + "=" * 60)
        print("Diagnostics completed")
        print("=" * 60)

if __name__ == '__main__':
    asyncio.run(diagnose())