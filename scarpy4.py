from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import pandas as pd
import numpy as np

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
        return element.text.strip() if element.text else ""

def check_stock_availability(driver):
    """
    Check if the product has stock available or not
    Returns: True if stock available, False if no stock
    """
    try:
        # Check for "No Stock Available" title
        no_stock_element = driver.find_elements(By.XPATH, '//h2[contains(@class, "BuyingOptions-title") and contains(text(), "No Stock Available")]')
        if no_stock_element:
            print("✗ No Stock Available detected")
            return False
        
        # Check for stock information in the normal flow
        stock_elements = driver.find_elements(By.XPATH, '//li[contains(text(), "In stock:")]')
        if stock_elements:
            print("✓ Stock Available detected")
            return True
        
        # Additional check for other stock indicators
        buy_button = driver.find_elements(By.XPATH, '//button[contains(@class, "BuyingOptions-submit") and contains(text(), "Add to Cart")]')
        if buy_button:
            print("✓ Stock Available (Add to Cart button found)")
            return True
        
        # Check for Quote button which might indicate no stock
        quote_button = driver.find_elements(By.XPATH, '//button[contains(@class, "BuyingOptions-submit") and contains(text(), "Quote")]')
        if quote_button:
            print("✗ No Stock Available (Quote button found)")
            return False
        
        # Default to assuming stock is available if we can't determine
        print("? Stock status unclear, assuming available")
        return True
        
    except Exception as e:
        print(f"Error checking stock availability: {e}")
        return True

def extract_no_stock_minimum_order_quantity(driver):
    """
    Extract minimum order quantity for no stock products
    """
    try:
        # Look for minimum quantity in BuyingOptions-caption
        minimum_qty_elements = driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption") and contains(text(), "Minimum")]')
        if minimum_qty_elements:
            minimum_text = minimum_qty_elements[0].text.strip()
            # Extract number from "Minimum 1000"
            minimum_qty = minimum_text.replace("Minimum", "").strip()
            print(f"No Stock - Minimum Order Quantity: {minimum_qty}")
            return minimum_qty
        
        # Fallback: try to find from any span containing minimum
        all_spans = driver.find_elements(By.XPATH, '//span[contains(text(), "Minimum") or contains(text(), "minimum")]')
        for span in all_spans:
            text = span.text.strip()
            if "Minimum" in text:
                try:
                    # Extract number from text like "Minimum 1000"
                    import re
                    numbers = re.findall(r'\d+', text)
                    if numbers:
                        minimum_qty = numbers[-1]  # Take the last number found
                        print(f"No Stock - Minimum Order Quantity (fallback): {minimum_qty}")
                        return minimum_qty
                except:
                    continue
        
        print("No Stock - Could not find minimum order quantity, using default: 1")
        return "1"
        
    except Exception as e:
        print(f"Error extracting no stock minimum order quantity: {e}")
        return "1"

def extract_no_stock_shipper_details(driver):
    """
    Extract shipper details when no stock is available
    """
    all_shipping_details = []
    try:
        print("Extracting no stock shipper details...")
        
        # Look for the no stock buying options container
        option_containers = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-list")]//li[contains(@class, "BuyingOptions-option")]')
        
        if not option_containers:
            print("No option containers found, creating default no stock entry")
            # Create a default entry if no containers found
            default_option = {
                'name': "No Stock Available",
                'service_fee': "",
                'shipping': "Quote Required",
                'stock': "0",
                'specifications': {
                    'availability': 'Out of Stock',
                    'manufacturer_lead_time': '0 weeks'
                },
                'price_tiers': []
            }
            all_shipping_details.append(default_option)
            return all_shipping_details
        
        for container in option_containers:
            option_data = {}
            option_data['name'] = "No Stock Available"
            option_data['service_fee'] = ""
            option_data['shipping'] = "Quote Required"
            option_data['stock'] = "0"
            
            # Specifications from definition list
            specs = {}
            try:
                dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
                for dt in dt_elements:
                    try:
                        label_text = dt.text.strip().replace(":", "")
                        label = label_text.replace(" ", "_").lower()
                        value_element = dt.find_element(By.XPATH, './following-sibling::dd[1]')
                        value = value_element.text.strip()
                        specs[label] = value
                        print(f"No Stock Spec - {label}: {value}")
                    except Exception as spec_error:
                        print(f"Error extracting spec from dt: {spec_error}")
                        continue
            except Exception as dt_error:
                print(f"No dt elements found for specifications: {dt_error}")
            
            # Add default specifications if none found
            if not specs:
                specs = {
                    'availability': 'Out of Stock',
                    'manufacturer_lead_time': '0 weeks'
                }
            
            option_data['specifications'] = specs

            # Price tiers for no stock scenario - look for pricing tiers
            tiers = []
            try:
                tier_rows = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
                for row in tier_rows:
                    try:
                        qty_element = row.find_element(By.XPATH, './/span[contains(@class, "quantity")]')
                        price_element = row.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]')
                        
                        qty = qty_element.text.strip()
                        price = price_element.text.strip()
                        tiers.append({'quantity': qty, 'price': price})
                        print(f"No Stock Price Tier - Quantity: {qty}, Price: {price}")
                    except Exception as tier_error:
                        print(f"Error extracting individual price tier: {tier_error}")
                        continue
            except Exception as tiers_error:
                print(f"No price tiers found: {tiers_error}")
            
            option_data['price_tiers'] = tiers
            all_shipping_details.append(option_data)

        print(f"Extracted {len(all_shipping_details)} no stock shipper details")
        return all_shipping_details
    
    except Exception as e:
        print(f"No stock shipper details extraction failed: {e}")
        # Return a default entry in case of complete failure
        default_option = {
            'name': "No Stock Available",
            'service_fee': "",
            'shipping': "Quote Required", 
            'stock': "0",
            'specifications': {
                'availability': 'Out of Stock'
            },
            'price_tiers': []
        }
        return [default_option]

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

