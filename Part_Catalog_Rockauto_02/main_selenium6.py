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

def _click_toggle_and_wait(driver, node, timeout=15):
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
        # Check current state before clicking
        current_state = node.find_element(By.CSS_SELECTOR, "div.nchildren").get_attribute("class")
        
        # Execute click via JS to avoid issues with overlays
        driver.execute_script("arguments[0].click();", toggle)
        time.sleep(3)  # Increased wait time for UI to update
        
        # Wait until there is at least one child ranavnode under the node's nchildren
        if idx:
            xpath = f"//div[@id='navchildren[{idx}]']//div[contains(@class,'ranavnode')]"
        else:
            # fallback: look for direct child .nchildren
            xpath = ".//div[contains(@class,'nchildren')]//div[contains(@class,'ranavnode')]"
        
        # Use a more robust wait condition
        try:
            WebDriverWait(driver, timeout).until(
                EC.presence_of_all_elements_located((By.XPATH, xpath))
            )
        except TimeoutException:
            # Alternative wait - check if the nchildren class changed
            try:
                WebDriverWait(driver, 5).until(
                    lambda d: node.find_element(By.CSS_SELECTOR, "div.nchildren").get_attribute("class") != current_state
                )
            except:
                pass
        
        # Additional wait for any animations to complete
        time.sleep(1)
        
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

