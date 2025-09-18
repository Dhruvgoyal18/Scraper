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
    """Search for a specific part number and navigate to results page"""
    try:
        # Navigate to the base URL
        driver.get(base_url)
        print(f"Navigated to: {base_url}")
        
        search_input = None
        possible_selectors = [
            "//input[@id='partnum_partsearch_007']",
            "//input[contains(@name, 'partnum')]",
            "//input[contains(@id, 'partnum')]",
            "//input[@type='text' and contains(@placeholder, 'part')]",
            "//input[@type='text'][1]"  # fallback to first text input
        ]
        
        for selector in possible_selectors:
            try:
                search_input = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.XPATH, selector))
                )
                print(f"Found search input with selector: {selector}")
                break
            except TimeoutException:
                continue
        
        if not search_input:
            print("Could not find search input field")
            return False
        
        # Clear and enter part number
        search_input.clear()
        search_input.send_keys(part_number)
        print(f"Entered part number: {part_number}")
        
        # Try to find and click search button
        search_button = None
        button_selectors = [
            "//input[@name='partsearch[do][partsearch_007]' and @value='Search']",
            "//input[@value='Search']",
            "//button[contains(text(), 'Search')]",
            "//input[@type='submit']"
        ]
        
        for selector in button_selectors:
            try:
                search_button = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, selector))
                )
                print(f"Found search button with selector: {selector}")
                break
            except TimeoutException:
                continue
        
        if search_button:
            search_button.click()
            print("Clicked search button")
        else:
            # Fallback: press Enter on search input
            search_input.send_keys(Keys.RETURN)
            print("Pressed Enter on search input")
        
        # Wait for page navigation/results to load
        time.sleep(5)
        
        # Check if we've been redirected to a results page
        current_url = driver.current_url
        print(f"Current URL after search: {current_url}")
        
        # Wait for results to appear
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'listing')]"))
            )
            print("Results page loaded successfully")
            return True
        except TimeoutException:
            print("No results found or results page didn't load")
            return False
        
    except Exception as e:
        print(f"Error during search: {e}")
        return False

def extract_search_results(driver):
    """Extract search results from the page using the actual HTML structure"""
    results = []
    try:
        # Wait for results to load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'listing')]"))
        )
        
        # Get page source and parse with BeautifulSoup for more reliable extraction
        page_source = driver.page_source
        soup = BeautifulSoup(page_source, 'html.parser')
        
        # Find all listing containers
        listings = soup.find_all('div', class_=lambda x: x and 'listing' in x)
        
        for i, listing in enumerate(listings):
            try:
                result = {}
                
                # Extract manufacturer (brand)
                manufacturer_elem = listing.find('span', class_='listing-final-manufacturer')
                result['manufacturer'] = manufacturer_elem.get_text(strip=True) if manufacturer_elem else "N/A"
                
                # Extract part number
                partnumber_elem = listing.find('span', class_='listing-final-partnumber')
                result['part_number'] = partnumber_elem.get_text(strip=True) if partnumber_elem else "N/A"
                
                # Extract description (the span with underline remover)
                desc_elem = listing.find('span', class_='span-link-underline-remover')
                result['description'] = desc_elem.get_text(strip=True) if desc_elem else "N/A"
                
                # Extract price information
                price_elems = listing.find_all('span', class_=lambda x: x and 'price' in x.lower() if x else False)
                prices = []
                for price_elem in price_elems:
                    price_text = price_elem.get_text(strip=True)
                    if price_text and '$' in price_text:
                        prices.append(price_text)
                result['prices'] = prices if prices else ["N/A"]
                
                # Extract more info link
                info_link_elem = listing.find('a', class_='ra-btn-moreinfo')
                result['more_info_link'] = info_link_elem.get('href') if info_link_elem else "N/A"
                
                # Extract any shipping/availability info
                truck_icon = listing.find('span', class_='truck')
                result['shipping_info'] = truck_icon.get('title') if truck_icon else "N/A"
                
                # Store the listing ID for buyer's guide access
                partnumber_id = partnumber_elem.get('id') if partnumber_elem else None
                result['partnumber_id'] = partnumber_id
                
                results.append(result)
                print(f"Extracted result {i+1}: {result['manufacturer']} {result['part_number']}")
                
            except Exception as e:
                print(f"Error extracting listing {i}: {e}")
                continue
                
    except Exception as e:
        print(f"Error extracting search results: {e}")
    
    return results

def extract_buyers_guide_info(driver, result):
    """Extract buyer's guide information for a specific part"""
    buyers_guide_data = {}
    try:
        if result.get('partnumber_id'):
            # Try to click on the part number to open buyer's guide
            partnumber_element = driver.find_element(By.ID, result['partnumber_id'])
            driver.execute_script("arguments[0].click();", partnumber_element)
            print(f"Clicked on part number: {result['part_number']}")
            
            # Wait for buyer's guide popup or content to load
            time.sleep(3)
            
            # Look for buyer's guide content in various possible containers
            guide_selectors = [
                "//div[contains(@class, 'buyers-guide')]",
                "//div[contains(@class, 'popup')]",
                "//div[contains(@class, 'modal')]",
                "//div[contains(text(), 'Buyer')]"
            ]
            
            for selector in guide_selectors:
                try:
                    guide_elements = driver.find_elements(By.XPATH, selector)
                    if guide_elements:
                        for elem in guide_elements:
                            text_content = elem.text.strip()
                            if text_content and len(text_content) > 10:  # Meaningful content
                                buyers_guide_data['content'] = text_content
                                break
                        if buyers_guide_data:
                            break
                except Exception:
                    continue
            
            # Close any popup that might be open
            try:
                close_buttons = driver.find_elements(By.XPATH, "//button[contains(text(), 'Close')] | //span[contains(@class, 'close')] | //div[contains(@class, 'close')]")
                for button in close_buttons:
                    if button.is_displayed():
                        button.click()
                        break
            except Exception:
                pass
                
    except Exception as e:
        print(f"Error extracting buyer's guide for {result.get('part_number', 'unknown')}: {e}")
    
    return buyers_guide_data

