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

logging.basicConfig(
    filename='scraper_no_db.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Global variables for file management
current_json_file_index = 1
current_json_file = f"scraped_products_{current_json_file_index}.json"
max_file_size_mb = 8

# Global variables for proxy management
proxy_list = []
current_proxy_index = 0
current_proxy = None
proxy_change_interval = 10
requests_with_current_proxy = 0

def load_proxies():
    """Load proxies from proxies_list.txt file"""
    global proxy_list
    try:
        proxy_file_path = "proxies_list.txt"
        if os.path.exists(proxy_file_path):
            with open(proxy_file_path, 'r', encoding='utf-8') as f:
                proxy_list = [line.strip() for line in f.readlines() if line.strip()]
            print(f"✅ Loaded {len(proxy_list)} proxies from {proxy_file_path}")
            logging.info(f"Loaded {len(proxy_list)} proxies")
        else:
            print(f"❌ Proxy file not found: {proxy_file_path}")
            logging.warning(f"Proxy file not found: {proxy_file_path}")
            proxy_list = []
    except Exception as e:
        print(f"❌ Error loading proxies: {e}")
        logging.error(f"Error loading proxies: {e}")
        proxy_list = []

def get_next_proxy():
    """Get the next proxy from the list"""
    global current_proxy_index, current_proxy, requests_with_current_proxy
    
    if not proxy_list:
        return None
    
    current_proxy = proxy_list[current_proxy_index]
    current_proxy_index = (current_proxy_index + 1) % len(proxy_list)
    requests_with_current_proxy = 0
    
    print(f"🔄 Switching to proxy: {current_proxy}")
    logging.info(f"Switched to proxy: {current_proxy}")
    
    return current_proxy

def should_change_proxy():
    """Check if proxy should be changed"""
    global requests_with_current_proxy
    return requests_with_current_proxy >= proxy_change_interval

def get_file_size_mb(filepath):
    """Get file size in MB"""
    try:
        if os.path.exists(filepath):
            size_bytes = os.path.getsize(filepath)
            size_mb = size_bytes / (1024 * 1024)
            return size_mb
        return 0
    except Exception as e:
        logging.error(f"Error getting file size: {e}")
        return 0

def get_next_json_filename():
    """Generate next JSON filename and update global variables"""
    global current_json_file_index, current_json_file
    current_json_file_index += 1
    current_json_file = f"scraped_products_{current_json_file_index}.json"
    print(f"🔄 Switching to new JSON file: {current_json_file}")
    logging.info(f"Switched to new JSON file: {current_json_file}")
    return current_json_file

def check_and_rotate_json_file():
    """Check current JSON file size and rotate if needed"""
    global current_json_file
    
    current_size = get_file_size_mb(current_json_file)
    print(f"📊 Current JSON file size: {current_size:.2f} MB")
    
    if current_size >= max_file_size_mb:
        print(f"🚨 File size limit reached ({max_file_size_mb} MB). Creating new file...")
        get_next_json_filename()
        return True
    return False

def update_csv_flag(csv_path, product_id, status='scraped'):
    """Update the flag column in CSV for a specific product ID"""
    try:
        df = pd.read_csv(csv_path)
        
        # Ensure flag column exists
        if 'flag' not in df.columns:
            df['flag'] = 'pending'
        
        # Update the flag for the specific product ID
        mask = df['id'] == product_id
        if mask.any():
            df.loc[mask, 'flag'] = status
            df.to_csv(csv_path, index=False)
            logging.info(f"Updated flag for product ID {product_id} to {status}")
        else:
            logging.warning(f"Product ID {product_id} not found in CSV")
            
    except Exception as e:
        logging.error(f"Error updating CSV flag: {e}")

def extract_clean_text(element, driver):
    """
    Extract text from an element while properly handling aria-hidden spans.
    Returns the accessible text that screen readers would see.
    """
    try:
        # Check if the element has a tooltip/aria-label first
        aria_label = element.get_attribute('aria-label')

        if aria_label:
            # If aria-label exists, extract the main text from it (before "Tooltip:")
            if "Tooltip:" in aria_label:
                return aria_label.split("Tooltip:")[0].strip().rstrip('.')
            return aria_label.strip()

        # If no aria-label, get all text but exclude aria-hidden spans
        driver.execute_script("""
            var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
            for (var i = 0; i < ariaHiddenElements.length; i++) {
                ariaHiddenElements[i].style.display = 'none';
            }
        """, element)

        text = element.text.strip()

        # Restore the hidden elements
        driver.execute_script("""
            var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
            for (var i = 0; i < ariaHiddenElements.length; i++) {
                ariaHiddenElements[i].style.display = '';
            }
        """, element)

        return text

    except Exception as e:
        logging.error(f"Error extracting text: {e}")
        try:
            return element.text.strip()
        except:
            return ""

def extract_buying_options_and_pricing(driver):
    """
    Extract comprehensive buying options including stock and pricing tiers
    """
    buying_info = {
        'stock_info': {},
        'pricing_tiers': [],
        'other_options': {}
    }
    
    try:
        # Extract stock information from ul list
        stock_elements = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues")]//li')
        
        for li in stock_elements:
            try:
                text = li.text.strip()
                if "In stock:" in text:
                    try:
                        strong_element = li.find_element(By.TAG_NAME, 'strong')
                        buying_info['stock_info']['in_stock'] = strong_element.text.strip()
                    except NoSuchElementException:
                        logging.warning("In-stock <strong> element not found.")
                        buying_info['stock_info']['in_stock'] = None
                elif "Price:" in text:
                    try:
                        strong_element = li.find_element(By.TAG_NAME, 'strong')
                        buying_info['stock_info']['mobile_price'] = strong_element.text.strip()
                    except NoSuchElementException:
                        logging.warning("Price <strong> element not found.")
                        buying_info['stock_info']['mobile_price'] = None
            except Exception as e:
                logging.error(f"Error processing stock element: {e}")
                continue
                
    except Exception as e:
        logging.error(f"Could not extract stock information: {e}")
    
    try:
        # Extract pricing tiers from ordered list
        price_tier_buttons = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//button')
        
        for button in price_tier_buttons:
            try:
                quantity_text = price_text = quantity_aria = price_aria = None

                try:
                    quantity_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                    quantity_text = quantity_span.text.strip()
                    quantity_aria = quantity_span.get_attribute('aria-label') or quantity_text
                except NoSuchElementException:
                    logging.warning("Quantity span not found in pricing tier button.")

                try:
                    price_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')
                    price_text = price_span.text.strip()
                    price_aria = price_span.get_attribute('aria-label') or price_text
                except NoSuchElementException:
                    logging.warning("Price span not found in pricing tier button.")

                tier_info = {
                    'quantity': quantity_text,
                    'price': price_text,
                    'quantity_description': quantity_aria,
                    'price_description': price_aria
                }

                buying_info['pricing_tiers'].append(tier_info)

            except Exception as e:
                logging.error(f"Error processing individual price tier: {e}")
                continue
        
        if buying_info['pricing_tiers']:
            print("\nPricing Tiers:")
            for tier in buying_info['pricing_tiers']:
                print(f"  Quantity: {tier['quantity']} | Price: {tier['price']}")
                if tier['quantity_description'] != tier['quantity']:
                    print(f"    Full Quantity Description: {tier['quantity_description']}")
                if tier['price_description'] != tier['price']:
                    print(f"    Full Price Description: {tier['price_description']}")
        
    except Exception as e:
        logging.error(f"Could not extract pricing tiers: {e}")
    
    try:
        # Extract other buying options from dl elements (if any)
        buying_options_elements = driver.find_elements(By.XPATH, '//dl[contains(@class, "BuyingOptions-labeledValues")]')
        
        for element in buying_options_elements:
            try:
                dt_elements = element.find_elements(By.TAG_NAME, 'dt')
                dd_elements = element.find_elements(By.TAG_NAME, 'dd')
                
                for dt, dd in zip(dt_elements, dd_elements):
                    try:
                        label = dt.text.strip().replace(":", "")
                        value = dd.text.strip()
                        if label and value:
                            buying_info['other_options'][label] = value
                    except Exception as e:
                        logging.error(f"Error extracting dt/dd pair: {e}")
                        continue
            except Exception as e:
                logging.error(f"Error processing buying options element: {e}")
                continue

        if buying_info['other_options']:
            for key, value in buying_info['other_options'].items():
                print(f"  {key}: {value}")
                
    except Exception as e:
        logging.error(f"Could not extract other buying options: {e}")
    
    return buying_info

def extract_specifications_properly(driver, specs_table):
    """
    Extract technical specifications with proper handling of aria-hidden elements
    """
    technical_specs = {}
    try:
        rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')
    except Exception as e:
        logging.error(f"Could not find specification rows: {e}")
        return technical_specs
    
    for row in rows:
        try:
            try:
                cells = row.find_elements(By.TAG_NAME, 'td')
            except Exception as e:
                logging.warning(f"Row has no <td> elements: {e}")
                continue

            if len(cells) >= 2:
                # --- Extract key ---
                key = None
                try:
                    key_cell = cells[0]
                    key = extract_clean_text(key_cell, driver)
                except Exception as e:
                    logging.error(f"Could not extract key cell text: {e}")
                    key = None

                # --- Extract value ---
                value = None
                try:
                    value_cell = cells[1]
                    try:
                        strong_elements = value_cell.find_elements(By.TAG_NAME, 'strong')
                        if strong_elements:
                            value = strong_elements[0].text.strip()
                        else:
                            value = extract_clean_text(value_cell, driver)

                    except Exception as e:
                        logging.warning(f"No <strong> element in value cell: {e}")
                        value = extract_clean_text(value_cell, driver)

                except Exception as e:
                    logging.error(f"Could not extract value cell text: {e}")
                    value = None

                if key and value:
                    technical_specs[key] = value
                else:
                    logging.warning("Key or value not found, skipping entry.")

            else:
                logging.warning("Row does not contain at least two <td> elements.")

        except Exception as e:
            logging.error(f"Error processing specification row: {e}")
            continue

    return technical_specs

def json_data_structure():
    data = {
        "product": [
            {   
                "id": "",
                "url": "",
                "location": [],
                "company_name": "",
                "part_number": "",
                "product_name": "",
                "product_description": "",
                "image_links": [],
                "country_of_origin": [],
                "minimum_order_quantity": "",
                "minimum_order_quantity_total_price": "",
                "total_stock": "",
                "shipper_details": [],
                "product_technical_specifications": {},
                "scraped_at": datetime.now().isoformat(),
                "scraping_status": "success"
            }
        ]
    }
    return data

def get_scraped_product_ids(json_file):
    """Get list of already scraped product IDs from JSON file"""
    try:
        if not os.path.exists(json_file):
            return set()
        
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        scraped_ids = set()
        for product in data:
            if 'id' in product:
                scraped_ids.add(str(product['id']))
        
        return scraped_ids
    except Exception as e:
        logging.error(f"Error reading scraped product IDs: {e}")
        return set()

def get_all_scraped_product_ids():
    """Get all scraped product IDs from all JSON files"""
    all_scraped_ids = set()
    
    # Check all existing JSON files
    i = 1
    while True:
        json_file = f"scraped_products_{i}.json"
        if os.path.exists(json_file):
            scraped_ids = get_scraped_product_ids(json_file)
            all_scraped_ids.update(scraped_ids)
            i += 1
        else:
            break
    
    return all_scraped_ids

def load_csv_data(csv_path):
    """
    Load products data from CSV file
    Returns list of tuples (id, url, company_name) for products to scrape
    """
    try:
        if not os.path.exists(csv_path):
            logging.error(f"CSV file not found: {csv_path}")
            return []
        
        df = pd.read_csv(csv_path)
        
        # Print column names for debugging
        print(f"CSV columns found: {df.columns.tolist()}")
        print(f"Total rows in CSV: {len(df)}")
        
        # Check if required columns exist
        required_columns = ['product_url']
        if not all(col in df.columns for col in required_columns):
            logging.error(f"Required columns {required_columns} not found in CSV")
            logging.error(f"Available columns: {df.columns.tolist()}")
            return []
        
        # Add id column if it doesn't exist
        if 'id' not in df.columns:
            df['id'] = range(1, len(df) + 1)
        
        # Add company_name column if it doesn't exist
        if 'company_name' not in df.columns:
            df['company_name'] = 'Unknown'
        
        # Add flag column if it doesn't exist
        if 'flag' not in df.columns:
            df['flag'] = 'pending'
            # Save the updated CSV with flag column
            df.to_csv(csv_path, index=False)
            print("Added 'flag' column to CSV file")
        
        # Filter out rows with empty/null product_url
        df = df.dropna(subset=['product_url'])
        df = df[df['product_url'].str.strip() != '']
        
        print(f"Rows with valid product_url: {len(df)}")
        
        # Show sample of company names if available
        if 'company_name' in df.columns:
            unique_companies = df['company_name'].unique()
            print(f"Unique companies found: {unique_companies[:10]}")  # Show first 10
        
        # Filter out already scraped products (where flag is 'scraped')
        df_filtered = df[df['flag'] != 'scraped']
        
        print(f"Products with 'scraped' flag: {len(df) - len(df_filtered)}")
        print(f"Products remaining to scrape: {len(df_filtered)}")
        
        if len(df_filtered) == 0:
            print("🎉 All products have been scraped!")
            return []
        
        # Convert to list of tuples
        products = []
        for _, row in df_filtered.iterrows():
            products.append((row['id'], row['product_url'], row.get('company_name', 'Unknown')))
        
        return products
        
    except Exception as e:
        logging.error(f"Error loading CSV data: {e}")
        return []

def save_product_to_json(product_data, output_file=None):
    """
    Save single product data to JSON file with automatic file rotation
    """
    global current_json_file
    
    if output_file is None:
        output_file = current_json_file
    
    try:
        # Check if we need to rotate the file before saving
        check_and_rotate_json_file()
        
        # Use the current file (might have been updated by rotation)
        output_file = current_json_file
        
        # Check if file exists and load existing data
        existing_data = []
        if os.path.exists(output_file):
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
            except json.JSONDecodeError:
                logging.warning(f"Could not decode existing JSON file {output_file}, starting fresh")
                existing_data = []
        
        # Append new product data
        existing_data.append(product_data)
        
        # Save back to file
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(existing_data, f, indent=2, ensure_ascii=False)
        
        logging.info(f"Product data saved to {output_file}")
        
    except Exception as e:
        logging.error(f"Error saving product to JSON: {e}")

def save_failed_product(product_id, url, error_msg, output_file="failed_products.json"):
    """
    Save failed product information to JSON file
    """
    try:
        failed_data = {
            "id": product_id,
            "url": url,
            "error": str(error_msg),
            "failed_at": datetime.now().isoformat()
        }
        
        # Check if file exists and load existing data
        existing_failures = []
        if os.path.exists(output_file):
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    existing_failures = json.load(f)
            except json.JSONDecodeError:
                existing_failures = []
        
        # Append new failure
        existing_failures.append(failed_data)
        
        # Save back to file
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(existing_failures, f, indent=2, ensure_ascii=False)
        
        logging.info(f"Failed product data saved to {output_file}")
        
    except Exception as e:
        logging.error(f"Error saving failed product: {e}")

def extract_images_urls(driver):
    all_images = []
    try:
        WebDriverWait(driver, 2).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@id, 'swiper-wrapper')]"))
        )
        # Find all image slides using XPath
        image_slides = driver.find_elements(By.XPATH, "//div[contains(@id, 'swiper-wrapper')]//li[contains(@class, 'Image-Slide')]")

        if not image_slides:
            logging.info("No Image Slides Found")

        for slide in image_slides:
            try:
                anchor = slide.find_element(By.XPATH, ".//a[contains(@class, 'Product-Summary-ImageCarousel-slide')]")
                data_large = anchor.get_attribute('data-large')
                data_image = anchor.get_attribute('data-image')
                img_element = slide.find_element(By.XPATH, ".//img")
                img_src = img_element.get_attribute('src')
                img_alt = img_element.get_attribute('alt')

                final_image_url = data_large or img_src or data_image

                if final_image_url and final_image_url.startswith('//'):
                    final_image_url = f'https:{final_image_url}'

                if final_image_url:
                    all_images.append(final_image_url)
            except Exception as e:
                logging.error(f"Error processing slide: {e}")
                continue
    except TimeoutException:
        logging.info("Single image present, so getting error for multi image component")
        try:
            image_element = WebDriverWait(driver, 2).until(
                EC.presence_of_element_located((By.XPATH, '//img[@class="Product-Summary-Image"]'))
            )
            
            image_url = (
                image_element.get_attribute('data-large') or
                image_element.get_attribute('src') or
                image_element.get_attribute('data-image')
            )
            if image_url and image_url.startswith('//'):
                image_url = f'https:{image_url}'

            if image_url:
                all_images.append(image_url)
        except TimeoutException:
            logging.warning("No images found")
        except Exception as e:
            logging.error(f"Error extracting single image: {e}")
    except Exception as e:
        logging.error(f"Error extracting images: {e}")

    return all_images

