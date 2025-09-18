from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import pandas as pd
import re
from urllib.parse import urljoin
import random
import os

def get_total_pages(driver):
    try:
        wait = WebDriverWait(driver, 2)  # Increased timeout
        
        last_page_xpath = "//ol[@class='SearchResults-pagination']//a[@aria-label='Last Page']"
        last_page_element = wait.until(
            EC.presence_of_element_located((By.XPATH, last_page_xpath))
        )
        
        last_page_text = last_page_element.get_attribute('href')
        if last_page_text:
            page_match = re.search(r'page=(\d+)', last_page_text)
            if page_match:
                return int(page_match.group(1))
        
        return int(last_page_element.text.strip())
        
    except Exception as e:
        print(f"Error getting total pages: {e}")
        # Fallback: try to find highest numbered page link
        try:
            page_links = driver.find_elements(By.XPATH, "//ol[@class='SearchResults-pagination']//a[contains(@aria-label, 'Results Page')]")
            if page_links:
                page_numbers = []
                for link in page_links:
                    page_num = re.search(r'page=(\d+)', link.get_attribute('href'))
                    if page_num:
                        page_numbers.append(int(page_num.group(1)))
                return max(page_numbers) if page_numbers else 1
        except:
            pass
        return 1
    
def scrape_product_links(driver):
    products = []
    
    try:
        wait = WebDriverWait(driver, 2)  # Increased timeout
        wait.until(EC.presence_of_element_located((By.XPATH, "//td[@class='SearchResults-column SearchResults-column--name']")))
        
        product_containers = driver.find_elements(By.XPATH, "//td[@class='SearchResults-column SearchResults-column--name']")
        
        print(f"Found {len(product_containers)} products on this page")
        
        for container in product_containers:
            try:
                # Extract product ID from data-part-id attribute
                product_id = container.get_attribute('data-part-id')
                
                link_element = container.find_element(By.XPATH, ".//a[@class='SearchResults-productLink Custom-Link']")
                product_link = link_element.get_attribute('href')
                
                # Convert relative URL to absolute URL
                if product_link.startswith('/'):
                    product_link = urljoin('https://www.arrow.com', product_link)
                
                product_data = {
                    # 'product_id': product_id,
                    'product_link': product_link
                }
                
                products.append(product_data)
                print(f"Scraped: {product_link}")
                
            except Exception as e:
                print(f"Error scraping individual product: {e}")
                continue
                
    except Exception as e:
        print(f"Error finding products on page: {e}")
    
    return products

def safe_navigate(driver, url, max_retries=3):
    """Safely navigate to URL with retries and error handling"""
    for attempt in range(max_retries):
        try:
            print(f"Attempting to navigate to: {url} (Attempt {attempt + 1}/{max_retries})")
            driver.uc_open_with_reconnect(url, reconnect_time=3)
            
            # Wait for page to load
            time.sleep(random.uniform(3, 6))  # Random delay between 3-6 seconds
            
            # Check if page loaded successfully
            if "error" not in driver.current_url.lower() and driver.current_url != "about:blank":
                return True
            else:
                print(f"Page load failed, retrying... (Attempt {attempt + 1})")
                
        except Exception as e:
            print(f"Navigation error on attempt {attempt + 1}: {e}")
            if attempt < max_retries - 1:
                time.sleep(random.uniform(5, 2))  # Wait before retry
            
    print(f"Failed to navigate to {url} after {max_retries} attempts")
    return False