def scrape_buyers_guide(driver, part_element, base_url, part_number):
    """
    Scrape buyers guide information by clicking on a part number element.
    Returns list of applicable vehicles.
    """
    applicable_vehicles = []
    
    try:
        # Store current window state
        original_windows = set(driver.window_handles)
        main_window = driver.current_window_handle
        
        # Try to find and click the buyers guide link
        buyers_guide_clicked = False
        
        # Method 1: Try clicking directly on the part element if it's clickable
        try:
            # Check if the element itself is clickable and has onclick
            onclick_attr = part_element.get_attribute("onclick")
            if onclick_attr and ("buyers" in onclick_attr.lower() or "popup" in onclick_attr.lower()):
                logging.info(f"Clicking part element directly for {part_number}")
                driver.execute_script("arguments[0].click();", part_element)
                buyers_guide_clicked = True
            else:
                # Look for a clickable child element
                clickable_elements = part_element.find_elements(By.CSS_SELECTOR, "a, span[onclick], td[onclick]")
                for elem in clickable_elements:
                    onclick_attr = elem.get_attribute("onclick") or ""
                    href_attr = elem.get_attribute("href") or ""
                    
                    if ("buyers" in onclick_attr.lower() or "popup" in onclick_attr.lower() or
                        "buyers" in href_attr.lower() or "popup" in href_attr.lower()):
                        logging.info(f"Clicking child element for {part_number}")
                        driver.execute_script("arguments[0].click();", elem)
                        buyers_guide_clicked = True
                        break
        except Exception as e:
            logging.debug(f"Method 1 failed for {part_number}: {e}")
        
        # Method 2: If direct click didn't work, try finding parent row and clicking it
        if not buyers_guide_clicked:
            try:
                # Find the parent row (tr or tbody)
                parent_row = part_element
                for _ in range(5):  # Try up to 5 levels up
                    parent_row = parent_row.find_element(By.XPATH, "..")
                    tag_name = parent_row.tag_name.lower()
                    if tag_name in ['tr', 'tbody']:
                        break
                
                # Look for clickable elements in the parent row
                clickable_elements = parent_row.find_elements(By.CSS_SELECTOR, 
                    "a[onclick*='buyers'], span[onclick*='buyers'], td[onclick*='buyers'], "
                    "a[onclick*='popup'], span[onclick*='popup'], td[onclick*='popup']")
                
                for elem in clickable_elements:
                    try:
                        logging.info(f"Clicking parent row element for {part_number}")
                        driver.execute_script("arguments[0].click();", elem)
                        buyers_guide_clicked = True
                        break
                    except Exception as e:
                        logging.debug(f"Failed to click parent element: {e}")
                        continue
                        
            except Exception as e:
                logging.debug(f"Method 2 failed for {part_number}: {e}")
        
        if not buyers_guide_clicked:
            logging.warning(f"Could not find clickable buyers guide element for {part_number}")
            return applicable_vehicles
        
        # Wait for popup to appear
        time.sleep(2)
        
        # Check if a new window/tab opened
        new_windows = set(driver.window_handles) - original_windows
        if new_windows:
            # Switch to the new window
            new_window = list(new_windows)[0]
            driver.switch_to.window(new_window)
            logging.info(f"Switched to new window for {part_number}")
        
        # Look for the buyers guide popup content
        popup_found = False
        popup_selectors = [
            "div[id*='buyersguidepopup']",
            "div.buyersguide-nested", 
            "div.bd",
            ".popup",
            ".modal"
        ]
        
        for selector in popup_selectors:
            try:
                popup_containers = driver.find_elements(By.CSS_SELECTOR, selector)
                if popup_containers:
                    logging.info(f"Found popup container using selector: {selector}")
                    
                    for container in popup_containers:
                        # Look for the table within this container
                        tables = container.find_elements(By.CSS_SELECTOR, "table.nobmp, table")
                        
                        for table in tables:
                            # Extract vehicle data from the table
                            rows = table.find_elements(By.CSS_SELECTOR, "tr")
                            
                            for row in rows:
                                try:
                                    # Look for cells with alternating classes first
                                    cells = row.find_elements(By.CSS_SELECTOR, "td.altrow-a-0, td.altrow-a-1")
                                    
                                    # If no alternating cells, try regular td cells
                                    if not cells:
                                        cells = row.find_elements(By.CSS_SELECTOR, "td")
                                    
                                    # Need at least 3 columns: Brand, Model, Years
                                    if len(cells) >= 3:
                                        brand_text = cells[0].text.strip()
                                        model_text = cells[1].text.strip()
                                        years_text = cells[2].text.strip()
                                        
                                        # Validate the data
                                        if (brand_text and model_text and years_text and
                                            len(brand_text) > 0 and len(model_text) > 0 and
                                            # Check if years contains numeric data
                                            re.search(r'\d{4}', years_text) and
                                            # Skip header rows
                                            brand_text.upper() not in ['BRAND', 'MAKE', 'MANUFACTURER']):
                                            
                                            vehicle_data = {
                                                "brand": brand_text,
                                                "model": model_text,
                                                "years": years_text
                                            }
                                            
                                            # Avoid duplicates
                                            if vehicle_data not in applicable_vehicles:
                                                applicable_vehicles.append(vehicle_data)
                                                popup_found = True
                                            
                                except Exception as e:
                                    logging.debug(f"Error parsing table row: {e}")
                                    continue
                        
                        if popup_found:
                            break
                    
                    if popup_found:
                        break
                        
            except Exception as e:
                logging.debug(f"Error with popup selector {selector}: {e}")
                continue
        
        # If structured table parsing didn't work, try text-based extraction
        if not popup_found:
            try:
                # Get all text from the page and look for vehicle patterns
                page_text = driver.find_element(By.TAG_NAME, "body").text
                
                # Look for lines that match vehicle pattern: BRAND MODEL YEARS
                lines = page_text.split('\n')
                for line in lines:
                    line = line.strip()
                    if line:
                        # Split by tabs or multiple spaces
                        parts = re.split(r'\t+|\s{2,}', line)
                        
                        if len(parts) >= 3:
                            brand_text = parts[0].strip()
                            model_text = parts[1].strip()
                            years_text = parts[2].strip()
                            
                            # Validate the data
                            if (brand_text and model_text and years_text and
                                re.search(r'\d{4}', years_text) and
                                brand_text.upper() not in ['BRAND', 'MAKE', 'MANUFACTURER'] and
                                len(brand_text) > 1):
                                
                                vehicle_data = {
                                    "brand": brand_text,
                                    "model": model_text,
                                    "years": years_text
                                }
                                
                                if vehicle_data not in applicable_vehicles:
                                    applicable_vehicles.append(vehicle_data)
                                    popup_found = True
                                    
            except Exception as e:
                logging.debug(f"Error with text-based extraction: {e}")
        
        # Clean up - close popup/window
        try:
            # If we're in a new window, close it and return to main
            current_windows = set(driver.window_handles)
            if len(current_windows) > 1 and new_windows:
                driver.close()
                driver.switch_to.window(main_window)
            else:
                # Look for close buttons in the popup
                close_selectors = [
                    "a[onclick*='close']",
                    "button[onclick*='close']", 
                    ".close",
                    ".popup-close",
                    "[title*='close']",
                    "[alt*='close']",
                    "img[src*='close']"
                ]
                
                for selector in close_selectors:
                    try:
                        close_buttons = driver.find_elements(By.CSS_SELECTOR, selector)
                        for close_btn in close_buttons:
                            if close_btn.is_displayed():
                                driver.execute_script("arguments[0].click();", close_btn)
                                time.sleep(0.5)
                                break
                        if close_buttons:
                            break
                    except:
                        continue
                
                # Try pressing Escape key as fallback
                try:
                    from selenium.webdriver.common.keys import Keys
                    driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
                    time.sleep(0.5)
                except:
                    pass
        
        except Exception as e:
            logging.debug(f"Error during popup cleanup: {e}")
        
        # Ensure we're back on the main window
        try:
            if driver.current_window_handle != main_window:
                driver.switch_to.window(main_window)
        except:
            # If main window is gone, switch to any available window
            if driver.window_handles:
                driver.switch_to.window(driver.window_handles[0])
        
        logging.info(f"Extracted {len(applicable_vehicles)} applicable vehicles for {part_number}")
        
        # Log sample of extracted data for debugging
        if applicable_vehicles:
            sample_size = min(3, len(applicable_vehicles))
            logging.info(f"Sample vehicles for {part_number}: {applicable_vehicles[:sample_size]}")
        
    except Exception as e:
        logging.error(f"Error scraping buyers guide for {part_number}: {e}")
        
        # Emergency cleanup
        try:
            current_windows = set(driver.window_handles)
            if len(current_windows) > 1:
                for handle in current_windows:
                    if handle != main_window:
                        try:
                            driver.switch_to.window(handle)
                            driver.close()
                        except:
                            continue
                try:
                    driver.switch_to.window(main_window)
                except:
                    if driver.window_handles:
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
            price_elem = container.find_element(By.CSS_SELECTOR, "span[id*='dprice']")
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
        
        # Try to scrape buyers guide by finding the clickable part number element
        try:
            part_number = product_data['part_number']
            if part_number:
                # Look for the part number element that can be clicked
                part_elements = container.find_elements(By.CSS_SELECTOR, 
                    ".listing-final-partnumber, .listing-final-partnumber a, .listing-final-partnumber span")
                
                for part_elem in part_elements:
                    # Check if this element or its parent is clickable
                    onclick_attr = part_elem.get_attribute("onclick") or ""
                    parent_onclick = ""
                    try:
                        parent = part_elem.find_element(By.XPATH, "..")
                        parent_onclick = parent.get_attribute("onclick") or ""
                    except:
                        pass
                    
                    if (onclick_attr or parent_onclick or 
                        part_elem.get_attribute("href") or
                        part_elem.tag_name == 'a'):
                        
                        logging.info(f"Attempting to scrape buyers guide for part {part_number}")
                        applicable_vehicles = scrape_buyers_guide(driver, part_elem, base_url, part_number)
                        product_data['buyers_guide']['applicable_vehicles'] = applicable_vehicles
                        
                        if applicable_vehicles:
                            logging.info(f"Successfully extracted {len(applicable_vehicles)} vehicles for {part_number}")
                        else:
                            logging.info(f"No buyers guide data found for {part_number}")
                        
                        break  # Stop after first successful attempt
                
        except Exception as e:
            logging.error(f"Error accessing buyers guide for part {product_data['part_number']}: {e}")
        
    except Exception as e:
        logging.error(f"Error extracting product data: {e}")
        return None
    
    return product_data