def json_data_structure():
    data = {
        "product": [
            {   
                "id": "",
                "url": "",
                # "flag" : [],
                "location": [],
                "company_name": "",
                "part_number": "",
                "product_name": "",
                "product_description": "",
                "image_links": [],
                "country_of_origin": [],
                "minimum_order_quantity": "",
                "minimum_order_quantity_total_price": "",
                "total_stock": "",
                "shipper_details": [],
                "product_technical_specifications": {},
            }
        ]
    }
    return data

def extract_images_urls(driver):
    all_images = []
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@id, 'swiper-wrapper')]"))
        )
        # Find all image slides using XPath
        image_slides = driver.find_elements(By.XPATH, "//div[contains(@id, 'swiper-wrapper')]//li[contains(@class, 'Image-Slide')]")

        if not image_slides:
            raise ValueError("No image slides found.")
        for slide in image_slides:
            try:
                # Get the anchor element using XPath
                anchor = slide.find_element(By.XPATH, ".//a[contains(@class, 'Product-Summary-ImageCarousel-slide')]")
                # Get image URL from data attributes using XPath and get_attribute
                data_large = anchor.get_attribute('data-large')
                data_image = anchor.get_attribute('data-image')
                # Find the img element using XPath
                img_element = slide.find_element(By.XPATH, ".//img")
                img_src = img_element.get_attribute('src')
                img_alt = img_element.get_attribute('alt')
                # Use the best available image URL (prioritizing data-large, then src, then data-image)
                final_image_url = data_large or img_src or data_image
                # Fix protocol-relative URLs
                if final_image_url and final_image_url.startswith('//'):
                    final_image_url = f'https:{final_image_url}'
                if final_image_url:
                    image_info = {
                        'image_url': final_image_url,
                        'alt_text': img_alt,
                        'data_large': data_large,
                        'data_image': data_image,
                        'src': img_src
                    }
                    all_images.append(image_info['image_url'])
                    # print(f"Found image: {img_alt} - {final_image_url}")
            except Exception as e:
                print(f"Error processing slide: {e}")
                continue
    except Exception as e:
        try:
            image_element = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, '//img[@class="Product-Summary-Image"]'))
            )
            # Get the most relevant image URL (prioritizing data-large, then src, then data-image)
            image_url = (
                image_element.get_attribute('data-large') or
                image_element.get_attribute('src') or
                image_element.get_attribute('data-image')
            )
            if image_url and image_url.startswith('//'):
                image_url = f'https:{image_url}'
            if image_url:
                all_images.append(image_url)
        except Exception as img_error:
            print(f"Could not extract images: {img_error}")
    return all_images

