from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from urllib.parse import urljoin
import logging
import json
import os
import uuid

# Configure logging
logging.basicConfig(
    filename='scraper_no_db.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def generate_id():
    """Generate a unique ID for each item"""
    return str(uuid.uuid4())

def save_data_to_json(data, filename='rockauto_partcatalog.json'):
    """Save data to JSON file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        logging.info(f"Data saved to {filename}")
        print(f"✓ Data saved to {filename}")
    except Exception as e:
        logging.error(f"Error saving data to JSON: {e}")
        print(f"✗ Error saving data: {e}")

def load_existing_data(filename='rockauto_partcatalog.json'):
    """Load existing data from JSON file if it exists"""
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logging.warning(f"Error loading existing data: {e}")
    return []

def wait_for_content_load(driver, timeout=10):
    """Wait for dynamic content to load after clicking toggle"""
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "table.tbl, div.ranavouter"))
        )
        # Additional wait for content to stabilize
        WebDriverWait(driver, 3).until(
            lambda d: d.execute_script("return jQuery.active == 0") if d.execute_script("return typeof jQuery !== 'undefined'") else True
        )
    except TimeoutException:
        logging.warning("Timeout waiting for content to load")
    except Exception as e:
        logging.warning(f"Error waiting for content: {e}")

def click_toggle_and_wait(element, context_name, driver):
    """Click toggle icon and wait for content to load"""
    try:
        # Look for toggle icon
        toggle_selectors = [
            'td.ncollapsedicon a',
            'a[onclick*="toggle"]',
            '.toggle-icon',
            'td.ncollapsedicon'
        ]
        
        toggle_clicked = False
        for selector in toggle_selectors:
            try:
                toggle_icon = element.find_element(By.CSS_SELECTOR, selector)
                driver.execute_script("arguments[0].click();", toggle_icon)
                logging.info(f"Clicked toggle for: {context_name}")
                wait_for_content_load(driver)
                toggle_clicked = True
                break
            except NoSuchElementException:
                continue
        
        if not toggle_clicked:
            logging.warning(f"No toggle found for: {context_name}")
            return False
            
        return True
    except Exception as e:
        logging.warning(f"Error clicking toggle for {context_name}: {e}")
        return False

def get_nested_elements(parent_element, driver, level_name):
    """Get nested elements within a parent context"""
    try:
        # Wait a bit for content to load after toggle
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ranavouter, table.tbl"))
        )
        
        # Multiple strategies to find nested elements
        nested_elements = []
        
        # Strategy 1: Look for sibling divs
        try:
            siblings = parent_element.find_elements(
                By.XPATH, 
                './/following-sibling::div[contains(@class, "ranavouter")]'
            )
            nested_elements.extend(siblings)
        except:
            pass
        
        # Strategy 2: Look for nested divs within current element
        try:
            nested = parent_element.find_elements(
                By.XPATH,
                './/div[contains(@class, "ranavouter")]'
            )
            nested_elements.extend(nested)
        except:
            pass
        
        # Strategy 3: Look for table rows if it's a table structure
        try:
            rows = parent_element.find_elements(
                By.XPATH,
                './/table[@class="tbl"]//tr[td[@class="nlabel"]]'
            )
            nested_elements.extend(rows)
        except:
            pass
        
        # Remove duplicates
        unique_elements = []
        for elem in nested_elements:
            if elem not in unique_elements:
                unique_elements.append(elem)
        
        logging.info(f"Found {len(unique_elements)} nested elements for {level_name}")
        return unique_elements
        
    except Exception as e:
        logging.warning(f"Error getting nested elements for {level_name}: {e}")
        return []

def scrape_products(subcategory_element, base_url, driver):
    """Scrape products for a given subcategory"""
    products = []
    
    try:
        subcategory_link = subcategory_element.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
        subcategory_name = subcategory_link.text.strip()
        subcategory_url = urljoin(base_url, subcategory_link.get_attribute("href"))
        
        # Navigate to subcategory page to get products
        current_url = driver.current_url
        driver.get(subcategory_url)
        
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "body"))
            )
            
            # Look for product listings (this would need to be customized based on actual product page structure)
            product_elements = driver.find_elements(By.CSS_SELECTOR, ".product-item, .part-item, tr[data-part]")
            
            for prod_elem in product_elements:
                try:
                    # Extract product details (customize selectors based on actual page structure)
                    product_name = ""
                    product_url = ""
                    price = ""
                    description = ""
                    availability = ""
                    manufacturer = ""
                    part_number = ""
                    
                    # Try to extract product information
                    try:
                        product_name = prod_elem.find_element(By.CSS_SELECTOR, ".product-name, .part-name").text.strip()
                    except:
                        pass
                    
                    try:
                        product_link = prod_elem.find_element(By.CSS_SELECTOR, "a")
                        product_url = urljoin(base_url, product_link.get_attribute("href"))
                    except:
                        pass
                    
                    if product_name:  # Only add if we have at least a name
                        products.append({
                            "product_id": generate_id(),
                            "product_name": product_name,
                            "product_url": product_url,
                            "price": price,
                            "description": description,
                            "availability": availability,
                            "manufacturer": manufacturer,
                            "part_number": part_number,
                            "buyers_guide": {
                                "applicable_vehicles": []
                            }
                        })
                        
                except Exception as e:
                    logging.warning(f"Error extracting product: {e}")
                    continue
                    
        except TimeoutException:
            logging.warning(f"Timeout loading subcategory page: {subcategory_url}")
        
        # Navigate back
        driver.get(current_url)
        wait_for_content_load(driver)
            
    except Exception as e:
        logging.warning(f"Error scraping products: {e}")
    
    return products

def scrape_subcategories(category_element, base_url, driver):
    """Scrape subcategories for a given category"""
    subcategories = []
    
    try:
        category_link = category_element.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
        category_name = category_link.text.strip()
        
        # Click toggle to reveal subcategories
        if click_toggle_and_wait(category_element, f"category: {category_name}", driver):
            # Get subcategory elements
            subcategory_elements = get_nested_elements(category_element, driver, "subcategories")
            
            for sub_elem in subcategory_elements:
                try:
                    sub_link = sub_elem.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                    sub_name = sub_link.text.strip()
                    sub_href = sub_link.get_attribute("href")
                    sub_url = urljoin(base_url, sub_href)
                    
                    print(f"        🔄 Processing Subcategory: {sub_name}")
                    logging.info(f"        Processing Subcategory: {sub_name}")
                    
                    # Get products for this subcategory
                    products = scrape_products(sub_elem, base_url, driver)
                    
                    subcategories.append({
                        "subcategory_id": generate_id(),
                        "subcategory_name": sub_name,
                        "subcategory_url": sub_url,
                        "products": products
                    })
                    
                except NoSuchElementException:
                    continue
                    
    except Exception as e:
        logging.warning(f"Error scraping subcategories: {e}")
    
    return subcategories

def scrape_categories(submodel_element, base_url, driver):
    """Scrape categories for a given submodel"""
    categories = []
    
    try:
        submodel_link = submodel_element.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
        submodel_name = submodel_link.text.strip()
        
        # Click toggle to reveal categories
        if click_toggle_and_wait(submodel_element, f"submodel: {submodel_name}", driver):
            # Get category elements
            category_elements = get_nested_elements(submodel_element, driver, "categories")
            
            for cat_elem in category_elements:
                try:
                    cat_link = cat_elem.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                    cat_name = cat_link.text.strip()
                    cat_href = cat_link.get_attribute("href")
                    cat_url = urljoin(base_url, cat_href)
                    
                    print(f"      🔄 Processing Category: {cat_name}")
                    logging.info(f"      Processing Category: {cat_name}")
                    
                    # Get subcategories for this category
                    subcategories = scrape_subcategories(cat_elem, base_url, driver)
                    
                    categories.append({
                        "category_id": generate_id(),
                        "category_name": cat_name,
                        "category_url": cat_url,
                        "subcategories": subcategories
                    })
                    
                except NoSuchElementException:
                    continue
                    
    except Exception as e:
        logging.warning(f"Error scraping categories: {e}")
    
    return categories

def scrape_submodels(model_element, base_url, driver):
    """Scrape submodels for a given model"""
    submodels = []
    
    try:
        model_link = model_element.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
        model_name = model_link.text.strip()
        
        # Click toggle to reveal submodels
        if click_toggle_and_wait(model_element, f"model: {model_name}", driver):
            # Get submodel elements
            submodel_elements = get_nested_elements(model_element, driver, "submodels")
            
            for sub_elem in submodel_elements:
                try:
                    sub_link = sub_elem.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                    sub_name = sub_link.text.strip()
                    sub_href = sub_link.get_attribute("href")
                    sub_url = urljoin(base_url, sub_href)
                    
                    print(f"    🔄 Processing Submodel: {sub_name}")
                    logging.info(f"    Processing Submodel: {sub_name}")
                    
                    # Get categories for this submodel
                    categories = scrape_categories(sub_elem, base_url, driver)
                    
                    submodels.append({
                        "submodel_id": generate_id(),
                        "submodel_name": sub_name,
                        "submodel_url": sub_url,
                        "categories": categories
                    })
                    
                except NoSuchElementException:
                    continue
                    
    except Exception as e:
        logging.warning(f"Error scraping submodels: {e}")
    
    return submodels

def scrape_models(year_element, base_url, driver):
    """Scrape models for a given year"""
    models = []
    
    try:
        year_link = year_element.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
        year_name = year_link.text.strip()
        
        # Click toggle to reveal models
        if click_toggle_and_wait(year_element, f"year: {year_name}", driver):
            # Get model elements
            model_elements = get_nested_elements(year_element, driver, "models")
            
            for model_elem in model_elements:
                try:
                    model_link = model_elem.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                    model_name = model_link.text.strip()
                    model_href = model_link.get_attribute("href")
                    model_url = urljoin(base_url, model_href)
                    
                    print(f"   🔄 Processing Model: {model_name}")
                    logging.info(f"   Processing Model: {model_name}")
                    
                    # Get submodels for this model
                    submodels = scrape_submodels(model_elem, base_url, driver)
                    
                    models.append({
                        "model_id": generate_id(),
                        "model_name": model_name,
                        "model_url": model_url,
                        "submodels": submodels
                    })
                    
                except NoSuchElementException:
                    continue
                    
    except Exception as e:
        logging.warning(f"Error scraping models: {e}")
    
    return models

def get_all_brands_and_years(driver, base_url):
    """Extracts the complete hierarchy: brands > years > models > submodels > categories > subcategories > products"""
    # Load existing data to continue from where we left off
    all_data = load_existing_data()
    processed_brands = {brand['brand_name']: brand for brand in all_data}

    try:
        # Wait for page to load
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ranavouter"))
        )

        brand_divs = driver.find_elements(By.CSS_SELECTOR, "div.ranavouter")
        print(f"Found {len(brand_divs)} brands to process")

        # Process first brand only for testing - change to brand_divs for all brands
        for i, brand_div in enumerate(brand_divs[0:1]):
            try:
                brand_link = brand_div.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                brand_name = brand_link.text.strip()
                brand_href = brand_link.get_attribute("href")
                brand_url = urljoin(base_url, brand_href)

                print(f"\n🔄 Processing Brand {i+1}/{len(brand_divs)}: {brand_name}")
                logging.info(f"Processing Brand: {brand_name}")

                # Get existing brand data or create new
                if brand_name in processed_brands:
                    current_brand = processed_brands[brand_name]
                    years = current_brand.get('years', [])
                    processed_years = {year['year']: year for year in years}
                else:
                    current_brand = {
                        "id": generate_id(),
                        "brand_name": brand_name,
                        "brand_url": brand_url,
                        "years": []
                    }
                    years = []
                    processed_years = {}

                # Click the toggle icon to reveal year data
                if click_toggle_and_wait(brand_div, f"brand: {brand_name}", driver):
                    # Get year elements
                    year_elements = get_nested_elements(brand_div, driver, "years")
                    print(f"  Found {len(year_elements)} years for brand {brand_name}")
                    for j, year_elem in enumerate(year_elements):
                        try:
                            year_link = year_elem.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                            year_name = year_link.text.strip()
                            year_href = year_link.get_attribute("href")
                            year_url = urljoin(base_url, year_href)

                            print(f"  🔄 Processing Year {j+1}/{len(year_elements)}: {year_name}")
                            logging.info(f"  Processing Year: {year_name} for Brand: {brand_name}")

                            # Skip if year already processed
                            if year_name in processed_years:
                                print(f"  ⏭️  Year {year_name} already processed, skipping...")
                                continue

                            # Get models for this year
                            models = scrape_models(year_elem, base_url, driver)

                            # Add the year to the years list
                            year_data = {
                                "year_id": generate_id(),
                                "year": year_name,
                                "year_url": year_url,
                                "models": models
                            }
                            years.append(year_data)
                            processed_years[year_name] = year_data

                            # Update current brand data
                            current_brand["years"] = years
                            
                            # Update the main data structure
                            if brand_name in processed_brands:
                                # Update existing brand
                                for k, brand in enumerate(all_data):
                                    if brand['brand_name'] == brand_name:
                                        all_data[k] = current_brand
                                        break
                            else:
                                # Add new brand
                                all_data.append(current_brand)
                                processed_brands[brand_name] = current_brand

                            # Save data after each year
                            save_data_to_json(all_data)
                            print(f"  ✅ Year {year_name} completed and saved")
                            logging.info(f"  Year {year_name} completed with {len(models)} models")

                        except NoSuchElementException:
                            logging.warning(f"Could not process year element")
                            continue
                        except Exception as e:
                            logging.error(f"Error processing year: {e}")
                            continue

                print(f"✅ Brand {brand_name} completed!")
                
            except NoSuchElementException:
                logging.warning("Missing brand element in one of the brand divs.")
                continue
            except Exception as e:
                logging.error(f"Error processing brand: {e}")
                continue

    except TimeoutException:
        logging.error("Timeout waiting for brand elements.")
    except Exception as e:
        logging.error(f"Error during scraping: {str(e)}")

    return all_data

def main():
    base_url = "https://www.rockauto.com"
    catalog_url = f"{base_url}/en/catalog"

    # Use more robust driver options
    driver = Driver(
        uc=True,
        headless=False,  # Set to True for headless mode
        page_load_strategy="eager"  # Don't wait for all resources
    )

    try:
        logging.info("Opening catalog page...")
        print("🚀 Starting RockAuto catalog scraper...")
        driver.get(catalog_url)
        
        # Wait for page to be ready
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ranavouter"))
        )

        data = get_all_brands_and_years(driver, base_url)

        # Final save
        save_data_to_json(data)
        print(f"\n🎉 Scraping completed! Total brands processed: {len(data)}")

        # Output summary
        for brand in data:
            print(f"\nBrand: {brand['brand_name']}")
            print(f"  Years: {len(brand.get('years', []))}")
            
            total_models = 0
            total_submodels = 0
            total_categories = 0
            total_subcategories = 0
            total_products = 0
            
            for year in brand.get('years', []):
                total_models += len(year.get('models', []))
                for model in year.get('models', []):
                    total_submodels += len(model.get('submodels', []))
                    for submodel in model.get('submodels', []):
                        total_categories += len(submodel.get('categories', []))
                        for category in submodel.get('categories', []):
                            total_subcategories += len(category.get('subcategories', []))
                            for subcategory in category.get('subcategories', []):
                                total_products += len(subcategory.get('products', []))
            
            print(f"  Total Models: {total_models}")
            print(f"  Total Submodels: {total_submodels}")
            print(f"  Total Categories: {total_categories}")
            print(f"  Total Subcategories: {total_subcategories}")
            print(f"  Total Products: {total_products}")
            
    except Exception as e:
        logging.error(f"Error in main: {e}")
        print(f"❌ Error: {e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    main()