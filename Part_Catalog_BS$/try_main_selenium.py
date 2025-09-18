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
    filename='scraper_rockauto.log',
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

        for brand_div in brand_divs:
            try:
                data = []
                brand_link = brand_div.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                brand_name = brand_link.text.strip()
                brand_href = brand_link.get_attribute("href")
                brand_url = urljoin(base_url, brand_href)
                # Collect brand data
                data.append({
                    "brand_name": brand_name,
                    "brand_url": brand_url,
                    "years": []
                })

                with open(f'rockauto_brands_{brand_name}.json', 'w') as f:
                    import json
                    json.dump(data, f, indent=4)
            except NoSuchElementException:
                logging.error(f"Brand link not found in brand div: {brand_div}")
                continue

    except TimeoutException:
        logging.error("Timed out waiting for brand elements to load.")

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


        
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
