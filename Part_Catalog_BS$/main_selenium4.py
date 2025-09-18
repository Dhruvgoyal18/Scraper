from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from urllib.parse import urljoin
import logging
import time
import json
import os

# Configure logging
logging.basicConfig(
    filename='scraper_no_db.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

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

def get_all_brands_and_years(driver, base_url):
    """Extracts brands, brand URLs, and nested years (with URLs) after toggle."""
    # Load existing data to continue from where we left off
    all_data = load_existing_data()
    processed_brands = {brand['brand_name']: brand for brand in all_data}

    try:
        # Wait for page to load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ranavouter"))
        )

        brand_divs = driver.find_elements(By.CSS_SELECTOR, "div.ranavouter")

        for brand_div in brand_divs[0:1]:
            try:
                brand_link = brand_div.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                brand_name = brand_link.text.strip()
                brand_href = brand_link.get_attribute("href")
                brand_url = urljoin(base_url, brand_href)

                print(f"\n🔄 Processing Brand: {brand_name}")
                logging.info(f"Processing Brand: {brand_name}")

                # Get existing brand data or create new
                if brand_name in processed_brands:
                    current_brand = processed_brands[brand_name]
                    years = current_brand.get('years', [])
                    processed_years = {year['year_name']: year for year in years}
                else:
                    current_brand = {
                        "brand_name": brand_name,
                        "brand_url": brand_url,
                        "years": []
                    }
                    years = []
                    processed_years = {}

                # Click the toggle icon to reveal year data
                try:
                    toggle_icon = brand_div.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                    driver.execute_script("arguments[0].click();", toggle_icon)
                    time.sleep(3) 
                except NoSuchElementException:
                    logging.warning(f"No toggle found for brand: {brand_name}")

                try:
                    year_rows = brand_div.find_elements(By.XPATH, './/following-sibling::div//table[@class="tbl"]')

                    for year_row in year_rows:
                        try:
                            year_link = year_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                            year_name = year_link.text.strip()
                            year_href = year_link.get_attribute("href")
                            year_url = urljoin(base_url, year_href)

                            print(f"  🔄 Processing Year: {year_name}")
                            logging.info(f"Processing Year: {year_name} for Brand: {brand_name}")

                            # Skip if year already processed
                            if year_name in processed_years:
                                print(f"  ⏭️  Year {year_name} already processed, skipping...")
                                continue

                            try:
                                toggle_icon = year_row.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                                driver.execute_script("arguments[0].click();", toggle_icon)
                                time.sleep(3) 
                            except NoSuchElementException:
                                logging.warning(f"No toggle found for year: {year_name}")
                            
                            model = []

                            try:
                                model_rows = brand_div.find_elements(By.XPATH, './/following-sibling::div//table[@class="tbl"]')
                                for model_row in model_rows[1:]:
                                    try:
                                        model_link = model_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                                        model_name = model_link.text.strip()
                                        model_href = model_link.get_attribute("href")
                                        model_url = urljoin(base_url, model_href)

                                        try:
                                            toggle_icon = model_row.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                                            driver.execute_script("arguments[0].click();", toggle_icon)
                                            time.sleep(3) 
                                        except NoSuchElementException:
                                            logging.warning(f"No toggle found for model: {model_name}")

                                        sub_model = []

                                        try:
                                            sub_model_rows = model_row.find_elements(By.XPATH, './/following-sibling::div//table[@class="tbl"]')
                                            for sub_model_row in sub_model_rows[1:]:
                                                try:
                                                    sub_model_link = sub_model_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                                                    sub_model_name = sub_model_link.text.strip()
                                                    sub_model_href = sub_model_link.get_attribute("href")
                                                    sub_model_url = urljoin(base_url, sub_model_href)

                                                    try:
                                                        toggle_icon = sub_model_row.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                                                        driver.execute_script("arguments[0].click();", toggle_icon)
                                                        time.sleep(3) 
                                                    except NoSuchElementException:
                                                        logging.warning(f"No toggle found for sub-model: {sub_model_name}")

                                                    category = []

                                                    try:
                                                        category_rows = sub_model_row.find_elements(By.XPATH, './/following-sibling::div//table[@class="tbl"]')
                                                        for category_row in category_rows[1:]:
                                                            try:
                                                                category_link = category_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                                                                category_name = category_link.text.strip()
                                                                category_href = category_link.get_attribute("href")
                                                                category_url = urljoin(base_url, category_href)

                                                                try:
                                                                    toggle_icon = category_row.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                                                                    driver.execute_script("arguments[0].click();", toggle_icon)
                                                                    time.sleep(3) 
                                                                except NoSuchElementException:
                                                                    logging.warning(f"No toggle found for sub-model: {category_row}")

                                                                sub_category = []

                                                                try:
                                                                    sub_category_rows = category_row.find_elements(By.XPATH, './/following-sibling::div//table[@class="tbl"]')
                                                                    for sub_category_row in sub_category_rows[1:]:
                                                                        try:
                                                                            sub_category_link = sub_category_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                                                                            sub_category_name = sub_category_link.text.strip()
                                                                            sub_category_href = sub_category_link.get_attribute("href")
                                                                            sub_category_url = urljoin(base_url, sub_category_href)
                            
                                                                            sub_category.append({
                                                                                "sub_category_name": sub_category_name,
                                                                                "sub_category_url": sub_category_url
                                                                            })
                                                                        except NoSuchElementException:
                                                                            continue

                                                                except Exception as e:
                                                                    logging.warning(f"No sub-category data found for category: {category_name} - {e}")
                                                                    continue

                                                                category.append({
                                                                    "category_name": category_name,
                                                                    "category_url": category_url,
                                                                    "sub_categories": sub_category
                                                                })
                                                            except NoSuchElementException:
                                                                continue

                                                    except Exception as e:
                                                        logging.warning(f"No category data found for sub model: {sub_model_name} - {e}")
                                                        continue

                                                    sub_model.append({
                                                        "model_name": sub_model_name,
                                                        "model_url": sub_model_url,
                                                        "categories": category
                                                    })
                                                except NoSuchElementException:
                                                    continue

                                        except Exception as e:
                                            logging.warning(f"No sub-model data found for model: {model_name} - {e}")
                                            continue

                                        model.append({
                                            "model_name": model_name,
                                            "model_url": model_url,
                                            "sub_models": sub_model
                                        })
                                    except NoSuchElementException:
                                        continue
                                    
                            except Exception as e:
                                logging.warning(f"No model data found for year: {year_name} - {e}")
                                continue

                            # Add the year to the years list
                            year_data = {
                                "year_name": year_name,
                                "year_url": year_url,
                                "models": model
                            }
                            years.append(year_data)
                            processed_years[year_name] = year_data

                            # Update current brand data
                            current_brand["years"] = years
                            
                            # Update the main data structure
                            if brand_name in processed_brands:
                                # Update existing brand
                                for i, brand in enumerate(all_data):
                                    if brand['brand_name'] == brand_name:
                                        all_data[i] = current_brand
                                        break
                            else:
                                # Add new brand
                                all_data.append(current_brand)
                                processed_brands[brand_name] = current_brand

                            # Save data after each year
                            save_data_to_json(all_data)
                            print(f"  ✅ Year {year_name} completed and saved")

                        except NoSuchElementException:
                            continue
                except Exception as e:
                    logging.warning(f"No year data found under brand: {brand_name} - {e}")

            except NoSuchElementException:
                logging.warning("Missing brand element in one of the brand divs.")
                continue

    except TimeoutException:
        logging.error("Timeout waiting for brand elements.")
    except Exception as e:
        logging.error(f"Error during scraping: {str(e)}")

    return all_data


def main():
    base_url = "https://www.rockauto.com"
    catalog_url = f"{base_url}/en/catalog"

    driver = Driver(uc=True)

    try:
        logging.info("Opening catalog page...")
        print("🚀 Starting RockAuto catalog scraper...")
        driver.get(catalog_url)

        data = get_all_brands_and_years(driver, base_url)

        # Final save
        save_data_to_json(data)
        print(f"\n🎉 Scraping completed! Total brands processed: {len(data)}")

        # Output summary
        for brand in data:
            print(f"\nBrand: {brand['brand_name']}")
            print(f"  Years: {len(brand.get('years', []))}")
            
    except Exception as e:
        logging.error(f"Error in main: {e}")
        print(f"❌ Error: {e}")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()