from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json


def extract_clean_text(element):
    """
    Extract text from an element while properly handling aria-hidden spans.
    Returns the accessible text that screen readers would see.
    """
    try:
        # Check if the element has a tooltip/aria-label first
        aria_label = element.get_attribute('aria-label')
        if aria_label:
            # If aria-label exists, extract the main text from it (before "Tooltip:")
            if "Tooltip:" in aria_label:
                return aria_label.split("Tooltip:")[0].strip().rstrip('.')
            return aria_label.strip()
        
        # If no aria-label, get all text but exclude aria-hidden spans
        driver.execute_script("""
            var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
            for (var i = 0; i < ariaHiddenElements.length; i++) {
                ariaHiddenElements[i].style.display = 'none';
            }
        """, element)
        
        text = element.text.strip()
        
        # Restore the hidden elements
        driver.execute_script("""
            var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
            for (var i = 0; i < ariaHiddenElements.length; i++) {
                ariaHiddenElements[i].style.display = '';
            }
        """, element)
        
        return text
    except Exception as e:
        print(f"Error extracting text: {e}")
        return element.text.strip()
    

def extract_buying_options_and_pricing(driver):
    """
    Extract comprehensive buying options including stock and pricing tiers
    """
    buying_info = {
        'stock_info': {},
        'pricing_tiers': [],
        'other_options': {}
    }
    
    try:
        # Extract stock information from ul list
        stock_elements = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues")]//li')
        
        for li in stock_elements:
            text = li.text.strip()
            if "In stock:" in text:
                strong_element = li.find_element(By.TAG_NAME, 'strong')
                stock_value = strong_element.text.strip()
                buying_info['stock_info']['in_stock'] = stock_value
                print(f"Stock Information: {stock_value}")
            elif "Price:" in text:
                strong_element = li.find_element(By.TAG_NAME, 'strong')
                price_value = strong_element.text.strip()
                buying_info['stock_info']['mobile_price'] = price_value
                print(f"Mobile Price: {price_value}")
                
    except Exception as e:
        print(f"Could not extract stock information: {e}")
    
    try:
        # Extract pricing tiers from ordered list
        price_tier_buttons = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//button')
        
        for button in price_tier_buttons:
            try:
                quantity_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                price_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')
                
                quantity_text = quantity_span.text.strip()
                price_text = price_span.text.strip()
                
                # Get aria-label for more detailed information
                quantity_aria = quantity_span.get_attribute('aria-label') or quantity_text
                price_aria = price_span.get_attribute('aria-label') or price_text
                
                tier_info = {
                    'quantity': quantity_text,
                    'price': price_text,
                    'quantity_description': quantity_aria,
                    'price_description': price_aria
                }
                
                buying_info['pricing_tiers'].append(tier_info)
                
            except Exception as e:
                print(f"Error processing individual price tier: {e}")
                continue
        
        if buying_info['pricing_tiers']:
            print("\nPricing Tiers:")
            for tier in buying_info['pricing_tiers']:
                print(f"  Quantity: {tier['quantity']} | Price: {tier['price']}")
                if tier['quantity_description'] != tier['quantity']:
                    print(f"    Full Quantity Description: {tier['quantity_description']}")
                if tier['price_description'] != tier['price']:
                    print(f"    Full Price Description: {tier['price_description']}")
        
    except Exception as e:
        print(f"Could not extract pricing tiers: {e}")
    
    try:
        # Extract other buying options from dl elements (if any)
        buying_options_elements = driver.find_elements(By.XPATH, '//dl[contains(@class, "BuyingOptions-labeledValues")]')
        
        for element in buying_options_elements:
            dt_elements = element.find_elements(By.TAG_NAME, 'dt')
            dd_elements = element.find_elements(By.TAG_NAME, 'dd')
            
            for dt, dd in zip(dt_elements, dd_elements):
                label = dt.text.strip().replace(":", "")
                value = dd.text.strip()
                if label and value:
                    buying_info['other_options'][label] = value
        
        if buying_info['other_options']:
            print("\nOther Buying Options:")
            for key, value in buying_info['other_options'].items():
                print(f"  {key}: {value}")
                
    except Exception as e:
        print(f"Could not extract other buying options: {e}")
    
    return buying_info


def extract_specifications_properly(driver, specs_table):
    """
    Extract technical specifications with proper handling of aria-hidden elements
    """
    technical_specs = {}
    rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')
    
    for row in rows:
        try:
            cells = row.find_elements(By.TAG_NAME, 'td')
            if len(cells) >= 2:
                # Extract key (first cell)
                key_cell = cells[0]
                key = extract_clean_text(key_cell)
                
                # Extract value (second cell) - get the strong element if it exists
                value_cell = cells[1]
                strong_element = value_cell.find_element(By.TAG_NAME, 'strong') if value_cell.find_elements(By.TAG_NAME, 'strong') else None
                
                if strong_element:
                    value = strong_element.text.strip()
                else:
                    value = extract_clean_text(value_cell)
                
                if key and value:
                    technical_specs[key] = value
                    
        except Exception as e:
            print(f"Error processing row: {e}")
            continue
    
    return technical_specs



