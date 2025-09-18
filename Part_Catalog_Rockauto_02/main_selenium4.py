from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, StaleElementReferenceException
from urllib.parse import urljoin, urlparse, parse_qs
import logging
import time
import re
import json
import html

# Configure logging
logging.basicConfig(
    filename='rockauto_scraper.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# -- Helper Functions -----------------------------------------------------------------

def _parse_jsn(node):
    """Return parsed JSON from the input[id^='jsn'] stored inside a ranavnode, or {}."""
    try:
        raw = node.find_element(By.CSS_SELECTOR, "input[id^='jsn']").get_attribute("value")
        raw = html.unescape(raw)            # converts &quot; etc -> "
        return json.loads(raw)
    except Exception:
        return {}

def _node_id(node):
    """Return the raw id attribute (e.g. 'nav[323]') and the numeric index '323' if present."""
    id_attr = node.get_attribute("id") or ""
    m = re.search(r'\[(\d+)\]', id_attr)
    return id_attr, (m.group(1) if m else None)

def _click_toggle_and_wait(driver, node, timeout=10):
    """
    Click the toggle inside the node (if present) and wait for the node's nchildren
    to contain ranavnode children (or for 'ra-hide' to be removed).
    """
    try:
        toggle = node.find_element(By.CSS_SELECTOR,
                                   "div.ranavouter td.ncollapsedicon a, div.ranavouter td.nexpandedicon a")
    except NoSuchElementException:
        logging.debug("No toggle found for node")
        return

    _, idx = _node_id(node)
    
    try:
        # Execute click via JS to avoid issues with overlays
        driver.execute_script("arguments[0].click();", toggle)
        time.sleep(2)  # Small delay for UI to update
        
        # Wait until there is at least one child ranavnode under the node's nchildren
        if idx:
            xpath = f"//div[@id='navchildren[{idx}]']//div[contains(@class,'ranavnode')]"
        else:
            # fallback: look for direct child .nchildren
            xpath = ".//div[contains(@class,'nchildren')]//div[contains(@class,'ranavnode')]"
        
        WebDriverWait(driver, timeout).until(
            EC.presence_of_all_elements_located((By.XPATH, xpath))
        )
        
    except TimeoutException:
        logging.warning(f"Timeout waiting for children to load after clicking toggle")
    except Exception as e:
        logging.error(f"Error clicking toggle: {e}")

def _refind_by_id(driver, node_id):
    """Re-find node by its id (string including brackets), returning a fresh WebElement."""
    try:
        return driver.find_element(By.XPATH, f"//div[@id='{node_id}']")
    except NoSuchElementException:
        logging.error(f"Could not re-find node with id: {node_id}")
        return None

def extract_id_from_url(url):
    """Extract ID from URL parameters or path"""
    if not url:
        return ""
    
    try:
        # Parse URL to extract parameters
        parsed = urlparse(url)
        
        # Try to get ID from query parameters
        params = parse_qs(parsed.query)
        if 'id' in params:
            return params['id'][0]
        
        # Try to extract from path segments
        path_segments = [seg for seg in parsed.path.split('/') if seg]
        if path_segments:
            # Look for numeric segments that might be IDs
            for segment in path_segments:
                if segment.isdigit():
                    return segment
                # Look for segments with commas (common in RockAuto URLs)
                if ',' in segment:
                    parts = segment.split(',')
                    for part in parts:
                        if part.isdigit():
                            return part
        
        # Fallback: use hash of URL
        return str(hash(url) % 1000000)
        
    except Exception:
        return str(hash(url) % 1000000)

# -- Buyers Guide Scraper --------------------------------------------------------

def scrape_buyers_guide(driver, part_number_link, base_url):
    """
    Scrape buyers guide information by clicking on a part number link.
    Returns list of applicable vehicles.
    """
    applicable_vehicles = []
    
    try:
        # Store current window handle
        main_window = driver.current_window_handle
        
        # Click the part number link (this might open a popup)
        driver.execute_script("arguments[0].click();", part_number_link)
        time.sleep(3)  # Wait for popup to load
        
        # Wait for buyers guide popup to appear
        try:
            WebDriverWait(driver, 2).until(
                EC.any_of(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div[id*='buyersguidepopup']")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".buyersguide-nested")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div.bd .buyersguide-nested")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, "table.nobmp")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, "td.altrow-a-0, td.altrow-a-1"))
                )
            )
            
            # Look for the specific buyers guide popup structure
            buyers_guide_found = False
            
            # Try to find the buyers guide popup container
            popup_selectors = [
                "div[id*='buyersguidepopup'] table.nobmp",
                ".buyersguide-nested table.nobmp", 
                "div.bd table.nobmp",
                "table.nobmp"
            ]
            
            for selector in popup_selectors:
                try:
                    tables = driver.find_elements(By.CSS_SELECTOR, selector)
                    if tables:
                        logging.info(f"Found buyers guide table using selector: {selector}")
                        
                        for table in tables:
                            # Look for rows with alternating classes (altrow-a-0, altrow-a-1)
                            rows = table.find_elements(By.CSS_SELECTOR, "tr")
                            
                            for row in rows:
                                try:
                                    # Look for cells with altrow classes
                                    cells = row.find_elements(By.CSS_SELECTOR, "td.altrow-a-0, td.altrow-a-1")
                                    
                                    # If we don't find altrow cells, try regular td cells
                                    if not cells:
                                        cells = row.find_elements(By.CSS_SELECTOR, "td")
                                    
                                    if len(cells) >= 3:  # Brand, Model, Years columns
                                        brand = cells[0].text.strip()
                                        model = cells[1].text.strip()
                                        years = cells[2].text.strip()
                                        
                                        if brand and model and years:
                                            # Skip header rows and empty rows
                                            if (brand.lower() not in ['brand', 'make', 'manufacturer'] and
                                                len(brand) > 0 and len(model) > 0 and len(years) > 0):
                                                
                                                applicable_vehicles.append({
                                                    "brand": brand,
                                                    "model": model,
                                                    "years": years
                                                })
                                                buyers_guide_found = True
                                                
                                except Exception as e:
                                    logging.debug(f"Error parsing row: {e}")
                                    continue
                        
                        if buyers_guide_found:
                            break
                            
                except Exception as e:
                    logging.debug(f"Error with selector {selector}: {e}")
                    continue
            
            # If no structured data found, try to find any table and parse it
            if not buyers_guide_found:
                try:
                    all_tables = driver.find_elements(By.CSS_SELECTOR, "table")
                    for table in all_tables:
                        rows = table.find_elements(By.CSS_SELECTOR, "tr")
                        
                        for row in rows:
                            cells = row.find_elements(By.CSS_SELECTOR, "td")
                            
                            if len(cells) >= 3:
                                brand = cells[0].text.strip()
                                model = cells[1].text.strip()
                                years = cells[2].text.strip()
                                
                                # Check if this looks like vehicle data
                                if (brand and model and years and
                                    re.match(r'\d{4}', years) and  # Years should start with 4 digits
                                    len(brand) > 1 and len(model) > 0):
                                    
                                    applicable_vehicles.append({
                                        "brand": brand,
                                        "model": model,
                                        "years": years
                                    })
                                    buyers_guide_found = True
                        
                        if buyers_guide_found:
                            break
                            
                except Exception as e:
                    logging.error(f"Error parsing fallback tables: {e}")
            
            # Close popup if it exists (look for close button)
            try:
                close_buttons = driver.find_elements(By.CSS_SELECTOR, 
                    "a[onclick*='close'], button[onclick*='close'], .close, .popup-close, [title*='close'], [alt*='close']")
                
                for close_btn in close_buttons:
                    if close_btn.is_displayed():
                        driver.execute_script("arguments[0].click();", close_btn)
                        time.sleep(1)
                        break
            except:
                pass
                
        except TimeoutException:
            logging.warning("Timeout waiting for buyers guide popup to load")
        
        # Handle any remaining popups or windows
        try:
            # If a new window/tab was opened, close it
            if len(driver.window_handles) > 1:
                for handle in driver.window_handles:
                    if handle != main_window:
                        driver.switch_to.window(handle)
                        driver.close()
                driver.switch_to.window(main_window)
            
            # Try to dismiss any modal overlays
            overlays = driver.find_elements(By.CSS_SELECTOR, 
                ".modal-backdrop, .overlay, .popup-overlay, [style*='z-index']")
            for overlay in overlays:
                try:
                    if overlay.is_displayed():
                        driver.execute_script("arguments[0].style.display = 'none';", overlay)
                except:
                    continue
                    
        except Exception as e:
            logging.debug(f"Error handling popup cleanup: {e}")
        
        logging.info(f"Extracted {len(applicable_vehicles)} applicable vehicles from buyers guide")
        
    except Exception as e:
        logging.error(f"Error scraping buyers guide: {e}")
        # Make sure we're back on the main window
        try:
            if len(driver.window_handles) > 1:
                for handle in driver.window_handles:
                    if handle != main_window:
                        try:
                            driver.switch_to.window(handle)
                            driver.close()
                        except:
                            continue
                driver.switch_to.window(main_window)
        except:
            pass
    
    return applicable_vehicles

