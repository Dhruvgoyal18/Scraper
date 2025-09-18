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
                EC.presence_of_element_located((By.XPATH, "//tbody[contains(@id, 'listingcontainer')]"))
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


def extract_basic_part_info(driver):
    """Extract basic information from all listing containers"""
    parts_info = []
    
    try:
        # Wait for listing containers to be present
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//tbody[contains(@id, 'listingcontainer')]"))
        )
        
        # Find all listing containers
        listing_containers = driver.find_elements(By.XPATH, "//tbody[contains(@id, 'listingcontainer')]")
        print(f"Found {len(listing_containers)} listing containers")
        
        for i, container in enumerate(listing_containers):
            try:
                part_info = {}
                
                # Extract manufacturer
                try:
                    manufacturer_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'listing-final-manufacturer')]")
                    part_info['manufacturer'] = manufacturer_elem.text.strip()
                except NoSuchElementException:
                    part_info['manufacturer'] = "N/A"
                
                # Extract part number and buyer's guide info
                try:
                    partnumber_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'listing-final-partnumber')]")
                    part_info['part_number'] = partnumber_elem.text.strip()
                    part_info['partnumber_id'] = partnumber_elem.get_attribute('id')
                    part_info['onclick_attr'] = partnumber_elem.get_attribute('onclick')
                    
                    # Check if it has buyer's guide functionality
                    onclick_text = part_info.get('onclick_attr', '')
                    part_info['has_buyers_guide'] = 'ShowBuyersGuidePopup' in onclick_text
                    
                except NoSuchElementException:
                    part_info['part_number'] = "N/A"
                    part_info['partnumber_id'] = None
                    part_info['onclick_attr'] = None
                    part_info['has_buyers_guide'] = False
                
                # Extract description
                try:
                    desc_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'span-link-underline-remover')]")
                    part_info['description'] = desc_elem.text.strip()
                except NoSuchElementException:
                    part_info['description'] = "N/A"

                # Extract Info URL - Multiple XPath attempts
                try:
                    # Try the first XPath pattern
                    url_elem = container.find_element(By.XPATH, ".//a[contains(@class, 'ra-btn ra-btn-moreinfo')]")
                    part_info['info_url'] = url_elem.get_attribute('href')
                    print(f"Extracted info URL (pattern 1): {part_info['info_url']}")
                except NoSuchElementException:
                    try:
                        # Try alternative XPath pattern
                        url_elem = container.find_element(By.XPATH, ".//a[contains(@class, 'ra-btn-moreinfo')]")
                        part_info['info_url'] = url_elem.get_attribute('href')
                        print(f"Extracted info URL (pattern 2): {part_info['info_url']}")
                    except NoSuchElementException:
                        try:
                            # Try more general pattern
                            url_elem = container.find_element(By.XPATH, ".//a[contains(text(), 'More Info') or contains(@title, 'More Info')]")
                            part_info['info_url'] = url_elem.get_attribute('href')
                            print(f"Extracted info URL (pattern 3): {part_info['info_url']}")
                        except NoSuchElementException:
                            part_info['info_url'] = None
                            print(f"No info URL found for {part_info.get('part_number', 'unknown part')}")

                # Extract shipping information
                try:
                    shipping_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'truck')]")
                    part_info['shipping_info'] = shipping_elem.get_attribute('title')
                except NoSuchElementException:
                    part_info['shipping_info'] = None

                # Only add parts that have basic information
                if part_info.get('manufacturer') != "N/A" or part_info.get('part_number') != "N/A":
                    parts_info.append(part_info)
                    print(f"Extracted part {i+1}: {part_info['manufacturer']} {part_info['part_number']} (BG: {part_info['has_buyers_guide']}, URL: {part_info['info_url'] is not None})")
                
            except Exception as e:
                print(f"Error extracting from container {i}: {e}")
                continue
                
    except Exception as e:
        print(f"Error extracting parts info: {e}")
    
    return parts_info


