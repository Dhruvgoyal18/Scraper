from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from bs4 import BeautifulSoup
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import time
import json
from selenium.webdriver.chrome.options import Options
import re

def setup_driver(headless=False):
    """Setup Chrome driver with options"""
    chrome_options = Options()
    if headless:
        chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
    
    driver = webdriver.Chrome(options=chrome_options)
    return driver


def search_part_number(driver, base_url, part_number):
    """Search for a specific part number"""
    try:
        driver.get(base_url)
        print(f"Navigated to: {base_url}")
        
        search_input = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//input[@id='partnum_partsearch_007']"))
        )
        
        search_input.clear()
        search_input.send_keys(part_number)
        print(f"Entered part number: {part_number}")
        
        search_button = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, "//input[@name='partsearch[do][partsearch_007]' and @value='Search']"))
        )
        search_button.click()
        print("Clicked search button")
        
        time.sleep(5)
        
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'listing')]"))
            )
            print("Results page loaded successfully")
            print(f"Current URL: {driver.current_url}")
            return True
        except TimeoutException:
            print("No results found or timeout waiting for results")
            return False
        
    except Exception as e:
        print(f"Error during search: {e}")
        return False


def extract_search_results(driver):
    """Extract search results from the page"""
    results = []
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'listing')]"))
        )
        
        listing_divs = driver.find_elements(By.XPATH, "//div[contains(@class, 'listing')]")
        print(f"Found {len(listing_divs)} listing containers")
        
        for i, listing in enumerate(listing_divs):
            try:
                text_row = listing.find_element(By.XPATH, ".//div[contains(@class, 'listing-text-row-moreinfo')]")
                
                result = {}
                
                try:
                    manufacturer_elem = text_row.find_element(By.XPATH, ".//span[contains(@class, 'listing-final-manufacturer')]")
                    result['manufacturer'] = manufacturer_elem.text.strip()
                except NoSuchElementException:
                    result['manufacturer'] = "N/A"
                
                try:
                    partnumber_elem = text_row.find_element(By.XPATH, ".//span[contains(@class, 'listing-final-partnumber')]")
                    result['part_number'] = partnumber_elem.text.strip()
                    result['partnumber_id'] = partnumber_elem.get_attribute('id')
                    result['partnumber_onclick'] = partnumber_elem.get_attribute('onclick')
                except NoSuchElementException:
                    result['part_number'] = "N/A"
                    result['partnumber_id'] = None
                    result['partnumber_onclick'] = None
                
                try:
                    desc_elem = text_row.find_element(By.XPATH, ".//span[contains(@class, 'span-link-underline-remover')]")
                    result['description'] = desc_elem.text.strip()
                except NoSuchElementException:
                    result['description'] = "N/A"
                
                try:
                    info_link_elem = text_row.find_element(By.XPATH, ".//a[contains(@class, 'ra-btn-moreinfo')]")
                    result['more_info_link'] = info_link_elem.get_attribute('href')
                except NoSuchElementException:
                    result['more_info_link'] = "N/A"
                
                try:
                    truck_elem = text_row.find_element(By.XPATH, ".//span[contains(@class, 'truck')]")
                    result['shipping_info'] = truck_elem.get_attribute('title')
                except NoSuchElementException:
                    result['shipping_info'] = "N/A"
                
                try:
                    price_elements = listing.find_elements(By.XPATH, ".//span[contains(@class, 'price') or contains(text(), '$')]")
                    prices = []
                    for price_elem in price_elements:
                        price_text = price_elem.text.strip()
                        if price_text and '$' in price_text:
                            prices.append(price_text)
                    result['prices'] = prices if prices else ["N/A"]
                except Exception:
                    result['prices'] = ["N/A"]
                
                if result['manufacturer'] != "N/A" or result['part_number'] != "N/A":
                    results.append(result)
                    print(f"Extracted result {len(results)}: {result['manufacturer']} {result['part_number']}")
                
            except Exception as e:
                print(f"Error extracting listing {i}: {e}")
                continue
                
    except Exception as e:
        print(f"Error extracting search results: {e}")
    
    return results