def extract_additional_info(driver):
    """Extract additional information from the results page"""
    additional_info = {}
    try:
        page_source = driver.page_source
        soup = BeautifulSoup(page_source, 'html.parser')
        
        # Look for warranty information
        warranty_text = soup.find_all(text=re.compile(r'warranty|guarantee', re.IGNORECASE))
        if warranty_text:
            additional_info['warranty_mentions'] = [text.strip() for text in warranty_text[:3]]
        
        # Look for shipping information
        shipping_text = soup.find_all(text=re.compile(r'shipping|delivery|freight', re.IGNORECASE))
        if shipping_text:
            additional_info['shipping_mentions'] = [text.strip() for text in shipping_text[:3]]
        
        # Extract page title and URL for reference
        additional_info['page_title'] = driver.title
        additional_info['page_url'] = driver.current_url
        
        # Look for any error messages or notifications
        error_elements = soup.find_all('div', class_=lambda x: x and ('error' in x.lower() or 'warning' in x.lower()) if x else False)
        if error_elements:
            additional_info['messages'] = [elem.get_text(strip=True) for elem in error_elements]
            
    except Exception as e:
        print(f"Error extracting additional info: {e}")
    
    return additional_info

def main_scraper(base_url, part_number, headless=False, extract_buyers_guides=True):
    """Main scraper function"""
    driver = setup_driver(headless=headless)
    
    try:
        # Search for the part number
        if not search_part_number(driver, base_url, part_number):
            print("Failed to search for part number")
            return None
        
        # Extract search results
        search_results = extract_search_results(driver)
        print(f"Found {len(search_results)} results")
        
        # Extract buyer's guide info for each result (if requested)
        if extract_buyers_guides and search_results:
            print("Extracting buyer's guide information...")
            for i, result in enumerate(search_results[:3]):  # Limit to first 3 to avoid too many popups
                guide_info = extract_buyers_guide_info(driver, result)
                result['buyers_guide'] = guide_info
                time.sleep(2)  # Brief pause between extractions
        
        # Extract additional information
        additional_info = extract_additional_info(driver)
        
        # Compile all data
        scraped_data = {
            "part_number_searched": part_number,
            "total_results_found": len(search_results),
            "search_results": search_results,
            "additional_info": additional_info,
            "scrape_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "final_url": driver.current_url
        }
        
        return scraped_data
        
    except Exception as e:
        print(f"Error in main scraper: {e}")
        return None
        
    finally:
        driver.quit()

def save_results(results, part_number):
    """Save results to JSON file"""
    if results:
        filename = f'rockauto_part_{part_number}_results.json'
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"Results saved to: {filename}")
        return filename
    return None

if __name__ == "__main__":
    # Configuration
    BASE_URL = "https://www.rockauto.com/en/parts/"  # Start from main page
    PART_NUMBER = "1224116"  # Replace with your desired part number
    
    # Run the scraper
    print(f"Starting scraper for part number: {PART_NUMBER}")
    print("="*60)
    
    results = main_scraper(
        BASE_URL, 
        PART_NUMBER, 
        headless=False,  # Set to True for headless mode
        extract_buyers_guides=True  # Set to False to skip buyer's guide extraction
    )
    
    if results:
        # Print results summary
        print("\n" + "="*60)
        print("SCRAPING RESULTS SUMMARY:")
        print("="*60)
        print(f"Part Number Searched: {results['part_number_searched']}")
        print(f"Total Results Found: {results['total_results_found']}")
        print(f"Final URL: {results['final_url']}")
        print(f"Scrape Timestamp: {results['scrape_timestamp']}")
        
        # Print first few results
        for i, result in enumerate(results['search_results'][:3]):
            print(f"\nResult {i+1}:")
            print(f"  Manufacturer: {result['manufacturer']}")
            print(f"  Part Number: {result['part_number']}")
            print(f"  Description: {result['description']}")
            print(f"  Prices: {', '.join(result['prices'])}")
        
        if len(results['search_results']) > 3:
            print(f"\n... and {len(results['search_results']) - 3} more results")
        
        # Save to file
        saved_file = save_results(results, PART_NUMBER)
        
        # Print full JSON if you want to see everything
        print(f"\nFull results saved to {saved_file}")
        print("Set 'print_full_json = True' below to see complete output")
        
        print_full_json = False  # Change to True if you want to see all data
        if print_full_json:
            print("\n" + "="*60)
            print("COMPLETE JSON OUTPUT:")
            print("="*60)
            print(json.dumps(results, indent=2, ensure_ascii=False))
            
    else:
        print("No results found or scraping failed")
        print("Common issues:")
        print("1. Website structure might have changed")
        print("2. Part number might not exist")
        print("3. Network connectivity issues")
        print("4. Anti-bot measures detected")