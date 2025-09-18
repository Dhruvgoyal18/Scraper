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
import os
from datetime import datetime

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
    seen_combinations = set()  # Track unique combinations to avoid duplicates
    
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
                
                # Store internal attributes for buyer's guide extraction but don't include in final result
                partnumber_id = None
                partnumber_onclick = None
                try:
                    partnumber_elem = text_row.find_element(By.XPATH, ".//span[contains(@class, 'listing-final-partnumber')]")
                    result['part_number'] = partnumber_elem.text.strip()
                    partnumber_id = partnumber_elem.get_attribute('id')
                    partnumber_onclick = partnumber_elem.get_attribute('onclick')
                except NoSuchElementException:
                    result['part_number'] = "N/A"
                
                # Store internal attributes temporarily for processing
                result['_internal_partnumber_id'] = partnumber_id
                result['_internal_partnumber_onclick'] = partnumber_onclick
                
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
                
                # Create unique identifier to avoid duplicates
                unique_key = (
                    result.get('manufacturer', ''),
                    result.get('part_number', ''),
                    result.get('description', ''),
                    result.get('more_info_link', ''),
                    str(result.get('prices', []))
                )
                
                # Only add if we haven't seen this combination before
                if (result['manufacturer'] != "N/A" or result['part_number'] != "N/A") and unique_key not in seen_combinations:
                    seen_combinations.add(unique_key)
                    results.append(result)
                    print(f"Extracted result {len(results)}: {result['manufacturer']} {result['part_number']}")
                elif unique_key in seen_combinations:
                    print(f"Skipping duplicate result: {result['manufacturer']} {result['part_number']}")
                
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
        if not result.get('_internal_partnumber_id'):
            print(f"No partnumber ID found for {result.get('part_number', 'unknown')}")
            return buyers_guide_data
        
        partnumber_element = driver.find_element(By.ID, result['_internal_partnumber_id'])
        
        driver.execute_script("arguments[0].click();", partnumber_element)
        print(f"Clicked on part number: {result['part_number']} (ID: {result['_internal_partnumber_id']})")
        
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


def clean_result_data(result):
    """Remove internal attributes from result before saving"""
    cleaned_result = {}
    for key, value in result.items():
        if not key.startswith('_internal_'):
            cleaned_result[key] = value
    return cleaned_result


def remove_duplicate_results(results):
    """Remove any remaining duplicate results based on key fields"""
    unique_results = []
    seen_keys = set()
    
    for result in results:
        # Create a unique key based on core identifying fields
        key = (
            result.get('manufacturer', ''),
            result.get('part_number', ''),
            result.get('description', ''),
            result.get('more_info_link', '')
        )
        
        if key not in seen_keys:
            seen_keys.add(key)
            unique_results.append(result)
        else:
            print(f"Removing duplicate result: {result.get('manufacturer', 'N/A')} {result.get('part_number', 'N/A')}")
    
    return unique_results


