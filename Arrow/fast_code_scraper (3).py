from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import pandas as pd
import random
import logging
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import os
from datetime import datetime
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import queue
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from selenium.webdriver.chrome.options import Options

# Enhanced logging configuration
logging.basicConfig(
    filename='scraper_optimized.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - [%(threadName)s] - %(message)s'
)

# Performance counters
@dataclass
class PerformanceMetrics:
    total_processed: int = 0
    total_successful: int = 0
    total_failed: int = 0
    start_time: float = 0
    batch_start_time: float = 0
    
    def calculate_rate(self) -> float:
        elapsed = time.time() - self.start_time
        return self.total_processed / elapsed if elapsed > 0 else 0

# Global variables
current_json_file_index = 1
current_json_file = f"scraped_products_{current_json_file_index}.json"
max_file_size_mb = 8
file_lock = threading.Lock()
metrics = PerformanceMetrics()

# Thread-safe queue for failed products
failed_queue = queue.Queue()

class OptimizedDriver:
    """Enhanced driver with better performance settings"""
    
    @staticmethod
    def create_optimized_driver(headless: bool = True) -> Driver:
        """Create driver with optimized settings for speed"""
        
        # Create driver with optimized settings
        driver = Driver(
            uc=True, 
            headless=headless,
            page_load_strategy='eager',  # Don't wait for all resources
            # Additional performance arguments
            chromium_arg='--no-sandbox --disable-dev-shm-usage --disable-gpu --disable-web-security --disable-features=VizDisplayCompositor --disable-extensions --disable-plugins --disable-images --aggressive-cache-discard --memory-pressure-off --max_old_space_size=4096 --aggressive --disable-background-timer-throttling --disable-renderer-backgrounding --disable-backgrounding-occluded-windows'
        )
        
        # Set optimized timeouts
        driver.set_page_load_timeout(15)  # Reduced from default
        driver.implicitly_wait(2)  # Reduced implicit wait
        
        return driver

def get_file_size_mb(filepath: str) -> float:
    """Get file size in MB with error handling"""
    try:
        if os.path.exists(filepath):
            return os.path.getsize(filepath) / (1024 * 1024)
        return 0
    except Exception as e:
        logging.error(f"Error getting file size: {e}")
        return 0

def get_next_json_filename() -> str:
    """Thread-safe file rotation"""
    global current_json_file_index, current_json_file
    
    with file_lock:
        current_json_file_index += 1
        current_json_file = f"scraped_products_{current_json_file_index}.json"
        print(f"🔄 Switching to new JSON file: {current_json_file}")
        logging.info(f"Switched to new JSON file: {current_json_file}")
        return current_json_file

def check_and_rotate_json_file() -> bool:
    """Thread-safe file size check and rotation"""
    global current_json_file
    
    current_size = get_file_size_mb(current_json_file)
    
    if current_size >= max_file_size_mb:
        print(f"🚨 File size limit reached ({max_file_size_mb} MB). Creating new file...")
        get_next_json_filename()
        return True
    return False

def fast_extract_text(element, driver) -> str:
    """Optimized text extraction with minimal DOM manipulation"""
    try:
        # Try aria-label first (fastest)
        aria_label = element.get_attribute('aria-label')
        if aria_label:
            if "Tooltip:" in aria_label:
                return aria_label.split("Tooltip:")[0].strip().rstrip('.')
            return aria_label.strip()
        
        # Fallback to text content
        return element.text.strip()
        
    except Exception as e:
        logging.error(f"Error extracting text: {e}")
        return ""

def fast_find_element(driver, xpath: str, timeout: int = 2) -> Optional[Any]:
    """Fast element finder with short timeout"""
    try:
        return WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.XPATH, xpath))
        )
    except TimeoutException:
        return None
    except Exception as e:
        logging.error(f"Error finding element {xpath}: {e}")
        return None