def extract_buyers_guide_data(driver, result):
    """Extract buyer's guide information by clicking on part number"""
    buyers_guide_data = {}
    
    try:
        if not result.get('partnumber_id'):
            print(f"No partnumber ID found for {result.get('part_number', 'unknown')}")
            return buyers_guide_data
        
        partnumber_element = driver.find_element(By.ID, result['partnumber_id'])
        
        driver.execute_script("arguments[0].click();", partnumber_element)
        print(f"Clicked on part number: {result['part_number']} (ID: {result['partnumber_id']})")
        
        # Wait for the buyer's guide popup to appear
        time.sleep(3)
        
        # Look for the buyer's guide popup
        try:
            # Wait for the popup to be visible
            popup_content = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[@id='buyersguidepopup-outer_b']"))
            )
            
            # Extract the popup title
            try:
                title_elem = driver.find_element(By.XPATH, "//div[@id='buyersguidepopup-outer_h']")
                buyers_guide_data['title'] = title_elem.text.strip()
            except NoSuchElementException:
                buyers_guide_data['title'] = "Buyer's Guide"
            
            # Parse the table data
            try:
                table_rows = popup_content.find_elements(By.XPATH, ".//table//tr")
                vehicle_compatibility = []
                
                for row in table_rows:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    if len(cells) >= 2:
                        brand = cells[0].text.strip()
                        years = cells[1].text.strip()
                        if brand and years:
                            vehicle_compatibility.append({
                                "brand": brand,
                                "years": years
                            })
                
                buyers_guide_data['vehicle_compatibility'] = vehicle_compatibility
                print(f"Found {len(vehicle_compatibility)} compatible vehicle brands")
                
            except Exception as e:
                print(f"Error extracting table data: {e}")
                buyers_guide_data['vehicle_compatibility'] = []
            
            # Extract any additional text/notes
            try:
                text_elements = popup_content.find_elements(By.XPATH, ".//div[not(.//table)]")
                notes = []
                for elem in text_elements:
                    text = elem.text.strip()
                    # Filter out empty text and common UI elements
                    if (text and len(text) > 5 and 
                        'Results may be incomplete' not in text and
                        'Please refer to catalog' not in text):
                        notes.append(text)
                
                if notes:
                    buyers_guide_data['notes'] = notes
                    
            except Exception as e:
                print(f"Error extracting notes: {e}")
            
            # Close the popup
            try:
                # Look for close button or click outside
                close_elements = driver.find_elements(By.XPATH, "//div[contains(@class, 'close')] | //button[contains(text(), 'Close')] | //span[contains(@class, 'close')]")
                if close_elements:
                    close_elements[0].click()
                else:
                    # Click outside the popup to close it
                    driver.execute_script("document.getElementById('buyersguidepopup-outer_h').style.display = 'none';")
                
                time.sleep(1)
                print("Closed buyer's guide popup")
                
            except Exception as e:
                print(f"Error closing popup: {e}")
                
        except TimeoutException:
            print("Buyer's guide popup did not appear")
            
    except Exception as e:
        print(f"Error extracting buyer's guide for {result.get('part_number', 'unknown')}: {e}")
    
    return buyers_guide_data