def extract_buyers_guide_data(driver, part_info):
    """Extract buyer's guide information by clicking on part number"""
    buyers_guide_data = {
        "status": "no_data",
        "message": "No application found",
        "vehicle_compatibility": [],
        "notes": []
    }
    
    if not part_info.get('has_buyers_guide') or not part_info.get('partnumber_id'):
        buyers_guide_data["message"] = "No buyer's guide available for this part"
        return buyers_guide_data
    
    try:
        # Find and click the part number element
        partnumber_element = driver.find_element(By.ID, part_info['partnumber_id'])
        
        # Scroll to element and click
        driver.execute_script("arguments[0].scrollIntoView(true);", partnumber_element)
        time.sleep(1)
        driver.execute_script("arguments[0].click();", partnumber_element)
        print(f"Clicked on part number: {part_info['part_number']} (ID: {part_info['partnumber_id']})")
        
        # Wait for the buyer's guide popup to appear
        time.sleep(3)
        
        try:
            # Wait for the popup to be visible
            popup_content = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[@id='buyersguidepopup-outer_b']"))
            )
            
            buyers_guide_data["status"] = "success"
            buyers_guide_data["message"] = "Buyer's guide data found"
            
            # Extract the popup title
            try:
                title_elem = driver.find_element(By.XPATH, "//div[@id='buyersguidepopup-outer_h']")
                popup_title = title_elem.text.strip()
                if popup_title:
                    buyers_guide_data['title'] = popup_title
            except NoSuchElementException:
                buyers_guide_data['title'] = "Buyer's Guide"
            
            # Parse the table data for vehicle compatibility
            try:
                table_rows = popup_content.find_elements(By.XPATH, ".//table//tr")
                vehicle_compatibility = []

                for row in table_rows:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    if not cells:
                        continue
                    row_data = [cell.text.strip() for cell in cells]

                    if any(val.lower() in ['make', 'model', 'year', 'years'] for val in row_data):
                        continue

                    # Only add if there is at least 1 non-empty value
                    if any(row_data):
                        vehicle_compatibility.append(row_data)
                
                buyers_guide_data['vehicle_compatibility'] = vehicle_compatibility
                print(f"Found {len(vehicle_compatibility)} compatible vehicle rows")

            except Exception as e:
                print(f"Error extracting table data: {e}")
            
            try:
                text_elements = popup_content.find_elements(By.XPATH, ".//div[not(.//table)]")
                notes = []
                
                for elem in text_elements:
                    text = elem.text.strip()
                    # Filter out empty text, common UI elements, and very short text
                    if (text and len(text) > 10 and 
                        'Results may be incomplete' not in text and
                        'Please refer to catalog' not in text and
                        'Buyer' not in text and
                        'Guide' not in text and
                        text not in [n for n in notes]):  # Avoid duplicates
                        notes.append(text)
                
                # Also check for any specific "no application" or similar messages
                popup_text = popup_content.text.lower()
                if ('no application' in popup_text or 
                    'not applicable' in popup_text or 
                    'no vehicles found' in popup_text or
                    'no compatibility' in popup_text):
                    buyers_guide_data["status"] = "no_application"
                    buyers_guide_data["message"] = "No application found for this part"
                
                if notes:
                    buyers_guide_data['notes'] = notes
                    
            except Exception as e:
                print(f"Error extracting notes: {e}")
            
            # If no vehicle compatibility found, check if it's explicitly stated
            if not buyers_guide_data['vehicle_compatibility']:
                popup_full_text = popup_content.text.strip()
                if popup_full_text:
                    if any(phrase in popup_full_text.lower() for phrase in [
                        'no application', 'not applicable', 'no vehicles', 
                        'no compatibility', 'not compatible']):
                        buyers_guide_data["status"] = "no_application"
                        buyers_guide_data["message"] = "No application found for this part"
                    else:
                        buyers_guide_data["message"] = popup_full_text[:200] + "..." if len(popup_full_text) > 200 else popup_full_text
            
            # Close the popup
            try:
                # Try multiple methods to close the popup
                close_elements = driver.find_elements(By.XPATH, 
                    "//div[contains(@class, 'close')] | //button[contains(text(), 'Close')] | "
                    "//span[contains(@class, 'close')] | //img[contains(@src, 'close')]")
                
                if close_elements:
                    driver.execute_script("arguments[0].click();", close_elements[0])
                else:
                    # Click outside the popup area or use escape key
                    driver.execute_script("document.body.click();")
                
                time.sleep(1)
                print("Closed buyer's guide popup")
                
            except Exception as e:
                print(f"Error closing popup: {e}")
                # Force close by executing JavaScript
                try:
                    driver.execute_script("""
                        var popup = document.getElementById('buyersguidepopup-outer_b');
                        if(popup) popup.style.display = 'none';
                        var overlay = document.getElementById('buyersguidepopup-outer_h');  
                        if(overlay) overlay.style.display = 'none';
                    """)
                except:
                    pass
                
        except TimeoutException:
            print("Buyer's guide popup did not appear")
            buyers_guide_data["status"] = "timeout"
            buyers_guide_data["message"] = "Buyer's guide popup did not load"
            
    except Exception as e:
        print(f"Error extracting buyer's guide for {part_info.get('part_number', 'unknown')}: {e}")
        buyers_guide_data["status"] = "error"
        buyers_guide_data["message"] = f"Error extracting buyer's guide: {str(e)}"
    
    return buyers_guide_data