def extract_shipper_details(driver):
    all_shipping_details = []

    try:
        option_containers = driver.find_elements(By.XPATH, '//ul[@class="BuyingOptions-list ng-star-inserted"]//li[contains(@class, "BuyingOptions-option")]')
    except Exception as e:
        logging.error(f"Could not find option containers: {e}")
        return all_shipping_details

    for container in option_containers:
        option_data = {}

        # --- Option name ---
        try:
            option_data['name'] = container.find_element(By.XPATH, './/label[contains(@class, "BuyingOptions-checkboxLabel")]').text.strip()
        except NoSuchElementException:
            logging.warning("Option name label not found.")
            option_data['name'] = None

        # --- Service fee ---
        try:
            service_fee = container.find_element(By.XPATH, './/div[contains(@class, "BuyingOptions-reelFee")]//span[contains(@class, "BuyingOptions-reelFeeAmount")]')
            option_data['service_fee'] = service_fee.text.strip()
        except NoSuchElementException:
            logging.warning("Service fee element not found.")
            option_data['service_fee'] = None

        # --- Shipping information ---
        try:
            shipping_info = container.find_element(By.XPATH, './/p[contains(@class, "BuyingOptions-shipsTitle")]')
            option_data['shipping'] = shipping_info.text.strip()
        except NoSuchElementException:
            logging.warning("Shipping information not found.")
            option_data['shipping'] = None

        # --- Stock information ---
        try:
            stock_text = container.find_element(By.XPATH, './/ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong').text.strip()
            if "parts" in stock_text.lower():
                option_data['stock'] = stock_text.split(" ")[0]

        except NoSuchElementException:
            logging.warning("Stock information not found.")
            option_data['stock'] = None

        # --- Specifications (definition list) ---
        specs = {}
        try:
            dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
            for dt in dt_elements:
                try:
                    label = dt.text.strip().replace(":", "")
                    value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                    label = label.replace(" ", "_").lower()
                    specs[label] = value
                except NoSuchElementException:
                    logging.warning(f"No matching <dd> found for specification label: {label}")
                    continue
                except Exception as e:
                    logging.error(f"Error extracting specification: {e}")
                    continue
        except Exception as e:
            logging.error(f"Error extracting specifications: {e}")

        option_data['specifications'] = specs

        # --- Price tiers ---
        tiers = []
        try:
            tier_buttons = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//button')
            for button in tier_buttons:
                try:
                    qty = button.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                    price = button.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                    tiers.append({'quantity': qty, 'price': price})
                except NoSuchElementException:
                    logging.warning("One or more elements (quantity/price) missing in a price tier button.")
                    continue
                except Exception as e:
                    logging.error(f"Error extracting price tier: {e}")
                    continue
        except Exception as e:
            logging.error(f"Error extracting price tiers: {e}")
        option_data['price_tiers'] = tiers

        all_shipping_details.append(option_data)

    return all_shipping_details