# -- Recursive Catalog Scraper --------------------------------------------------------

def scrape_brand_hierarchy(driver, brand_node, base_url, brand_data, max_depth=6, depth=0, parent_context=None):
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
        logging.warning(f"Error accessing node elements at depth {depth}: {e}")
        return

    # Initialize context tracking for proper data structure navigation
    current_context = parent_context.copy() if parent_context else {}
    
    # Determine what level we're at based on depth and store in appropriate place
    if depth == 0:  # Brand level
        brand_data['brand_name'] = label
        brand_data['brand_url'] = url
        current_context = {'brand': brand_data}
        
    elif depth == 1:  # Year level
        year_id = extract_id_from_url(url)
        year_data = {
            "year_id": year_id,
            "year": label,
            "year_url": url,
            "models": []
        }
        brand_data['years'].append(year_data)
        current_context['year'] = year_data
        
    elif depth == 2:  # Model level
        model_id = extract_id_from_url(url)
        model_data = {
            "model_id": model_id,
            "model_name": label,
            "model_url": url,
            "submodels": []
        }
        if current_context.get('year'):
            current_context['year']['models'].append(model_data)
            current_context['model'] = model_data
        else:
            logging.error(f"No year context for model: {label}")
        
    elif depth == 3:  # Submodel level
        submodel_id = extract_id_from_url(url)
        submodel_data = {
            "submodel_id": submodel_id,
            "submodel_name": label,
            "submodel_url": url,
            "categories": []
        }
        if current_context.get('model'):
            current_context['model']['submodels'].append(submodel_data)
            current_context['submodel'] = submodel_data
        else:
            logging.error(f"No model context for submodel: {label}")
        
    elif depth == 4:  # Category level
        category_id = extract_id_from_url(url)
        category_data = {
            "category_id": category_id,
            "category_name": label,
            "category_url": url,
            "subcategories": []
        }
        if current_context.get('submodel'):
            current_context['submodel']['categories'].append(category_data)
            current_context['category'] = category_data
        else:
            logging.error(f"No submodel context for category: {label}")
        
    elif depth == 5:  # Subcategory level
        subcategory_id = extract_id_from_url(url)
        subcategory_data = {
            "subcategory_id": subcategory_id,
            "subcategory_name": label,
            "subcategory_url": url,
            "products": []
        }
        
        if current_context.get('category'):
            current_context['category']['subcategories'].append(subcategory_data)
            
            # Scrape products for this subcategory
            if url:
                logging.info(f"Scraping products for subcategory: {label}")
                try:
                    products = scrape_product_listings(driver, base_url, url)
                    subcategory_data['products'] = products
                    logging.info(f"Found {len(products)} products in {label}")
                except Exception as e:
                    logging.error(f"Error scraping products for {label}: {e}")
                    subcategory_data['products'] = []
        else:
            logging.error(f"No category context for subcategory: {label}")
        
        # Don't go deeper than subcategory level
        return

    # Find and process children - but first check if we need to expand
    try:
        child_container = brand_node.find_element(By.CSS_SELECTOR, "div.nchildren")
    except NoSuchElementException:
        logging.debug(f"No children container found for {label}")
        return

    # Check if children need to be expanded
    loaded = meta.get("loaded", False)
    expanded = meta.get("expanded", False)
    
    # Always try to expand if we haven't reached max depth - some nodes may appear collapsed even if they have content
    if depth < max_depth - 1:
        logging.info(f"{'  ' * depth}Attempting to expand {label} (loaded: {loaded}, expanded: {expanded})")
        
        try:
            # Look for expand/collapse toggle
            toggle_found = False
            try:
                toggle = brand_node.find_element(By.CSS_SELECTOR, "div.ranavouter td.ncollapsedicon a")
                toggle_found = True
                logging.info(f"{'  ' * depth}Found collapsed icon for {label}, expanding...")
            except NoSuchElementException:
                try:
                    toggle = brand_node.find_element(By.CSS_SELECTOR, "div.ranavouter td.nexpandedicon a")
                    toggle_found = True
                    logging.info(f"{'  ' * depth}Found expanded icon for {label}, already expanded")
                except NoSuchElementException:
                    logging.debug(f"{'  ' * depth}No toggle found for {label}")
            
            if toggle_found and toggle:
                # Click the toggle
                driver.execute_script("arguments[0].click();", toggle)
                time.sleep(2)  # Wait for expansion
                
                # Re-find the node after clicking
                if id_attr:
                    brand_node = _refind_by_id(driver, id_attr)
                    if brand_node:
                        try:
                            child_container = brand_node.find_element(By.CSS_SELECTOR, "div.nchildren")
                        except NoSuchElementException:
                            logging.warning(f"Children container disappeared after expansion for {label}")
                            return
                    else:
                        logging.error(f"Could not re-find node {id_attr} after expanding")
                        return
            
        except Exception as e:
            logging.error(f"Error expanding node {label}: {e}")

    # Process child nodes with improved iteration
    try:
        # Wait a bit more for children to fully load
        time.sleep(1)
        
        child_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
        
        if not child_divs:
            logging.info(f"{'  ' * depth}No child nodes found for {label} after expansion attempt")
            return
            
        # Store child information before processing
        child_info = []
        for cd in child_divs:
            child_id = cd.get_attribute("id")
            if child_id:
                try:
                    child_label_el = cd.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                    child_label = child_label_el.text.strip()
                    child_info.append((child_id, child_label))
                except:
                    child_info.append((child_id, "Unknown"))
        
        logging.info(f"{'  ' * depth}Found {len(child_info)} children for {label}: {[info[1] for info in child_info]}")
        
        # Process each child with the current context
        for child_id, child_label in child_info:
            try:
                logging.info(f"{'  ' * depth}Processing child: {child_label}")
                child_node = _refind_by_id(driver, child_id)
                if child_node:
                    # Pass the current context to children
                    scrape_brand_hierarchy(driver, child_node, base_url, brand_data, 
                                         max_depth=max_depth, depth=depth+1, 
                                         parent_context=current_context)
                else:
                    logging.warning(f"Could not find child node: {child_id} ({child_label})")
                    
            except Exception as e:
                logging.error(f"Error processing child {child_id} ({child_label}): {e}")
                continue
                
    except Exception as e:
        logging.error(f"Error processing children for {label}: {e}")