def scrape_single_part(driver, base_url, part_data):
    """Scrape buyer's guide data for a single part number search"""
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
            return {
                "search_part_number": part_number,
                "search_url": part_url,
                "search_metadata": {
                    "search_url": driver.current_url if driver else "N/A",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "status": "search_failed",
                    "total_parts_found": 0
                },
                "parts_found": []
            }
        
        # Extract basic information from all parts found
        parts_info = extract_basic_part_info(driver)
        print(f"Found {len(parts_info)} parts for search: {part_number}")
        
        if not parts_info:
            return {
                "search_part_number": part_number,
                "search_url": part_url,
                "search_metadata": {
                    "search_url": driver.current_url,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "status": "no_parts_found",
                    "total_parts_found": 0
                },
                "parts_found": []
            }
        
        # Extract buyer's guide for each part found
        processed_parts = []
        parts_with_buyers_guide = 0
        
        for i, part_info in enumerate(parts_info):
            print(f"\nProcessing part {i+1}/{len(parts_info)}: {part_info['manufacturer']} {part_info['part_number']}")
            
            # Create the part result structure - REMOVED prices and container_id
            part_result = {
                "manufacturer": part_info['manufacturer'],
                "part_number": part_info['part_number'],
                "description": part_info['description'],
                "info_url": part_info['info_url'],
                "shipping_info": part_info.get('shipping_info'),
                "has_buyers_guide_feature": part_info['has_buyers_guide'],
                "buyers_guide": {}
            }
            
            # Extract buyer's guide if available
            if part_info['has_buyers_guide']:
                print(f"Extracting buyer's guide for: {part_info['part_number']}")
                buyers_guide = extract_buyers_guide_data(driver, part_info)
                part_result['buyers_guide'] = buyers_guide
                
                if buyers_guide['status'] == 'success':
                    parts_with_buyers_guide += 1
                    
                time.sleep(2)  # Pause between extractions
            else:
                part_result['buyers_guide'] = {
                    "status": "not_available",
                    "message": "This part does not have buyer's guide feature",
                    "vehicle_compatibility": [],
                    "notes": []
                }
            
            processed_parts.append(part_result)
            print(f"✓ Completed processing: {part_info['manufacturer']} {part_info['part_number']} (URL: {part_result['info_url'] is not None})")
        
        # Compile the final result
        search_result = {
            "search_part_number": part_number,
            "search_url": part_url,
            "search_metadata": {
                "search_url": driver.current_url,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "status": "success",
                "total_parts_found": len(processed_parts),
                "parts_with_buyers_guide": parts_with_buyers_guide,
                "parts_with_info_url": sum(1 for p in processed_parts if p.get('info_url'))
            },
            "parts_found": processed_parts
        }
        
        print(f"\n✓ Successfully processed search for {part_number}")
        print(f"  - Total parts found: {len(processed_parts)}")
        print(f"  - Parts with buyer's guide: {parts_with_buyers_guide}")
        print(f"  - Parts with info URL: {sum(1 for p in processed_parts if p.get('info_url'))}")
        
        return search_result
        
    except Exception as e:
        print(f"Error processing part {part_number}: {e}")
        return {
            "search_part_number": part_number,
            "search_url": part_url,
            "search_metadata": {
                "search_url": driver.current_url if driver else "N/A",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "status": "error",
                "error_message": str(e),
                "total_parts_found": 0
            },
            "parts_found": []
        }


