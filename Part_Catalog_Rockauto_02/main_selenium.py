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
import os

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

def _extract_id_from_url(url):
    """Extract ID from URL path for consistent identification"""
    if not url:
        return ""
    try:
        # Extract the last part of the path that might contain an ID
        parts = url.rstrip('/').split('/')
        if len(parts) > 0:
            last_part = parts[-1]
            # Look for numeric patterns in the URL
            match = re.search(r'(\d+)', last_part)
            return match.group(1) if match else last_part
    except:
        pass
    return ""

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

def save_brand_data(brand_data, brand_name):
    """Save individual brand data to a separate JSON file"""
    try:
        # Clean brand name for filename
        clean_name = re.sub(r'[^\w\s-]', '', brand_name).strip()
        clean_name = re.sub(r'[-\s]+', '_', clean_name).lower()
        filename = f'rockauto_brands_{clean_name}.json'
        
        # Create output directory if it doesn't exist
        os.makedirs('rockauto_data', exist_ok=True)
        filepath = os.path.join('rockauto_data', filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(brand_data, f, indent=2, ensure_ascii=False)
        
        logging.info(f"Brand data saved to {filepath}")
        print(f"Brand data saved to {filepath}")
        
    except Exception as e:
        logging.error(f"Error saving brand data for {brand_name}: {e}")
        print(f"Error saving brand data for {brand_name}: {e}")

def scrape_products(driver, subcategory_node, base_url):
    """Scrape products from a subcategory page"""
    products = []
    
    try:
        # Get subcategory URL and navigate to it
        label_el = subcategory_node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
        href = label_el.get_attribute("href")
        subcategory_url = urljoin(base_url, href) if href else None
        
        if not subcategory_url:
            return products
            
        logging.info(f"Navigating to subcategory page: {subcategory_url}")
        driver.get(subcategory_url)
        
        # Wait for products to load
        WebDriverWait(driver, 10).until(
            EC.any_of(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".listingproduct")),
                EC.presence_of_element_located((By.CSS_SELECTOR, ".productlisting")),
                EC.presence_of_element_located((By.CSS_SELECTOR, "[class*='product']"))
            )
        )
        
        # Try different selectors for product listings
        product_selectors = [
            ".listingproduct",
            ".productlisting", 
            "[class*='product'][class*='listing']",
            "tr[class*='product']",
            ".part"
        ]
        
        product_elements = []
        for selector in product_selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    product_elements = elements
                    logging.info(f"Found {len(elements)} products using selector: {selector}")
                    break
            except:
                continue
        
        # Extract product information
        for i, product_elem in enumerate(product_elements[:50]):  # Limit to 50 products per subcategory
            try:
                product_data = {
                    "product_id": "",
                    "product_name": "",
                    "product_url": "",
                    "price": "",
                    "description": "",
                    "availability": "",
                    "manufacturer": "",
                    "part_number": "",
                    "buyers_guide": {
                        "applicable_vehicles": []
                    }
                }
                
                # Extract product name and URL
                try:
                    name_link = product_elem.find_element(By.CSS_SELECTOR, "a")
                    product_data["product_name"] = name_link.text.strip()
                    product_href = name_link.get_attribute("href")
                    product_data["product_url"] = urljoin(base_url, product_href) if product_href else ""
                    product_data["product_id"] = _extract_id_from_url(product_data["product_url"])
                except:
                    product_data["product_name"] = f"Product {i+1}"
                    product_data["product_id"] = str(i+1)
                
                # Extract price
                try:
                    price_elem = product_elem.find_element(By.CSS_SELECTOR, "[class*='price'], .price, [data-price]")
                    product_data["price"] = price_elem.text.strip()
                except:
                    pass
                
                # Extract manufacturer/brand
                try:
                    brand_elem = product_elem.find_element(By.CSS_SELECTOR, "[class*='brand'], .brand, [class*='manufacturer']")
                    product_data["manufacturer"] = brand_elem.text.strip()
                except:
                    pass
                
                # Extract part number
                try:
                    part_elem = product_elem.find_element(By.CSS_SELECTOR, "[class*='part'], .partnum, [class*='sku']")
                    product_data["part_number"] = part_elem.text.strip()
                except:
                    pass
                
                # Extract availability
                try:
                    avail_elem = product_elem.find_element(By.CSS_SELECTOR, "[class*='stock'], [class*='availability'], .availability")
                    product_data["availability"] = avail_elem.text.strip()
                except:
                    pass
                
                # Extract description
                try:
                    desc_elem = product_elem.find_element(By.CSS_SELECTOR, "[class*='description'], .description, [class*='detail']")
                    product_data["description"] = desc_elem.text.strip()
                except:
                    pass
                
                products.append(product_data)
                
            except Exception as e:
                logging.warning(f"Error extracting product {i+1}: {e}")
                continue
                
    except TimeoutException:
        logging.warning("Timeout waiting for products page to load")
    except Exception as e:
        logging.error(f"Error scraping products: {e}")
    
    return products

