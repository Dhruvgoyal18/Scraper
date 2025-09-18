from selenium.webdriver import Chrome, ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import pandas as pd

# Configure Chrome options
browser_options = ChromeOptions()
browser_options.add_argument("--headless")
browser_options.add_argument("--no-sandbox")
browser_options.add_argument("--disable-dev-shm-usage")
browser_options.add_argument(
    "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
)

# Initialize the WebDriver
driver = Chrome(options=browser_options)

url = "https://www.arrow.com/en/products/1258.7041/mentor-gmbh-co"
driver.get(url)

try:
    # Wait for the element to be visible
    company_name_element = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]'))
    )
    company_name = company_name_element.text
    print(f"Company Name: {company_name}")

 
    product_id_element = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
    )
    product_id = product_id_element.text
    print(f"Product ID: {product_id}")


    product_name_element = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
    )
    product_name= product_name_element.text
    print(f"Product Name: {product_name}")


    product_description_element = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
    )
    product_description= product_description_element.text
    print(f"Product Description: {product_description}")


    buying_options_element = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.XPATH, '//dl[contains(@class, "BuyingOptions-labeledValues")]'))
    )

    # Extract all <dt> and <dd> elements
    dt_elements = buying_options_element.find_elements(By.TAG_NAME, 'dt')
    dd_elements = buying_options_element.find_elements(By.TAG_NAME, 'dd')

    # Create a dictionary to store the data
    buying_options = {}

    # Pair each <dt> with its corresponding <dd>
    for dt, dd in zip(dt_elements, dd_elements):
        label = dt.text.strip().replace(":", "")
        value = dd.text.strip()
        buying_options[label] = value

    # Print the extracted values
    for key, value in buying_options.items():
        print(f"{key}: {value}")



    specs_table = WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.XPATH, '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'))
    )

    print(specs_table)


    rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')

    technical_specs = {}

    for row in rows:
        try:
            key_element = row.find_element(By.XPATH, './/td[1]')
            value_element = row.find_element(By.XPATH, './/td[2]//strong')

            key = key_element.text.strip()
            value = value_element.text.strip()
            
            if key:  # Avoid empty keys
                technical_specs[key] = value
        except:
            continue  # In case any row is malformed

    # Print extracted specifications
    for key, value in technical_specs.items():
        print(f"{key}: {value}")


except Exception as e:
    print(f"An error occurred: {e}")