# -- Product Listing Scraper --------------------------------------------------------

def scrape_product_listings(driver, base_url, subcategory_url):
    """
    Scrape product listings from a RockAuto product page.
    Returns a list of product dictionaries with buyers guide info.
    """
    products = []
    
    try:
        # Navigate to the subcategory URL
        driver.get(subcategory_url)
        
        # Wait for product listings to load
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "tbody[id^='listingcontainer']"))
        )
        logging.info("Product listings page loaded successfully")
        
        # Find all product containers
        product_containers = driver.find_elements(By.CSS_SELECTOR, "tbody[id^='listingcontainer']")
        logging.info(f"Found {len(product_containers)} product listings")
        
        for i, container in enumerate(product_containers):
            try:
                product_data = extract_product_data(driver, container, base_url, i+1)
                if product_data:
                    products.append(product_data)
                    logging.info(f"Scraped product {i+1}: {product_data.get('manufacturer', '')} {product_data.get('part_number', '')}")
            except Exception as e:
                logging.error(f"Error scraping product container {i+1}: {e}")
                continue
                
    except TimeoutException:
        logging.error("Timeout waiting for product listings to load")
    except Exception as e:
        logging.error(f"Error during product scraping: {e}")
    
    return products

def extract_product_data(driver, container, base_url, product_index):
    """
    Extract product data from a single product container (tbody element).
    Includes buyers guide information by clicking on part numbers.
    """
    product_data = {}
    
    try:
        # Generate product ID
        product_data['product_id'] = str(product_index)
        
        # Extract manufacturer and part number
        try:
            manufacturer_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-manufacturer")
            product_data['manufacturer'] = manufacturer_elem.text.strip()
        except NoSuchElementException:
            product_data['manufacturer'] = ""
        
        try:
            part_number_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-partnumber")
            product_data['part_number'] = part_number_elem.text.strip()
        except NoSuchElementException:
            product_data['part_number'] = ""
        
        # Extract product description/name
        try:
            desc_elem = container.find_element(By.CSS_SELECTOR, ".span-link-underline-remover")
            product_data['product_name'] = desc_elem.text.strip()
            product_data['description'] = desc_elem.text.strip()
        except NoSuchElementException:
            product_data['product_name'] = ""
            product_data['description'] = ""
        
        # Extract price
        try:
            price_elem = container.find_element(By.CSS_SELECTOR, "#dprice\\[\\d+\\]\\[v\\]")
            product_data['price'] = price_elem.text.strip()
        except NoSuchElementException:
            product_data['price'] = ""
        
        # Extract availability/application info
        try:
            app_elem = container.find_element(By.CSS_SELECTOR, ".listing-footnote-text")
            product_data['availability'] = app_elem.text.strip()
        except NoSuchElementException:
            product_data['availability'] = ""
        
        # Extract product URL
        try:
            info_link_elem = container.find_element(By.CSS_SELECTOR, ".ra-btn-moreinfo")
            info_href = info_link_elem.get_attribute("href")
            product_data['product_url'] = urljoin(base_url, info_href) if info_href else ""
        except NoSuchElementException:
            product_data['product_url'] = ""
        
        # Initialize buyers guide
        product_data['buyers_guide'] = {
            "applicable_vehicles": []
        }
        
        # Try to scrape buyers guide by clicking on part number
        try:
            # Look for clickable part number link - try multiple selectors
            part_link = None
            part_link_selectors = [
                ".listing-final-partnumber a",  # Primary selector
                "a[onclick*='buyers']",         # Alternative selector for buyers guide
                "a[onclick*='popup']",          # General popup links
                ".listing-final-partnumber span[onclick]",  # Clickable spans
                "td[onclick*='buyers']"         # Clickable table cells
            ]
            
            for selector in part_link_selectors:
                try:
                    part_link = container.find_element(By.CSS_SELECTOR, selector)
                    if part_link:
                        break
                except NoSuchElementException:
                    continue
            
            if part_link:
                logging.info(f"Scraping buyers guide for part {product_data['part_number']}")
                applicable_vehicles = scrape_buyers_guide(driver, part_link, base_url)
                product_data['buyers_guide']['applicable_vehicles'] = applicable_vehicles
                logging.info(f"Found {len(applicable_vehicles)} applicable vehicles for {product_data['part_number']}")
            else:
                logging.debug(f"No buyers guide link found for part {product_data['part_number']}")
                
        except Exception as e:
            logging.error(f"Error accessing buyers guide for part {product_data['part_number']}: {e}")
        
    except Exception as e:
        logging.error(f"Error extracting product data: {e}")
        return None
    
    return product_data

