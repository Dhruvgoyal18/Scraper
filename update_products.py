from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import pandas as pd
import re
from urllib.parse import urljoin
import json

def get_total_pages(driver):
    try:

        wait = WebDriverWait(driver, 2)
        
        last_page_xpath = "//ol[@class='SearchResults-pagination']//a[@aria-label='Last Page']"
        last_page_element = wait.until(
            EC.presence_of_element_located((By.XPATH, last_page_xpath))
        )
        
        last_page_text = last_page_element.get_attribute('href')
        if last_page_text:
            page_match = re.search(r'page=(\d+)', last_page_text)
            if page_match:
                return int(page_match.group(1))
        
        return int(last_page_element.text.strip())
        
    except Exception as e:
        print(f"Error getting total pages: {e}")
        # Fallback: try to find highest numbered page link
        try:
            page_links = driver.find_elements(By.XPATH, "//ol[@class='SearchResults-pagination']//a[contains(@aria-label, 'Results Page')]")
            if page_links:
                page_numbers = []
                for link in page_links:
                    page_num = re.search(r'page=(\d+)', link.get_attribute('href'))
                    if page_num:
                        page_numbers.append(int(page_num.group(1)))
                return max(page_numbers) if page_numbers else 1
        except:
            pass
        return 1
    
def scrape_product_links(driver):
    products = []
    
    try:
        wait = WebDriverWait(driver, 2)
        wait.until(EC.presence_of_element_located((By.XPATH, "//td[@class='SearchResults-column SearchResults-column--name']")))
        
        product_containers = driver.find_elements(By.XPATH, "//td[@class='SearchResults-column SearchResults-column--name']")
        
        print(f"Found {len(product_containers)} products on this page")
        
        for container in product_containers:
            try:
                # Extract product ID from data-part-id attribute
                product_id = container.get_attribute('data-part-id')
                
                link_element = container.find_element(By.XPATH, ".//a[@class='SearchResults-productLink Custom-Link']")
                product_link = link_element.get_attribute('href')
                
                # Convert relative URL to absolute URL
                if product_link.startswith('/'):
                    product_link = urljoin('https://www.arrow.com', product_link)
                
                product_data = {
                    # 'product_id': product_id,
                    'product_link': product_link
                }
                
                products.append(product_data)
                print(f"Scraped: {product_link}")
                
            except Exception as e:
                print(f"Error scraping individual product: {e}")
                continue
                
    except Exception as e:
        print(f"Error finding products on page: {e}")
    
    return products


def main():
    # Initialize driver
    driver = Driver(uc=True, headless=False)  # Set headless=True for background execution
    
    try:
        # First, navigate to the base URL to get total pages
        all_product_details_array = []

        manufacturers_data = []

        with open('arrow_manufacturers.json', 'r', encoding='utf-8') as file:
            manufacturers_data = json.load(file)

        for i in range(len(manufacturers_data)): 
            base_url = manufacturers_data[i]['company_link'].rstrip('/') + "/view-all"

            print(f"Opening base URL: {base_url}")
            
            driver.uc_open_with_reconnect(base_url, reconnect_time=2)
            time.sleep(2)
            
            # Get total pages
            last_page = get_total_pages(driver)
            print(f"Total pages found: {last_page}")

            all_page_products = []
            all_product_details = {}
            # Now iterate through pages
            for it in range(1, last_page + 1):
                url = f"{base_url.rstrip('/')}?page={it}"
                print(f"Opening URL: {url}")
                
                driver.uc_open_with_reconnect(url, reconnect_time=2)
                time.sleep(2)

                page_products = scrape_product_links(driver)
                # print(page_products)
                for item in page_products:
                    all_page_products.append(item)
            
                all_product_details = {
                    "company_name": manufacturers_data[i]['company_name'],
                    "company_link": manufacturers_data[i]['company_link'],
                    "num_products": manufacturers_data[i]['num_products'],
                    "all_products_link": all_page_products
                }

                json_filename = "final_product_data.json"

                with open(json_filename, 'w', encoding='utf-8') as f:
                    json.dump(all_product_details, f, indent=2, ensure_ascii=False)

            print(all_product_details)


            all_product_details_array.append(all_product_details)


            json_filename_1 = "final_product_data_1.json"

            with open(json_filename_1, 'w', encoding='utf-8') as f:
                json.dump(all_product_details_array, f, indent=2, ensure_ascii=False)

            print(f"Data saved to {json_filename}")

            





            

            
            
    except Exception as e:
        print(f"An error occurred: {str(e)}")
        
    finally:
        driver.quit()
        print("Driver closed successfully")



main()