def fast_find_elements(driver, xpath: str, timeout: int = 1) -> List[Any]:
    """Fast elements finder with very short timeout"""
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.XPATH, xpath))
        )
        return driver.find_elements(By.XPATH, xpath)
    except (TimeoutException, NoSuchElementException):
        return []
    except Exception as e:
        logging.error(f"Error finding elements {xpath}: {e}")
        return []

def extract_basic_product_info(driver) -> Dict[str, Any]:
    """Extract basic product information with parallel processing"""
    info = {}
    
    # Define extraction tasks
    extraction_tasks = [
        ('location', '//li[contains(@class, "Breadcrumb-item")]', 'multiple_text'),
        ('company_name', '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]', 'single_text'),
        ('part_number', '//span[contains(@class, "product-summary-name--Original")]', 'single_text'),
        ('product_name', '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]', 'single_text'),
        ('product_description', '//p[contains(@class, "Product-Summary-Description")]', 'single_text'),
    ]
    
    # Execute extractions
    for field_name, xpath, extraction_type in extraction_tasks:
        try:
            if extraction_type == 'multiple_text':
                elements = fast_find_elements(driver, xpath, timeout=1)
                info[field_name] = [elem.text.strip() for elem in elements if elem.text.strip()]
            else:
                element = fast_find_element(driver, xpath, timeout=1)
                info[field_name] = element.text.strip() if element else ""
        except Exception as e:
            logging.error(f"Error extracting {field_name}: {e}")
            info[field_name] = [] if extraction_type == 'multiple_text' else ""
    
    return info

def fast_extract_images(driver) -> List[str]:
    """Optimized image extraction"""
    images = []
    
    try:
        # Try multi-image carousel first
        slides = fast_find_elements(driver, "//div[contains(@id, 'swiper-wrapper')]//li[contains(@class, 'Image-Slide')]", timeout=1)
        
        if slides:
            for slide in slides[:5]:  # Limit to first 5 images for speed
                try:
                    anchor = slide.find_element(By.XPATH, ".//a[contains(@class, 'Product-Summary-ImageCarousel-slide')]")
                    img_url = (anchor.get_attribute('data-large') or 
                              anchor.get_attribute('data-image') or
                              slide.find_element(By.XPATH, ".//img").get_attribute('src'))
                    
                    if img_url:
                        if img_url.startswith('//'):
                            img_url = f'https:{img_url}'
                        images.append(img_url)
                except Exception:
                    continue
        else:
            # Single image fallback
            img_element = fast_find_element(driver, '//img[@class="Product-Summary-Image"]', timeout=1)
            if img_element:
                img_url = (img_element.get_attribute('data-large') or
                          img_element.get_attribute('src') or
                          img_element.get_attribute('data-image'))
                if img_url:
                    if img_url.startswith('//'):
                        img_url = f'https:{img_url}'
                    images.append(img_url)
    
    except Exception as e:
        logging.error(f"Error extracting images: {e}")
    
    return images

def fast_check_stock(driver) -> bool:
    """Quick stock availability check"""
    try:
        # Check for no stock indicator
        no_stock = fast_find_elements(driver, '//h2[contains(@class, "BuyingOptions-title") and contains(text(), "No Stock Available")]', timeout=0.5)
        if no_stock:
            return False
        
        # Check for stock presence
        stock_elements = fast_find_elements(driver, '//li[contains(text(), "In stock:")]', timeout=0.5)
        return bool(stock_elements)
        
    except Exception:
        return True  # Assume stock available if check fails

