from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from urllib.parse import urljoin
import logging
import time
import json

# Configure logging
logging.basicConfig(
    filename='scraper_rockauto.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)


import time
import logging
from urllib.parse import urljoin
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException

from urllib.parse import urljoin
from selenium.webdriver.common.by import By

def get_years(driver, base_url, brand_data, brand_name):
    year_data = []
    j = 0
    for i in range(2, 322):
        year_divs = driver.find_elements(By.XPATH, f'//div[starts-with(@id, "navchildren[{i}]")]//div[starts-with(@id, "nav_o")]')
        if not year_divs:
            continue

        data = []

        for div in year_divs:
            try:
                year_link = div.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                year_name = year_link.text.strip()
                year_href = year_link.get_attribute('href')
                year_url = urljoin(base_url, year_href)
                # year_id = year_link.get_attribute('id')
                # # Extract number from "navhref[323]"
                # import re
                # match = re.search(r'navhref\[(\d+)\]', year_id)
                # year_id = match.group(1) if match else None

                data.append({
                    'year': year_name,
                    'year_url': year_url,
                    'models': []
                })

            except Exception as e:
                continue

        brand_data['years'] = data


        with open(f'rockauto_brands_{brand_name}.json', 'w') as f:
            import json
            json.dump(brand_data, f, indent=4)


    return year_data




def main():
    with open('rockauto_brands.json', 'r') as f:
        brands_data = json.load(f)

    driver = Driver(uc=True)

    for i, brand in enumerate(brands_data):
        brand_data = brands_data[i]
        brand_name = brand_data['brand_name']
        brand_url = brand_data['brand_url']
        print(f"Processing brand {i + 1}/{len(brands_data)}: {brand_data['brand_name']}")
        driver.get(brand_url)
        time.sleep(2)
        get_years(driver, brand_url, brand_data, brand_name)
        # brands_data[i]['years'] = year_data  # Assuming you want to update the brand data with years
        # with open(f'rockauto_brands_{brand_name}.json', 'w') as f:
        #     json.dump(brand_data, f, indent=4)

    driver.quit()


if __name__ == "__main__":
    main()