def extract_shipper_details(driver):
    all_shipping_details = []
    try:
        option_containers = driver.find_elements(By.XPATH, '//ul[@class="BuyingOptions-list ng-star-inserted"]//li[contains(@class, "BuyingOptions-option")]')
        for container in option_containers:
            option_data = {}
            # Option name
            try:
                option_data['name'] = container.find_element(By.XPATH, './/label[contains(@class, "BuyingOptions-checkboxLabel")]').text
            except:
                option_data['name'] = ""

            # Service fee
            service_fee_xpath = './/div[contains(@class, "BuyingOptions-reelFee")]//span[contains(@class, "BuyingOptions-reelFeeAmount")]'
            try:
                option_data['service_fee'] = container.find_element(By.XPATH, service_fee_xpath).text.strip()
            except:
                option_data['service_fee'] = ""

            # Shipping information
            try:
                option_data['shipping'] = container.find_element(By.XPATH, './/p[contains(@class, "BuyingOptions-shipsTitle")]').text.strip()
            except:
                option_data['shipping'] = ""

            # Stock information
            try:
                stock_text = container.find_element(By.XPATH, './/ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong').text
                if "parts" in stock_text.lower():
                    option_data['stock'] = stock_text.strip().split(" ")[0]
                else:
                    option_data['stock'] = stock_text.strip()
            except:
                option_data['stock'] = ""
                
            # Specifications from definition list
            specs = {}
            dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
            for dt in dt_elements:
                label = dt.text.strip().replace(":", "")
                try:
                    value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                    label = label.replace(" ", "_").lower()
                    specs[label] = value
                except:
                    continue

            option_data['specifications'] = specs

            # Price tiers
            tiers = []
            tier_buttons = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//button')
            for button in tier_buttons:
                try:
                    qty = button.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                    price = button.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                    tiers.append({'quantity': qty, 'price': price})
                except:
                    continue
            option_data['price_tiers'] = tiers
            all_shipping_details.append(option_data)

        return all_shipping_details
    
    except Exception as e:
        print(f"Standard shipper details extraction failed: {e}")
        return all_shipping_details

def extract_technical_details(driver):
    try:
        specs_table = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.XPATH, '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'))
        )

        technical_specs = extract_specifications_properly(driver, specs_table)

        data = {}
        
        for key, value in technical_specs.items():
            # print(f"{key}: {value}")
            key = key.replace(" ", "_").lower()
            data[key] = value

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
                        spec_name = spec_name.replace(" ", "_").lower()
                        data[spec_name] = spec_value
            except Exception as e:
                print(f"Error processing tooltip element: {e}")
                if 'spec_name' in locals():
                    data[spec_name] = ""
        return data
    except Exception as e:
        print(f"Could not extract technical details: {e}")
        return {}

