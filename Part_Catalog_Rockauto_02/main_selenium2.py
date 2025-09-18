from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, StaleElementReferenceException
from urllib.parse import urljoin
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

# -- Product Listing Scraper --------------------------------------------------------

def scrape_product_listings(driver, base_url):
    """
    Scrape product listings from a RockAuto product page.
    Returns a list of product dictionaries.
    """
    products = []
    
    try:
        # Wait for product listings to load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "tbody[id^='listingcontainer']"))
        )
        logging.info("Product listings page loaded successfully")
        
        # Find all product containers
        product_containers = driver.find_elements(By.CSS_SELECTOR, "tbody[id^='listingcontainer']")
        logging.info(f"Found {len(product_containers)} product listings")
        
        for container in product_containers:
            try:
                product_data = extract_product_data(container, base_url)
                if product_data:
                    products.append(product_data)
                    logging.info(f"Scraped product: {product_data.get('manufacturer', '')} {product_data.get('part_number', '')}")
            except Exception as e:
                logging.error(f"Error scraping product container: {e}")
                continue
                
    except TimeoutException:
        logging.error("Timeout waiting for product listings to load")
    except Exception as e:
        logging.error(f"Error during product scraping: {e}")
    
    return products

def extract_product_data(container, base_url):
    """
    Extract product data from a single product container (tbody element).
    """
    product_data = {}
    
    try:
        # Extract manufacturer and part number
        manufacturer_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-manufacturer")
        product_data['manufacturer'] = manufacturer_elem.text.strip()
        
        part_number_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-partnumber")
        product_data['part_number'] = part_number_elem.text.strip()
        
        # Extract product description/type
        try:
            desc_elem = container.find_element(By.CSS_SELECTOR, ".span-link-underline-remover")
            product_data['description'] = desc_elem.text.strip()
        except NoSuchElementException:
            product_data['description'] = ""
        
        # Extract price
        try:
            price_elem = container.find_element(By.CSS_SELECTOR, "#dprice\\[\\d+\\]\\[v\\]")
            product_data['price'] = price_elem.text.strip()
        except NoSuchElementException:
            product_data['price'] = ""
        
        # Extract application info (Front, Rear, etc.)
        try:
            app_elem = container.find_element(By.CSS_SELECTOR, ".listing-footnote-text")
            product_data['application'] = app_elem.text.strip()
        except NoSuchElementException:
            product_data['application'] = ""
        
        # Extract more info link
        try:
            info_link_elem = container.find_element(By.CSS_SELECTOR, ".ra-btn-moreinfo")
            info_href = info_link_elem.get_attribute("href")
            product_data['info_url'] = urljoin(base_url, info_href) if info_href else ""
        except NoSuchElementException:
            product_data['info_url'] = ""
        
        # Extract image URL
        try:
            image_elem = container.find_element(By.CSS_SELECTOR, ".listing-inline-image")
            image_src = image_elem.get_attribute("src")
            product_data['image_url'] = urljoin(base_url, image_src) if image_src else ""
        except NoSuchElementException:
            product_data['image_url'] = ""
        
        # Extract core price (if available)
        try:
            core_elem = container.find_element(By.CSS_SELECTOR, "#dcore\\[\\d+\\]\\[v\\]")
            product_data['core_price'] = core_elem.text.strip()
        except NoSuchElementException:
            product_data['core_price'] = "$0.00"
        
        # Extract pack size
        try:
            pack_elem = container.find_element(By.CSS_SELECTOR, ".pack_size_box .text")
            product_data['pack_size'] = pack_elem.text.strip()
        except NoSuchElementException:
            product_data['pack_size'] = "x1"
        
        # Extract total price (if different from unit price)
        try:
            total_elem = container.find_element(By.CSS_SELECTOR, "#dtotal\\[\\d+\\]\\[v\\]")
            product_data['total_price'] = total_elem.text.strip()
        except NoSuchElementException:
            product_data['total_price'] = product_data.get('price', '')
        
        # Extract alternate/OE part numbers
        try:
            alt_parts_elem = container.find_element(By.CSS_SELECTOR, "span[title*='Alternate/ OE Part Numbers']")
            product_data['alternate_parts'] = alt_parts_elem.get_attribute('title').replace('Replaces these Alternate/ OE Part Numbers', '').strip()
        except NoSuchElementException:
            product_data['alternate_parts'] = ""
        
        # Extract hidden JSON data for additional info
        try:
            essential_data_elem = container.find_element(By.CSS_SELECTOR, "input[id^='listing_data_essential']")
            essential_data = json.loads(essential_data_elem.get_attribute('value'))
            product_data['part_key'] = essential_data.get('partkey', '')
            product_data['car_code'] = essential_data.get('carcode', '')
            product_data['part_type'] = essential_data.get('parttype', '')
        except (NoSuchElementException, json.JSONDecodeError):
            pass
        
        # Extract supplemental data
        try:
            supp_data_elem = container.find_element(By.CSS_SELECTOR, "input[id^='listing_data_supplemental']")
            supp_data = json.loads(supp_data_elem.get_attribute('value'))
            product_data['catalog_name'] = supp_data.get('catalogname', '')
            product_data['belongs_to_listing'] = supp_data.get('belongstolisting', '')
        except (NoSuchElementException, json.JSONDecodeError):
            pass
        
    except Exception as e:
        logging.error(f"Error extracting product data: {e}")
        return None
    
    return product_data