def fast_extract_stock_info(driver, has_stock: bool) -> Dict[str, Any]:
    """Optimized stock information extraction"""
    stock_info = {
        'minimum_order_quantity': "Minimum 1",
        'minimum_order_quantity_total_price': "$0",
        'total_stock': "0"
    }
    
    if not has_stock:
        return stock_info
    
    try:
        # Extract minimum order quantity
        min_qty_elem = fast_find_element(driver, 
            '(//label[contains(@class, "BuyingOptions-label")]//span[contains(@class, "BuyingOptions-caption")])[2]', 
            timeout=1)
        if min_qty_elem:
            stock_info['minimum_order_quantity'] = min_qty_elem.text.strip()
        
        # Extract price
        price_elem = fast_find_element(driver,
            '(//p[contains(@class, "BuyingOptions-subTitle BuyingOptions-total is-visible")]//span[contains(@class, "BuyingOptions-total-price ng-star-inserted")])[1]',
            timeout=1)
        if price_elem:
            stock_info['minimum_order_quantity_total_price'] = price_elem.text.strip()
        
        # Extract total stock
        stock_elem = fast_find_element(driver, '//li[contains(text(), "In stock:")]', timeout=1)
        if stock_elem:
            try:
                stock_value = stock_elem.find_element(By.TAG_NAME, 'strong').text.strip()
                stock_info['total_stock'] = stock_value.split(" ")[0]
            except Exception:
                pass
    
    except Exception as e:
        logging.error(f"Error extracting stock info: {e}")
    
    return stock_info

def fast_extract_technical_specs(driver) -> Dict[str, Any]:
    """Optimized technical specifications extraction"""
    specs = {}
    
    try:
        specs_table = fast_find_element(driver, 
            '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]',
            timeout=1)
        
        if not specs_table:
            return specs
        
        rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')
        
        for row in rows[:20]:  # Limit to first 20 specs for speed
            try:
                cells = row.find_elements(By.TAG_NAME, 'td')
                if len(cells) >= 2:
                    key = fast_extract_text(cells[0], driver)
                    
                    # Try strong element first, then fallback
                    value = ""
                    try:
                        strong_elem = cells[1].find_element(By.TAG_NAME, 'strong')
                        value = strong_elem.text.strip()
                    except NoSuchElementException:
                        value = fast_extract_text(cells[1], driver)
                    
                    if key and value:
                        specs[key.replace(" ", "_").lower()] = value
            except Exception:
                continue
    
    except Exception as e:
        logging.error(f"Error extracting technical specs: {e}")
    
    return specs

def fast_extract_shipper_details(driver, has_stock: bool) -> List[Dict[str, Any]]:
    """Optimized shipper details extraction"""
    all_shipping_details = []
    
    try:
        if not has_stock:
            # Handle no stock scenario
            no_stock_shipper = {
                'name': 'No Stock Available',
                'service_fee': '',
                'shipping': 'Quote Required',
                'stock': '0',
                'specifications': {'availability': 'Out of Stock'},
                'price_tiers': []
            }
            all_shipping_details.append(no_stock_shipper)
            return all_shipping_details
        
        # Find option containers
        option_containers = fast_find_elements(driver, 
            '//ul[@class="BuyingOptions-list ng-star-inserted"]//li[contains(@class, "BuyingOptions-option")]', 
            timeout=1)
        
        for container in option_containers[:3]:  # Limit to first 3 for speed
            option_data = {}
            
            # Extract option name
            try:
                name_elem = container.find_element(By.XPATH, './/label[contains(@class, "BuyingOptions-checkboxLabel")]')
                option_data['name'] = name_elem.text.strip()
            except:
                option_data['name'] = 'Unknown Option'
            
            # Extract service fee
            try:
                fee_elem = container.find_element(By.XPATH, './/div[contains(@class, "BuyingOptions-reelFee")]//span[contains(@class, "BuyingOptions-reelFeeAmount")]')
                option_data['service_fee'] = fee_elem.text.strip()
            except:
                option_data['service_fee'] = ''
            
            # Extract shipping info
            try:
                shipping_elem = container.find_element(By.XPATH, './/p[contains(@class, "BuyingOptions-shipsTitle")]')
                option_data['shipping'] = shipping_elem.text.strip()
            except:
                option_data['shipping'] = ''
            
            # Extract stock
            try:
                stock_elem = container.find_element(By.XPATH, './/ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong')
                stock_text = stock_elem.text.strip()
                option_data['stock'] = stock_text.split(" ")[0] if "parts" in stock_text.lower() else '0'
            except:
                option_data['stock'] = '0'
            
            # Extract specifications (limited for speed)
            specs = {}
            try:
                dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')[:5]  # Only first 5
                for dt in dt_elements:
                    try:
                        label = dt.text.strip().replace(":", "").replace(" ", "_").lower()
                        value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                        specs[label] = value
                    except:
                        continue
            except:
                pass
            option_data['specifications'] = specs
            
            # Extract price tiers (limited)
            tiers = []
            try:
                tier_buttons = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//button')[:3]  # Only first 3
                for button in tier_buttons:
                    try:
                        qty = button.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                        price = button.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                        tiers.append({'quantity': qty, 'price': price})
                    except:
                        continue
            except:
                pass
            option_data['price_tiers'] = tiers
            
            all_shipping_details.append(option_data)
    
    except Exception as e:
        logging.error(f"Error extracting shipper details: {e}")
    
    return all_shipping_details