def load_json_schema(file_path):
    try:
        with open(file_path, 'r') as f:
            schema_content = json.load(f)
            return schema_content
    except FileNotFoundError:
        print(f"The specified file '{file_path}' was not found.")
        return None
    except json.JSONDecodeError:
        print("Failed to decode JSON.")
        return None

def json_data_structure():
    data = {
        "product": [
            {   
                "id": "",
                "url": "",
                "flag" : "",
                "company_name": "",
                "product_id": "",
                "product_name": "",
                "product_description": "",
                "image_link": "",
                "product_technical_specifications": {
                    # "Automotive": "",
                    # "PPAP": "",
                    # "Mounting": "",
                    # "Package Height": "",
                    # "Package Width": "",
                    # "Package Length": "",
                    # "PCB changed": "",
                    # "EU RoHS": "",
                    # "ECCN (US)": "",
                    # "Part Status": "",
                    # "Type": "",
                    # "Product Category": "",
                    # "Color": "",
                    # "Number of LEDs": "",
                    # "Lens Shape Type": "",
                    # "Lens Appearance": "",
                    # "Mounting Orientation": "",
                    # "Intensity": "",
                    # "Dominant Wavelength (nm)": "",
                    # "Viewing Angle (°)": "",
                    # "Maximum Forward Current (mA)": "",
                    # "Test Current (mA)": "",
                    # "Maximum Forward Voltage (V)": "",
                    # "Reverse Voltage (V)": "",
                    # "Minimum Operating Temperature (°C)": "",
                    # "Maximum Operating Temperature (°C)": "",
                    # "Lead Standoff": "",
                    # "Supplier Color": "",
                    # "High Power": "",
                    # "High Brightness": "",
                    # "Packaging": "",
                    # "Pin Count": ""
                },
                "product_inventory": [
                    {
                        "stock_available": "",
                        "minimum_order_quantity": "",
                        "Ships from": "",
                        "Country Of Origin": "",
                        "Date Code": "",
                        "Manufacturer Lead Time": "",
                        "price_breaks": [
                            {
                                "quantity_range": "",
                                "unit_price": ""
                            },
                            {
                                "quantity_range": "",
                                "unit_price": ""
                            },
                            {
                                "quantity_range": "",
                                "unit_price": ""
                            }
                        ]
                    }
                ]
            }
        ]
    }
    return data