# -- Recursive Catalog Scraper (Original) --------------------------------------------------------

def scrape_node(driver, node, base_url, max_depth=6, depth=0):
    """
    Recursively scrape a ranavnode and its children.
    Returns a dict: {label, url, meta, children}
    """
    if not node:
        return None
        
    try:
        id_attr, idx = _node_id(node)
        meta = _parse_jsn(node)
        
        label_el = node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
        label = label_el.text.strip()
        href = label_el.get_attribute("href")
        
        logging.info(f"{'  ' * depth}Processing: {label} (depth: {depth})")
        
    except NoSuchElementException as e:
        logging.warning(f"Missing required elements in node: {e}")
        return None
    except StaleElementReferenceException:
        logging.warning("Stale element reference, skipping node")
        return None

    result = {
        "label": label,
        "url": urljoin(base_url, href) if href else None,
        "meta": meta,
        "children": []
    }

    # Stop if depth limit reached
    if depth >= max_depth:
        logging.info(f"{'  ' * depth}Max depth reached for {label}")
        return result

    # Find the child container (exists even if it has class 'ra-hide')
    try:
        child_container = node.find_element(By.CSS_SELECTOR, "div.nchildren")
    except NoSuchElementException:
        # No children container, this is a leaf node
        return result

    # Check if children need to be expanded
    loaded = meta.get("loaded", False)
    expanded = meta.get("expanded", False)
    
    if (not loaded) or (not expanded):
        logging.info(f"{'  ' * depth}Expanding {label}...")
        try:
            _click_toggle_and_wait(driver, node, timeout=5)
            
            # Re-find node and update meta after expanding
            if id_attr:
                node = _refind_by_id(driver, id_attr)
                if node:
                    meta = _parse_jsn(node)
                    result["meta"] = meta
                    child_container = node.find_element(By.CSS_SELECTOR, "div.nchildren")
                else:
                    logging.error(f"Could not re-find node {id_attr} after expanding")
                    return result
            
        except TimeoutException:
            logging.warning(f"Timeout while expanding node {id_attr} / {label}")
            return result
        except Exception as e:
            logging.error(f"Error expanding node {label}: {e}")
            return result

    # Gather child ranavnodes
    try:
        child_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
        child_ids = [cd.get_attribute("id") for cd in child_divs if cd.get_attribute("id")]
        
        logging.info(f"{'  ' * depth}Found {len(child_ids)} children for {label}")
        
        for child_id in child_ids:
            try:
                child_node = _refind_by_id(driver, child_id)
                if child_node:
                    child_data = scrape_node(driver, child_node, base_url, 
                                           max_depth=max_depth, depth=depth+1)
                    if child_data:
                        result["children"].append(child_data)
                else:
                    logging.warning(f"Could not find child node: {child_id}")
                    
            except Exception as e:
                logging.error(f"Error processing child {child_id}: {e}")
                continue
                
    except Exception as e:
        logging.error(f"Error gathering children for {label}: {e}")

    return result

