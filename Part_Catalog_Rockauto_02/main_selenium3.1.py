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
        # Try multiple selectors for the toggle button
        toggle_selectors = [
            "div.ranavouter td.ncollapsedicon a",
            "div.ranavouter td.nexpandedicon a",
            "td.ncollapsedicon a",
            "td.nexpandedicon a"
        ]
        
        toggle = None
        for selector in toggle_selectors:
            try:
                toggle = node.find_element(By.CSS_SELECTOR, selector)
                break
            except NoSuchElementException:
                continue
                
        if not toggle:
            logging.debug("No toggle found for node")
            return False
            
    except NoSuchElementException:
        logging.debug("No toggle found for node")
        return False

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
        logging.debug("Successfully expanded node and found children")
        return True
        
    except TimeoutException:
        logging.warning(f"Timeout waiting for children to load after clicking toggle")
        return False
    except Exception as e:
        logging.error(f"Error clicking toggle: {e}")
        return False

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
        
        # Click the part number link (this might open a new window or popup)
        driver.execute_script("arguments[0].click();", part_number_link)
        time.sleep(3)  # Wait for any popup/window to load
        
        # Check if a new window/tab was opened
        if len(driver.window_handles) > 1:
            # Switch to new window
            for handle in driver.window_handles:
                if handle != main_window:
                    driver.switch_to.window(handle)
                    break
        
        # Wait for buyers guide content to load
        try:
            WebDriverWait(driver, 10).until(
                EC.any_of(
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".buyers-guide-table")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, "table[summary*='buyer']")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".fitment-table")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, "table.ra-table")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div[id*='fitment']")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div[id*='buyer']"))
                )
            )
            
            # Try multiple selectors to find buyers guide data
            guide_tables = []
            
            # Try different table selectors
            selectors = [
                "table[summary*='buyer']",
                ".buyers-guide-table",
                ".fitment-table", 
                "table.ra-table",
                "table[cellpadding='0'][cellspacing='0']",
                "div[id*='fitment'] table",
                "div[id*='buyer'] table"
            ]
            
            for selector in selectors:
                try:
                    tables = driver.find_elements(By.CSS_SELECTOR, selector)
                    if tables:
                        guide_tables.extend(tables)
                        break
                except:
                    continue
            
            # Parse the buyers guide tables
            for table in guide_tables:
                try:
                    # Look for vehicle information in table rows
                    rows = table.find_elements(By.CSS_SELECTOR, "tr")
                    
                    for row in rows:
                        try:
                            cells = row.find_elements(By.CSS_SELECTOR, "td, th")
                            if len(cells) >= 3:  # Expecting Brand, Model, Years columns
                                brand = cells[0].text.strip()
                                model = cells[1].text.strip()
                                years = cells[2].text.strip()
                                
                                if brand and model and years:
                                    # Skip header rows
                                    if brand.lower() in ['brand', 'make', 'manufacturer']:
                                        continue
                                        
                                    applicable_vehicles.append({
                                        "brand": brand,
                                        "model": model,
                                        "years": years
                                    })
                        except:
                            continue
                            
                except Exception as e:
                    logging.error(f"Error parsing buyers guide table: {e}")
                    continue
            
            # If no structured table found, try to find vehicle info in text
            if not applicable_vehicles:
                try:
                    # Look for text patterns that might contain vehicle info
                    text_elements = driver.find_elements(By.CSS_SELECTOR, "div, p, span")
                    
                    for elem in text_elements:
                        text = elem.text.strip()
                        # Look for patterns like "2019-2023 Honda Civic"
                        vehicle_pattern = r'(\d{4}(?:-\d{4})?)\s+([A-Za-z]+)\s+([A-Za-z0-9\s]+)'
                        matches = re.findall(vehicle_pattern, text)
                        
                        for match in matches:
                            years, brand, model = match
                            applicable_vehicles.append({
                                "brand": brand,
                                "model": model.strip(),
                                "years": years
                            })
                except:
                    pass
        
        except TimeoutException:
            logging.warning("Timeout waiting for buyers guide to load")
        
        # Close new window/tab if opened and switch back to main window
        if len(driver.window_handles) > 1:
            driver.close()
            driver.switch_to.window(main_window)
        
    except Exception as e:
        logging.error(f"Error scraping buyers guide: {e}")
        # Make sure we're back on the main window
        try:
            if len(driver.window_handles) > 1:
                driver.close()
            driver.switch_to.window(driver.window_handles[0])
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
            # Look for clickable part number link
            part_link = container.find_element(By.CSS_SELECTOR, ".listing-final-partnumber a")
            if part_link:
                logging.info(f"Scraping buyers guide for part {product_data['part_number']}")
                applicable_vehicles = scrape_buyers_guide(driver, part_link, base_url)
                product_data['buyers_guide']['applicable_vehicles'] = applicable_vehicles
                
        except NoSuchElementException:
            # Try alternative selectors for part number links
            try:
                part_link = container.find_element(By.CSS_SELECTOR, "a[onclick*='buyers']")
                if part_link:
                    applicable_vehicles = scrape_buyers_guide(driver, part_link, base_url)
                    product_data['buyers_guide']['applicable_vehicles'] = applicable_vehicles
            except NoSuchElementException:
                logging.debug(f"No buyers guide link found for part {product_data['part_number']}")
        
    except Exception as e:
        logging.error(f"Error extracting product data: {e}")
        return None
    
    return product_data