def save_product_to_json_threadsafe(product_data: Dict[str, Any], output_file: Optional[str] = None):
    """Thread-safe JSON saving with automatic rotation"""
    global current_json_file
    
    with file_lock:
        if output_file is None:
            output_file = current_json_file
        
        try:
            # Check rotation before saving
            check_and_rotate_json_file()
            output_file = current_json_file
            
            # Load existing data
            existing_data = []
            if os.path.exists(output_file):
                try:
                    with open(output_file, 'r', encoding='utf-8') as f:
                        existing_data = json.load(f)
                except json.JSONDecodeError:
                    existing_data = []
            
            # Append and save
            existing_data.append(product_data)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(existing_data, f, indent=2, ensure_ascii=False)
            
            logging.info(f"Product data saved to {output_file}")
            
        except Exception as e:
            logging.error(f"Error saving product to JSON: {e}")

def save_failed_product_threadsafe(product_id: str, url: str, error_msg: str):
    """Thread-safe failed product logging"""
    failed_queue.put({
        "id": product_id,
        "url": url,
        "error": str(error_msg),
        "failed_at": datetime.now().isoformat()
    })

def process_failed_queue():
    """Process failed products queue periodically"""
    failed_products = []
    
    while not failed_queue.empty():
        try:
            failed_products.append(failed_queue.get_nowait())
        except queue.Empty:
            break
    
    if failed_products:
        try:
            # Load existing failures
            existing_failures = []
            if os.path.exists("failed_products.json"):
                try:
                    with open("failed_products.json", 'r', encoding='utf-8') as f:
                        existing_failures = json.load(f)
                except json.JSONDecodeError:
                    existing_failures = []
            
            # Append new failures
            existing_failures.extend(failed_products)
            
            # Save back
            with open("failed_products.json", 'w', encoding='utf-8') as f:
                json.dump(existing_failures, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            logging.error(f"Error saving failed products: {e}")

def optimized_scrape_product(item_data: tuple, driver_pool_index: int = 0) -> bool:
    """Highly optimized single product scraping function"""
    product_id = None
    url = None
    
    try:
        product_id, url, company_name = item_data
        
        # Create thread-local driver
        driver = OptimizedDriver.create_optimized_driver(headless=True)
        
        try:
            # Navigate with timeout
            driver.uc_open_with_reconnect(url, reconnect_time=5)
            
            # Wait for page ready (reduced timeout)
            WebDriverWait(driver, 3).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
            
            # Small delay to ensure content loads
            time.sleep(0.5)
            
            # Extract all basic info in parallel
            basic_info = extract_basic_product_info(driver)
            
            # Create product data structure
            product_data = {
                "id": str(product_id),
                "url": url,
                "location": basic_info.get('location', []),
                "company_name": basic_info.get('company_name', company_name or ""),
                "part_number": basic_info.get('part_number', ""),
                "product_name": basic_info.get('product_name', ""),
                "product_description": basic_info.get('product_description', ""),
                "image_links": fast_extract_images(driver),
                "country_of_origin": [],
                "scraped_at": datetime.now().isoformat(),
                "scraping_status": "success"
            }
            
            # Quick stock check
            has_stock = fast_check_stock(driver)
            
            # Extract stock-related information
            stock_info = fast_extract_stock_info(driver, has_stock)
            product_data.update(stock_info)
            
            # Extract technical specifications (limited for speed)
            product_data["product_technical_specifications"] = fast_extract_technical_specs(driver)
            
            # Extract shipper details
            product_data["shipper_details"] = fast_extract_shipper_details(driver, has_stock)
            
            # Extract country of origin from shipper details
            try:
                country_list = []
                for item in product_data["shipper_details"]:
                    if 'specifications' in item and 'country_of_origin' in item['specifications']:
                        country_list.append(item["specifications"]["country_of_origin"])
                
                if country_list:
                    product_data['country_of_origin'] = list(set(country_list))  # Remove duplicates
            except Exception as e:
                logging.error(f"Error extracting country of origin: {e}")
            
            # Save data
            save_product_to_json_threadsafe(product_data)
            
            return True
            
        finally:
            # Always close the driver
            try:
                driver.quit()
            except Exception as e:
                logging.error(f"Error closing driver: {e}")
    
    except Exception as e:
        error_msg = str(e)
        if product_id and url:
            logging.error(f"❌ Failed to scrape {url}: {e}")
            save_failed_product_threadsafe(product_id, url, error_msg)
        else:
            logging.error(f"❌ Failed during initialization: {e}")
        
        return False

def load_csv_data_optimized(csv_path: str) -> List[tuple]:
    """Optimized CSV loading with better memory management"""
    try:
        if not os.path.exists(csv_path):
            logging.error(f"CSV file not found: {csv_path}")
            return []
        
        # Read CSV in chunks for better memory usage
        chunk_size = 10000
        all_data = []
        
        for chunk in pd.read_csv(csv_path, chunksize=chunk_size):
            # Process chunk
            if 'id' not in chunk.columns:
                chunk['id'] = range(len(all_data) + 1, len(all_data) + len(chunk) + 1)
            
            if 'company_name' not in chunk.columns:
                chunk['company_name'] = 'Unknown'
            
            # Filter valid URLs
            chunk = chunk.dropna(subset=['product_url'])
            chunk = chunk[chunk['product_url'].str.strip() != '']
            
            # Convert to list of tuples
            for _, row in chunk.iterrows():
                all_data.append((row['id'], row['product_url'], row.get('company_name', 'Unknown')))
        
        # Get already scraped IDs
        scraped_ids = get_all_scraped_product_ids()
        
        # Filter out already scraped
        filtered_data = [item for item in all_data if str(item[0]) not in scraped_ids]
        
        print(f"Total products: {len(all_data)}")
        print(f"Already scraped: {len(scraped_ids)}")
        print(f"Remaining to scrape: {len(filtered_data)}")
        
        return filtered_data
        
    except Exception as e:
        logging.error(f"Error loading CSV data: {e}")
        return []

def get_all_scraped_product_ids() -> set:
    """Optimized function to get all scraped product IDs"""
    all_scraped_ids = set()
    
    i = 1
    while True:
        json_file = f"scraped_products_{i}.json"
        if os.path.exists(json_file):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for product in data:
                        if 'id' in product:
                            all_scraped_ids.add(str(product['id']))
            except Exception as e:
                logging.error(f"Error reading {json_file}: {e}")
            i += 1
        else:
            break
    
    return all_scraped_ids

def print_performance_stats():
    """Print current performance statistics"""
    rate = metrics.calculate_rate()
    elapsed = time.time() - metrics.start_time
    
    print(f"\n📊 Performance Stats:")
    print(f"   ⏱️  Total Time: {elapsed/60:.1f} minutes")
    print(f"   ✅ Successful: {metrics.total_successful}")
    print(f"   ❌ Failed: {metrics.total_failed}")
    print(f"   🚀 Rate: {rate:.2f} products/second")
    if rate > 0:
        remaining = 600000 - metrics.total_processed  # Assuming 600k total products
        print(f"   📈 Estimated completion: {remaining / rate / 3600:.1f} hours")

# Main execution with multi-threading
if __name__ == "__main__":
    # Configuration
    csv_file_path = "C:\\Scraper\\Arrow\\company_product_links(in).csv"
    max_workers = 8  # Adjust based on your system capabilities
    batch_size = 100  # Process in smaller batches
    
    print(f"🚀 Starting optimized scraper with {max_workers} threads")
    print(f"📁 Loading data from: {csv_file_path}")
    
    metrics.start_time = time.time()
    
    try:
        while True:
            batch_start = time.time()
            
            # Load data for current batch
            data_to_scrape = load_csv_data_optimized(csv_file_path)
            
            if not data_to_scrape:
                print("🎉 All products have been scraped!")
                break
            
            # Take batch
            current_batch = data_to_scrape[:batch_size]
            print(f"\n🔄 Processing batch of {len(current_batch)} products...")
            
            # Process batch with thread pool
            with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="Scraper") as executor:
                # Submit all tasks
                future_to_data = {
                    executor.submit(optimized_scrape_product, item, i % max_workers): item 
                    for i, item in enumerate(current_batch)
                }
                
                # Process completed tasks
                batch_successful = 0
                batch_failed = 0
                
                for future in as_completed(future_to_data):
                    try:
                        success = future.result(timeout=30)  # 30 second timeout per task
                        if success:
                            batch_successful += 1
                            metrics.total_successful += 1
                        else:
                            batch_failed += 1
                            metrics.total_failed += 1
                    except Exception as e:
                        logging.error(f"Task failed with exception: {e}")
                        batch_failed += 1
                        metrics.total_failed += 1
                    
                    metrics.total_processed += 1
                    
                    # Print progress every 10 products
                    if metrics.total_processed % 10 == 0:
                        print(f"📈 Processed: {metrics.total_processed}, Success: {metrics.total_successful}, Failed: {metrics.total_failed}")
            
            # Process any failed products in queue
            process_failed_queue()
            
            # Batch summary
            batch_time = time.time() - batch_start
            batch_rate = len(current_batch) / batch_time
            
            print(f"✅ Batch completed in {batch_time:.1f}s")
            print(f"📊 Batch stats: {batch_successful} success, {batch_failed} failed")
            print(f"🚀 Batch rate: {batch_rate:.2f} products/second")
            
            # Overall performance stats
            print_performance_stats()
            
            # Brief pause between batches
            time.sleep(1)
    
    except KeyboardInterrupt:
        print("\n🛑 Stopping scraper...")
        logging.info("Scraper stopped by user")
    
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logging.error(f"Unexpected error in main: {e}")
    
    finally:
        # Final cleanup
        process_failed_queue()
        
        # Final stats
        total_time = time.time() - metrics.start_time
        final_rate = metrics.total_processed / total_time if total_time > 0 else 0
        
        print(f"\n🎯 Final Results:")
        print(f"   ⏱️  Total Runtime: {total_time/60:.1f} minutes")
        print(f"   📊 Total Processed: {metrics.total_processed}")
        print(f"   ✅ Successful: {metrics.total_successful}")
        print(f"   ❌ Failed: {metrics.total_failed}")
        print(f"   🚀 Average Rate: {final_rate:.2f} products/second")
        print(f"   📁 Check output files: scraped_products_*.json, failed_products.json")