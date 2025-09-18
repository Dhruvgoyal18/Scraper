import json
import time
from urllib.parse import urljoin
from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from seleniumbase import Driver
from selenium.webdriver.chrome.options import Options

chrome_options = Options()
chrome_options.add_argument("--disable-blink-features=AutomationControlled")
chrome_options.add_argument("--disable-extensions")
chrome_options.add_argument("--disable-plugins-discovery")




def wait_for_element_and_click(driver, xpath, timeout=10):
    """Wait for element to be clickable and click it"""
    try:
        element = WebDriverWait(driver, timeout).until(
            EC.element_to_be_clickable((By.XPATH, xpath))
        )
        driver.execute_script("arguments[0].scrollIntoView(true);", element)
        time.sleep(0.5)
        driver.execute_script("arguments[0].click();", element)
        return True
    except TimeoutException:
        print(f"Timeout waiting for element: {xpath}")
        return False


def click_toggle(driver, node_id, max_attempts=3):
    """Click toggle with retry logic and better error handling"""
    for attempt in range(max_attempts):
        try:
            # Try multiple possible XPath patterns
            xpath_patterns = [
                f'//td[@id="navicon[{node_id}]"]/a',
                f'//td[@id="navicon[{node_id}]"]//a',
                f'//a[@id="navicon[{node_id}]"]'
            ]
            
            clicked = False
            for xpath in xpath_patterns:
                if wait_for_element_and_click(driver, xpath, 5):
                    clicked = True
                    break
            
            if clicked:
                # Wait for content to load with explicit wait
                time.sleep(2 + attempt)  # Progressive delay
                return True
                
        except Exception as e:
            print(f"Attempt {attempt + 1} failed for node {node_id}: {e}")
            time.sleep(1)
    
    print(f"Failed to click toggle for node {node_id} after {max_attempts} attempts")
    return False


def get_models(driver, parent_id, base_url):
    """Get models with improved waiting and error handling"""
    models = []
    
    # Wait for models to appear after clicking year toggle
    time.sleep(2)
    
    # Try multiple XPath patterns for models
    xpath_patterns = [
        f'//td[starts-with(@id, "navicon[{parent_id},")]/following-sibling::td[@class="nlabel"]/a',
        f'//tr[.//td[@id="navicon[{parent_id}]"]]//following-sibling::tr//td[@class="nlabel"]/a',
        f'//td[@id="navicon[{parent_id}]"]/ancestor::tr/following-sibling::tr//td[@class="nlabel"]/a'
    ]
    
    for xpath in xpath_patterns:
        try:
            # Wait for model links to appear
            WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.XPATH, xpath))
            )
            model_links = driver.find_elements(By.XPATH, xpath)
            if model_links:
                break
        except TimeoutException:
            continue
    
    if not model_links:
        print(f"No models found for parent_id: {parent_id}")
        return models
    
    print(f"Found {len(model_links)} models for parent_id: {parent_id}")
    
    for model in model_links[:5]:  # Limit to first 5 models for testing
        try:
            model_name = model.text.strip()
            model_href = model.get_attribute("href")
            if model_name and model_href:
                model_url = urljoin(base_url, model_href)
                models.append({
                    "model_name": model_name,
                    "model_url": model_url
                })
        except Exception as e:
            print(f"Error processing model: {e}")
            continue
    
    return models