# -- Main Scraping Function --------------------------------------------------

def validate_buyers_guide_data(brand_data):
    """Validate and report on buyers guide data quality"""
    print(f"\n📊 Buyers Guide Data Quality Report")
    print("="*50)
    
    total_products = 0
    products_with_guide = 0
    products_with_empty_guide = 0
    unique_brands = set()
    unique_models = set()
    year_ranges = []
    
    for year in brand_data.get('years', []):
        for model in year.get('models', []):
            for submodel in model.get('submodels', []):
                for category in submodel.get('categories', []):
                    for subcategory in category.get('subcategories', []):
                        for product in subcategory.get('products', []):
                            total_products += 1
                            
                            buyers_guide = product.get('buyers_guide', {})
                            applicable_vehicles = buyers_guide.get('applicable_vehicles', [])
                            
                            if applicable_vehicles:
                                products_with_guide += 1
                                
                                for vehicle in applicable_vehicles:
                                    unique_brands.add(vehicle.get('brand', '').upper())
                                    unique_models.add(vehicle.get('model', '').upper())
                                    
                                    years = vehicle.get('years', '')
                                    if years:
                                        year_ranges.append(years)
                            else:
                                products_with_empty_guide += 1
    
    print(f"Total Products Analyzed: {total_products}")
    print(f"Products with Buyers Guide: {products_with_guide}")
    print(f"Products without Buyers Guide: {products_with_empty_guide}")
    
    if total_products > 0:
        coverage = (products_with_guide / total_products) * 100
        print(f"Buyers Guide Coverage: {coverage:.1f}%")
    
    print(f"Unique Vehicle Brands Found: {len(unique_brands)}")
    print(f"Unique Vehicle Models Found: {len(unique_models)}")
    
    # Show sample of brands found
    if unique_brands:
        sample_brands = sorted(list(unique_brands))[:10]
        print(f"Sample Brands: {', '.join(sample_brands)}")
    
    # Analyze year ranges
    if year_ranges:
        single_years = sum(1 for yr in year_ranges if '-' not in yr and len(yr) == 4)
        year_ranges_count = len(year_ranges) - single_years
        print(f"Single Year Entries: {single_years}")
        print(f"Year Range Entries: {year_ranges_count}")
    
    print("="*50)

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

        # Find all brand nodes (only top-level nodes)
        brand_divs = driver.find_elements(By.CSS_SELECTOR, "div.ranavnode")
        logging.info(f"Found {len(brand_divs)} total nodes on page")

        # Filter to only top-level brand nodes (no parent ranavnode)
        top_level_brands = []
        for div in brand_divs:
            try:
                # Check if this div is a direct child of the main container, not nested
                parent = div.find_element(By.XPATH, "..")
                if "ranavnode" not in parent.get_attribute("class"):
                    top_level_brands.append(div)
            except:
                top_level_brands.append(div)  # Fallback: include if we can't determine
        
        logging.info(f"Found {len(top_level_brands)} top-level brand nodes")

        # Find the specific brand
        target_brand_node = None
        for div in top_level_brands:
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
            # Try a more thorough search if not found in top-level
            logging.info("Brand not found in top-level, searching all nodes...")
            all_brand_divs = driver.find_elements(By.CSS_SELECTOR, "div.ranavnode")
            
            for div in all_brand_divs:
                try:
                    label_el = div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                    label = label_el.text.strip()
                    
                    if label.lower() == brand_name.lower():
                        target_brand_node = div
                        logging.info(f"Found target brand in full search: {label}")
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

        # Scrape the brand hierarchy - start with depth 0 (brand level)
        scrape_brand_hierarchy(driver, target_brand_node, base_url, brand_data, max_depth=max_depth)
        
        return brand_data

    except TimeoutException:
        logging.error("Timeout waiting for catalog page to load")
    except Exception as e:
        logging.error(f"Error during brand scraping: {e}")
        import traceback
        logging.error(f"Full traceback: {traceback.format_exc()}")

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

