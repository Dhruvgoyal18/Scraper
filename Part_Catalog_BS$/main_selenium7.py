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

def is_product_listing_page(driver):
    """Check if current page contains product listings (not catalog navigation)."""
    try:
        # Look for product listing containers
        product_containers = driver.find_elements(By.CSS_SELECTOR, "tbody[id^='listingcontainer']")
        return len(product_containers) > 0
    except:
        return False

def extract_product_info_links(driver, base_url):
    """Extract all product info links from the current product listing page."""
    product_links = []
    
    try:
        if not is_product_listing_page(driver):
            return product_links
        
        # Wait for product listings to load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "tbody[id^='listingcontainer']"))
        )
        
        # Find all "More Info" links
        info_links = driver.find_elements(By.CSS_SELECTOR, ".ra-btn-moreinfo")
        
        for link in info_links:
            try:
                href = link.get_attribute("href")
                if href:
                    # Try to get product context from the same container
                    container = link.find_element(By.XPATH, "./ancestor::tbody[contains(@id, 'listingcontainer')]")
                    
                    # Extract basic product info for context
                    manufacturer = ""
                    part_number = ""
                    try:
                        manufacturer_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-manufacturer")
                        manufacturer = manufacturer_elem.text.strip()
                    except:
                        pass
                    
                    try:
                        part_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-partnumber")
                        part_number = part_elem.text.strip()
                    except:
                        pass
                    
                    product_links.append({
                        "info_url": href,
                        "manufacturer": manufacturer,
                        "part_number": part_number,
                        "page_url": driver.current_url
                    })
                    
            except Exception as e:
                logging.error(f"Error extracting info link: {e}")
                continue
                
        logging.info(f"Found {len(product_links)} product info links on page")
        
    except Exception as e:
        logging.error(f"Error extracting product info links: {e}")
    
    return product_links

def check_for_products_at_max_depth(driver, node, base_url, max_depth, current_depth):
    """
    Check for products only when we've reached max depth by clicking the link.
    This is where products should appear after full category navigation.
    """
    product_links = []
    
    try:
        # Get the navigation link
        label_el = node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
        href = label_el.get_attribute("href")
        label = label_el.text.strip()
        
        if not href:
            return product_links
            
        logging.info(f"{'  ' * current_depth}Checking for products at max depth: {label}")
        
        # Save current URL to return to
        current_url = driver.current_url
        target_url = urljoin(base_url, href)
        
        # Navigate to the target page
        driver.get(target_url)
        time.sleep(3)  # Wait for page load
        
        # Check if this page has product listings
        if is_product_listing_page(driver):
            logging.info(f"{'  ' * current_depth}Found product listing page at max depth: {label}")
            product_links = extract_product_info_links(driver, base_url)
            
            if product_links:
                logging.info(f"{'  ' * current_depth}Collected {len(product_links)} product links from {label}")
        else:
            logging.info(f"{'  ' * current_depth}No products found at max depth for: {label}")
        
        # Return to catalog page
        driver.get(current_url)
        time.sleep(2)
        
    except Exception as e:
        logging.error(f"Error checking for products at max depth in {label}: {e}")
        try:
            # Try to return to catalog page
            driver.get(current_url)
            time.sleep(2)
        except:
            pass
    
    return product_links

# -- Recursive Scraper --------------------------------------------------------