def extract_technical_details(driver):
    data = {}

    try:
        specs_table = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((
                By.XPATH,
                '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'
            ))
        )
    except TimeoutException:
        logging.info("Specifications table not found within timeout.")
        return data
    except Exception as e:
        logging.error(f"Unexpected error locating specifications table: {e}")
        return data

    # Extract the base technical specifications
    try:
        technical_specs = extract_specifications_properly(driver, specs_table)
        for key, value in technical_specs.items():
            normalized_key = key.replace(" ", "_").lower()
            data[normalized_key] = value
    except Exception as e:
        logging.error(f"Error extracting base specifications: {e}")

    # Extract tooltip-based specs
    try:
        tooltip_elements = specs_table.find_elements(By.XPATH, './/span[@role="tooltip"]')
    except Exception as e:
        logging.error(f"Error finding tooltip elements: {e}")
        tooltip_elements = []

    for tooltip_element in tooltip_elements:
        spec_name = None  # Initialize to handle fallback in except
        try:
            aria_label = tooltip_element.get_attribute('aria-label')
            if aria_label and "Tooltip:" in aria_label:
                parts = aria_label.split("Tooltip:")
                spec_name = parts[0].strip().rstrip('.')
                spec_description = parts[1].strip()

                # Try to get the corresponding row and value
                try:
                    row = tooltip_element.find_element(By.XPATH, './ancestor::tr')
                    value_cell = row.find_element(By.XPATH, './td[2]')
                except NoSuchElementException:
                    logging.warning(f"Row or value cell not found for tooltip '{spec_name}'.")
                    if spec_name:
                        data[spec_name.replace(" ", "_").lower()] = None
                    continue

                try:
                    strong_element = value_cell.find_element(By.TAG_NAME, 'strong')
                    spec_value = strong_element.text.strip()
                except NoSuchElementException:
                    logging.warning(f"Hidden element technical specification for {spec_name}")
                    spec_value = None

                if spec_name:
                    normalized_key = spec_name.replace(" ", "_").lower()
                    data[normalized_key] = spec_value

        except Exception as e:
            logging.error(f"Error processing tooltip element: {e}")
            if spec_name:
                data[spec_name.replace(" ", "_").lower()] = ""

    return data