def main_scraper(base_url, part_number, headless=False, extract_buyers_guides=True):
    """Main scraper function"""
    driver = setup_driver(headless=headless)
    
    try:
        # Step 1: Search for the part number
        if not search_part_number(driver, base_url, part_number):
            print("Failed to search for part number")
            return None
        
        # Step 2: Extract search results from listing divs
        search_results = extract_search_results(driver)
        print(f"Found {len(search_results)} valid results")
        
        if not search_results:
            print("No valid results found")
            return None
        
        # Step 3: Extract buyer's guide for each result
        if extract_buyers_guides:
            print("Extracting buyer's guide information...")
            for i, result in enumerate(search_results):
                if result.get('partnumber_id'):
                    print(f"Processing buyer's guide for result {i+1}...")
                    buyers_guide = extract_buyers_guide_data(driver, result)
                    result['buyers_guide'] = buyers_guide
                    time.sleep(2)  # Pause between extractions
                else:
                    result['buyers_guide'] = {}
                    print(f"Skipping buyer's guide for result {i+1} (no ID found)")
        
        # Step 4: Compile final data
        scraped_data = {
            "search_query": {
                "part_number": part_number,
                "search_url": driver.current_url,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            },
            "results_summary": {
                "total_results": len(search_results),
                "results_with_buyers_guide": sum(1 for r in search_results if r.get('buyers_guide', {}).get('vehicle_compatibility'))
            },
            "results": search_results
        }
        
        return scraped_data
        
    except Exception as e:
        print(f"Error in main scraper: {e}")
        return None
        
    finally:
        driver.quit()


def save_results(results, part_number):
    """Save results to JSON file with proper formatting"""
    if results:
        filename = f'rockauto_part_{part_number}_complete.json'
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"Results saved to: {filename}")
        return filename
    return None


def print_results_summary(results):
    """Print a formatted summary of the results"""
    if not results:
        print("No results to display")
        return
    
    print("\n" + "="*80)
    print("SCRAPING RESULTS SUMMARY")
    print("="*80)
    
    # Search info
    search_info = results.get('search_query', {})
    print(f"Part Number: {search_info.get('part_number', 'N/A')}")
    print(f"Search URL: {search_info.get('search_url', 'N/A')}")
    print(f"Timestamp: {search_info.get('timestamp', 'N/A')}")
    
    # Results summary
    summary = results.get('results_summary', {})
    print(f"Total Results: {summary.get('total_results', 0)}")
    print(f"Results with Buyer's Guide: {summary.get('results_with_buyers_guide', 0)}")
    
    # Individual results
    for i, result in enumerate(results.get('results', [])[:5]):  # Show first 5
        print(f"\n--- Result {i+1} ---")
        print(f"Manufacturer: {result.get('manufacturer', 'N/A')}")
        print(f"Part Number: {result.get('part_number', 'N/A')}")
        print(f"Description: {result.get('description', 'N/A')}")
        print(f"Prices: {', '.join(result.get('prices', ['N/A']))}")
        
        # Buyer's guide summary
        buyers_guide = result.get('buyers_guide', {})
        if buyers_guide.get('vehicle_compatibility'):
            print(f"Compatible Vehicles: {len(buyers_guide['vehicle_compatibility'])} brands")
            # Show first few brands
            for brand_info in buyers_guide['vehicle_compatibility'][:3]:
                print(f"  - {brand_info['brand']}: {brand_info['years']}")
            if len(buyers_guide['vehicle_compatibility']) > 3:
                print(f"  ... and {len(buyers_guide['vehicle_compatibility']) - 3} more")
        else:
            print("Buyer's Guide: Not available")
    
    if len(results.get('results', [])) > 5:
        print(f"\n... and {len(results['results']) - 5} more results")


if __name__ == "__main__":
    # Configuration
    BASE_URL = "https://www.rockauto.com/en/parts/"
    PART_NUMBER = "1224116"  # Replace with desired part number
    
    print(f"RockAuto Part Scraper")
    print(f"Searching for part number: {PART_NUMBER}")
    print("="*80)
    
    # Run the scraper
    results = main_scraper(
        BASE_URL, 
        PART_NUMBER, 
        headless=False,  # Set to True for headless mode
        extract_buyers_guides=True  # Set to False to skip buyer's guide
    )
    
    if results:
        # Print summary
        print_results_summary(results)
        
        # Save to file
        saved_file = save_results(results, PART_NUMBER)
        
        print(f"\n" + "="*80)
        print(f"Complete results saved to: {saved_file}")
        print("="*80)
        
    else:
        print("\nScraping failed. Common issues:")
        print("1. Part number doesn't exist")
        print("2. Website structure changed")
        print("3. Network/connectivity issues")
        print("4. Anti-bot detection")