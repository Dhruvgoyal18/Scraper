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

def get_models(driver, base_url, brand_data, brand_name):
    model_data = []

    for i in range(2, 322):
        year_divs = driver.find_elements(By.XPATH, f'//div[starts-with(@id, "navchildren[{i}]")]//div[starts-with(@id, "nav_o")]')
        if not year_divs:
            continue

        data = []

        for div in model_divs:
            try:
                model_link = div.find_element(By.CSS_SELECTOR, 'td.nlabel a.navlabellink')
                model_name = model_link.text.strip()
                model_href = model_link.get_attribute('href')
                model_url = urljoin(base_url, model_href)

                data.append({
                    'model': model_name,
                    'model_url': model_url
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

        with open(f'rockauto_brands_{brand_name}.json', 'r') as f:
            year_data = json.load(f)

        year_url = year_data['years'][i]['year_url']
        print(f"Processing year {i + 1}/{len(year_data)}: {brand_data['brand_name']}")
        driver.get(year_url)

        time.sleep(2)
        get_models(driver, year_url, brand_data, brand_name)

    driver.quit()


if __name__ == "__main__":
    main()