def check_stock_availability(driver):
    """
    Check if the product has stock available or not
    Returns: True if stock available, False if no stock
    """
    try:
        no_stock_element = driver.find_elements(By.XPATH, '//h2[contains(@class, "BuyingOptions-title") and contains(text(), "No Stock Available")]')
        if no_stock_element:
            print("No Stock Available detected")
            return False
        else:
            logging.info("No stock element not present")
        
        # Check for stock information in the normal flow
        stock_elements = driver.find_elements(By.XPATH, '//li[contains(text(), "In stock:")]')
        if stock_elements:
            print("Stock Available detected")
            return True
        else:
            logging.info("Stock Element not present")
        
        # Default to assuming stock is available if we can't determine
        return True
        
    except Exception as e:
        logging.error(f"Error checking stock availability: {e}")
        return True

def extract_no_stock_data(driver):
    """
    Extract data when product has no stock available
    """
    no_stock_info = {
        'stock_info': {
            'in_stock': '0',
            'mobile_price': 'Quote Required'
        },
        'pricing_tiers': [],
        'other_options': {},
        'shipper_details': []
    }

    try:
        try:
            minimum_qty_element = driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption") and contains(text(), "Minimum")]')
            if minimum_qty_element:
                try:
                    minimum_qty = minimum_qty_element[0].text.strip().replace("Minimum", "").strip()
                    no_stock_info['minimum_quantity'] = minimum_qty
                    print(f"Minimum Quantity: {minimum_qty}")
                except Exception as e:
                    logging.error(f"Error extracting minimum quantity text: {e}")
        except Exception as e:
            logging.error(f"Error locating minimum quantity element: {e}")

        # Extract increment information
        try:
            increment_element = driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption") and contains(text(), "Increments of")]')
            if increment_element:
                try:
                    increment = increment_element[0].text.strip().replace("Increments of", "").strip()
                    no_stock_info['increment'] = increment
                    print(f"Increment: {increment}")
                except Exception as e:
                    logging.error(f"Error extracting increment text: {e}")
        except Exception as e:
            logging.error(f"Error locating increment element: {e}")

        # Extract manufacturer lead time
        try:
            lead_time_element = driver.find_elements(By.XPATH, '//dt[contains(text(), "Manufacturer Lead Time:")]/following-sibling::dd[1]')
            if lead_time_element:
                try:
                    lead_time = lead_time_element[0].text.strip()
                    no_stock_info['other_options']['manufacturer_lead_time'] = lead_time
                    print(f"Manufacturer Lead Time: {lead_time}")
                except Exception as e:
                    logging.error(f"Error extracting manufacturer lead time text: {e}")
        except Exception as e:
            logging.error(f"Error locating manufacturer lead time element: {e}")

        # Extract pricing tiers (even when no stock)
        try:
            price_tier_rows = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
            for row in price_tier_rows:
                try:
                    quantity_span = row.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                    price_span = row.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')

                    quantity_text = quantity_span.text.strip()
                    price_text = price_span.text.strip()

                    tier_info = {
                        'quantity': quantity_text,
                        'price': price_text,
                        'quantity_description': quantity_text,
                        'price_description': price_text
                    }

                    no_stock_info['pricing_tiers'].append(tier_info)
                    print(f"No Stock Price Tier - Quantity: {quantity_text} | Price: {price_text}")
                except Exception as e:
                    logging.error(f"Error processing no stock price tier row: {e}")
                    continue
        except Exception as e:
            logging.error(f"Error locating price tier rows: {e}")

        # Extract mobile price (for small screens)
        try:
            mobile_price_element = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong')
            if mobile_price_element:
                try:
                    mobile_price = mobile_price_element[0].text.strip()
                    no_stock_info['stock_info']['mobile_price'] = mobile_price
                    print(f"Mobile Price: {mobile_price}")
                except Exception as e:
                    logging.error(f"Error extracting mobile price text: {e}")
        except Exception as e:
            logging.error(f"Error locating mobile price element: {e}")

        # Create a shipper detail entry for no stock scenario
        try:
            no_stock_shipper = {
                'name': 'No Stock Available',
                'service_fee': '',
                'shipping': 'Quote Required',
                'stock': '0',
                'specifications': {
                    'manufacturer_lead_time': no_stock_info['other_options'].get('manufacturer_lead_time', ''),
                    'availability': 'Out of Stock'
                },
                'price_tiers': no_stock_info['pricing_tiers']
            }

            no_stock_info['shipper_details'].append(no_stock_shipper)
        except Exception as e:
            logging.error(f"Error creating no stock shipper details: {e}")

    except Exception as e:
        logging.error(f"Error extracting no stock data: {e}")

    return no_stock_info

