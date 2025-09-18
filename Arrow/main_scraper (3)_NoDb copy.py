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

        # If no aria-label, get text directly without hiding elements (faster)
        text = element.text.strip()
        return text

    except Exception as e:
        logging.error(f"Error extracting text: {e}")
        try:
            return element.text.strip()
        except:
            return ""
    
def extract_buying_options_and_pricing(driver):
    """
    Extract comprehensive buying options including stock and pricing tiers - OPTIMIZED
    """
    buying_info = {
        'stock_info': {},
        'pricing_tiers': [],
        'other_options': {}
    }
    
    try:
        # Single query to get all stock elements at once
        stock_elements = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues")]//li | //li[contains(text(), "In stock:")] | //li[contains(text(), "Price:")]')
        
        for li in stock_elements:
            try:
                text = li.text.strip()
                if "In stock:" in text:
                    try:
                        strong_element = li.find_element(By.TAG_NAME, 'strong')
                        buying_info['stock_info']['in_stock'] = strong_element.text.strip()
                    except NoSuchElementException:
                        buying_info['stock_info']['in_stock'] = None
                elif "Price:" in text:
                    try:
                        strong_element = li.find_element(By.TAG_NAME, 'strong')
                        buying_info['stock_info']['mobile_price'] = strong_element.text.strip()
                    except NoSuchElementException:
                        buying_info['stock_info']['mobile_price'] = None
            except Exception as e:
                continue
                
    except Exception as e:
        logging.error(f"Could not extract stock information: {e}")
    
    try:
        # Extract pricing tiers - optimized query
        price_tier_buttons = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//button')
        
        for button in price_tier_buttons:
            try:
                # Get both elements in one go
                spans = button.find_elements(By.TAG_NAME, 'span')
                quantity_text = price_text = None
                
                for span in spans:
                    class_attr = span.get_attribute('class') or ''
                    if 'quantity' in class_attr:
                        quantity_text = span.text.strip()
                    elif 'price' in class_attr and 'quantity' not in class_attr:
                        price_text = span.text.strip()

                if quantity_text and price_text:
                    tier_info = {
                        'quantity': quantity_text,
                        'price': price_text,
                        'quantity_description': quantity_text,
                        'price_description': price_text
                    }
                    buying_info['pricing_tiers'].append(tier_info)

            except Exception as e:
                continue
        
    except Exception as e:
        logging.error(f"Could not extract pricing tiers: {e}")
    
    return buying_info