def batch_scraper(base_url, parts_data, batch_size=5, headless=False, resume=True):
    """Main batch scraper function focused on buyer's guide extraction"""
    
    # Load or initialize progress
    progress_file = 'buyers_guide_progress.json'
    results_file = 'buyers_guide_results.json'
    
    if resume and os.path.exists(progress_file):
        try:
            with open(progress_file, 'r', encoding='utf-8') as f:
                progress_state = json.load(f)
            start_index = progress_state.get("last_processed", -1) + 1
            print(f"Resuming from part index: {start_index}")
        except Exception as e:
            print(f"Error loading progress: {e}")
            progress_state = {"last_processed": -1, "processed_parts": []}
            start_index = 0
    else:
        progress_state = {"last_processed": -1, "processed_parts": []}
        start_index = 0
        print("Starting fresh scraping session")
    
    # Load or initialize results
    if resume and os.path.exists(results_file):
        try:
            with open(results_file, 'r', encoding='utf-8') as f:
                main_results = json.load(f)
        except Exception as e:
            print(f"Error loading results: {e}")
            main_results = initialize_results_structure()
    else:
        main_results = initialize_results_structure()
    
    total_parts = len(parts_data)
    print(f"Total parts to process: {total_parts}")
    print(f"Batch size: {batch_size}")
    print(f"Starting from index: {start_index}")
    
    if start_index >= total_parts:
        print("All parts have been processed!")
        main_results["scraping_metadata"]["status"] = "completed"
        save_results(main_results, results_file)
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
        
        try:
            for i, part_data in enumerate(current_batch):
                actual_index = current_index + i
                print(f"\n[{actual_index + 1}/{total_parts}] Processing: {part_data['part_number']}")
                
                # Scrape single part
                search_result = scrape_single_part(driver, base_url, part_data)
                
                if search_result:
                    # Add to main results
                    main_results["search_results"].append(search_result)
                    
                    # Update progress
                    progress_state["last_processed"] = actual_index
                    progress_state["processed_parts"].append(part_data['part_number'])
                    
                    # Update metadata
                    main_results["scraping_metadata"]["total_searches_completed"] = len(main_results["search_results"])
                    main_results["scraping_metadata"]["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    
                    # Save progress after each part
                    save_progress(progress_state, progress_file)
                    save_results(main_results, results_file)
                    
                    print(f"✓ Completed: {part_data['part_number']}")
                else:
                    print(f"✗ Failed: {part_data['part_number']}")
                
                # Short pause between parts
                time.sleep(2)
                
        except Exception as e:
            print(f"Error in batch processing: {e}")
        finally:
            driver.quit()
            print(f"Batch completed. Driver closed.")
        
        # Update current index for next batch
        current_index = batch_end
        
        # Pause between batches
        if current_index < total_parts:
            print(f"\nBatch completed. Pausing for 5 seconds before next batch...")
            time.sleep(5)
    
    # Mark as completed
    main_results["scraping_metadata"]["status"] = "completed"
    main_results["scraping_metadata"]["completion_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_results(main_results, results_file)
    
    print(f"\n{'='*80}")
    print("SCRAPING COMPLETED!")
    print(f"Total searches completed: {len(main_results['search_results'])}")
    print(f"{'='*80}")
    
    return main_results


def initialize_results_structure():
    """Initialize the results structure"""
    return {
        "scraping_metadata": {
            "start_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "last_update": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_searches_completed": 0,
            "status": "in_progress",
            "focus": "buyer_guide_extraction"
        },
        "search_results": []
    }


def save_progress(progress_state, progress_file):
    """Save progress state"""
    try:
        with open(progress_file, 'w', encoding='utf-8') as f:
            json.dump(progress_state, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving progress: {e}")


def save_results(results, results_file):
    """Save main results"""
    try:
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving results: {e}")


def print_summary(results):
    """Print a summary of the scraping results"""
    if not results:
        print("No results to display")
        return
    
    print("\n" + "="*80)
    print("BUYER'S GUIDE SCRAPING SUMMARY")
    print("="*80)
    
    metadata = results.get("scraping_metadata", {})
    print(f"Start Date: {metadata.get('start_date', 'N/A')}")
    print(f"Last Update: {metadata.get('last_update', 'N/A')}")
    print(f"Status: {metadata.get('status', 'N/A')}")
    print(f"Total Searches: {metadata.get('total_searches_completed', 0)}")
    
    search_results = results.get("search_results", [])
    successful_searches = [s for s in search_results if s.get("search_metadata", {}).get("status") == "success"]
    total_parts_found = sum(s.get("search_metadata", {}).get("total_parts_found", 0) for s in search_results)
    parts_with_bg = sum(s.get("search_metadata", {}).get("parts_with_buyers_guide", 0) for s in search_results)
    
    # Count parts with info URLs
    total_parts_with_urls = 0
    for search in search_results:
        for part in search.get('parts_found', []):
            if part.get('info_url'):
                total_parts_with_urls += 1
    
    print(f"Successful Searches: {len(successful_searches)}")
    print(f"Total Parts Found: {total_parts_found}")
    print(f"Parts with Buyer's Guide: {parts_with_bg}")
    print(f"Parts with Info URLs: {total_parts_with_urls}")
    
    # Show sample results
    print(f"\nSample Search Results (first 3):")
    for i, search in enumerate(search_results[:3]):
        print(f"  {i+1}. Search: {search.get('search_part_number', 'N/A')}")
        print(f"     Parts Found: {search.get('search_metadata', {}).get('total_parts_found', 0)}")
        print(f"     With BG: {search.get('search_metadata', {}).get('parts_with_buyers_guide', 0)}")
        print(f"     With URLs: {search.get('search_metadata', {}).get('parts_with_info_url', 0)}")
        
        # Show first part if available
        parts = search.get('parts_found', [])
        if parts:
            first_part = parts[0]
            bg_status = first_part.get('buyers_guide', {}).get('status', 'unknown')
            has_url = "Yes" if first_part.get('info_url') else "No"
            print(f"     First Part: {first_part.get('manufacturer', 'N/A')} {first_part.get('part_number', 'N/A')} (BG: {bg_status}, URL: {has_url})")


if __name__ == "__main__":
    # Configuration
    BASE_URL = "https://www.rockauto.com/en/parts/"
    BATCH_SIZE = 5  # Smaller batch size for more reliable processing
    HEADLESS_MODE = False  # Set to True for headless browsing
    RESUME_SCRAPING = True  # Set to False to start fresh
    
    # Load parts data
    try:
        with open('extracted_parts.json', 'r', encoding='utf-8') as f:
            parts_data = json.load(f)
        print(f"Loaded {len(parts_data)} parts from extracted_parts.json")
    except FileNotFoundError:
        print("Error: extracted_parts.json file not found!")
        print("Please ensure the file exists with part data in the format:")
        print('[{"part_number": "ABC123", "url": "optional_url"}, ...]')
        exit(1)
    except Exception as e:
        print(f"Error loading parts data: {e}")
        exit(1)
    
    print(f"\nRockAuto Buyer's Guide Scraper Configuration:")
    print(f"Batch Size: {BATCH_SIZE}")
    print(f"Headless Mode: {HEADLESS_MODE}")
    print(f"Resume Previous Session: {RESUME_SCRAPING}")
    print(f"Focus: Buyer's Guide Extraction + Info URLs")
    print("="*80)
    
    # Run the batch scraper
    results = batch_scraper(
        BASE_URL, 
        parts_data,
        batch_size=BATCH_SIZE,
        headless=HEADLESS_MODE,
        resume=RESUME_SCRAPING
    )
    
    if results:
        # Print final summary
        print_summary(results)
        print(f"\nFiles created:")
        print(f"  - buyers_guide_results.json (Main results with buyer's guide data)")
        print(f"  - buyers_guide_progress.json (Progress tracking)")
        print("="*80)
    else:
        print("\nBatch scraping failed.")
        print("Check the error messages above for troubleshooting.")