def scrape_subcategories(driver, category_node, base_url):
    """Scrape subcategories from a category node"""
    subcategories = []
    
    try:
        id_attr, idx = _node_id(category_node)
        meta = _parse_jsn(category_node)
        
        # Check if subcategories need to be expanded
        loaded = meta.get("loaded", False)
        expanded = meta.get("expanded", False)
        
        if (not loaded) or (not expanded):
            try:
                _click_toggle_and_wait(driver, category_node, timeout=15)
                if id_attr:
                    category_node = _refind_by_id(driver, id_attr)
                    if not category_node:
                        return subcategories
            except Exception as e:
                logging.error(f"Error expanding category: {e}")
                return subcategories
        
        # Find subcategory nodes
        try:
            child_container = category_node.find_element(By.CSS_SELECTOR, "div.nchildren")
            subcategory_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
            
            for subcat_div in subcategory_divs:
                try:
                    label_el = subcat_div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                    subcategory_name = label_el.text.strip()
                    href = label_el.get_attribute("href")
                    subcategory_url = urljoin(base_url, href) if href else ""
                    
                    subcategory_data = {
                        "subcategory_id": _extract_id_from_url(subcategory_url),
                        "subcategory_name": subcategory_name,
                        "subcategory_url": subcategory_url,
                        "products": []
                    }
                    
                    # Scrape products for this subcategory
                    logging.info(f"Scraping products for subcategory: {subcategory_name}")
                    products = scrape_products(driver, subcat_div, base_url)
                    subcategory_data["products"] = products
                    
                    subcategories.append(subcategory_data)
                    logging.info(f"Found {len(products)} products in subcategory: {subcategory_name}")
                    
                except Exception as e:
                    logging.warning(f"Error processing subcategory: {e}")
                    continue
                    
        except NoSuchElementException:
            # No subcategories, this category might be a leaf with direct products
            logging.info("No subcategories found, checking for direct products")
            
    except Exception as e:
        logging.error(f"Error scraping subcategories: {e}")
    
    return subcategories

def scrape_categories(driver, submodel_node, base_url):
    """Scrape categories from a submodel node"""
    categories = []
    
    try:
        id_attr, idx = _node_id(submodel_node)
        meta = _parse_jsn(submodel_node)
        
        # Check if categories need to be expanded
        loaded = meta.get("loaded", False)
        expanded = meta.get("expanded", False)
        
        if (not loaded) or (not expanded):
            try:
                _click_toggle_and_wait(driver, submodel_node, timeout=15)
                if id_attr:
                    submodel_node = _refind_by_id(driver, id_attr)
                    if not submodel_node:
                        return categories
            except Exception as e:
                logging.error(f"Error expanding submodel: {e}")
                return categories
        
        # Find category nodes
        try:
            child_container = submodel_node.find_element(By.CSS_SELECTOR, "div.nchildren")
            category_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
            
            for cat_div in category_divs:
                try:
                    label_el = cat_div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                    category_name = label_el.text.strip()
                    href = label_el.get_attribute("href")
                    category_url = urljoin(base_url, href) if href else ""
                    
                    category_data = {
                        "category_id": _extract_id_from_url(category_url),
                        "category_name": category_name,
                        "category_url": category_url,
                        "subcategories": []
                    }
                    
                    # Scrape subcategories for this category
                    logging.info(f"Scraping subcategories for category: {category_name}")
                    subcategories = scrape_subcategories(driver, cat_div, base_url)
                    category_data["subcategories"] = subcategories
                    
                    categories.append(category_data)
                    logging.info(f"Found {len(subcategories)} subcategories in category: {category_name}")
                    
                except Exception as e:
                    logging.warning(f"Error processing category: {e}")
                    continue
                    
        except NoSuchElementException:
            logging.info("No categories found")
            
    except Exception as e:
        logging.error(f"Error scraping categories: {e}")
    
    return categories