# -- Main Scraping Function --------------------------------------------------

def scrape_rockauto_catalog(driver, base_url, max_brands=None, max_depth=6):
    """
    Scrape the RockAuto catalog starting from the main catalog page.
    
    Args:
        driver: SeleniumBase driver instance
        base_url: Base URL for the site
        max_brands: Maximum number of brands to scrape (None for all)
        max_depth: Maximum depth to recurse (Brand -> Year -> Model -> etc.)
    
    Returns:
        List of brand data dictionaries
    """
    all_data = []

    try:
        # Wait for page to load
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ranavouter"))
        )
        logging.info("Catalog page loaded successfully")

        # Find all brand nodes
        brand_divs = driver.find_elements(By.CSS_SELECTOR, "div.ranavnode")
        logging.info(f"Found {len(brand_divs)} total nodes on page")

        # Filter for actual brand nodes (top-level nodes)
        brand_nodes = []
        for div in brand_divs:
            try:
                # Check if this is a top-level brand node by looking for brand-like structure
                label_el = div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                parent_div = div.find_element(By.XPATH, "./parent::*")
                
                # Top-level brands should be direct children of the main container
                if "navchildren" not in parent_div.get_attribute("class"):
                    brand_nodes.append(div)
            except NoSuchElementException:
                continue

        logging.info(f"Identified {len(brand_nodes)} brand nodes")

        # Limit brands if specified
        if max_brands:
            brand_nodes = brand_nodes[:max_brands]
            logging.info(f"Limited to {max_brands} brands")

        # Process each brand
        for i, brand_node in enumerate(brand_nodes, 1):
            try:
                logging.info(f"Processing brand {i}/{len(brand_nodes)}")
                brand_data = scrape_node(driver, brand_node, base_url, max_depth=max_depth)
                
                if brand_data:
                    all_data.append(brand_data)
                    logging.info(f"Successfully scraped brand: {brand_data['label']}")
                else:
                    logging.warning(f"Failed to scrape brand {i}")
                    
            except Exception as e:
                logging.error(f"Error processing brand {i}: {e}")
                continue

    except TimeoutException:
        logging.error("Timeout waiting for catalog page to load")
    except Exception as e:
        logging.error(f"Error during catalog scraping: {e}")

    return all_data

# -- Output Functions --------------------------------------------------------

def print_catalog_tree(data, indent=0):
    """Print the catalog data in a tree format"""
    for item in data:
        prefix = "  " * indent
        print(f"{prefix}- {item['label']}")
        if item.get('url'):
            print(f"{prefix}  URL: {item['url']}")
        if item.get('children'):
            print_catalog_tree(item['children'], indent + 1)

def print_products(products):
    """Print product data in a readable format"""
    print(f"\n{'='*80}")
    print(f"PRODUCT LISTINGS ({len(products)} products found)")
    print(f"{'='*80}")
    
    for i, product in enumerate(products, 1):
        print(f"\nProduct {i}:")
        print(f"  Manufacturer: {product.get('manufacturer', 'N/A')}")
        print(f"  Part Number: {product.get('part_number', 'N/A')}")
        print(f"  Description: {product.get('description', 'N/A')}")
        print(f"  Application: {product.get('application', 'N/A')}")
        print(f"  Price: {product.get('price', 'N/A')}")
        print(f"  Core Price: {product.get('core_price', 'N/A')}")
        print(f"  Pack Size: {product.get('pack_size', 'N/A')}")
        print(f"  Total Price: {product.get('total_price', 'N/A')}")
        print(f"  Info URL: {product.get('info_url', 'N/A')}")
        print(f"  Image URL: {product.get('image_url', 'N/A')}")
        if product.get('alternate_parts'):
            print(f"  Alternate Parts: {product.get('alternate_parts', 'N/A')}")
        print(f"  Part Key: {product.get('part_key', 'N/A')}")
        print(f"  Car Code: {product.get('car_code', 'N/A')}")
        print("-" * 60)

