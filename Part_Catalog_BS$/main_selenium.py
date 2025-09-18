from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from urllib.parse import urljoin
import logging
import time

# Configure logging
logging.basicConfig(
    filename='scraper_no_db.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)


def get_all_brands_and_years(driver, base_url):
    """Extracts brands, brand URLs, and nested years (with URLs) after toggle."""
    all_data = []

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

                # Click the toggle icon to reveal year data
                try:
                    toggle_icon = brand_div.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                    driver.execute_script("arguments[0].click();", toggle_icon)
                    time.sleep(3) 
                except NoSuchElementException:
                    logging.warning(f"No toggle found for brand: {brand_name}")


                years = []
                try:
                    # XPath: Find all tables following the current brand row (could refine this)
                    year_rows = brand_div.find_elements(By.XPATH, './/following-sibling::div//table[@class="tbl"]')
                    print(f"Found {len(year_rows)} year rows for brand: {brand_name}")
                    for year_row in year_rows:  # Skip the first row as it is the header
                        try:
                            year_link = year_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                            print(f"Processing year: {year_link.text.strip()}")
                            year_name = year_link.text.strip()
                            year_href = year_link.get_attribute("href")
                            year_url = urljoin(base_url, year_href)
                            # print(f"{year_row}")
                            try:
                                toggle_icon = year_row.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                                driver.execute_script("arguments[0].click();", toggle_icon)
                                print(f'{year_row}')
                                time.sleep(3) 
                            except NoSuchElementException:
                                logging.warning(f"No toggle found for brand: {brand_name}")
                            
                            model = []

                            try:
                                model_rows = brand_div.find_elements(By.XPATH, './/following-sibling::*[1]//table[@class="tbl"]')
                                print(f"Found {len(model_rows)} model rows for year: {year_name}")
                                for model_row in model_rows:
                                    try:
                                        model_link = model_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                                        print(f"Processing model: {model_link.text.strip()}")
                                        model_name = model_link.text.strip()
                                        model_href = model_link.get_attribute("href")
                                        model_url = urljoin(base_url, model_href)

                                        try:
                                            toggle_icon = model_row.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                                            time.sleep(5) 
                                            driver.execute_script("arguments[0].click();", toggle_icon)
                                        except NoSuchElementException:
                                            logging.warning(f"No toggle found for brand: {brand_name}")

                                        sub_model = []

                                        try:
                                            sub_model_rows = brand_div.find_elements(By.XPATH, './/following-sibling::div//table[@class="tbl"]')
                                            print(f"Found {len(sub_model_rows)} sub-model rows for model: {model_name}")
                                            for sub_model_row in sub_model_rows:
                                                try:
                                                    sub_model_link = sub_model_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                                                    print(f"Processing sub-model: {sub_model_link.text.strip()}")
                                                    sub_model_name = sub_model_link.text.strip()
                                                    sub_model_href = sub_model_link.get_attribute("href")
                                                    sub_model_url = urljoin(base_url, sub_model_href)

                                                    try:
                                                        toggle_icon = sub_model_row.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                                                        time.sleep(5) 
                                                        driver.execute_script("arguments[0].click();", toggle_icon)
                                                    except NoSuchElementException:
                                                        logging.warning(f"No toggle found for brand: {brand_name}")


                                                    category = []

                                                    try:
                                                        category_rows = sub_model_row.find_elements(By.XPATH, './/following-sibling::div//table[@class="tbl"]')
                                                        print(f"Found {len(category_rows)} category rows for sub-model: {sub_model_name}")
                                                        for category_row in category_rows:
                                                            try:
                                                                category_link = category_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                                                                print(f"Processing category: {category_link.text.strip()}")
                                                                category_name = category_link.text.strip()
                                                                category_href = category_link.get_attribute("href")
                                                                category_url = urljoin(base_url, category_href)
                                                                try:
                                                                    toggle_icon = category_row.find_element(By.CSS_SELECTOR, 'td.ncollapsedicon a')
                                                                    time.sleep(3) 
                                                                    driver.execute_script("arguments[0].click();", toggle_icon)
                                                                except NoSuchElementException:
                                                                    logging.warning(f"No toggle found for sub-model: {sub_model_name}")


                                                                sub_category = []

                                                                try:
                                                                    sub_category_rows = category_row.find_elements(By.XPATH, './/following-sibling::div//table[@class="tbl"]')
                                                                    print(f"Found {len(sub_category_rows)} sub-category rows for category: {category_name}")
                                                                    for sub_category_row in sub_category_rows:
                                                                        try:
                                                                            sub_category_link = sub_category_row.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                                                                            print(f"Processing sub-category: {sub_category_link.text.strip()}")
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
                                            logging.warning(f"No model data found for year: {year_name} - {e}")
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

                            years.append({
                                "year_name": year_name,
                                "year_url": year_url,
                                "models": model
                            })

                        except NoSuchElementException:
                            continue
                except Exception as e:
                    logging.warning(f"No year data found under brand: {brand_name} - {e}")

                # Save brand + year info
                all_data.append({
                    "brand_name": brand_name,
                    "brand_url": brand_url,
                    "years": years
                })

            except NoSuchElementException:
                logging.warning("Missing brand element in one of the brand divs.")
                continue

    except TimeoutException:
        logging.error("Timeout waiting for brand elements.")
    except Exception as e:
        logging.error(f"Error during scraping: {str(e)}")

    return all_data


def main():
    base_url = "https://www.rockauto.com"  # Replace with actual domain
    catalog_url = f"{base_url}/en/catalog"

    driver = Driver(uc=True)

    try:
        logging.info("Opening catalog page...")
        driver.get(catalog_url)

        data = get_all_brands_and_years(driver, base_url)

        # Output the result
        for brand in data:
            print(f"\nBrand: {brand['brand_name']}")
            print(f"URL  : {brand['brand_url']}")
            for year in brand['years']:
                print(f"  - Year: {year['year_name']}, URL: {year['year_url']}")
                for model in year['models']:
                    print(f"    - Model: {model['model_name']}, URL: {model['model_url']}")
                    for category in model['categories']:
                        print(f"      - Category: {category['category_name']}, URL: {category['category_url']}")
                        for sub_category in category['sub_categories']:
                            print(f"        - Sub-category: {sub_category['sub_category_name']}, URL: {sub_category['sub_category_url']}")

        
        with open('rockauto_brandssss.json', 'w') as f:
            import json
            json.dump(data, f, indent=4)
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