# -- Recursive Catalog Scraper --------------------------------------------------------

def scrape_brand_hierarchy(driver, brand_node, base_url, brand_data, max_depth=6, depth=0):
    """
    Recursively scrape a brand's complete hierarchy following the JSON schema.
    """
    if not brand_node or depth >= max_depth:
        return
        
    try:
        id_attr, idx = _node_id(brand_node)
        meta = _parse_jsn(brand_node)
        
        label_el = brand_node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
        label = label_el.text.strip()
        href = label_el.get_attribute("href")
        url = urljoin(base_url, href) if href else None
        
        logging.info(f"{'  ' * depth}Processing: {label} (depth: {depth})")
        
    except (NoSuchElementException, StaleElementReferenceException) as e:
        logging.warning(f"Error accessing node elements: {e}")
        return

    # Determine what level we're at based on depth
    if depth == 0:  # Brand level
        brand_data['brand_name'] = label
        brand_data['brand_url'] = url
        
    elif depth == 1:  # Year level
        year_id = extract_id_from_url(url)
        year_data = {
            "year_id": year_id,
            "year": label,
            "year_url": url,
            "models": []
        }
        brand_data['years'].append(year_data)
        current_year = year_data
        
    elif depth == 2:  # Model level
        model_id = extract_id_from_url(url)
        model_data = {
            "model_id": model_id,
            "model_name": label,
            "model_url": url,
            "submodels": []
        }
        # Find the current year to add this model to
        if brand_data['years']:
            brand_data['years'][-1]['models'].append(model_data)
            current_model = model_data
        
    elif depth == 3:  # Submodel level
        submodel_id = extract_id_from_url(url)
        submodel_data = {
            "submodel_id": submodel_id,
            "submodel_name": label,
            "submodel_url": url,
            "categories": []
        }
        # Find the current model to add this submodel to
        if (brand_data['years'] and 
            brand_data['years'][-1]['models'] and
            brand_data['years'][-1]['models'][-1]['submodels'] is not None):
            brand_data['years'][-1]['models'][-1]['submodels'].append(submodel_data)
            current_submodel = submodel_data
        
    elif depth == 4:  # Category level
        category_id = extract_id_from_url(url)
        category_data = {
            "category_id": category_id,
            "category_name": label,
            "category_url": url,
            "subcategories": []
        }
        # Find the current submodel to add this category to
        if (brand_data['years'] and 
            brand_data['years'][-1]['models'] and
            brand_data['years'][-1]['models'][-1]['submodels'] and
            brand_data['years'][-1]['models'][-1]['submodels'][-1]['categories'] is not None):
            brand_data['years'][-1]['models'][-1]['submodels'][-1]['categories'].append(category_data)
            current_category = category_data
        
    elif depth == 5:  # Subcategory level
        subcategory_id = extract_id_from_url(url)
        subcategory_data = {
            "subcategory_id": subcategory_id,
            "subcategory_name": label,
            "subcategory_url": url,
            "products": []
        }
        
        # Find the current category to add this subcategory to
        if (brand_data['years'] and 
            brand_data['years'][-1]['models'] and
            brand_data['years'][-1]['models'][-1]['submodels'] and
            brand_data['years'][-1]['models'][-1]['submodels'][-1]['categories'] and
            brand_data['years'][-1]['models'][-1]['submodels'][-1]['categories'][-1]['subcategories'] is not None):
            brand_data['years'][-1]['models'][-1]['submodels'][-1]['categories'][-1]['subcategories'].append(subcategory_data)
            
            # Scrape products for this subcategory
            if url:
                logging.info(f"Scraping products for subcategory: {label}")
                products = scrape_product_listings(driver, base_url, url)
                subcategory_data['products'] = products
                logging.info(f"Found {len(products)} products in {label}")
        
        # Don't go deeper than subcategory level
        return

    # Find and process children
    try:
        child_container = brand_node.find_element(By.CSS_SELECTOR, "div.nchildren")
    except NoSuchElementException:
        return

    # Check if children need to be expanded
    loaded = meta.get("loaded", False)
    expanded = meta.get("expanded", False)
    
    if (not loaded) or (not expanded):
        logging.info(f"{'  ' * depth}Expanding {label}...")
        try:
            _click_toggle_and_wait(driver, brand_node, timeout=10)
            
            # Re-find node after expanding
            if id_attr:
                brand_node = _refind_by_id(driver, id_attr)
                if brand_node:
                    child_container = brand_node.find_element(By.CSS_SELECTOR, "div.nchildren")
                else:
                    logging.error(f"Could not re-find node {id_attr} after expanding")
                    return
            
        except Exception as e:
            logging.error(f"Error expanding node {label}: {e}")
            return

    # Process child nodes
    try:
        child_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
        child_ids = [cd.get_attribute("id") for cd in child_divs if cd.get_attribute("id")]
        
        logging.info(f"{'  ' * depth}Found {len(child_ids)} children for {label}")
        
        for child_id in child_ids:
            try:
                child_node = _refind_by_id(driver, child_id)
                if child_node:
                    scrape_brand_hierarchy(driver, child_node, base_url, brand_data, 
                                         max_depth=max_depth, depth=depth+1)
                else:
                    logging.warning(f"Could not find child node: {child_id}")
                    
            except Exception as e:
                logging.error(f"Error processing child {child_id}: {e}")
                continue
                
    except Exception as e:
        logging.error(f"Error processing children for {label}: {e}")