def print_hierarchy_progress(brand_data):
    """Print detailed progress of hierarchy scraping"""
    print(f"\n🔄 Hierarchy Scraping Progress for {brand_data.get('brand_name', 'Unknown')}")
    print("="*60)
    
    total_years = len(brand_data.get('years', []))
    print(f"📅 Years found: {total_years}")
    
    for year in brand_data.get('years', []):
        year_name = year.get('year', 'Unknown')
        models = year.get('models', [])
        print(f"  └── {year_name}: {len(models)} models")
        
        for model in models:
            model_name = model.get('model_name', 'Unknown')
            submodels = model.get('submodels', [])
            print(f"      └── {model_name}: {len(submodels)} submodels")
            
            for submodel in submodels:
                submodel_name = submodel.get('submodel_name', 'Unknown')
                categories = submodel.get('categories', [])
                print(f"          └── {submodel_name}: {len(categories)} categories")
                
                for category in categories:
                    category_name = category.get('category_name', 'Unknown')
                    subcategories = category.get('subcategories', [])
                    print(f"              └── {category_name}: {len(subcategories)} subcategories")
                    
                    for subcategory in subcategories:
                        subcategory_name = subcategory.get('subcategory_name', 'Unknown')
                        products = subcategory.get('products', [])
                        print(f"                  └── {subcategory_name}: {len(products)} products")
    
    print("="*60)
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
    
    total_vehicles_found = sum(
        len(product.get('buyers_guide', {}).get('applicable_vehicles', []))
        for year in brand_data.get('years', [])
        for model in year.get('models', [])
        for submodel in model.get('submodels', [])
        for category in submodel.get('categories', [])
        for subcategory in category.get('subcategories', [])
        for product in subcategory.get('products', [])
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
    print(f"Total Applicable Vehicles Found: {total_vehicles_found}")
    
    if total_products > 0:
        buyers_guide_percentage = (products_with_buyers_guide / total_products) * 100
        print(f"Buyers Guide Coverage: {buyers_guide_percentage:.1f}%")
    
    print("="*60)

def print_brand_stats(brand_data):
    """Validate and report on buyers guide data quality"""
    print(f"\n📊 Buyers Guide Data Quality Report")
    print("="*50)
    
    total_products = 0
    products_with_guide = 0
    products_with_empty_guide = 0
    unique_brands = set()
    unique_models = set()
    year_ranges = []
    
    for year in brand_data.get('years', []):
        for model in year.get('models', []):
            for submodel in model.get('submodels', []):
                for category in submodel.get('categories', []):
                    for subcategory in category.get('subcategories', []):
                        for product in subcategory.get('products', []):
                            total_products += 1
                            
                            buyers_guide = product.get('buyers_guide', {})
                            applicable_vehicles = buyers_guide.get('applicable_vehicles', [])
                            
                            if applicable_vehicles:
                                products_with_guide += 1
                                
                                for vehicle in applicable_vehicles:
                                    unique_brands.add(vehicle.get('brand', '').upper())
                                    unique_models.add(vehicle.get('model', '').upper())
                                    
                                    years = vehicle.get('years', '')
                                    if years:
                                        year_ranges.append(years)
                            else:
                                products_with_empty_guide += 1
    
    print(f"Total Products Analyzed: {total_products}")
    print(f"Products with Buyers Guide: {products_with_guide}")
    print(f"Products without Buyers Guide: {products_with_empty_guide}")
    
    if total_products > 0:
        coverage = (products_with_guide / total_products) * 100
        print(f"Buyers Guide Coverage: {coverage:.1f}%")
    
    print(f"Unique Vehicle Brands Found: {len(unique_brands)}")
    print(f"Unique Vehicle Models Found: {len(unique_models)}")
    
    # Show sample of brands found
    if unique_brands:
        sample_brands = sorted(list(unique_brands))[:10]
        print(f"Sample Brands: {', '.join(sample_brands)}")
    
    # Analyze year ranges
    if year_ranges:
        single_years = sum(1 for yr in year_ranges if '-' not in yr and len(yr) == 4)
        year_ranges_count = len(year_ranges) - single_years
        print(f"Single Year Entries: {single_years}")
        print(f"Year Range Entries: {year_ranges_count}")
    
    print("="*50)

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
        headless=False
    )

    # Set timeouts
    driver.implicitly_wait(3)
    driver.set_page_load_timeout(30)
    
    try:
        logging.info(f"Starting RockAuto brand scraper for: {BRAND_NAME}")
        print(f"🚀 Starting RockAuto brand scraper for: {BRAND_NAME}")
        print("⏳ Note: This process may take a while as it scrapes the complete brand hierarchy with buyers guide data...")
        
        # Scrape the specific brand
        brand_data = scrape_rockauto_brand(driver, base_url, BRAND_NAME, max_depth=MAX_DEPTH)
        
        if brand_data:
            # Print hierarchy progress
            print_hierarchy_progress(brand_data)
            
            # Print statistics
            print_brand_stats(brand_data)
            
            # Validate buyers guide data
            validate_buyers_guide_data(brand_data)
            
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
                    print(f"\n📋 Sample Buyers Guide Data:")
                    print("="*50)
                    for i, product in enumerate(sample_products_with_guide[:3], 1):
                        manufacturer = product.get('manufacturer', 'Unknown')
                        part_number = product.get('part_number', 'Unknown')
                        print(f"\nProduct {i}: {manufacturer} {part_number}")
                        
                        vehicles = product.get('buyers_guide', {}).get('applicable_vehicles', [])
                        print(f"  Applicable to {len(vehicles)} vehicles:")
                        
                        for vehicle in vehicles[:5]:  # Show first 5 vehicles
                            brand = vehicle.get('brand', 'Unknown')
                            model = vehicle.get('model', 'Unknown') 
                            years = vehicle.get('years', 'Unknown')
                            print(f"    - {brand} {model} ({years})")
                            
                        if len(vehicles) > 5:
                            print(f"    ... and {len(vehicles) - 5} more vehicles")
                    print("="*50)
                else:
                    print("\n⚠️ No buyers guide data was successfully extracted.")
                    print("This could indicate:")
                    print("- The popup detection selectors need adjustment")
                    print("- The website structure has changed")
                    print("- Network or timing issues")
            
        else:
            print(f"❌ No data was scraped for brand: {BRAND_NAME}")
            print("This could be due to:")
            print("- Brand name not found (check spelling/case)")
            print("- Network connectivity issues") 
            print("- Website structure changes")
            print("- Timeout issues")
            logging.warning(f"No data was scraped for brand: {BRAND_NAME}")
            
    except KeyboardInterrupt:
        print("\n⚠️ Scraping interrupted by user")
        logging.info("Scraping interrupted by user")
    except Exception as e:
        print(f"❌ Error during scraping: {e}")
        logging.error(f"Error during scraping: {e}")
        import traceback
        logging.error(f"Traceback: {traceback.format_exc()}")
    finally:
        print("🔄 Closing browser...")
        try:
            driver.quit()
        except:
            pass
        logging.info("Brand scraper finished")

if __name__ == "__main__":
    main()