def scrape_submodels(driver, model_node, base_url):
    """Scrape submodels from a model node"""
    submodels = []
    
    try:
        id_attr, idx = _node_id(model_node)
        meta = _parse_jsn(model_node)
        
        # Check if submodels need to be expanded
        loaded = meta.get("loaded", False)
        expanded = meta.get("expanded", False)
        
        if (not loaded) or (not expanded):
            try:
                _click_toggle_and_wait(driver, model_node, timeout=15)
                if id_attr:
                    model_node = _refind_by_id(driver, id_attr)
                    if not model_node:
                        return submodels
            except Exception as e:
                logging.error(f"Error expanding model: {e}")
                return submodels
        
        # Find submodel nodes
        try:
            child_container = model_node.find_element(By.CSS_SELECTOR, "div.nchildren")
            submodel_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
            
            for submodel_div in submodel_divs:
                try:
                    label_el = submodel_div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                    submodel_name = label_el.text.strip()
                    href = label_el.get_attribute("href")
                    submodel_url = urljoin(base_url, href) if href else ""
                    
                    submodel_data = {
                        "submodel_id": _extract_id_from_url(submodel_url),
                        "submodel_name": submodel_name,
                        "submodel_url": submodel_url,
                        "categories": []
                    }
                    
                    # Scrape categories for this submodel
                    logging.info(f"Scraping categories for submodel: {submodel_name}")
                    categories = scrape_categories(driver, submodel_div, base_url)
                    submodel_data["categories"] = categories
                    
                    submodels.append(submodel_data)
                    logging.info(f"Found {len(categories)} categories in submodel: {submodel_name}")
                    
                except Exception as e:
                    logging.warning(f"Error processing submodel: {e}")
                    continue
                    
        except NoSuchElementException:
            logging.info("No submodels found")
            
    except Exception as e:
        logging.error(f"Error scraping submodels: {e}")
    
    return submodels

def scrape_models(driver, year_node, base_url):
    """Scrape models from a year node"""
    models = []
    
    try:
        id_attr, idx = _node_id(year_node)
        meta = _parse_jsn(year_node)
        
        # Check if models need to be expanded
        loaded = meta.get("loaded", False)
        expanded = meta.get("expanded", False)
        
        if (not loaded) or (not expanded):
            try:
                _click_toggle_and_wait(driver, year_node, timeout=15)
                if id_attr:
                    year_node = _refind_by_id(driver, id_attr)
                    if not year_node:
                        return models
            except Exception as e:
                logging.error(f"Error expanding year: {e}")
                return models
        
        # Find model nodes
        try:
            child_container = year_node.find_element(By.CSS_SELECTOR, "div.nchildren")
            model_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
            
            for model_div in model_divs:
                try:
                    label_el = model_div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                    model_name = label_el.text.strip()
                    href = label_el.get_attribute("href")
                    model_url = urljoin(base_url, href) if href else ""
                    
                    model_data = {
                        "model_id": _extract_id_from_url(model_url),
                        "model_name": model_name,
                        "model_url": model_url,
                        "submodels": []
                    }
                    
                    # Scrape submodels for this model
                    logging.info(f"Scraping submodels for model: {model_name}")
                    submodels = scrape_submodels(driver, model_div, base_url)
                    model_data["submodels"] = submodels
                    
                    models.append(model_data)
                    logging.info(f"Found {len(submodels)} submodels in model: {model_name}")
                    
                except Exception as e:
                    logging.warning(f"Error processing model: {e}")
                    continue
                    
        except NoSuchElementException:
            logging.info("No models found")
            
    except Exception as e:
        logging.error(f"Error scraping models: {e}")
    
    return models