def extract_no_stock_shipper_details(driver):
    """
    Extract shipper details when no stock is available
    """
    all_shipping_details = []
    try:
        # Look for the no stock buying options container
        try:
            option_containers = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-list")]//li[contains(@class, "BuyingOptions-option")]')
        except Exception as e:
            logging.error(f"Error finding option containers: {e}")
            return all_shipping_details

        for container in option_containers:
            option_data = {}
            option_data['name'] = "No Stock Available"
            option_data['service_fee'] = ""
            option_data['shipping'] = ""
            option_data['stock'] = "0"

            # Specifications from definition list
            specs = {}
            try:
                dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
                for dt in dt_elements:
                    try:
                        label = dt.text.strip().replace(":", "").replace(" ", "_").lower()
                        value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                        specs[label] = value
                    except Exception as e:
                        logging.error(f"Error extracting specification: {e}")
                        continue
            except Exception as e:
                logging.error(f"Error extracting specification elements: {e}")
            option_data['specifications'] = specs

            # Price tiers for no stock scenario
            tiers = []
            try:
                tier_rows = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
                for row in tier_rows:
                    try:
                        qty = row.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                        price = row.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                        tiers.append({'quantity': qty, 'price': price})
                    except Exception as e:
                        logging.error(f"Error extracting price tier: {e}")
                        continue
            except Exception as e:
                logging.error(f"Error extracting price tier elements: {e}")

            option_data['price_tiers'] = tiers
            all_shipping_details.append(option_data)

        return all_shipping_details

    except Exception as e:
        logging.error(f"No stock shipper details extraction failed: {e}")
        return all_shipping_details