def save_progress(data, filename):
    """Save progress to file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Progress saved to {filename}")
    except Exception as e:
        print(f"Error saving progress: {e}")

def load_progress(filename):
    """Load progress from file"""
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading progress: {e}")
    return []

def restart_driver(driver):
    """Restart the driver to prevent memory issues"""
    try:
        driver.quit()
        time.sleep(5)  # Wait before restarting
    except:
        pass
    
    # Create new driver instance
    return Driver(uc=True, headless=False)

def main():
    # Initialize driver
    driver = Driver(uc=True, headless=False)
    
    try:
        # Load existing progress
        progress_file = "scraping_progress.json"
        all_product_details_array = load_progress(progress_file)
        
        # Keep track of processed companies
        processed_companies = set()
        if all_product_details_array:
            processed_companies = {item['company_name'] for item in all_product_details_array}
            print(f"Resuming from previous session. Already processed: {len(processed_companies)} companies")

        manufacturers_data = []

        with open('arrow_manufacturers (3).json', 'r', encoding='utf-8') as file:
            manufacturers_data = json.load(file)

        request_count = 0
        driver_restart_interval = 50  # Restart driver every 50 requests

        for i in range(len(manufacturers_data)): 
            
            if manufacturers_data[i]['flag']: 
                continue

            company_name = manufacturers_data[i]['company_name']
            
            # Skip if already processed
            if company_name in processed_companies:
                print(f"Skipping {company_name} - already processed")
                continue
                
            base_url = manufacturers_data[i]['company_link'].rstrip('/') + "/view-all?perPage=100"
            print(f"Processing company {i+1}/{len(manufacturers_data)}: {company_name}")
            print(f"Opening base URL: {base_url}")
            
            # Restart driver periodically to prevent memory issues
            if request_count > 0 and request_count % driver_restart_interval == 0:
                print(f"Restarting driver after {request_count} requests...")
                driver = restart_driver(driver)
                time.sleep(5)
            
            # Navigate to base URL
            if not safe_navigate(driver, base_url):
                print(f"Failed to load base URL for {company_name}, skipping...")
                continue
                
            request_count += 1
            
            # Get total pages
            try:
                last_page = get_total_pages(driver)
                print(f"Total pages found: {last_page}")
            except Exception as e:
                print(f"Error getting total pages for {company_name}: {e}")
                continue

            all_page_products = []
            
            # Process pages with better error handling
            for it in range(1, last_page + 1):
                test = base_url.split("?")[0]
                url = f"{test.rstrip('/')}?page={it}&perPage=100"
                print(f"Processing page {it}/{last_page}")
                
                # Add delay and restart driver if needed
                if request_count > 0 and request_count % driver_restart_interval == 0:
                    print(f"Restarting driver after {request_count} requests...")
                    driver = restart_driver(driver)
                    time.sleep(5)
                
                # Navigate to page
                if not safe_navigate(driver, url):
                    print(f"Failed to load page {it}, skipping...")
                    continue
                
                request_count += 1
                
                try:
                    page_products = scrape_product_links(driver)
                    all_page_products.extend(page_products)
                    
                    # Add random delay between pages
                    delay = random.uniform(2, 5)
                    print(f"Waiting {delay:.1f} seconds before next page...")
                    time.sleep(delay)
                    
                except Exception as e:
                    print(f"Error scraping page {it}: {e}")
                    continue
            
            # Save company data
            all_product_details = {
                "company_name": company_name,
                "company_link": manufacturers_data[i]['company_link'],
                "num_products": manufacturers_data[i]['num_products'],
                "all_products_link": all_page_products
            }
            
            all_product_details_array.append(all_product_details)
            
            # Save progress after each company
            save_progress(all_product_details_array, progress_file)
            
            # Save final files
            json_filename = "final_product_data.json"
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump(all_product_details, f, indent=2, ensure_ascii=False)
                
            json_filename_1 = "final_product_data_1.json"
            with open(json_filename_1, 'w', encoding='utf-8') as f:
                json.dump(all_product_details_array, f, indent=2, ensure_ascii=False)
            
            print(f"Completed processing {company_name}")
            print(f"Total companies processed: {len(all_product_details_array)}")
            
            # Add delay between companies
            if i < len(manufacturers_data) - 1:  # Don't delay after last company
                delay = random.uniform(5, 2)
                print(f"Waiting {delay:.1f} seconds before next company...")
                time.sleep(delay)
            
    except KeyboardInterrupt:
        print("\nScript interrupted by user. Progress has been saved.")
        
    except Exception as e:
        print(f"An error occurred: {str(e)}")
        
    finally:
        try:
            driver.quit()
            print("Driver closed successfully")
        except:
            pass

if __name__ == "__main__":
    main()