if __name__ == "__main__":
    driver = Driver(uc=True, headless=True)
    
    data = pd.read_csv("Arrow_data_extract.csv")
    print(data)
    output_json_list = []
    
    for url_index in range(len(data)):
        print(f"\n{'='*50}")
        print(f"Processing URL {url_index + 1}/{len(data)}")
        print(f"{'='*50}")
        
        # Json data structure
        product_data = json_data_structure()

        # adding id as an index
        url = data["Urls"][url_index]
        product_data['product'][0]['id'] = url_index

        try:
            driver.uc_open_with_reconnect(url, reconnect_time=10)

            # Open the URL with reconnect to bypass bot detection
            product_data['product'][0]['url'] = url

            # Wait for page load
            WebDriverWait(driver, 20).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
            time.sleep(2)

            # Check if stock is available
            has_stock = check_stock_availability(driver)

            # Extract location (breadcrumb)
            try:
                list_items = WebDriverWait(driver, 20).until(
                    EC.visibility_of_all_elements_located(
                        (By.XPATH, '//li[contains(@class, "Breadcrumb-item")]')
                    )
                )
                scraped_data = [item.text for item in list_items]
                print('Location', scraped_data)
                product_data["product"][0]["location"] = scraped_data
            except Exception as e:
                print(f"Could not extract location: {e}")
                product_data["product"][0]["location"] = []

            # Extract company name
            try:
                company_name_element = WebDriverWait(driver, 10).until(
                    EC.visibility_of_element_located(
                        (By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]')
                    )
                )
                company_name = company_name_element.text
                print(f"Company Name: {company_name}")
                product_data['product'][0]['company_name'] = company_name
            except Exception as e:
                print(f"Could not extract company name: {e}")
                product_data['product'][0]['company_name'] = ""

            # Extract part number
            try:
                part_number = WebDriverWait(driver, 10).until(
                    EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
                ).text
                print(f"Product ID: {part_number}")
                product_data['product'][0]['part_number'] = part_number
            except Exception as e:
                print(f"Could not extract part number: {e}")
                product_data['product'][0]['part_number'] = ""

            # Extract product name
            try:
                product_name = WebDriverWait(driver, 10).until(
                    EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
                ).text
                print(f"Product Name: {product_name}")
                product_data['product'][0]['product_name'] = product_name
            except Exception as e:
                print(f"Could not extract product name: {e}")
                product_data['product'][0]['product_name'] = ""

            # Extract product description
            try:
                product_description = WebDriverWait(driver, 10).until(
                    EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
                ).text
                print(f"Product Description: {product_description}")
                product_data['product'][0]['product_description'] = product_description
            except Exception as e:
                print(f"Could not extract product description: {e}")
                product_data['product'][0]['product_description'] = ""

            # Extracting product images
            try:
                product_data['product'][0]['image_links'] = extract_images_urls(driver)
                print("extract_images_urls: ", product_data['product'][0]['image_links'])
            except Exception as e:
                print(f"Could not extract images: {e}")
                product_data['product'][0]['image_links'] = []

            if has_stock:
                # Extract data for products with stock
                print("\n=== EXTRACTING DATA FOR PRODUCT WITH STOCK ===")
                
                try:
                    # Extracting minimum order quantity
                    minimum_order_quantity_element = WebDriverWait(driver, 10).until(
                        EC.visibility_of_element_located((
                            By.XPATH,
                            '(//label[contains(@class, "BuyingOptions-label")]//span[contains(@class, "BuyingOptions-caption")])[2]'
                        ))
                    )
                    minimum_order_quantity = minimum_order_quantity_element.text.split()[-1]
                    print(f"Minimum Order Quantity: {minimum_order_quantity}")
                    product_data['product'][0]['minimum_order_quantity'] = minimum_order_quantity
                except Exception as e:
                    print(f"Could not extract minimum order quantity: {e}")
                    product_data['product'][0]['minimum_order_quantity'] = "1"

                try:
                    # Extracting Price at minimum quantity
                    minimum_order_quantity_total_price = WebDriverWait(driver, 10).until(
                        EC.visibility_of_element_located((
                            By.XPATH,
                            '(//p[contains(@class, "BuyingOptions-subTitle BuyingOptions-total is-visible")]//span[contains(@class, "BuyingOptions-total-price ng-star-inserted")])[1]'
                        ))
                    ).text
                    print(f"minimum_order_quantity_total_price: {minimum_order_quantity_total_price}")
                    product_data['product'][0]['minimum_order_quantity_total_price'] = minimum_order_quantity_total_price
                except Exception as e:
                    print(f"Could not extract minimum order quantity total price: {e}")
                    product_data['product'][0]['minimum_order_quantity_total_price'] = ""
                
                try:
                    # Extract total stock
                    total_stock = WebDriverWait(driver, 10).until(
                        EC.visibility_of_element_located((By.XPATH, '//li[contains(text(), "In stock:")]'))
                    )
                    stock_value = total_stock.find_element(By.TAG_NAME, 'strong').text.strip()
                    stock_number = stock_value.strip().split(" ")[0]
                    product_data['product'][0]['total_stock'] = stock_number
                    print(f"Total Stock: {stock_number}")
                except Exception as e:
                    print(f"Could not extract total stock: {e}")
                    product_data['product'][0]['total_stock'] = "0"

                # Extract shipper details for products with stock
                try:
                    product_data['product'][0]['shipper_details'] = extract_shipper_details(driver)
                    print(f"Extracted {len(product_data['product'][0]['shipper_details'])} shipper details")
                except Exception as e:
                    print(f"Could not extract shipper details: {e}")
                    product_data['product'][0]['shipper_details'] = []
                
            else:
                # Extract data for products with no stock
                print("\n=== EXTRACTING DATA FOR PRODUCT WITH NO STOCK ===")
                
                # Extract minimum order quantity for no stock products
                product_data['product'][0]['minimum_order_quantity'] = extract_no_stock_minimum_order_quantity(driver)
                product_data['product'][0]['minimum_order_quantity_total_price'] = 'Quote Required'
                product_data['product'][0]['total_stock'] = '0'
                
                # Use
                print(f"No Stock - Minimum Order Quantity: {product_data['product'][0]['minimum_order_quantity']}")
                print(f"No Stock - Total Stock: {product_data['product'][0]['total_stock']}")


                product_data['product'][0]['shipper_details'] = extract_no_stock_shipper_details(driver)
                print(f"Extracted {len(product_data['product'][0]['shipper_details'])} shipper details")

        except: 
            print("ERRRRROOOORRR")