def scrap_product_data(item_data, driver, csv_path):
    """
    This function is the "worker". It processes a single data item.
    """
    product_id = None
    url = None
    
    try:
        product_id, url, company_name = item_data
        print(f"🚀 Worker starting for URL: {url}")
    
        product_data = json_data_structure()
        
        # This is your original scraping logic, now correctly placed
        product_data['product'][0]['id'] = str(product_id)
        product_data['product'][0]['url'] = url
        driver.uc_open_with_reconnect(url, reconnect_time=10)
        try:
            WebDriverWait(driver, 20).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
        except TimeoutException:
            logging.warning("Page load timeout, but continuing...")
        except Exception as e:
            logging.error(f"Error in webDriverWait: {e}")
        time.sleep(2)

        # Extract breadcrumb/location information
        try:
            list_items = WebDriverWait(driver, 10).until(
                EC.visibility_of_all_elements_located(
                    (By.XPATH, '//li[contains(@class, "Breadcrumb-item")]')
                )
            )
            scraped_data = [item.text for item in list_items]
            product_data["product"][0]["location"] = scraped_data
        except TimeoutException:
            logging.warning("Breadcrumb items not found within timeout")
            product_data['product'][0]['location'] = []
        except Exception as e:
            logging.error(f"Error in category and subcategory part: {e}")
            product_data['product'][0]['location'] = []
        
        # Extract company name
        try:
            company_name_element = WebDriverWait(driver, 3).until(
                EC.visibility_of_element_located(
                    (By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]')
                )
            )
            company_name = company_name_element.text
            product_data['product'][0]['company_name'] = company_name
        except TimeoutException:
            logging.warning("Company name element not found within timeout")
            product_data['product'][0]['company_name'] = company_name or ""
        except Exception as e:
            logging.error(f"Error in company name: {e}")
            product_data['product'][0]['company_name'] = company_name or ""

        # Extract part number
        try:
            part_number = WebDriverWait(driver, 3).until(
                EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
            ).text
            print(f"Product ID: {part_number}")
            product_data['product'][0]['part_number'] = part_number
        except TimeoutException:
            logging.warning("Part number element not found within timeout")
            product_data['product'][0]['part_number'] = ""
        except Exception as e:
            logging.error(f"Error in part number: {e}")
            product_data['product'][0]['part_number'] = ""

        # Extract product name
        try:
            product_name = WebDriverWait(driver, 3).until(
                EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
            ).text
            product_data['product'][0]['product_name'] = product_name
        except TimeoutException:
            logging.warning("Product name element not found within timeout")
            product_data['product'][0]['product_name'] = ""
        except Exception as e:
            logging.error(f"Error in product name: {e}")
            product_data['product'][0]['product_name'] = ""

        # Extract product description
        try:
            product_description = WebDriverWait(driver, 3).until(
                EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
            ).text
            product_data['product'][0]['product_description'] = product_description
        except TimeoutException:
            logging.warning("Product description element not found within timeout")
            product_data['product'][0]['product_description'] = ""
        except Exception as e:
            logging.error(f"Error in description: {e}")
            product_data['product'][0]['product_description'] = ""

        # Extracting product images
        product_data['product'][0]['image_links'] = extract_images_urls(driver)
        
        # Check stock availability
        has_stock = check_stock_availability(driver)

        if has_stock:
            # Extract minimum order quantity
            try:
                minimum_order_quantity = WebDriverWait(driver, 3).until(
                    EC.visibility_of_element_located((
                        By.XPATH,
                        '(//label[contains(@class, "BuyingOptions-label")]//span[contains(@class, "BuyingOptions-caption")])[2]'
                    ))
                ).text

                print(f"Minimum Order Quantity: {minimum_order_quantity}")
                product_data['product'][0]['minimum_order_quantity'] = minimum_order_quantity
            except TimeoutException:
                logging.warning("Minimum order quantity element not found within timeout")
                product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"
            except Exception as e:
                logging.error(f"Here we have stock but error in fetching minimum_order_quantity: {e}")
                product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"

            # Extracting Price at minimum quantity
            try:
                minimum_order_quantity_total_price = WebDriverWait(driver, 3).until(
                    EC.visibility_of_element_located((
                        By.XPATH,
                        '(//p[contains(@class, "BuyingOptions-subTitle BuyingOptions-total is-visible")]//span[contains(@class, "BuyingOptions-total-price ng-star-inserted")])[1]'
                    ))
                ).text
                product_data['product'][0]['minimum_order_quantity_total_price'] = minimum_order_quantity_total_price
            except TimeoutException:
                logging.warning("Minimum order quantity total price element not found within timeout")
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"
            except Exception as e:
                logging.error(f"Here we have stock but error in fetching minimum_order_quantity_total_price: {e}")
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"

            # Extract total stock
            try:
                total_stock = WebDriverWait(driver, 3).until(
                    EC.visibility_of_element_located((By.XPATH, '//li[contains(text(), "In stock:")]'))
                )
                stock_value = total_stock.find_element(By.TAG_NAME, 'strong').text.strip()
                product_data['product'][0]['total_stock'] = stock_value.strip().split(" ")[0]
                print("product_data['product'][0]['total_stock']: ", product_data['product'][0]['total_stock'])
            except TimeoutException:
                logging.warning("Total stock element not found within timeout")
                product_data['product'][0]['total_stock'] = "0"
            except Exception as e:
                logging.error(f"Error in getting total stocks: {e}")
                product_data['product'][0]['total_stock'] = "0"

            # Extract shipper details
            product_data['product'][0]['shipper_details'] = extract_shipper_details(driver)
            
            # Country of origin
            try:
                country_list = []
                for item in product_data["product"][0]["shipper_details"]:
                    if 'specifications' in item and 'country_of_origin' in item['specifications']:
                        country_list.append(item["specifications"]["country_of_origin"])
                
                if country_list:
                    country_list = pd.unique(pd.Series(country_list))
                    product_data['product'][0]['country_of_origin'] = country_list.tolist()
                else:
                    product_data['product'][0]['country_of_origin'] = []
            except Exception as e:
                logging.error(f"Error in getting country of origin: {e}")
                product_data['product'][0]['country_of_origin'] = []

            # Technical Information
            product_data['product'][0]['product_technical_specifications'] = extract_technical_details(driver)
        else:
            # Extract data for products with no stock
            print("=== EXTRACTING DATA FOR PRODUCT WITH NO STOCK ===")
            
            # Extract no stock specific data
            try:
                no_stock_data = extract_no_stock_data(driver)
                try:
                    product_data['product'][0]['minimum_order_quantity'] = no_stock_data.get('minimum_quantity', "Minimum 1")
                except Exception as e:
                    logging.error(f"Error in extracting no_stock_data_function: {e}")
                    product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"
                
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"
                product_data['product'][0]['total_stock'] = '0'
                
                # Use no stock shipper details extraction
                product_data['product'][0]['shipper_details'] = extract_no_stock_shipper_details(driver)
                
                print(f"No Stock - Minimum Order Quantity: {product_data['product'][0]['minimum_order_quantity']}")
                print(f"No Stock - Total Stock: {product_data['product'][0]['total_stock']}")

                product_data['product'][0]['country_of_origin'] = []

                product_data['product'][0]['product_technical_specifications'] = extract_technical_details(driver)
            except Exception as e:
                logging.error(f"Error in no stocks: {e}")

        # Save data to JSON file
        save_product_to_json(product_data['product'][0])
        
        # Update CSV flag to 'scraped'
        update_csv_flag(csv_path, product_id, 'scraped')
        
        print(f"✅ Worker finished successfully for URL: {url}")
        return True

    except Exception as e:
        error_msg = str(e)
        if product_id and url:
            logging.error(f"❌ Worker failed for URL: {url}. Error: {e}")
            # Save failed product info
            save_failed_product(product_id, url, error_msg)
            # Update CSV flag to 'failed'
            if csv_path:
                update_csv_flag(csv_path, product_id, 'failed')
        else:
            logging.error(f"❌ Worker failed during initialization. Error: {e}")
        
        return False

