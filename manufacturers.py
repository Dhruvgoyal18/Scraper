from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import pandas as pd
import re



def extract_manufacturer_details(driver):
    """Extract manufacturer details using XPath selectors"""
    manufacturers_data = []
    
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.XPATH, '//div[contains(@class, "ManufacturersTabs-results-listGrid")]')
            )
        )
        
        manufacturer_items = driver.find_elements(
            By.XPATH, 
            '//div[contains(@class, "ManufacturersTabs-results-listGrid")]//a[contains(@class, "ManufacturersTabs-results-item")]'
        )
        
        print(f"Found {len(manufacturer_items)} manufacturers")
        
        for i, item in enumerate(manufacturer_items, 1):
            try:
                company_name_element = item.find_element(
                    By.XPATH, 
                    './/span[contains(@class, "ManufacturersTabs-results-item-link")]'
                )
                company_name = company_name_element.text.strip()
            
                company_link = item.get_attribute('href')
                
                products_element = item.find_element(
                    By.XPATH, 
                    './/span[contains(@class, "ManufacturersTabs-results-item-num")]'
                )
                products_text = products_element.text.strip()
                
                # Extract numeric value from products text (e.g., "7811 Products" -> 7811)
                products_match = re.search(r'(\d+)', products_text)
                num_products = int(products_match.group(1)) if products_match else 0
                
                manufacturer_data = {
                    'company_name': company_name,
                    'company_link': company_link,
                    'num_products': num_products
                    # 'image_url': image_url
                }
                
                manufacturers_data.append(manufacturer_data)
                print(f"{i}. {company_name} - {num_products} products")
                
            except Exception as e:
                print(f"Error extracting data for manufacturer {i}: {str(e)}")
                continue
                
    except Exception as e:
        print(f"Error finding manufacturers grid: {str(e)}")
        return []
    
    return manufacturers_data


def save_data(manufacturers_data, filename_prefix="arrow_manufacturers"):
    """Save extracted data to JSON and CSV files"""
    if not manufacturers_data:
        print("No data to save")
        return
    
    # Save to JSON
    json_filename = f"{filename_prefix}.json"
    with open(json_filename, 'w', encoding='utf-8') as f:
        json.dump(manufacturers_data, f, indent=2, ensure_ascii=False)
    print(f"Data saved to {json_filename}")
    
    # Save to CSV
    csv_filename = f"{filename_prefix}.csv"
    df = pd.DataFrame(manufacturers_data)
    df.to_csv(csv_filename, index=False, encoding='utf-8')
    print(f"Data saved to {csv_filename}")
    
    # Print summary statistics
    print(f"\nSummary:")
    print(f"Total manufacturers: {len(manufacturers_data)}")
    print(f"Total products across all manufacturers: {sum(item['num_products'] for item in manufacturers_data)}")


def scroll_and_load_all_manufacturers(driver):
    """Scroll down to load all manufacturers if there's lazy loading"""
    last_height = driver.execute_script("return document.body.scrollHeight")
    
    while True:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        
        time.sleep(2)
        
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height


if __name__ == "__main__":
    # Initialize driver
    driver = Driver(uc=True, headless=False)  # Set headless=True for background execution
    
    try:
        url = 'https://www.arrow.com/en/manufacturers?tab=showall'
        print(f"Opening URL: {url}")
        
        driver.uc_open_with_reconnect(url, reconnect_time=10)
        
        time.sleep(5)
        
        print("Scrolling to load all manufacturers...")
        scroll_and_load_all_manufacturers(driver)
        
        print("Extracting manufacturer details...")
        manufacturers_data = extract_manufacturer_details(driver)

        
        if manufacturers_data:
            save_data(manufacturers_data)
            
            # Display first few results
            print("\nFirst 5 manufacturers:")
            for i, manufacturer in enumerate(manufacturers_data[:5], 1):
                print(f"{i}. {manufacturer['company_name']}")
                print(f"   Link: {manufacturer['company_link']}")
                print(f"   Products: {manufacturer['num_products']}")
        else:
            print("No manufacturer data extracted")
            
    except Exception as e:
        print(f"An error occurred: {str(e)}")
        
    finally:
        # Close the driver
        driver.quit()
        print("Driver closed successfully")
