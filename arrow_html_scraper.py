# pip3 install seleniumbase
from seleniumbase import Driver
import time
import os

def scrape_arrow_html(url, output_file="arrow_page.html"):
    """
    Simple HTML scraper for Arrow.com
    """
    # Initialize driver with UC mode
    driver = Driver(
        uc=True, 
        headless=False,  # Set to True for headless mode
        incognito=True
    )
    
    # Set user agent after driver initialization
    driver.execute_script("""
        Object.defineProperty(navigator, 'userAgent', {
            get: function() { return 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'; }
        });
    """)
    
    try:
        print(f"🔄 Loading URL: {url}")
        
        # Open URL
        driver.uc_open_with_reconnect(url, reconnect_time=6)
        time.sleep(5)
        
        # Handle privacy banner
        print("🔍 Handling privacy banner...")
        try:
            if driver.is_element_present("button:contains('ACCEPT TERMS')"):
                driver.click("button:contains('ACCEPT TERMS')")
                print("✅ Privacy banner accepted")
                time.sleep(3)
            else:
                # Try JavaScript approach
                js_script = """
                var buttons = document.querySelectorAll('button, input[type="button"]');
                for (var i = 0; i < buttons.length; i++) {
                    var text = (buttons[i].textContent || '').toUpperCase();
                    if (text.includes('ACCEPT TERMS') || text.includes('ACCEPT')) {
                        buttons[i].click();
                        return 'clicked';
                    }
                }
                return 'not found';
                """
                result = driver.execute_script(js_script)
                if result == 'clicked':
                    print("✅ Privacy banner accepted via JavaScript")
                    time.sleep(3)
                else:
                    print("⚠️  Privacy banner not found")
        except Exception as e:
            print(f"⚠️  Banner handling failed: {e}")
        
        # Wait for page to fully load
        driver.wait_for_ready_state_complete()
        time.sleep(3)
        
        # Get HTML content
        print("📄 Extracting HTML content...")
        html_content = driver.get_page_source()
        
        # Save HTML
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"✅ HTML saved to: {output_file}")
        print(f"📊 HTML size: {len(html_content):,} characters")
        
        # Print some basic info about what we found
        print("\n📋 Quick content check:")
        if "arrow.com" in html_content.lower():
            print("✅ Arrow.com content detected")
        if "part number" in html_content.lower():
            print("✅ Part number information found")
        if "price" in html_content.lower():
            print("✅ Price information found")
        if "datasheet" in html_content.lower():
            print("✅ Datasheet links found")
        
        return html_content
        
    except Exception as e:
        print(f"❌ Error occurred: {e}")
        return None
        
    finally:
        driver.quit()

def extract_basic_info(html_content):
    """
    Extract basic info without BeautifulSoup (using simple string operations)
    """
    if not html_content:
        return
    
    print("\n🔍 Extracting basic information...")
    
    # Simple text extraction using string operations
    try:
        # Look for title
        if "<title>" in html_content:
            title_start = html_content.find("<title>") + 7
            title_end = html_content.find("</title>")
            if title_end > title_start:
                title = html_content[title_start:title_end].strip()
                print(f"📝 Title: {title}")
        
        # Look for part numbers (simple pattern matching)
        import re
        
        # Common part number patterns
        part_patterns = [
            r'part[- ]?number[:\s]+([A-Z0-9\.\-]+)',
            r'part[- ]?#[:\s]+([A-Z0-9\.\-]+)',
            r'mfg[- ]?part[- ]?#[:\s]+([A-Z0-9\.\-]+)'
        ]
        
        for pattern in part_patterns:
            matches = re.findall(pattern, html_content, re.IGNORECASE)
            if matches:
                print(f"🔢 Part numbers found: {matches[:3]}")  # Show first 3
                break
        
        # Look for prices
        price_patterns = [
            r'\$[\d,]+\.?\d*',
            r'USD\s*[\d,]+\.?\d*',
            r'Price[:\s]+\$?[\d,]+\.?\d*'
        ]
        
        for pattern in price_patterns:
            matches = re.findall(pattern, html_content, re.IGNORECASE)
            if matches:
                print(f"💰 Prices found: {matches[:3]}")  # Show first 3
                break
        
        # Count common elements
        img_count = html_content.count("<img")
        link_count = html_content.count("<a href")
        table_count = html_content.count("<table")
        
        print(f"📊 Content summary:")
        print(f"   Images: {img_count}")
        print(f"   Links: {link_count}")
        print(f"   Tables: {table_count}")
        
    except Exception as e:
        print(f"⚠️  Basic extraction failed: {e}")

if __name__ == "__main__":
    # Target URL
    url = "https://www.arrow.com/en/products/1258.7041/mentor-gmbh-co"
    
    print("🚀 Starting simple Arrow.com HTML scraper...")
    print("=" * 50)
    
    # Scrape HTML
    html_content = scrape_arrow_html(url, "arrow_product_page.html")
    
    if html_content:
        # Extract basic info without BeautifulSoup
        extract_basic_info(html_content)
        
        print("\n✅ Success! You can now:")
        print("   1. Open 'arrow_product_page.html' in a browser to view")
        print("   2. Parse the HTML with your preferred method")
        print("   3. Search for specific content using text editors")
    else:
        print("❌ Failed to scrape HTML")
    
    print("\n" + "=" * 50)
    print("🎯 Scraping complete!")