def scrape_node(driver, node, base_url, max_depth=6, depth=0, all_product_links=None):
    """
    Recursively scrape a ranavnode and its children, collecting product info links only at max depth.
    Returns a dict: {label, url, meta, children, product_links}
    """
    if all_product_links is None:
        all_product_links = []
    
    if not node:
        return None
        
    try:
        id_attr, idx = _node_id(node)
        meta = _parse_jsn(node)
        
        label_el = node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
        label = label_el.text.strip()
        href = label_el.get_attribute("href")
        
        logging.info(f"{'  ' * depth}Processing: {label} (depth: {depth}/{max_depth})")
        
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
        "children": [],
        "product_links": []
    }

    # Check for products ONLY when we've reached the maximum depth
    if depth >= max_depth:
        logging.info(f"{'  ' * depth}Reached max depth ({max_depth}) for {label}, checking for products...")
        
        if href:
            product_links = check_for_products_at_max_depth(driver, node, base_url, max_depth, depth)
            
            if product_links:
                result["product_links"] = product_links
                all_product_links.extend(product_links)
                logging.info(f"{'  ' * depth}Collected {len(product_links)} product links from {label}")
        
        # Return early since we've reached max depth
        return result

    # Continue navigation if we haven't reached max depth yet
    # Find the child container (exists even if it has class 'ra-hide')
    try:
        child_container = node.find_element(By.CSS_SELECTOR, "div.nchildren")
    except NoSuchElementException:
        # No children container, but we haven't reached max depth
        # This might be a leaf node that should be checked for products
        if href:
            logging.info(f"{'  ' * depth}Leaf node before max depth, checking for products: {label}")
            product_links = check_for_products_at_max_depth(driver, node, base_url, max_depth, depth)
            
            if product_links:
                result["product_links"] = product_links
                all_product_links.extend(product_links)
                logging.info(f"{'  ' * depth}Collected {len(product_links)} product links from leaf node {label}")
        
        return result

    # Check if children need to be expanded
    loaded = meta.get("loaded", False)
    expanded = meta.get("expanded", False)
    
    if (not loaded) or (not expanded):
        logging.info(f"{'  ' * depth}Expanding {label}...")
        try:
            _click_toggle_and_wait(driver, node, timeout=10)
            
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
                                           max_depth=max_depth, depth=depth+1, 
                                           all_product_links=all_product_links)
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
    Products are only fetched when max_depth is reached.
    
    Args:
        driver: SeleniumBase driver instance
        base_url: Base URL for the site
        max_brands: Maximum number of brands to scrape (None for all)
        max_depth: Maximum depth to recurse (Brand -> Year -> Model -> etc.)
    
    Returns:
        Tuple of (catalog_data, all_product_links)
    """
    all_data = []
    all_product_links = []

    try:
        # Wait for page to load
        WebDriverWait(driver, 10).until(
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
                brand_data = scrape_node(driver, brand_node, base_url, 
                                       max_depth=max_depth, depth=0, 
                                       all_product_links=all_product_links)
                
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

    return all_data, all_product_links

# -- Output Functions --------------------------------------------------------

def print_catalog_tree(data, indent=0):
    """Print the catalog data in a tree format"""
    for item in data:
        prefix = "  " * indent
        print(f"{prefix}- {item['label']}")
        if item.get('url'):
            print(f"{prefix}  URL: {item['url']}")
        if item.get('product_links'):
            print(f"{prefix}  Product Links: {len(item['product_links'])}")
            for link in item['product_links'][:3]:  # Show first 3 links
                print(f"{prefix}    - {link['manufacturer']} {link['part_number']}: {link['info_url']}")
        if item.get('children'):
            print_catalog_tree(item['children'], indent + 1)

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

def save_product_links(links, filename='rockauto_product_links.json'):
    """Save product links to a separate JSON file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(links, f, indent=2, ensure_ascii=False)
        logging.info(f"Product links saved to {filename}")
        print(f"Product links saved to {filename}")
    except Exception as e:
        logging.error(f"Error saving product links: {e}")
        print(f"Error saving product links: {e}")

def get_catalog_stats(data, product_links):
    """Get statistics about the scraped catalog"""
    def count_nodes(nodes, depth=0):
        count = len(nodes)
        max_d = depth
        links_count = 0
        
        for node in nodes:
            if node.get('product_links'):
                links_count += len(node['product_links'])
            if node.get('children'):
                child_count, child_links, child_max_depth = count_nodes(node['children'], depth + 1)
                count += child_count
                links_count += child_links
                max_d = max(max_d, child_max_depth)
        return count, links_count, max_d
    
    total_nodes, embedded_links, max_depth = count_nodes(data)
    brands = len(data)
    
    return {
        'total_brands': brands,
        'total_nodes': total_nodes,
        'total_product_links': len(product_links),
        'max_depth': max_depth
    }

# -- Main Function -----------------------------------------------------------

def main():
    """Main function to run the scraper"""
    base_url = "https://www.rockauto.com"
    catalog_url = f"{base_url}/en/catalog"
    
    # Configuration
    MAX_BRANDS = 2  # Set to None to scrape all brands
    MAX_DEPTH = 6   # Brand -> Year -> Model -> SubModel -> Category -> SubCategory
    
    # Initialize driver
    driver = Driver(uc=True, headless=False)  # Set headless=True for production
    
    try:
        logging.info("Starting RockAuto catalog scraper for product info links (max depth strategy)")
        print("Starting RockAuto catalog scraper for product info links (max depth strategy)...")
        
        # Navigate to catalog page
        logging.info(f"Opening catalog page: {catalog_url}")
        driver.get(catalog_url)
        
        # Wait a moment for page to fully load
        time.sleep(5)
        
        # Scrape the catalog
        print(f"Scraping catalog (max {MAX_BRANDS or 'all'} brands, depth {MAX_DEPTH})...")
        print(f"Products will only be fetched at max depth ({MAX_DEPTH})...")
        data, all_product_links = scrape_rockauto_catalog(driver, base_url, 
                                                        max_brands=MAX_BRANDS, 
                                                        max_depth=MAX_DEPTH)
        
        if data or all_product_links:
            # Print statistics
            stats = get_catalog_stats(data, all_product_links)
            print(f"\nScraping completed!")
            print(f"- Brands scraped: {stats['total_brands']}")
            print(f"- Total nodes: {stats['total_nodes']}")
            print(f"- Product info links found: {stats['total_product_links']}")
            print(f"- Max depth: {stats['max_depth']}")
            
            # Save data
            save_catalog_data(data)
            save_product_links(all_product_links, 'rockauto_product_info_links.json')
            
            # Print a sample of the tree structure
            print(f"\nSample of scraped data:")
            print_catalog_tree(data[:1])  # Show first brand only
            
            # Print sample product links
            if all_product_links:
                print(f"\nSample product info links:")
                for link in all_product_links[:5]:
                    print(f"- {link['manufacturer']} {link['part_number']}: {link['info_url']}")
            
        else:
            print("No data was scraped")
            logging.warning("No data was scraped")
            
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