def save_catalog_data(data, filename='rockauto_catalog.json'):
    """Save catalog data to JSON file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logging.info(f"Catalog data saved to {filename}")
        print(f"Data saved to {filename}")
    except Exception as e:
        logging.error(f"Error saving data: {e}")
        print(f"Error saving data: {e}")

def save_products_data(products, filename='rockauto_products.json'):
    """Save products data to JSON file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(products, f, indent=2, ensure_ascii=False)
        logging.info(f"Products data saved to {filename}")
        print(f"Products data saved to {filename}")
    except Exception as e:
        logging.error(f"Error saving products data: {e}")
        print(f"Error saving products data: {e}")

def get_catalog_stats(data):
    """Get statistics about the scraped catalog"""
    def count_nodes(nodes, depth=0):
        count = len(nodes)
        max_d = depth
        for node in nodes:
            if node.get('children'):
                child_count, child_max_depth = count_nodes(node['children'], depth + 1)
                count += child_count
                max_d = max(max_d, child_max_depth)
        return count, max_d
    
    total_nodes, max_depth = count_nodes(data)
    brands = len(data)
    
    return {
        'total_brands': brands,
        'total_nodes': total_nodes,
        'max_depth': max_depth
    }

# -- Main Function -----------------------------------------------------------

def main():
    """Main function to run the scraper"""
    base_url = "https://www.rockauto.com"
    
    # Configuration
    SCRAPE_TYPE = "products"  # Change to "catalog" to scrape the catalog tree
    
    # For catalog scraping
    catalog_url = f"{base_url}/en/catalog"
    MAX_BRANDS = 2  # Set to None to scrape all brands
    MAX_DEPTH = 6   # Brand -> Year -> Model -> SubModel -> Category -> SubCategory
    
    # For product scraping - use a specific product page URL
    # Example: brake pads for 1969 Abarth 1000
    product_url = "https://www.rockauto.com/en/catalog/abarth,1969,1000,982cc+l4,1438885,brake+%26+wheel+hub,brake+pad,1684"
    
    # Initialize driver
    driver = Driver(uc=True, headless=False)  # Set headless=True for production
    
    try:
        logging.info("Starting RockAuto scraper")
        print("Starting RockAuto scraper...")
        
        if SCRAPE_TYPE == "products":
            # Scrape product listings
            print("Scraping product listings...")
            logging.info(f"Opening product page: {product_url}")
            driver.get(product_url)
            
            # Wait for page to load
            time.sleep(5)
            
            # Scrape products
            products = scrape_product_listings(driver, base_url)
            
            if products:
                print_products(products)
                save_products_data(products)
            else:
                print("No products were scraped")
                logging.warning("No products were scraped")
        
        elif SCRAPE_TYPE == "catalog":
            # Scrape catalog tree
            print(f"Scraping catalog tree (max {MAX_BRANDS or 'all'} brands, depth {MAX_DEPTH})...")
            logging.info(f"Opening catalog page: {catalog_url}")
            driver.get(catalog_url)
            
            # Wait for page to load
            time.sleep(5)
            
            # Scrape the catalog
            data = scrape_rockauto_catalog(driver, base_url, 
                                         max_brands=MAX_BRANDS, 
                                         max_depth=MAX_DEPTH)
            
            if data:
                # Print statistics
                stats = get_catalog_stats(data)
                print(f"\nCatalog scraping completed!")
                print(f"- Brands scraped: {stats['total_brands']}")
                print(f"- Total nodes: {stats['total_nodes']}")
                print(f"- Max depth: {stats['max_depth']}")
                
                # Save data
                save_catalog_data(data)
                
                # Print a sample of the tree structure
                print(f"\nSample of scraped data:")
                print_catalog_tree(data[:1])  # Show first brand only
                
            else:
                print("No catalog data was scraped")
                logging.warning("No catalog data was scraped")
            
    except KeyboardInterrupt:
        print("\nScraping interrupted by user")
        logging.info("Scraping interrupted by user")
    except Exception as e:
        print(f"Error during scraping: {e}")
        logging.error(f"Error during scraping: {e}")
    finally:
        print("Closing browser...")
        driver.quit()
        logging.info("Scraper finished")

if __name__ == "__main__":
    main()