# The main execution block should be the orchestrator
if __name__ == "__main__":
    
    # Load proxies first
    load_proxies()
    
    # Load products from CSV file
    csv_file_path = "C:\\Scraper\\Arrow\\company_product_links(in).csv"
    print(f"Loading products from {csv_file_path}")
    
    batch_number = 1
    driver_restart_interval = 40
    request_count = 0
    total_scraped = 0

    # Initialize driver with first proxy
    proxy = get_next_proxy() if proxy_list else None
    driver_options = {
        'uc': True, 
        'headless': False,
        'proxy': proxy if proxy else None
    }
    
    if proxy:
        print(f"🌐 Starting with proxy: {proxy}")
    else:
        print("⚠️  Starting without proxy (no proxies available)")
    
    driver = Driver(**driver_options)

    try:
        while True:
            print(f"\n🔄 === BATCH {batch_number} ===")
            
            # Load fresh data from CSV (filters out already scraped products)
            data_to_scrape = load_csv_data(csv_file_path)
            
            # Break if there's no more data to scrape
            if not data_to_scrape:
                print("🎉 All products have been scraped successfully!")
                break
            
            print(f"📊 Products in this batch: {len(data_to_scrape)}")
            time.sleep(random.uniform(3, 6))
            
            k = 1
            batch_scraped = 0
            
            for d in data_to_scrape:
                # Check if we should change proxy
                if proxy_list and should_change_proxy():
                    new_proxy = get_next_proxy()
                    print(f"🔄 Changing proxy to: {new_proxy}")
                    
                    # Restart driver with new proxy
                    try:
                        driver.quit()
                    except Exception as e:
                        logging.error(f"Error quitting driver for proxy change: {e}")
                    
                    driver_options['proxy'] = new_proxy
                    try:
                        driver = Driver(**driver_options)
                        time.sleep(3)
                        print(f"✅ Driver restarted with new proxy: {new_proxy}")
                    except Exception as e:
                        logging.error(f"Error creating driver with new proxy: {e}")
                        print(f"❌ Failed to restart driver with proxy. Continuing without proxy...")
                        driver_options['proxy'] = None
                        driver = Driver(**driver_options)

                # Restart driver periodically to avoid memory issues or crashes
                elif request_count > 0 and request_count % driver_restart_interval == 0:
                    print(f"🔄 Restarting driver after {request_count} requests...")
                    try:
                        driver.quit()
                    except Exception as e:
                        logging.error(f"Error quitting driver: {e}")
                    
                    try:
                        driver = Driver(**driver_options)
                        time.sleep(5)
                        print(f"✅ Driver restarted successfully")
                    except Exception as e:
                        logging.error(f"Error creating new driver: {e}")
                        print(f"❌ Failed to restart driver. Exiting...")
                        break

                logging.info(f"\n\nFor url: {d[1]}\n")
                print(f"📦 Scraping link number: {k} (Total: {total_scraped + k})")
                if current_proxy:
                    print(f"🌐 Using proxy: {current_proxy}")
                
                success = scrap_product_data(d, driver, csv_file_path)
                
                if success:
                    batch_scraped += 1
                    total_scraped += 1
                
                k += 1
                request_count += 1
                
                # Increment proxy request counter (this is handled in the global functions)
                # requests_with_current_proxy is already being incremented in get_next_proxy()
                
                # Add a small delay between requests
                time.sleep(random.uniform(1, 3))
                
                # Show progress
                if k % 10 == 0:
                    print(f"📈 Progress: {k}/{len(data_to_scrape)} products in current batch")
                    print(f"📊 Current JSON file: {current_json_file} ({get_file_size_mb(current_json_file):.2f} MB)")
                    if current_proxy:
                        print(f"🌐 Current proxy: {current_proxy} (used {requests_with_current_proxy} times)")

            print(f"✅ Batch {batch_number} completed!")
            print(f"📊 Products scraped in this batch: {batch_scraped}/{len(data_to_scrape)}")
            print(f"📊 Total products scraped so far: {total_scraped}")
            
            batch_number += 1
            
            # Small delay before next batch
            time.sleep(random.uniform(2, 5))

    except KeyboardInterrupt:
        logging.info("\n🛑 KeyboardInterrupt received. Stopping scraper gracefully.")
        print("\n🛑 Scraper stopped by user.")
    except Exception as e:
        logging.error(f"❌ Unexpected error in main loop: {e}")
        print(f"❌ Unexpected error: {e}")

    finally:
        try:
            if 'driver' in locals() and driver:
                driver.quit()
                print("🔧 Driver closed successfully")
        except Exception as e:
            logging.error(f"Error quitting driver in finally block: {e}")
        
        print("\n🎯 Scraping session completed. Check the following files:")
        
        # List all created JSON files
        i = 1
        total_products = 0
        while True:
            json_file = f"scraped_products_{i}.json"
            if os.path.exists(json_file):
                try:
                    with open(json_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        products_count = len(data)
                        file_size = get_file_size_mb(json_file)
                        total_products += products_count
                        print(f"  📄 {json_file}: {products_count} products ({file_size:.2f} MB)")
                except Exception as e:
                    print(f"  ❌ Error reading {json_file}: {e}")
                i += 1
            else:
                break
        
        print(f"  📊 Total products scraped: {total_products}")
        print("  📄 failed_products.json: Failed products with error details")
        print("  📄 scraper_no_db.log: Detailed logs")
        print(f"  📄 {csv_file_path}: Updated CSV with flag status")