def extract_specifications_properly(driver, specs_table):
    """
    Extract technical specifications with proper handling of aria-hidden elements - OPTIMIZED
    """
    technical_specs = {}
    try:
        rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')
    except Exception as e:
        logging.error(f"Could not find specification rows: {e}")
        return technical_specs
    
    for row in rows:
        try:
            cells = row.find_elements(By.TAG_NAME, 'td')
            if len(cells) >= 2:
                # Faster text extraction
                key = cells[0].text.strip()
                
                # Check for strong element first, fallback to cell text
                strong_elements = cells[1].find_elements(By.TAG_NAME, 'strong')
                if strong_elements:
                    value = strong_elements[0].text.strip()
                else:
                    value = cells[1].text.strip()

                if key and value:
                    technical_specs[key] = value

        except Exception as e:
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
    Load products data from CSV file - OPTIMIZED
    Returns list of tuples (id, url, company_name) for products to scrape
    """
    try:
        if not os.path.exists(csv_path):
            logging.error(f"CSV file not found: {csv_path}")
            return []
        
        # Read CSV with optimized settings
        df = pd.read_csv(csv_path, dtype=str, na_filter=False)
        
        print(f"CSV columns found: {df.columns.tolist()}")
        print(f"Total rows in CSV: {len(df)}")
        
        # Check if required columns exist
        required_columns = ['product_url']
        if not all(col in df.columns for col in required_columns):
            logging.error(f"Required columns {required_columns} not found in CSV")
            return []
        
        # Add id column if it doesn't exist
        if 'id' not in df.columns:
            df['id'] = range(1, len(df) + 1)
        
        # Add company_name column if it doesn't exist
        if 'company_name' not in df.columns:
            df['company_name'] = 'Unknown'
        
        # Filter out rows with empty/null product_url
        df = df[df['product_url'].str.strip().astype(bool)]
        
        print(f"Rows with valid product_url: {len(df)}")
        
        # Get all already scraped product IDs
        all_scraped_ids = get_all_scraped_product_ids()
        print(f"Already scraped products: {len(all_scraped_ids)}")
        
        # Filter out already scraped products
        df_filtered = df[~df['id'].astype(str).isin(all_scraped_ids)]
        print(f"Products remaining to scrape: {len(df_filtered)}")
        
        if len(df_filtered) == 0:
            print("🎉 All products have been scraped!")
            return []
        
        # Convert to list of tuples more efficiently
        products = list(zip(df_filtered['id'], df_filtered['product_url'], df_filtered['company_name']))
        
        return products
        
    except Exception as e:
        logging.error(f"Error loading CSV data: {e}")
        return []

def save_product_to_json(product_data, output_file=None):
    """Save single product data to JSON file with automatic file rotation"""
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
    """Save failed product information to JSON file"""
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
    """Extract images URLs - OPTIMIZED"""
    all_images = []
    try:
        # Try to find multi-image carousel first
        image_slides = driver.find_elements(By.XPATH, "//div[contains(@id, 'swiper-wrapper')]//li[contains(@class, 'Image-Slide')]")

        if image_slides:
            for slide in image_slides:
                try:
                    anchor = slide.find_element(By.XPATH, ".//a[contains(@class, 'Product-Summary-ImageCarousel-slide')]")
                    data_large = anchor.get_attribute('data-large')
                    data_image = anchor.get_attribute('data-image')
                    img_element = slide.find_element(By.XPATH, ".//img")
                    img_src = img_element.get_attribute('src')

                    final_image_url = data_large or img_src or data_image

                    if final_image_url and final_image_url.startswith('//'):
                        final_image_url = f'https:{final_image_url}'

                    if final_image_url:
                        all_images.append(final_image_url)
                except Exception as e:
                    continue
        else:
            # Try single image
            try:
                image_element = driver.find_element(By.XPATH, '//img[@class="Product-Summary-Image"]')
                
                image_url = (
                    image_element.get_attribute('data-large') or
                    image_element.get_attribute('src') or
                    image_element.get_attribute('data-image')
                )
                if image_url and image_url.startswith('//'):
                    image_url = f'https:{image_url}'

                if image_url:
                    all_images.append(image_url)
            except Exception as e:
                logging.warning("No images found")

    except Exception as e:
        logging.error(f"Error extracting images: {e}")

    return all_images


def extract_shipper_details(driver):
    """Extract shipper details - OPTIMIZED"""
    all_shipping_details = []

    try:
        option_containers = driver.find_elements(By.XPATH, '//ul[@class="BuyingOptions-list ng-star-inserted"]//li[contains(@class, "BuyingOptions-option")]')
    except Exception as e:
        return all_shipping_details

    for container in option_containers:
        option_data = {}

        # Extract all data in one pass to minimize DOM queries
        try:
            # Option name
            label_element = container.find_elements(By.XPATH, './/label[contains(@class, "BuyingOptions-checkboxLabel")]')
            option_data['name'] = label_element[0].text.strip() if label_element else None

            # Service fee
            service_fee_element = container.find_elements(By.XPATH, './/div[contains(@class, "BuyingOptions-reelFee")]//span[contains(@class, "BuyingOptions-reelFeeAmount")]')
            option_data['service_fee'] = service_fee_element[0].text.strip() if service_fee_element else None

            # Shipping information
            shipping_element = container.find_elements(By.XPATH, './/p[contains(@class, "BuyingOptions-shipsTitle")]')
            option_data['shipping'] = shipping_element[0].text.strip() if shipping_element else None

            # Stock information
            stock_element = container.find_elements(By.XPATH, './/ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong')
            if stock_element:
                stock_text = stock_element[0].text.strip()
                if "parts" in stock_text.lower():
                    option_data['stock'] = stock_text.split(" ")[0]
            else:
                option_data['stock'] = None

            # Specifications (optimized)
            specs = {}
            dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
            for dt in dt_elements:
                try:
                    label = dt.text.strip().replace(":", "").replace(" ", "_").lower()
                    value_element = dt.find_element(By.XPATH, './following-sibling::dd[1]')
                    value = value_element.text.strip()
                    specs[label] = value
                except:
                    continue
            option_data['specifications'] = specs

            # Price tiers (optimized)
            tiers = []
            tier_buttons = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//button')
            for button in tier_buttons:
                try:
                    spans = button.find_elements(By.TAG_NAME, 'span')
                    qty = price = None
                    
                    for span in spans:
                        class_attr = span.get_attribute('class') or ''
                        if 'quantity' in class_attr:
                            qty = span.text.strip()
                        elif 'price' in class_attr and 'quantity' not in class_attr:
                            price = span.text.strip()
                    
                    if qty and price:
                        tiers.append({'quantity': qty, 'price': price})
                except:
                    continue

            option_data['price_tiers'] = tiers
            all_shipping_details.append(option_data)

        except Exception as e:
            continue

    return all_shipping_details


def extract_technical_details(driver):
    """Extract technical details - OPTIMIZED"""
    data = {}

    try:
        specs_table = driver.find_element(By.XPATH, '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]')
    except:
        return data

    # Extract the base technical specifications
    try:
        technical_specs = extract_specifications_properly(driver, specs_table)
        for key, value in technical_specs.items():
            normalized_key = key.replace(" ", "_").lower()
            data[normalized_key] = value
    except Exception as e:
        logging.error(f"Error extracting base specifications: {e}")

    # Extract tooltip-based specs (simplified)
    try:
        tooltip_elements = specs_table.find_elements(By.XPATH, './/span[@role="tooltip"]')
        
        for tooltip_element in tooltip_elements:
            try:
                aria_label = tooltip_element.get_attribute('aria-label')
                if aria_label and "Tooltip:" in aria_label:
                    parts = aria_label.split("Tooltip:")
                    spec_name = parts[0].strip().rstrip('.')

                    # Get the corresponding value more efficiently
                    try:
                        row = tooltip_element.find_element(By.XPATH, './ancestor::tr')
                        value_cell = row.find_element(By.XPATH, './td[2]')
                        strong_elements = value_cell.find_elements(By.TAG_NAME, 'strong')
                        spec_value = strong_elements[0].text.strip() if strong_elements else None
                        
                        if spec_name:
                            normalized_key = spec_name.replace(" ", "_").lower()
                            data[normalized_key] = spec_value
                    except:
                        continue
            except:
                continue

    except Exception as e:
        logging.error(f"Error extracting tooltip specifications: {e}")

    return data

def check_stock_availability(driver):
    """Check if the product has stock available or not - OPTIMIZED"""
    try:
        # Single query to check for both conditions
        elements = driver.find_elements(By.XPATH, '//h2[contains(@class, "BuyingOptions-title") and contains(text(), "No Stock Available")] | //li[contains(text(), "In stock:")]')
        
        for element in elements:
            text = element.text.lower()
            if "no stock available" in text:
                print("No Stock Available detected")
                return False
            elif "in stock:" in text:
                print("Stock Available detected")
                return True
        
        # Default to assuming stock is available if we can't determine
        return True
        
    except Exception as e:
        logging.error(f"Error checking stock availability: {e}")
        return True

def extract_no_stock_data(driver):
    """Extract data when product has no stock available - OPTIMIZED"""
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
        # Get all relevant elements in fewer queries
        elements = driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption")] | //dt[contains(text(), "Manufacturer Lead Time:")]/following-sibling::dd[1] | //ol[contains(@class, "BuyingOptions-priceTiers")]//li | //ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong')
        
        for element in elements:
            try:
                text = element.text.strip()
                if "Minimum" in text:
                    minimum_qty = text.replace("Minimum", "").strip()
                    no_stock_info['minimum_quantity'] = minimum_qty
                elif "Increments of" in text:
                    increment = text.replace("Increments of", "").strip()
                    no_stock_info['increment'] = increment
                elif element.tag_name == 'dd':
                    no_stock_info['other_options']['manufacturer_lead_time'] = text
                elif element.tag_name == 'strong' and '$' in text:
                    no_stock_info['stock_info']['mobile_price'] = text
            except:
                continue

        # Extract pricing tiers for no stock scenario
        try:
            price_tier_rows = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
            for row in price_tier_rows:
                try:
                    spans = row.find_elements(By.TAG_NAME, 'span')
                    quantity_text = price_text = None
                    
                    for span in spans:
                        class_attr = span.get_attribute('class') or ''
                        if 'quantity' in class_attr:
                            quantity_text = span.text.strip()
                        elif 'price' in class_attr:
                            price_text = span.text.strip()

                    if quantity_text and price_text:
                        tier_info = {
                            'quantity': quantity_text,
                            'price': price_text,
                            'quantity_description': quantity_text,
                            'price_description': price_text
                        }
                        no_stock_info['pricing_tiers'].append(tier_info)
                except:
                    continue
        except:
            pass

    except Exception as e:
        logging.error(f"Error extracting no stock data: {e}")

    return no_stock_info

def extract_no_stock_shipper_details(driver):
    """Extract shipper details when no stock is available - OPTIMIZED"""
    all_shipping_details = []
    try:
        option_containers = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-list")]//li[contains(@class, "BuyingOptions-option")]')

        for container in option_containers:
            option_data = {
                'name': "No Stock Available",
                'service_fee': "",
                'shipping': "",
                'stock': "0",
                'specifications': {},
                'price_tiers': []
            }

            # Extract specifications more efficiently
            dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
            for dt in dt_elements:
                try:
                    label = dt.text.strip().replace(":", "").replace(" ", "_").lower()
                    value_element = dt.find_element(By.XPATH, './following-sibling::dd[1]')
                    value = value_element.text.strip()
                    option_data['specifications'][label] = value
                except:
                    continue

            # Extract price tiers
            tier_rows = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//li')
            for row in tier_rows:
                try:
                    spans = row.find_elements(By.TAG_NAME, 'span')
                    qty = price = None
                    
                    for span in spans:
                        class_attr = span.get_attribute('class') or ''
                        if 'quantity' in class_attr:
                            qty = span.text.strip()
                        elif 'price' in class_attr:
                            price = span.text.strip()
                    
                    if qty and price:
                        option_data['price_tiers'].append({'quantity': qty, 'price': price})
                except:
                    continue

            all_shipping_details.append(option_data)

        return all_shipping_details

    except Exception as e:
        logging.error(f"No stock shipper details extraction failed: {e}")
        return all_shipping_details

def scrap_product_data(item_data, driver):
    """Main scraping function - OPTIMIZED with reduced waits and parallel extraction"""
    product_id = None
    url = None
    
    try:
        product_id, url, company_name = item_data
        print(f"🚀 Worker starting for URL: {url}")
    
        product_data = json_data_structure()
        
        product_data['product'][0]['id'] = str(product_id)
        product_data['product'][0]['url'] = url
        
        # Open URL with optimized settings
        driver.uc_open_with_reconnect(url, reconnect_time=5)  # Reduced from 10
        
        # Reduced wait time and simplified check
        try:
            WebDriverWait(driver, 1).until(  # Reduced from 2 seconds
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
        except:
            pass  # Continue anyway
        
        time.sleep(1)  # Reduced from 2 seconds

        # Parallel extraction of basic elements - get all at once
        try:
            # Single query to get multiple elements
            basic_elements = driver.find_elements(By.XPATH, 
                '//li[contains(@class, "Breadcrumb-item")] | ' +
                '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")] | ' +
                '//span[contains(@class, "product-summary-name--Original")] | ' +
                '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")] | ' +
                '//p[contains(@class, "Product-Summary-Description")]'
            )
            
            breadcrumb_items = []
            for element in basic_elements:
                class_attr = element.get_attribute('class') or ''
                text = element.text.strip()
                
                if 'Breadcrumb-item' in class_attr:
                    breadcrumb_items.append(text)
                elif 'SubHeading-Manufacturer' in class_attr:
                    product_data['product'][0]['company_name'] = text
                elif 'summary-name--Original' in class_attr:
                    product_data['product'][0]['part_number'] = text
                elif 'SubHeading-ProductLine' in class_attr:
                    product_data['product'][0]['product_name'] = text
                elif 'Summary-Description' in class_attr:
                    product_data['product'][0]['product_description'] = text
            
            product_data["product"][0]["location"] = breadcrumb_items
            
            # Set defaults for missing data
            if not product_data['product'][0]['company_name']:
                product_data['product'][0]['company_name'] = company_name or ""
            
        except Exception as e:
            logging.error(f"Error extracting basic elements: {e}")
            # Set defaults
            product_data['product'][0]['location'] = []
            product_data['product'][0]['company_name'] = company_name or ""
            product_data['product'][0]['part_number'] = ""
            product_data['product'][0]['product_name'] = ""
            product_data['product'][0]['product_description'] = ""

        # Extract product images (no wait needed)
        product_data['product'][0]['image_links'] = extract_images_urls(driver)
        
        # Check stock availability (optimized)
        has_stock = check_stock_availability(driver)

        if has_stock:
            try:
                # Get stock and pricing elements in single query
                stock_price_elements = driver.find_elements(By.XPATH, 
                    '//label[contains(@class, "BuyingOptions-label")]//span[contains(@class, "BuyingOptions-caption")] | ' +
                    '//p[contains(@class, "BuyingOptions-subTitle")]//span[contains(@class, "BuyingOptions-total-price")] | ' +
                    '//li[contains(text(), "In stock:")]//strong'
                )
                
                for element in stock_price_elements:
                    text = element.text.strip()
                    class_attr = element.get_attribute('class') or ''
                    
                    if 'caption' in class_attr and ('Minimum' in text or 'minimum' in text):
                        product_data['product'][0]['minimum_order_quantity'] = text
                    elif 'total-price' in class_attr:
                        product_data['product'][0]['minimum_order_quantity_total_price'] = text
                    elif element.tag_name == 'strong' and element.find_element(By.XPATH, './parent::li[contains(text(), "In stock:")]'):
                        stock_parts = text.strip().split(" ")
                        product_data['product'][0]['total_stock'] = stock_parts[0] if stock_parts else "0"
                
                # Set defaults if not found
                if not product_data['product'][0]['minimum_order_quantity']:
                    product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"
                if not product_data['product'][0]['minimum_order_quantity_total_price']:
                    product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"
                if not product_data['product'][0]['total_stock']:
                    product_data['product'][0]['total_stock'] = "0"

            except Exception as e:
                logging.error(f"Error extracting stock/pricing: {e}")
                product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"
                product_data['product'][0]['total_stock'] = "0"

            # Extract shipper details
            product_data['product'][0]['shipper_details'] = extract_shipper_details(driver)
            
            # Country of origin (optimized)
            try:
                country_list = []
                for item in product_data["product"][0]["shipper_details"]:
                    if 'specifications' in item and 'country_of_origin' in item['specifications']:
                        country_list.append(item["specifications"]["country_of_origin"])
                
                if country_list:
                    product_data['product'][0]['country_of_origin'] = list(set(country_list))  # Remove duplicates faster
                else:
                    product_data['product'][0]['country_of_origin'] = []
            except Exception as e:
                product_data['product'][0]['country_of_origin'] = []

        else:
            # Handle no stock scenario (optimized)
            print("=== EXTRACTING DATA FOR PRODUCT WITH NO STOCK ===")
            
            try:
                no_stock_data = extract_no_stock_data(driver)
                product_data['product'][0]['minimum_order_quantity'] = no_stock_data.get('minimum_quantity', "Minimum 1")
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"
                product_data['product'][0]['total_stock'] = '0'
                product_data['product'][0]['shipper_details'] = extract_no_stock_shipper_details(driver)
                product_data['product'][0]['country_of_origin'] = []
            except Exception as e:
                logging.error(f"Error in no stock extraction: {e}")
                product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"
                product_data['product'][0]['total_stock'] = "0"
                product_data['product'][0]['shipper_details'] = []
                product_data['product'][0]['country_of_origin'] = []

        # Technical specifications (always extract)
        product_data['product'][0]['product_technical_specifications'] = extract_technical_details(driver)

        # Save data to JSON file
        save_product_to_json(product_data['product'][0])
        print(f"✅ Worker finished successfully for URL: {url}")
        return True

    except Exception as e:
        error_msg = str(e)
        if product_id and url:
            logging.error(f"❌ Worker failed for URL: {url}. Error: {e}")
            save_failed_product(product_id, url, error_msg)
        else:
            logging.error(f"❌ Worker failed during initialization. Error: {e}")
        
        return False


# The main execution block - OPTIMIZED
if __name__ == "__main__":
    
    # Load products from CSV file
    csv_file_path = "C:\\Scraper\\Arrow\\company_product_links(in).csv"
    print(f"Loading products from {csv_file_path}")
    
    batch_number = 1
    driver_restart_interval = 50  # Increased from 40 for better stability
    request_count = 0
    total_scraped = 0

    # Initialize driver with optimized settings
    driver = Driver(
        uc=True, 
        headless=False,
        page_load_strategy="eager",  # Don't wait for all resources
        undetectable=True,
        # Add performance settings
        # You can also set browser='chrome' and add chrome options for better performance
    )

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
            time.sleep(random.uniform(1, 2))  # Reduced sleep time
            
            k = 1
            batch_scraped = 0
            
            for d in data_to_scrape:
                # Restart driver periodically to avoid memory issues or crashes
                if request_count > 0 and request_count % driver_restart_interval == 0:
                    print(f"🔄 Restarting driver after {request_count} requests...")
                    try:
                        driver.quit()
                    except Exception as e:
                        logging.error(f"Error quitting driver: {e}")
                    
                    try:
                        driver = Driver(
                            uc=True, 
                            headless=False,
                            page_load_strategy="eager",
                            undetectable=True
                        )
                        time.sleep(2)  # Reduced from 5
                        print(f"✅ Driver restarted successfully")
                    except Exception as e:
                        logging.error(f"Error creating new driver: {e}")
                        print(f"❌ Failed to restart driver. Exiting...")
                        break

                logging.info(f"\n\nFor url: {d[1]}\n")
                print(f"📦 Scraping link number: {k} (Total: {total_scraped + k})")
                
                success = scrap_product_data(d, driver)
                
                if success:
                    batch_scraped += 1
                    total_scraped += 1
                
                k += 1
                request_count += 1
                
                # Reduced delay between requests
                time.sleep(random.uniform(0.5, 1.5))  # Reduced from (1, 3)
                
                # Show progress
                if k % 5 == 0:  # More frequent progress updates
                    print(f"📈 Progress: {k}/{len(data_to_scrape)} products in current batch")
                    print(f"📊 Current JSON file: {current_json_file} ({get_file_size_mb(current_json_file):.2f} MB)")

            print(f"✅ Batch {batch_number} completed!")
            print(f"📊 Products scraped in this batch: {batch_scraped}/{len(data_to_scrape)}")
            print(f"📊 Total products scraped so far: {total_scraped}")
            
            batch_number += 1
            
            # Reduced delay before next batch
            time.sleep(random.uniform(1, 2))  # Reduced from (2, 5)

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