# -- Main Scraping Function --------------------------------------------------

def scrape_rockauto_brand(driver, base_url, brand_name, max_depth=6):
    """
    Scrape a specific brand's complete hierarchy with products and buyers guide info.
    
    Args:
        driver: SeleniumBase driver instance
        base_url: Base URL for the site
        brand_name: Name of the brand to scrape (case-insensitive)
        max_depth: Maximum depth to recurse
    
    Returns:
        Brand data dictionary following the JSON schema
    """
    catalog_url = f"{base_url}/en/catalog"
    
    try:
        # Navigate to catalog page
        driver.get(catalog_url)
        
        # Wait for page to load
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ranavouter"))
        )
        logging.info("Catalog page loaded successfully")

        # Find all brand nodes
        brand_divs = driver.find_elements(By.CSS_SELECTOR, "div.ranavnode")
        logging.info(f"Found {len(brand_divs)} total nodes on page")

        # Find the specific brand
        target_brand_node = None
        for div in brand_divs:
            try:
                label_el = div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                label = label_el.text.strip()
                
                if label.lower() == brand_name.lower():
                    target_brand_node = div
                    logging.info(f"Found target brand: {label}")
                    break
                    
            except NoSuchElementException:
                continue

        if not target_brand_node:
            logging.error(f"Brand '{brand_name}' not found")
            return None

        # Initialize brand data structure
        brand_data = {
            "id": "1",
            "brand_name": "",
            "brand_url": "",
            "years": []
        }

        # Scrape the brand hierarchy
        scrape_brand_hierarchy(driver, target_brand_node, base_url, brand_data, max_depth=max_depth)
        
        return brand_data

    except TimeoutException:
        logging.error("Timeout waiting for catalog page to load")
    except Exception as e:
        logging.error(f"Error during brand scraping: {e}")

    return None