def scrape_years(driver, brand_node, base_url, brand_data):
    """Scrape years from a brand node and update brand_data incrementally"""
    try:
        id_attr, idx = _node_id(brand_node)
        meta = _parse_jsn(brand_node)
        
        # Check if years need to be expanded
        loaded = meta.get("loaded", False)
        expanded = meta.get("expanded", False)
        
        if (not loaded) or (not expanded):
            try:
                _click_toggle_and_wait(driver, brand_node, timeout=15)
                if id_attr:
                    brand_node = _refind_by_id(driver, id_attr)
                    if not brand_node:
                        return
            except Exception as e:
                logging.error(f"Error expanding brand: {e}")
                return
        
        # Find year nodes
        try:
            child_container = brand_node.find_element(By.CSS_SELECTOR, "div.nchildren")
            year_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
            
            for i, year_div in enumerate(year_divs):
                try:
                    label_el = year_div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                    year_name = label_el.text.strip()
                    href = label_el.get_attribute("href")
                    year_url = urljoin(base_url, href) if href else ""
                    
                    year_data = {
                        "year_id": _extract_id_from_url(year_url),
                        "year": year_name,
                        "year_url": year_url,
                        "models": []
                    }
                    
                    # Scrape models for this year
                    logging.info(f"Scraping models for year: {year_name}")
                    models = scrape_models(driver, year_div, base_url)
                    year_data["models"] = models
                    
                    # Add year to brand data
                    brand_data["years"].append(year_data)
                    logging.info(f"Found {len(models)} models in year: {year_name}")
                    
                    # Save updated brand data after each year
                    save_brand_data(brand_data, brand_data["brand_name"])
                    print(f"Updated data for {brand_data['brand_name']} - Year {year_name} ({i+1}/{len(year_divs)})")
                    
                except Exception as e:
                    logging.warning(f"Error processing year: {e}")
                    continue
                    
        except NoSuchElementException:
            logging.info("No years found")
            
    except Exception as e:
        logging.error(f"Error scraping years: {e}")

def scrape_rockauto_catalog(driver, base_url, max_brands=None):
    """
    Scrape the RockAuto catalog and save data incrementally by brand.
    """
    
    try:
        # Wait for page to load
        WebDriverWait(driver, 15).until(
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
                
                # Get brand information
                label_el = brand_node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                brand_name = label_el.text.strip()
                href = label_el.get_attribute("href")
                brand_url = urljoin(base_url, href) if href else ""
                
                # Initialize brand data structure
                brand_data = {
                    "id": str(i),
                    "brand_name": brand_name,
                    "brand_url": brand_url,
                    "years": []
                }
                
                print(f"Starting scrape for brand: {brand_name}")
                logging.info(f"Starting scrape for brand: {brand_name}")
                
                # Scrape years for this brand (this will update brand_data incrementally)
                scrape_years(driver, brand_node, base_url, brand_data)
                
                # Final save for the complete brand
                save_brand_data(brand_data, brand_name)
                print(f"Completed scraping brand: {brand_name}")
                logging.info(f"Successfully completed brand: {brand_name}")
                    
            except Exception as e:
                logging.error(f"Error processing brand {i}: {e}")
                print(f"Error processing brand {i}: {e}")
                continue

    except TimeoutException:
        logging.error("Timeout waiting for catalog page to load")
    except Exception as e:
        logging.error(f"Error during catalog scraping: {e}")

# -- Main Function -----------------------------------------------------------

def main():
    """Main function to run the scraper"""
    base_url = "https://www.rockauto.com"
    catalog_url = f"{base_url}/en/catalog"
    
    # Configuration
    MAX_BRANDS = 2  # Set to None to scrape all brands
    
    # Initialize driver
    driver = Driver(uc=True, headless=False)  # Set headless=True for production
    
    try:
        logging.info("Starting RockAuto catalog scraper")
        print("Starting RockAuto catalog scraper...")
        
        # Navigate to catalog page
        logging.info(f"Opening catalog page: {catalog_url}")
        driver.get(catalog_url)
        
        # Wait a moment for page to fully load
        time.sleep(5)
        
        # Scrape the catalog
        print(f"Scraping catalog (max {MAX_BRANDS or 'all'} brands)...")
        scrape_rockauto_catalog(driver, base_url, max_brands=MAX_BRANDS)
        
        print(f"\nScraping completed! Check the 'rockauto_data' directory for individual brand files.")
            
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