# -- Recursive Catalog Scraper --------------------------------------------------------

def scrape_brand_hierarchy(driver, node, base_url, max_depth=6, depth=0):
    """
    Recursively scrape a brand's complete hierarchy following the JSON schema.
    Returns the data structure for the current node.
    """
    if not node or depth >= max_depth:
        return None
        
    try:
        id_attr, idx = _node_id(node)
        meta = _parse_jsn(node)
        
        label_el = node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
        label = label_el.text.strip()
        href = label_el.get_attribute("href")
        url = urljoin(base_url, href) if href else None
        
        logging.info(f"{'  ' * depth}Processing: {label} (depth: {depth})")
        
    except (NoSuchElementException, StaleElementReferenceException) as e:
        logging.warning(f"Error accessing node elements: {e}")
        return None

    # Create node data based on depth
    node_data = None
    
    if depth == 0:  # Brand level
        node_data = {
            "id": "1",
            "brand_name": label,
            "brand_url": url,
            "years": []
        }
        
    elif depth == 1:  # Year level
        year_id = extract_id_from_url(url)
        node_data = {
            "year_id": year_id,
            "year": label,
            "year_url": url,
            "models": []
        }
        
    elif depth == 2:  # Model level
        model_id = extract_id_from_url(url)
        node_data = {
            "model_id": model_id,
            "model_name": label,
            "model_url": url,
            "submodels": []
        }
        
    elif depth == 3:  # Submodel level
        submodel_id = extract_id_from_url(url)
        node_data = {
            "submodel_id": submodel_id,
            "submodel_name": label,
            "submodel_url": url,
            "categories": []
        }
        
    elif depth == 4:  # Category level
        category_id = extract_id_from_url(url)
        node_data = {
            "category_id": category_id,
            "category_name": label,
            "category_url": url,
            "subcategories": []
        }
        
    elif depth == 5:  # Subcategory level
        subcategory_id = extract_id_from_url(url)
        node_data = {
            "subcategory_id": subcategory_id,
            "subcategory_name": label,
            "subcategory_url": url,
            "products": []
        }
        
        # Scrape products for this subcategory
        if url:
            logging.info(f"Scraping products for subcategory: {label}")
            products = scrape_product_listings(driver, base_url, url)
            node_data['products'] = products
            logging.info(f"Found {len(products)} products in {label}")
        
        # Return early for subcategory level (no more children)
        return node_data

    # Process children if not at max depth
    if depth < 5:  # Don't expand subcategories
        try:
            # Find the child container
            child_container = node.find_element(By.CSS_SELECTOR, "div.nchildren")
        except NoSuchElementException:
            # No children container, this is a leaf node
            return node_data

        # Check if children need to be expanded
        loaded = meta.get("loaded", False)
        expanded = meta.get("expanded", False)
        
        if (not loaded) or (not expanded):
            logging.info(f"{'  ' * depth}Expanding {label}...")
            success = _click_toggle_and_wait(driver, node, timeout=10)
            
            if not success:
                logging.warning(f"Failed to expand node: {label}")
                return node_data
            
            # Re-find node and update meta after expanding
            if id_attr:
                node = _refind_by_id(driver, id_attr)
                if node:
                    meta = _parse_jsn(node)
                    try:
                        child_container = node.find_element(By.CSS_SELECTOR, "div.nchildren")
                    except NoSuchElementException:
                        logging.warning(f"No children found after expanding {label}")
                        return node_data
                else:
                    logging.error(f"Could not re-find node {id_attr} after expanding")
                    return node_data

        # Gather child ranavnodes
        try:
            # Add small delay to ensure children are fully loaded
            time.sleep(1)
            
            child_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
            child_ids = [cd.get_attribute("id") for cd in child_divs if cd.get_attribute("id")]
            
            logging.info(f"{'  ' * depth}Found {len(child_ids)} children for {label}")
            
            children_data = []
            for i, child_id in enumerate(child_ids, 1):
                try:
                    logging.info(f"{'  ' * depth}Processing child {i}/{len(child_ids)}: {child_id}")
                    child_node = _refind_by_id(driver, child_id)
                    if child_node:
                        child_data = scrape_brand_hierarchy(driver, child_node, base_url, 
                                                          max_depth=max_depth, depth=depth+1)
                        if child_data:
                            children_data.append(child_data)
                    else:
                        logging.warning(f"Could not find child node: {child_id}")
                        
                except Exception as e:
                    logging.error(f"Error processing child {child_id}: {e}")
                    continue
            
            # Add children to appropriate list based on depth
            if depth == 0:  # Brand level
                node_data['years'] = children_data
            elif depth == 1:  # Year level
                node_data['models'] = children_data
            elif depth == 2:  # Model level
                node_data['submodels'] = children_data
            elif depth == 3:  # Submodel level
                node_data['categories'] = children_data
            elif depth == 4:  # Category level
                node_data['subcategories'] = children_data
                
        except Exception as e:
            logging.error(f"Error gathering children for {label}: {e}")

    return node_data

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
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ranavouter"))
        )
        logging.info("Catalog page loaded successfully")
        print("Catalog page loaded successfully")

        # Find all brand nodes
        brand_divs = driver.find_elements(By.CSS_SELECTOR, "div.ranavnode")
        logging.info(f"Found {len(brand_divs)} total nodes on page")
        print(f"{len(brand_divs)} brand nodes found")

        # Find the specific brand
        target_brand_node = None
        for div in brand_divs:
            try:
                label_el = div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                label = label_el.text.strip()
                
                if label.lower() == brand_name.lower():
                    target_brand_node = div
                    logging.info(f"Found target brand: {label}")
                    print(f"Found target brand: {label}")
                    break
                    
            except NoSuchElementException:
                continue

        if not target_brand_node:
            logging.error(f"Brand '{brand_name}' not found")
            print(f"Brand '{brand_name}' not found")
            return None

        # Scrape the brand hierarchy
        brand_data = scrape_brand_hierarchy(driver, target_brand_node, base_url, 
                                          max_depth=max_depth, depth=0)
        
        return brand_data

    except TimeoutException:
        logging.error("Timeout waiting for catalog page to load")
        print("Timeout waiting for catalog page to load")
    except Exception as e:
        logging.error(f"Error during brand scraping: {e}")
        print(f"Error during brand scraping: {e}")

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
    BRAND_NAME = "Abarth"  # Change this to the brand you want to scrape
    MAX_DEPTH = 6  # Brand -> Year -> Model -> SubModel -> Category -> SubCategory
    
    # Initialize driver
    driver = Driver(uc=True, headless=False)  # Set headless=True for production
    
    try:
        logging.info(f"Starting RockAuto brand scraper for: {BRAND_NAME}")
        print(f"Starting RockAuto brand scraper for: {BRAND_NAME}")
        
        # Scrape the specific brand
        brand_data = scrape_rockauto_brand(driver, base_url, BRAND_NAME, max_depth=MAX_DEPTH)
        
        if brand_data:
            # Print statistics
            print_brand_stats(brand_data)
            
            # Save data
            filename = save_brand_data(brand_data, BRAND_NAME)
            if filename:
                print(f"Brand data successfully saved to: {filename}")
            
        else:
            print(f"No data was scraped for brand: {BRAND_NAME}")
            logging.warning(f"No data was scraped for brand: {BRAND_NAME}")
            
    except KeyboardInterrupt:
        print("\nScraping interrupted by user")
        logging.info("Scraping interrupted by user")
    except Exception as e:
        print(f"Error during scraping: {e}")
        logging.error(f"Error during scraping: {e}")
    finally:
        print("Closing browser...")
        driver.quit()
        logging.info("Brand scraper finished")

if __name__ == "__main__":
    main()