# -- Output Functions --------------------------------------------------------

def save_brand_data(brand_data, brand_name):
    """Save brand data to JSON file with brand name"""
    if not brand_data:
        logging.error("No brand data to save")
        return
        
    # Clean brand name for filename
    clean_name = re.sub(r'[^\w\-_\.]', '_', brand_name.lower())
    filename = f'rockauto_brand_{clean_name}.json'
    
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(brand_data, f, indent=2, ensure_ascii=False)
        logging.info(f"Brand data saved to {filename}")
        print(f"Data saved to {filename}")
        return filename
    except Exception as e:
        logging.error(f"Error saving brand data: {e}")
        print(f"Error saving brand data: {e}")
        return None

def print_brand_stats(brand_data):
    """Print statistics about the scraped brand data"""
    if not brand_data:
        return
        
    total_years = len(brand_data.get('years', []))
    total_models = sum(len(year.get('models', [])) for year in brand_data.get('years', []))
    total_submodels = sum(
        len(model.get('submodels', [])) 
        for year in brand_data.get('years', [])
        for model in year.get('models', [])
    )
    total_categories = sum(
        len(submodel.get('categories', []))
        for year in brand_data.get('years', [])
        for model in year.get('models', [])
        for submodel in model.get('submodels', [])
    )
    total_subcategories = sum(
        len(category.get('subcategories', []))
        for year in brand_data.get('years', [])
        for model in year.get('models', [])
        for submodel in model.get('submodels', [])
        for category in submodel.get('categories', [])
    )
    total_products = sum(
        len(subcategory.get('products', []))
        for year in brand_data.get('years', [])
        for model in year.get('models', [])
        for submodel in model.get('submodels', [])
        for category in submodel.get('categories', [])
        for subcategory in category.get('subcategories', [])
    )
    
    products_with_buyers_guide = sum(
        1 for year in brand_data.get('years', [])
        for model in year.get('models', [])
        for submodel in model.get('submodels', [])
        for category in submodel.get('categories', [])
        for subcategory in category.get('subcategories', [])
        for product in subcategory.get('products', [])
        if product.get('buyers_guide', {}).get('applicable_vehicles')
    )
    
    print(f"\nBrand Scraping Results for {brand_data.get('brand_name', 'Unknown')}")
    print("="*60)
    print(f"Total Years: {total_years}")
    print(f"Total Models: {total_models}")
    print(f"Total Submodels: {total_submodels}")
    print(f"Total Categories: {total_categories}")
    print(f"Total Subcategories: {total_subcategories}")
    print(f"Total Products: {total_products}")
    print(f"Products with Buyers Guide: {products_with_buyers_guide}")
    print("="*60)