if __name__ == "__main__":
    driver = Driver(uc=True, headless=True)
    # schema = load_json_schema('website_schema.json')
    product_data = json_data_structure()


    try:
        url = "https://www.arrow.com/en/products/1296.1054/mentor-gmbh-co"

        # Open the URL with reconnect to bypass bot detection
        driver.uc_open_with_reconnect(url, reconnect_time=10)
        product_data = json_data_structure()
        product_data['product'][0]['url'] = url
        # product_data['product'][0]['id'] = ""
        
        # Wait for page load
        WebDriverWait(driver, 20).until(
            lambda d: d.execute_script('return document.readyState') == 'complete'
        )
        time.sleep(2) 

        # print("Looking for the privacy banner to accept...")

        company_name_element = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located(
                (By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]')
            )
        )
        company_name = company_name_element.text
        print(f"Company Name: {company_name}")
        product_data['product'][0]['company_name'] = company_name
        

        # Extract product ID
        product_id = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
        ).text
        print(f"Product ID: {product_id}")
        product_data['product'][0]['product_id'] = product_id


        # Extract product name
        product_name = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
        ).text
        print(f"Product Name: {product_name}")
        product_data['product'][0]['product_name'] = product_name


        # Extract product description
        product_description = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
        ).text
        print(f"Product Description: {product_description}")
        product_data['product'][0]['product_description'] = product_description


        image_element = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, '//img[@class="Product-Summary-Image"]'))
        )
        
        # Get the most relevant image URL (prioritizing data-large, then src, then data-image)
        image_url = (
            image_element.get_attribute('data-large') or 
            image_element.get_attribute('src') or 
            image_element.get_attribute('data-image')
        )

        if image_url.startswith('//'):
            image_url = f'https:{image_url}'

        product_data['product'][0]['image_link'] = image_url



        # Extract buying options including stock and pricing tiers
        buying_options = {}
        stock_info = {}
        pricing_tiers = []
        
        try:
            # Extract stock information
            stock_element = WebDriverWait(driver, 10).until(
                EC.visibility_of_element_located((By.XPATH, '//li[contains(text(), "In stock:")]'))
            )
            stock_text = stock_element.text.strip()
            stock_value = stock_element.find_element(By.TAG_NAME, 'strong').text.strip()
            stock_info['in_stock'] = stock_value
            print(f"Stock Information: {stock_value}")
            product_data['product'][0]['product_inventory'][0]['stock_available'] = stock_value
            
        except Exception as e:
            print(f"Could not extract stock information: {e}")
        
        try:
            # Extract pricing tiers
            price_tier_buttons = WebDriverWait(driver, 10).until(
                EC.presence_of_all_elements_located((By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//button'))
            )
            
            for button in price_tier_buttons:
                try:
                    quantity_element = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                    price_element = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')
                    
                    quantity = quantity_element.text.strip()
                    price = price_element.text.strip()
                    
                    # Also get aria-label for more detailed info
                    quantity_aria = quantity_element.get_attribute('aria-label') or quantity
                    price_aria = price_element.get_attribute('aria-label') or price
                    
                    pricing_tiers.append({
                        'quantity': quantity,
                        'price': price,
                        'quantity_description': quantity_aria,
                        'price_description': price_aria
                    })
                    
                except Exception as e:
                    print(f"Error processing price tier: {e}")
                    continue
            
            print("\nPricing Tiers:")
            i=0
            for tier in pricing_tiers:
                print(f"  {tier['quantity']}: {tier['price']}")
                if tier['quantity_description'] != tier['quantity']:
                    print(f"    Quantity: {tier['quantity_description']}")
                    product_data['product'][0]['product_inventory'][0]['price_breaks'][i]['quantity_range'] = tier['quantity_description']

                if tier['price_description'] != tier['price']:
                    print(f"    Price: {tier['price_description']}")
                    product_data['product'][0]['product_inventory'][0]['price_breaks'][i]['unit_price'] = tier['price_description']
                i=i+1
            
        except Exception as e:
            print(f"Could not extract pricing tiers: {e}")
        
        try:
            # Extract other buying options (fallback for other elements)
            buying_options_elements = driver.find_elements(By.XPATH, '//dl[contains(@class, "BuyingOptions-labeledValues")]')
            
            for element in buying_options_elements:
                dt_elements = element.find_elements(By.TAG_NAME, 'dt')
                dd_elements = element.find_elements(By.TAG_NAME, 'dd')
                
                for dt, dd in zip(dt_elements, dd_elements):
                    label = dt.text.strip().replace(":", "")
                    value = dd.text.strip()
                    buying_options[label] = value
            
            if buying_options:
                print("\nOther Buying Options:")
                for key, value in buying_options.items():
                    print(f"{key}: {value}")
                    print(key.replace(" ", "_").lower())
                    product_data['product'][0]['product_inventory'][0][key] = value

                    
        except Exception as e:
            print(f"Could not extract other buying options: {e}")

        # Extract technical specifications with proper aria-hidden handling
        specs_table = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.XPATH, '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'))
        )
        
        technical_specs = extract_specifications_properly(driver, specs_table)
        
        print("\nTechnical Specifications:")
        for key, value in technical_specs.items():
            print(f"{key}: {value}")
            print(key.replace(" ", "_").lower())
            product_data['product'][0]['product_technical_specifications'][key] = value


        # Alternative approach: Extract specifications using aria-label attributes
        print("\nAlternative extraction using aria-label:")
        tooltip_elements = specs_table.find_elements(By.XPATH, './/span[@role="tooltip"]')
        
        for tooltip_element in tooltip_elements:
            try:
                aria_label = tooltip_element.get_attribute('aria-label')
                if aria_label and "Tooltip:" in aria_label:
                    parts = aria_label.split("Tooltip:")
                    spec_name = parts[0].strip().rstrip('.')
                    spec_description = parts[1].strip()
                    
                    # Find the corresponding value in the same row
                    row = tooltip_element.find_element(By.XPATH, './ancestor::tr')
                    value_cell = row.find_element(By.XPATH, './td[2]')
                    strong_element = value_cell.find_element(By.TAG_NAME, 'strong') if value_cell.find_elements(By.TAG_NAME, 'strong') else None
                    
                    if strong_element:
                        spec_value = strong_element.text.strip()
                        print(f"{spec_name}: {spec_value}")
                        print(f"  Description: {spec_description}")
                        print("dhruv goyal")

                        product_data['product'][0]['product_technical_specifications'][spec_name] = spec_value
                        
            except Exception as e:
                print(f"Error processing tooltip element: {e}")
                continue
        
        print(product_data)

    finally:
        driver.quit()