def get_years(driver, brand_id, base_url):
    """Get years with improved waiting and debugging"""
    years = []
    
    # Wait for years to appear after clicking brand toggle
    time.sleep(3)
    
    # Try multiple XPath patterns for years
    xpath_patterns = [
        f'//td[starts-with(@id, "navicon[{brand_id},")]/following-sibling::td[@class="nlabel"]/a',
        f'//tr[.//td[@id="navicon[{brand_id}]"]]//following-sibling::tr//td[@class="nlabel"]/a',
        f'//td[@id="navicon[{brand_id}]"]/ancestor::tr/following-sibling::tr//td[@class="nlabel"]/a'
    ]
    
    year_links = []
    for xpath in xpath_patterns:
        try:
            WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.XPATH, xpath))
            )
            year_links = driver.find_elements(By.XPATH, xpath)
            if year_links:
                print(f"Found {len(year_links)} years using xpath: {xpath}")
                break
        except TimeoutException:
            print(f"Timeout with xpath: {xpath}")
            continue
    
    if not year_links:
        print(f"No years found for brand_id: {brand_id}")
        # Debug: Print page source around the brand
        try:
            brand_element = driver.find_element(By.XPATH, f'//td[@id="navicon[{brand_id}]"]')
            parent_row = brand_element.find_element(By.XPATH, "./ancestor::tr")
            print("Brand row HTML:", parent_row.get_attribute("outerHTML")[:500])
        except:
            pass
        return years
    
    # Process only first few years for testing
    for year in year_links[:3]:
        try:
            year_name = year.text.strip()
            year_href = year.get_attribute("href")
            year_id_attr = year.get_attribute("id")
            
            if not all([year_name, year_href, year_id_attr]):
                continue
            
            year_url = urljoin(base_url, year_href)
            
            # Extract year ID from the id attribute
            try:
                year_id = year_id_attr.split("[")[-1].split("]")[0]
            except:
                print(f"Could not extract year_id from: {year_id_attr}")
                continue
            
            print(f"Processing year: {year_name} (ID: {year_id})")
            
            # Click the year toggle to expand models
            if click_toggle(driver, year_id):
                models = get_models(driver, year_id, base_url)
                years.append({
                    "year_name": year_name,
                    "year_url": year_url,
                    "models": models
                })
            else:
                # Still add year even if toggle failed
                years.append({
                    "year_name": year_name,
                    "year_url": year_url,
                    "models": []
                })
                
        except Exception as e:
            print(f"Error processing year: {e}")
            continue
    
    return years


def get_all_data(driver, base_url):
    """Main function to get all data with debugging"""
    all_data = []
    
    # Wait longer for initial page load
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_all_elements_located((By.XPATH, '//td[@id][starts-with(@id, "navicon[")]/following-sibling::td[@class="nlabel"]/a'))
        )
    except TimeoutException:
        print("Timeout waiting for brand links to load")
        return all_data
    
    # Get brand links
    brand_links = driver.find_elements(By.XPATH, '//td[@id][starts-with(@id, "navicon[")]/following-sibling::td[@class="nlabel"]/a')
    print(f"Found {len(brand_links)} brands")
    
    # Process only first 2 brands for testing
    for i, brand in enumerate(brand_links[:2]):
        try:
            brand_name = brand.text.strip()
            brand_href = brand.get_attribute("href")
            brand_id_attr = brand.get_attribute("id")
            
            if not all([brand_name, brand_href, brand_id_attr]):
                print(f"Skipping brand {i} due to missing attributes")
                continue
            
            brand_url = urljoin(base_url, brand_href)
            brand_id = brand_id_attr.split("[")[-1].split("]")[0]
            
            print(f"\nProcessing brand: {brand_name} (ID: {brand_id})")
            
            # Click brand toggle to expand years
            if click_toggle(driver, brand_id):
                years = get_years(driver, brand_id, base_url)
                all_data.append({
                    "brand_name": brand_name,
                    "brand_url": brand_url,
                    "years": years
                })
            else:
                # Still add brand even if toggle failed
                all_data.append({
                    "brand_name": brand_name,
                    "brand_url": brand_url,
                    "years": []
                })
                
        except Exception as e:
            print(f"Error processing brand {i}: {e}")
            continue
    
    return all_data


def scrape_rockauto_catalog():
    """Main scraping function with better configuration"""
    base_url = "https://www.rockauto.com"
    catalog_url = f"{base_url}/en/catalog"
    
    # Configure driver with more stealth options
    driver = Driver(uc=True, headless=False, options=chrome_options)
    
    try:
        print("Navigating to RockAuto catalog...")
        driver.get(catalog_url)
        
        # Wait for page to fully load
        time.sleep(5)
        
        print("Starting data extraction...")
        data = get_all_data(driver, base_url)
        
        # Save results
        output_file = "rock_auto_improved.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        
        print(f"✅ Scraping complete. Output saved to {output_file}")
        print(f"Extracted {len(data)} brands")
        for brand in data:
            print(f"  - {brand['brand_name']}: {len(brand['years'])} years")
            
    except Exception as e:
        print(f"❌ Scraping failed: {e}")
        
    finally:
        driver.quit()


if __name__ == "__main__":
    scrape_rockauto_catalog()