# -- Main Function -----------------------------------------------------------

def main():
    """Main function to run the brand scraper"""
    base_url = "https://www.rockauto.com"
    
    # Configuration
    BRAND_NAME = "ABARTH"  # Change this to the brand you want to scrape
    MAX_DEPTH = 6  # Brand -> Year -> Model -> SubModel -> Category -> SubCategory
    
    # Initialize driver with better settings for popup handling
    driver = Driver(
        uc=True, 
        headless=False # Set headless=True for production
        # disable_web_security=True,  # Help with popup handling
        # disable_extensions=True,
        # disable_dev_shm_usage=True
    )
    
    # Set implicit wait for better element finding
    driver.implicitly_wait(5)
    
    try:
        logging.info(f"Starting RockAuto brand scraper for: {BRAND_NAME}")
        print(f"Starting RockAuto brand scraper for: {BRAND_NAME}")
        print("Note: This process may take a while as it scrapes the complete brand hierarchy with buyers guide data...")
        
        # Scrape the specific brand
        brand_data = scrape_rockauto_brand(driver, base_url, BRAND_NAME, max_depth=MAX_DEPTH)
        
        if brand_data:
            # Print statistics
            print_brand_stats(brand_data)
            
            # Save data
            filename = save_brand_data(brand_data, BRAND_NAME)
            if filename:
                print(f"✅ Brand data successfully saved to: {filename}")
                
                # Print sample buyers guide data
                sample_products_with_guide = []
                for year in brand_data.get('years', []):
                    for model in year.get('models', []):
                        for submodel in model.get('submodels', []):
                            for category in submodel.get('categories', []):
                                for subcategory in category.get('subcategories', []):
                                    for product in subcategory.get('products', []):
                                        if product.get('buyers_guide', {}).get('applicable_vehicles'):
                                            sample_products_with_guide.append(product)
                                            if len(sample_products_with_guide) >= 3:
                                                break
                
                if sample_products_with_guide:
                    print("\n📋 Sample Buyers Guide Data:")
                    print("="*50)
                    for i, product in enumerate(sample_products_with_guide[:3], 1):
                        print(f"\nProduct {i}: {product.get('manufacturer', '')} {product.get('part_number', '')}")
                        vehicles = product.get('buyers_guide', {}).get('applicable_vehicles', [])
                        print(f"  Applicable to {len(vehicles)} vehicles:")
                        for vehicle in vehicles[:5]:  # Show first 5 vehicles
                            print(f"    - {vehicle['brand']} {vehicle['model']} ({vehicle['years']})")
                        if len(vehicles) > 5:
                            print(f"    ... and {len(vehicles) - 5} more vehicles")
                    print("="*50)
            
        else:
            print(f"❌ No data was scraped for brand: {BRAND_NAME}")
            print("This could be due to:")
            print("- Brand name not found (check spelling/case)")
            print("- Network connectivity issues")
            print("- Website structure changes")
            logging.warning(f"No data was scraped for brand: {BRAND_NAME}")
            
    except KeyboardInterrupt:
        print("\n⚠️ Scraping interrupted by user")
        logging.info("Scraping interrupted by user")
    except Exception as e:
        print(f"❌ Error during scraping: {e}")
        logging.error(f"Error during scraping: {e}")
    finally:
        print("🔄 Closing browser...")
        try:
            driver.quit()
        except:
            pass
        logging.info("Brand scraper finished")

if __name__ == "__main__":
    main()