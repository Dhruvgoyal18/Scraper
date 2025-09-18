from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from urllib.parse import urljoin
import json
import time
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)

def get_all_brands_and_years(driver, base_url):
    all_data = []
    driver.get(f"{base_url}/en/catalog")
    WebDriverWait(driver, 10).until(EC.presence_of_all_elements_located((By.XPATH, "//div[contains(@class, 'ranavouter')]")))
    
    brand_divs = driver.find_elements(By.XPATH, "//div[contains(@class, 'ranavouter')]")

    for brand_div in brand_divs[:2]:  # Remove limit to scrape all brands
        try:
            brand_link = brand_div.find_element(By.XPATH, ".//td[@class='nlabel']/a")
            brand_name = brand_link.text.strip()
            brand_href = brand_link.get_attribute("href")
            brand_url = urljoin(base_url, brand_href)

            try:
                toggle_icon = brand_div.find_element(By.XPATH, ".//td[contains(@class,'ncollapsedicon')]/a")
                driver.execute_script("arguments[0].click();", toggle_icon)
                time.sleep(1)
            except NoSuchElementException:
                logging.warning(f"No toggle for brand: {brand_name}")

            years = []
            year_divs = brand_div.find_elements(By.XPATH, "./following-sibling::div[contains(@id,'nav_o')]")
            for year_div in year_divs:
                try:
                    year_link = year_div.find_element(By.XPATH, ".//td[@class='nlabel']/a")
                    year_name = year_link.text.strip()
                    year_href = year_link.get_attribute("href")
                    year_url = urljoin(base_url, year_href)

                    try:
                        toggle_icon = year_div.find_element(By.XPATH, ".//td[contains(@class,'ncollapsedicon')]/a")
                        driver.execute_script("arguments[0].click();", toggle_icon)
                        time.sleep(1)
                    except NoSuchElementException:
                        logging.warning(f"No toggle for year: {year_name}")

                    models = []
                    model_divs = year_div.find_elements(By.XPATH, "./following-sibling::div[contains(@id,'nav_o')]")
                    for model_div in model_divs:
                        try:
                            model_link = model_div.find_element(By.XPATH, ".//td[@class='nlabel']/a")
                            model_name = model_link.text.strip()
                            model_href = model_link.get_attribute("href")
                            model_url = urljoin(base_url, model_href)
                            models.append({
                                "model_name": model_name,
                                "model_url": model_url
                            })
                        except NoSuchElementException:
                            continue

                    years.append({
                        "year_name": year_name,
                        "year_url": year_url,
                        "models": models
                    })

                except NoSuchElementException:
                    continue

            all_data.append({
                "brand_name": brand_name,
                "brand_url": brand_url,
                "years": years
            })

        except NoSuchElementException:
            continue

    return all_data


def main():
    base_url = "https://www.rockauto.com"
    options = webdriver.ChromeOptions()
    options.add_argument('--headless')
    driver = webdriver.Chrome(options=options)

    try:
        data = get_all_brands_and_years(driver, base_url)
        with open("rock_auto.json", "w") as f:
            json.dump(data, f, indent=4)
        print("✅ Data saved to rock_auto.json")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
