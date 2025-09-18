from selenium.webdriver import Chrome, ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

# Configure Chrome options
browser_options = ChromeOptions()
browser_options.add_argument("--headless")
browser_options.add_argument("--no-sandbox")
browser_options.add_argument("--disable-dev-shm-usage")
browser_options.add_argument('--ignore-certificate-errors')
browser_options.add_argument('--allow-running-insecure-content')
browser_options.add_argument("--disable-blink-features=AutomationControlled")
browser_options.add_argument(
    "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
)
browser_options.add_experimental_option("excludeSwitches", ["enable-automation"])
browser_options.add_experimental_option('useAutomationExtension', False)

# Initialize the WebDriver
driver = Chrome(options=browser_options)

url = "https://www.arrow.com/en/products/1258.7041/mentor-gmbh-co"

try:
    driver.get(url)
    
    # Wait for page to fully load
    WebDriverWait(driver, 20).until(
        lambda d: d.execute_script('return document.readyState') == 'complete'
    )
    time.sleep(2)  # Additional small delay

    # Extract company name
    company_name = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]'))
    ).text
    print(f"Company Name: {company_name}")

    # Extract product ID
    product_id = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
    ).text
    print(f"Product ID: {product_id}")

    # Extract product name
    product_name = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
    ).text
    print(f"Product Name: {product_name}")

    # Extract product description
    product_description = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
    ).text
    print(f"Product Description: {product_description}")

    # Extract buying options
    buying_options = {}
    buying_options_element = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//dl[contains(@class, "BuyingOptions-labeledValues")]'))
    )
    
    dt_elements = buying_options_element.find_elements(By.TAG_NAME, 'dt')
    dd_elements = buying_options_element.find_elements(By.TAG_NAME, 'dd')
    
    for dt, dd in zip(dt_elements, dd_elements):
        label = dt.text.strip().replace(":", "")
        value = dd.text.strip()
        buying_options[label] = value
    
    print("Buying Options:")
    for key, value in buying_options.items():
        print(f"{key}: {value}")

    # Extract technical specifications
    specs_table = WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.XPATH, '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'))
    )
    
    technical_specs = {}
    rows = specs_table.find_elements(By.XPATH, './/tr')
    
    for row in rows:
        try:
            cells = row.find_elements(By.TAG_NAME, 'td')
            if len(cells) >= 2:
                key = cells[0].text.strip()
                value = cells[1].text.strip()
                if key:
                    technical_specs[key] = value
        except Exception as e:
            print(f"Error processing row: {e}")
            continue
    
    print("\nTechnical Specifications:")
    for key, value in technical_specs.items():
        print(f"{key}: {value}")

except Exception as e:
    print(f"An error occurred: {e}")
finally:
    driver.quit()