def load_progress_state():
    """Load the progress state from file"""
    progress_file = 'scraping_progress.json'
    if os.path.exists(progress_file):
        try:
            with open(progress_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading progress state: {e}")
            return {"last_processed": -1, "processed_parts": []}
    return {"last_processed": -1, "processed_parts": []}


def save_progress_state(progress_data):
    """Save the progress state to file"""
    progress_file = 'scraping_progress.json'
    try:
        with open(progress_file, 'w', encoding='utf-8') as f:
            json.dump(progress_data, f, indent=2, ensure_ascii=False)
        print(f"Progress saved: {len(progress_data.get('processed_parts', []))} parts completed")
    except Exception as e:
        print(f"Error saving progress state: {e}")


def load_main_results():
    """Load the main consolidated results file"""
    main_file = 'rockauto_consolidated_results.json'
    if os.path.exists(main_file):
        try:
            with open(main_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading main results: {e}")
            return initialize_main_results()
    return initialize_main_results()


def initialize_main_results():
    """Initialize the main results structure"""
    return {
        "scraping_metadata": {
            "start_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "last_update": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_parts_processed": 0,
            "total_results_found": 0,
            "batch_size": 10,
            "status": "in_progress"
        },
        "processed_parts": [],
        "all_results": []
    }


def save_main_results(main_data):
    """Save the main consolidated results"""
    main_file = 'rockauto_consolidated_results.json'
    try:
        # Update metadata
        main_data["scraping_metadata"]["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        main_data["scraping_metadata"]["total_parts_processed"] = len(main_data["processed_parts"])
        main_data["scraping_metadata"]["total_results_found"] = len(main_data["all_results"])
        
        with open(main_file, 'w', encoding='utf-8') as f:
            json.dump(main_data, f, indent=2, ensure_ascii=False)
        print(f"Main results saved: {main_data['scraping_metadata']['total_parts_processed']} parts, {main_data['scraping_metadata']['total_results_found']} total results")
    except Exception as e:
        print(f"Error saving main results: {e}")


def scrape_single_part(driver, base_url, part_data, extract_buyers_guides=True):
    """Scrape data for a single part"""
    part_number = part_data['part_number']
    part_url = part_data.get('url', 'N/A')
    
    print(f"\n{'='*60}")
    print(f"Processing part: {part_number}")
    print(f"URL: {part_url}")
    print(f"{'='*60}")
    
    try:
        # Search for the part number
        if not search_part_number(driver, base_url, part_number):
            print(f"Failed to search for part number: {part_number}")
            return None
        
        # Extract search results
        search_results = extract_search_results(driver)
        print(f"Found {len(search_results)} valid results for {part_number}")
        
        if not search_results:
            print(f"No valid results found for {part_number}")
            return {
                "part_info": part_data,
                "search_metadata": {
                    "search_url": driver.current_url,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "results_count": 0,
                    "status": "no_results"
                },
                "results": []
            }
        
        # Extract buyer's guide for each result
        if extract_buyers_guides:
            print(f"Extracting buyer's guide information for {part_number}...")
            for i, result in enumerate(search_results):
                if result.get('_internal_partnumber_id'):
                    print(f"Processing buyer's guide for result {i+1}/{len(search_results)}...")
                    buyers_guide = extract_buyers_guide_data(driver, result)
                    result['buyers_guide'] = buyers_guide
                    time.sleep(2)  # Pause between extractions
                else:
                    result['buyers_guide'] = {}
                    print(f"Skipping buyer's guide for result {i+1} (no ID found)")
        
        # Clean results and remove internal attributes
        cleaned_results = []
        for result in search_results:
            cleaned_result = clean_result_data(result)
            cleaned_results.append(cleaned_result)
        
        # Remove duplicates
        cleaned_results = remove_duplicate_results(cleaned_results)
        
        # Compile part data
        part_scraped_data = {
            "part_info": part_data,
            "search_metadata": {
                "search_url": driver.current_url,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "results_count": len(cleaned_results),
                "results_with_buyers_guide": sum(1 for r in cleaned_results if r.get('buyers_guide', {}).get('vehicle_compatibility')),
                "status": "success"
            },
            "results": cleaned_results
        }
        
        print(f"Successfully processed {part_number}: {len(cleaned_results)} results")
        return part_scraped_data
        
    except Exception as e:
        print(f"Error processing part {part_number}: {e}")
        return {
            "part_info": part_data,
            "search_metadata": {
                "search_url": driver.current_url if driver else "N/A",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "results_count": 0,
                "error": str(e),
                "status": "error"
            },
            "results": []
        }


def batch_scraper(base_url, parts_data, batch_size=10, headless=False, extract_buyers_guides=True, resume=True):
    """Main batch scraper function"""
    
    # Load progress and main results
    if resume:
        progress_state = load_progress_state()
        main_results = load_main_results()
        start_index = progress_state["last_processed"] + 1
        print(f"Resuming from part index: {start_index}")
    else:
        progress_state = {"last_processed": -1, "processed_parts": []}
        main_results = initialize_main_results()
        start_index = 0
        print("Starting fresh scraping session")
    
    total_parts = len(parts_data)
    print(f"Total parts to process: {total_parts}")
    print(f"Batch size: {batch_size}")
    print(f"Starting from index: {start_index}")
    
    if start_index >= total_parts:
        print("All parts have been processed!")
        main_results["scraping_metadata"]["status"] = "completed"
        save_main_results(main_results)
        return main_results
    
    # Process in batches
    current_index = start_index
    
    while current_index < total_parts:
        batch_end = min(current_index + batch_size, total_parts)
        current_batch = parts_data[current_index:batch_end]
        
        print(f"\n{'='*80}")
        print(f"PROCESSING BATCH: Parts {current_index + 1} to {batch_end} of {total_parts}")
        print(f"{'='*80}")
        
        # Setup driver for this batch
        driver = setup_driver(headless=headless)
        batch_results = []
        
        try:
            for i, part_data in enumerate(current_batch):
                actual_index = current_index + i
                print(f"\nProcessing part {actual_index + 1}/{total_parts}: {part_data['part_number']}")
                
                # Scrape single part
                part_result = scrape_single_part(driver, base_url, part_data, extract_buyers_guides)
                
                if part_result:
                    batch_results.append(part_result)
                    
                    # Add to main results
                    main_results["processed_parts"].append(part_result)
                    
                    # Add individual results to consolidated results
                    for result in part_result.get("results", []):
                        # Add part context to each result
                        result_with_context = result.copy()
                        result_with_context["source_part_number"] = part_data['part_number']
                        result_with_context["source_url"] = part_data.get('url', 'N/A')
                        result_with_context["scraped_timestamp"] = part_result["search_metadata"]["timestamp"]
                        main_results["all_results"].append(result_with_context)
                    
                    # Update progress
                    progress_state["last_processed"] = actual_index
                    progress_state["processed_parts"].append(part_data['part_number'])
                    
                    # Save progress after each part
                    save_progress_state(progress_state)
                    save_main_results(main_results)
                    
                    print(f"✓ Completed part {actual_index + 1}: {part_data['part_number']}")
                else:
                    print(f"✗ Failed to process part {actual_index + 1}: {part_data['part_number']}")
                
                # Short pause between parts
                time.sleep(1)
                
        except Exception as e:
            print(f"Error in batch processing: {e}")
        finally:
            driver.quit()
            print(f"Batch {current_index//batch_size + 1} completed. Driver closed.")
        
        # Update current index for next batch
        current_index = batch_end
        
        # Pause between batches
        if current_index < total_parts:
            print(f"\nBatch completed. Pausing for 5 seconds before next batch...")
            time.sleep(5)
    
    # Mark as completed
    main_results["scraping_metadata"]["status"] = "completed"
    main_results["scraping_metadata"]["completion_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_main_results(main_results)
    
    print(f"\n{'='*80}")
    print("SCRAPING COMPLETED!")
    print(f"Total parts processed: {len(main_results['processed_parts'])}")
    print(f"Total results found: {len(main_results['all_results'])}")
    print(f"{'='*80}")
    
    return main_results


def print_batch_summary(main_results):
    """Print a summary of the batch scraping results"""
    if not main_results:
        print("No results to display")
        return
    
    print("\n" + "="*80)
    print("BATCH SCRAPING SUMMARY")
    print("="*80)
    
    # Metadata
    metadata = main_results.get("scraping_metadata", {})
    print(f"Start Date: {metadata.get('start_date', 'N/A')}")
    print(f"Last Update: {metadata.get('last_update', 'N/A')}")
    print(f"Status: {metadata.get('status', 'N/A')}")
    print(f"Batch Size: {metadata.get('batch_size', 'N/A')}")
    
    # Summary statistics
    print(f"Total Parts Processed: {metadata.get('total_parts_processed', 0)}")
    print(f"Total Results Found: {metadata.get('total_results_found', 0)}")
    
    # Parts with results
    parts_with_results = [p for p in main_results.get("processed_parts", []) if p.get("search_metadata", {}).get("results_count", 0) > 0]
    print(f"Parts with Results: {len(parts_with_results)}")
    
    # Parts with buyer's guide
    parts_with_bg = [p for p in main_results.get("processed_parts", []) if p.get("search_metadata", {}).get("results_with_buyers_guide", 0) > 0]
    print(f"Parts with Buyer's Guide: {len(parts_with_bg)}")
    
    # Show sample results
    print(f"\nSample Results (first 5):")
    for i, result in enumerate(main_results.get("all_results", [])[:5]):
        print(f"  {i+1}. {result.get('manufacturer', 'N/A')} - {result.get('part_number', 'N/A')}")
        print(f"     Source: {result.get('source_part_number', 'N/A')}")
        print(f"     Description: {result.get('description', 'N/A')}")
    
    if len(main_results.get("all_results", [])) > 5:
        print(f"     ... and {len(main_results['all_results']) - 5} more results")


if __name__ == "__main__":
    # Configuration
    BASE_URL = "https://www.rockauto.com/en/parts/"
    BATCH_SIZE = 10
    HEADLESS_MODE = False  # Set to True for headless browsing
    EXTRACT_BUYERS_GUIDES = True  # Set to False to skip buyer's guide extraction
    RESUME_SCRAPING = True  # Set to False to start fresh
    
    # Load parts data
    try:
        with open('extracted_parts.json', 'r', encoding='utf-8') as f:
            parts_data = json.load(f)
        print(f"Loaded {len(parts_data)} parts from extracted_parts.json")
    except FileNotFoundError:
        print("Error: extracted_parts.json file not found!")
        exit(1)
    except Exception as e:
        print(f"Error loading parts data: {e}")
        exit(1)
    
    print(f"\nRockAuto Batch Scraper Configuration:")
    print(f"Batch Size: {BATCH_SIZE}")
    print(f"Headless Mode: {HEADLESS_MODE}")
    print(f"Extract Buyer's Guides: {EXTRACT_BUYERS_GUIDES}")
    print(f"Resume Previous Session: {RESUME_SCRAPING}")
    print("="*80)
    
    # Run the batch scraper
    results = batch_scraper(
        BASE_URL, 
        parts_data,
        batch_size=BATCH_SIZE,
        headless=HEADLESS_MODE,
        extract_buyers_guides=EXTRACT_BUYERS_GUIDES,
        resume=RESUME_SCRAPING
    )
    
    if results:
        # Print final summary
        print_batch_summary(results)
        print(f"\nFiles created:")
        print(f"  - rockauto_consolidated_results.json (Main consolidated results)")
        print(f"  - scraping_progress.json (Progress tracking)")
        print("="*80)
    else:
        print("\nBatch scraping failed.")
        print("Check the error messages above for troubleshooting.")