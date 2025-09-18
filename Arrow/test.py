from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import pandas as pd
import psycopg2
import json
import random
import logging
from selenium.common.exceptions import TimeoutException, NoSuchElementException

logging.basicConfig(
    filename='existing_organizations.log',
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)

def extract_clean_text(element, driver):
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
        logging.error(f"Error extracting text: {e}")
        try:
            return element.text.strip()
        except:
            return ""
    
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
            try:
                text = li.text.strip()
                if "In stock:" in text:
                    try:
                        strong_element = li.find_element(By.TAG_NAME, 'strong')
                        buying_info['stock_info']['in_stock'] = strong_element.text.strip()
                    except NoSuchElementException:
                        logging.warning("In-stock <strong> element not found.")
                        buying_info['stock_info']['in_stock'] = None
                elif "Price:" in text:
                    try:
                        strong_element = li.find_element(By.TAG_NAME, 'strong')
                        buying_info['stock_info']['mobile_price'] = strong_element.text.strip()
                    except NoSuchElementException:
                        logging.warning("Price <strong> element not found.")
                        buying_info['stock_info']['mobile_price'] = None
            except Exception as e:
            logging.error(f"Error locating mobile price element: {e}")

        # Create a shipper detail entry for no stock scenario
        try:
            no_stock_shipper = {
                'name': 'No Stock Available',
                'service_fee': '',
                'shipping': 'Quote Required',
                'stock': '0',
                'specifications': {
                    'manufacturer_lead_time': no_stock_info['other_options'].get('manufacturer_lead_time', ''),
                    'availability': 'Out of Stock'
                },
                'price_tiers': no_stock_info['pricing_tiers']
            }

            no_stock_info['shipper_details'].append(no_stock_shipper)
        except Exception as e:
            logging.error(f"Error creating no stock shipper details: {e}")

    except Exception as e:
        logging.error(f"Error extracting no stock data: {e}")

    return no_stock_info

def extract_no_stock_shipper_details(driver):
    """
    Extract shipper details when no stock is available
    """
    all_shipping_details = []
    try:
        # Look for the no stock buying options container
        try:
            option_containers = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-list")]//li[contains(@class, "BuyingOptions-option")]')
        except Exception as e:
            logging.error(f"Error finding option containers: {e}")
            return all_shipping_details

        for container in option_containers:
            option_data = {}
            option_data['name'] = "No Stock Available"
            option_data['service_fee'] = ""
            option_data['shipping'] = ""
            option_data['stock'] = "0"

            # Specifications from definition list
            specs = {}
            try:
                dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
                for dt in dt_elements:
                    try:
                        label = dt.text.strip().replace(":", "").replace(" ", "_").lower()
                        value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                        specs[label] = value
                    except Exception as e:
                        logging.error(f"Error extracting specification: {e}")
                        continue
            except Exception as e:
                logging.error(f"Error extracting specification elements: {e}")
            option_data['specifications'] = specs

            # Price tiers for no stock scenario
            tiers = []
            try:
                tier_rows = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
                for row in tier_rows:
                    try:
                        qty = row.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                        price = row.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                        tiers.append({'quantity': qty, 'price': price})
                    except Exception as e:
                        logging.error(f"Error extracting price tier: {e}")
                        continue
            except Exception as e:
                logging.error(f"Error extracting price tier elements: {e}")

            option_data['price_tiers'] = tiers
            all_shipping_details.append(option_data)

        return all_shipping_details

    except Exception as e:
        logging.error(f"No stock shipper details extraction failed: {e}")
        return all_shipping_details

def scrap_product_data(conn, item_data, driver):
    """
    This function is the "worker". It processes a single data item.
    """
    product_id = None
    url = None
    
    try:
        product_id, url = item_data
        print(f"🚀 Worker starting for URL: {url}")
    
        product_data = json_data_structure()
        
        # This is your original scraping logic, now correctly placed
        product_data['product'][0]['id'] = product_id
        product_data['product'][0]['url'] = url
        driver.uc_open_with_reconnect(url, reconnect_time=10)
        try:
            WebDriverWait(driver, 20).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
        except TimeoutException:
            logging.warning("Page load timeout, but continuing...")
        except Exception as e:
            logging.error(f"Error in webDriverWait: {e}")
        time.sleep(2)

        # Extract breadcrumb/location information
        try:
            list_items = WebDriverWait(driver, 10).until(
                EC.visibility_of_all_elements_located(
                    (By.XPATH, '//li[contains(@class, "Breadcrumb-item")]')
                )
            )
            scraped_data = [item.text for item in list_items]
            product_data["product"][0]["location"] = scraped_data
        except TimeoutException:
            logging.warning("Breadcrumb items not found within timeout")
            product_data['product'][0]['location'] = []
        except Exception as e:
            logging.error(f"Error in category and subcategory part: {e}")
            product_data['product'][0]['location'] = []
        
        # Extract company name
        try:
            company_name_element = WebDriverWait(driver, 3).until(
                EC.visibility_of_element_located(
                    (By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]')
                )
            )
            company_name = company_name_element.text
            product_data['product'][0]['company_name'] = company_name
        except TimeoutException:
            logging.warning("Company name element not found within timeout")
            product_data['product'][0]['company_name'] = ""
        except Exception as e:
            logging.error(f"Error in company name: {e}")
            product_data['product'][0]['company_name'] = ""

        # Extract part number
        try:
            part_number = WebDriverWait(driver, 3).until(
                EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
            ).text
            print(f"Product ID: {part_number}")
            product_data['product'][0]['part_number'] = part_number
        except TimeoutException:
            logging.warning("Part number element not found within timeout")
            product_data['product'][0]['part_number'] = ""
        except Exception as e:
            logging.error(f"Error in part number: {e}")
            product_data['product'][0]['part_number'] = ""

        # Extract product name
        try:
            product_name = WebDriverWait(driver, 3).until(
                EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
            ).text
            product_data['product'][0]['product_name'] = product_name
        except TimeoutException:
            logging.warning("Product name element not found within timeout")
            product_data['product'][0]['product_name'] = ""
        except Exception as e:
            logging.error(f"Error in product name: {e}")
            product_data['product'][0]['product_name'] = ""

        # Extract product description
        try:
            product_description = WebDriverWait(driver, 3).until(
                EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
            ).text
            product_data['product'][0]['product_description'] = product_description
        except TimeoutException:
            logging.warning("Product description element not found within timeout")
            product_data['product'][0]['product_description'] = ""
        except Exception as e:
            logging.error(f"Error in description: {e}")
            product_data['product'][0]['product_description'] = ""

        # Extracting product images
        product_data['product'][0]['image_links'] = extract_images_urls(driver)
        
        # Check stock availability
        has_stock = check_stock_availability(driver)

        if has_stock:
            # Extract minimum order quantity
            try:
                minimum_order_quantity = WebDriverWait(driver, 3).until(
                    EC.visibility_of_element_located((
                        By.XPATH,
                        '(//label[contains(@class, "BuyingOptions-label")]//span[contains(@class, "BuyingOptions-caption")])[2]'
                    ))
                ).text

                print(f"Minimum Order Quantity: {minimum_order_quantity}")
                product_data['product'][0]['minimum_order_quantity'] = minimum_order_quantity
            except TimeoutException:
                logging.warning("Minimum order quantity element not found within timeout")
                product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"
            except Exception as e:
                logging.error(f"Here we have stock but error in fetching minimum_order_quantity: {e}")
                product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"

            # Extracting Price at minimum quantity
            try:
                minimum_order_quantity_total_price = WebDriverWait(driver, 3).until(
                    EC.visibility_of_element_located((
                        By.XPATH,
                        '(//p[contains(@class, "BuyingOptions-subTitle BuyingOptions-total is-visible")]//span[contains(@class, "BuyingOptions-total-price ng-star-inserted")])[1]'
                    ))
                ).text
                product_data['product'][0]['minimum_order_quantity_total_price'] = minimum_order_quantity_total_price
            except TimeoutException:
                logging.warning("Minimum order quantity total price element not found within timeout")
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"
            except Exception as e:
                logging.error(f"Here we have stock but error in fetching minimum_order_quantity_total_price: {e}")
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"

            # Extract total stock
            try:
                total_stock = WebDriverWait(driver, 3).until(
                    EC.visibility_of_element_located((By.XPATH, '//li[contains(text(), "In stock:")]'))
                )
                stock_value = total_stock.find_element(By.TAG_NAME, 'strong').text.strip()
                product_data['product'][0]['total_stock'] = stock_value.strip().split(" ")[0]
                print("product_data['product'][0]['total_stock']: ", product_data['product'][0]['total_stock'])
            except TimeoutException:
                logging.warning("Total stock element not found within timeout")
                product_data['product'][0]['total_stock'] = "0"
            except Exception as e:
                logging.error(f"Error in getting total stocks: {e}")
                product_data['product'][0]['total_stock'] = "0"

            # Extract shipper details
            product_data['product'][0]['shipper_details'] = extract_shipper_details(driver)
            
            # Country of origin
            try:
                country_list = []
                for item in product_data["product"][0]["shipper_details"]:
                    if 'specifications' in item and 'country_of_origin' in item['specifications']:
                        country_list.append(item["specifications"]["country_of_origin"])
                
                if country_list:
                    country_list = pd.unique(pd.Series(country_list))
                    product_data['product'][0]['country_of_origin'] = country_list.tolist()
                else:
                    product_data['product'][0]['country_of_origin'] = []
            except Exception as e:
                logging.error(f"Error in getting country of origin: {e}")
                product_data['product'][0]['country_of_origin'] = []

            # Technical Information
            product_data['product'][0]['product_technical_specifications'] = extract_technical_details(driver)
        else:
            # Extract data for products with no stock
            print("=== EXTRACTING DATA FOR PRODUCT WITH NO STOCK ===")
            
            # Extract no stock specific data
            try:
                no_stock_data = extract_no_stock_data(driver)
                try:
                    product_data['product'][0]['minimum_order_quantity'] = no_stock_data.get('minimum_quantity', "Minimum 1")
                except Exception as e:
                    logging.error(f"Error in extracting no_stock_data_function: {e}")
                    product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"
                
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"
                product_data['product'][0]['total_stock'] = '0'
                
                # Use no stock shipper details extraction
                product_data['product'][0]['shipper_details'] = extract_no_stock_shipper_details(driver)
                
                print(f"No Stock - Minimum Order Quantity: {product_data['product'][0]['minimum_order_quantity']}")
                print(f"No Stock - Total Stock: {product_data['product'][0]['total_stock']}")

                product_data['product'][0]['country_of_origin'] = []

                product_data['product'][0]['product_technical_specifications'] = extract_technical_details(driver)
            except Exception as e:
                logging.error(f"Error in no stocks: {e}")

        # Insert data into database
        insert_single_product(conn, product_data['product'][0])
        update_product_row(conn, product_id, product_data, True)
        print(f"✅ Worker finished successfully for URL: {url}")

    except Exception as e:
        if product_id and url:
            logging.error(f"❌ Worker failed for URL: {url}. Error: {e}")
        else:
            logging.error(f"❌ Worker failed during initialization. Error: {e}")
        
        # Try to update the row as failed if we have the product_id
        if product_id:
            try:
                update_product_row(conn, product_id, {}, False)
            except Exception as update_error:
                logging.error(f"Failed to update product row for failed scrape: {update_error}")


# The main execution block should be the orchestrator
if __name__ == "__main__":

    conn = connect_to_db()
    if not conn:
        logging.error("Database is not able to connect")
        exit()
    
    create_table(conn)

    batch_number = 1
    driver_restart_interval = 40
    request_count = 0

    driver = Driver(uc=True, headless=False)  # Initialize driver once before the loop

    try:
        while True:
            print(f"Batch number: {batch_number}")
            data_to_scrape = fetch_products_to_scrape(conn)
            
            # Break if there's no data to scrape
            if not data_to_scrape:
                print("No more data to scrape. Exiting loop.")
                break
            
            time.sleep(random.uniform(3, 6))
            
            k = 1
            for d in data_to_scrape:
                # Restart driver periodically to avoid memory issues or crashes
                if request_count > 0 and request_count % driver_restart_interval == 0:
                    print(f"Restarting driver after {request_count} requests...")
                    try:
                        driver.quit()
                    except Exception as e:
                        logging.error(f"Error quitting driver: {e}")
                    
                    try:
                        driver = Driver(uc=True, headless=False)
                        time.sleep(5)
                    except Exception as e:
                        logging.error(f"Error creating new driver: {e}")
                        break

                logging.info(f"\n\nFor url: {d[1]}\n")
                print(f"Scraping link number: {k}")
                scrap_product_data(conn, d, driver)
                k += 1
                request_count += 1
                
                # Add a small delay between requests
                time.sleep(random.uniform(1, 3))

            batch_number += 1

    except KeyboardInterrupt:
        logging.info("\nKeyboardInterrupt received. Stopping scraper gracefully.")
    except Exception as e:
        logging.error(f"Unexpected error in main loop: {e}")

    finally:
        try:
            if 'driver' in locals() and driver:
                driver.quit()
        except Exception as e:
            logging.error(f"Error quitting driver in finally block: {e}")
        
        try:
            if conn:
                conn.close()
        except Exception as e:
            logging.error(f"Error closing database connection: {e}")
                logging.error(f"Error processing stock element: {e}")
                continue
                
    except Exception as e:
        logging.error(f"Could not extract stock information: {e}")
    
    try:
        # Extract pricing tiers from ordered list
        price_tier_buttons = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//button')
        
        for button in price_tier_buttons:
            try:
                quantity_text = price_text = quantity_aria = price_aria = None

                try:
                    quantity_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                    quantity_text = quantity_span.text.strip()
                    quantity_aria = quantity_span.get_attribute('aria-label') or quantity_text
                except NoSuchElementException:
                    logging.warning("Quantity span not found in pricing tier button.")

                try:
                    price_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')
                    price_text = price_span.text.strip()
                    price_aria = price_span.get_attribute('aria-label') or price_text
                except NoSuchElementException:
                    logging.warning("Price span not found in pricing tier button.")

                tier_info = {
                    'quantity': quantity_text,
                    'price': price_text,
                    'quantity_description': quantity_aria,
                    'price_description': price_aria
                }

                buying_info['pricing_tiers'].append(tier_info)

            except Exception as e:
                logging.error(f"Error processing individual price tier: {e}")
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
        logging.error(f"Could not extract pricing tiers: {e}")
    
    try:
        # Extract other buying options from dl elements (if any)
        buying_options_elements = driver.find_elements(By.XPATH, '//dl[contains(@class, "BuyingOptions-labeledValues")]')
        
        for element in buying_options_elements:
            try:
                dt_elements = element.find_elements(By.TAG_NAME, 'dt')
                dd_elements = element.find_elements(By.TAG_NAME, 'dd')
                
                for dt, dd in zip(dt_elements, dd_elements):
                    try:
                        label = dt.text.strip().replace(":", "")
                        value = dd.text.strip()
                        if label and value:
                            buying_info['other_options'][label] = value
                    except Exception as e:
                        logging.error(f"Error extracting dt/dd pair: {e}")
                        continue
            except Exception as e:
                logging.error(f"Error processing buying options element: {e}")
                continue

        if buying_info['other_options']:
            for key, value in buying_info['other_options'].items():
                print(f"  {key}: {value}")
                
    except Exception as e:
        logging.error(f"Could not extract other buying options: {e}")
    
    return buying_info


def extract_specifications_properly(driver, specs_table):
    """
    Extract technical specifications with proper handling of aria-hidden elements
    """
    technical_specs = {}
    try:
        rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')
    except Exception as e:
        logging.error(f"Could not find specification rows: {e}")
        return technical_specs
    
    for row in rows:
        try:
            try:
                cells = row.find_elements(By.TAG_NAME, 'td')
            except Exception as e:
                logging.warning(f"Row has no <td> elements: {e}")
                continue

            if len(cells) >= 2:
                # --- Extract key ---
                key = None
                try:
                    key_cell = cells[0]
                    key = extract_clean_text(key_cell, driver)
                except Exception as e:
                    logging.error(f"Could not extract key cell text: {e}")
                    key = None

                # --- Extract value ---
                value = None
                try:
                    value_cell = cells[1]
                    try:
                        strong_elements = value_cell.find_elements(By.TAG_NAME, 'strong')
                        if strong_elements:
                            value = strong_elements[0].text.strip()
                        else:
                            value = extract_clean_text(value_cell, driver)

                    except Exception as e:
                        logging.warning(f"No <strong> element in value cell: {e}")
                        value = extract_clean_text(value_cell, driver)

                except Exception as e:
                    logging.error(f"Could not extract value cell text: {e}")
                    value = None

                if key and value:
                    technical_specs[key] = value
                else:
                    logging.warning("Key or value not found, skipping entry.")

            else:
                logging.warning("Row does not contain at least two <td> elements.")

        except Exception as e:
            logging.error(f"Error processing specification row: {e}")
            continue

    return technical_specs

def json_data_structure():
    data = {
        "product": [
            {   
                "id": "",
                "url": "",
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


def connect_to_db():
    """
    Establishes a connection to the PostgreSQL database.
    Replace the placeholder values with your actual database credentials.
    These details can be found in your pgAdmin4 server settings.
    """
    try:
        conn = psycopg2.connect(
            dbname="TestDatabase",  # The name of your database
            user="postgres",          # Your PostgreSQL username
            password="Pokey@09",      # Your PostgreSQL password
            host="localhost",              # Or the IP address of your server
            port="5432"                    # The default port for PostgreSQL
        )
        print("Database connection successful.")
        return conn
    except psycopg2.OperationalError as e:
        logging.error(f"Could not connect to the database: {e}")
        return None

def insert_single_product(conn, product):
    if not conn:
        return

    insert_query = """
        INSERT INTO product_data (
            url, location, company_name, part_name, product_name, product_description,
            image_links, country_of_origin, minimum_order_quantity,
            minimum_order_quantity_total_price, total_stock, shipper_details,
            product_technical_specifications
        ) VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s,
            %s
        )
        ON CONFLICT (url) DO UPDATE SET
        location = EXCLUDED.location,
        company_name = EXCLUDED.company_name,
        part_name = EXCLUDED.part_name,
        product_name = EXCLUDED.product_name,
        product_description = EXCLUDED.product_description,
        image_links = EXCLUDED.image_links,
        country_of_origin = EXCLUDED.country_of_origin,
        minimum_order_quantity = EXCLUDED.minimum_order_quantity,
        minimum_order_quantity_total_price = EXCLUDED.minimum_order_quantity_total_price,
        total_stock = EXCLUDED.total_stock,
        shipper_details = EXCLUDED.shipper_details,
        product_technical_specifications = EXCLUDED.product_technical_specifications;
    """

    try:
        with conn.cursor() as cur:
            # Clean minimum order quantity
            min_qty_raw = product.get("minimum_order_quantity", "")
            min_qty = int(''.join(filter(str.isdigit, min_qty_raw)) or 0)
            
            # Clean total stock
            total_stock_raw = product.get("total_stock", "")
            if isinstance(total_stock_raw, str):
                total_stock = int(total_stock_raw.replace(",", "") if total_stock_raw else 0)
            else:
                total_stock = int(total_stock_raw or 0)
            
            # Clean price
            price_raw = product.get("minimum_order_quantity_total_price", "")
            price_clean = price_raw.replace('$', '') if price_raw else None

            cur.execute(insert_query, (
                product.get("url"),
                product.get("location"),
                product.get("company_name"),
                product.get("part_number"),
                product.get("product_name"),
                product.get("product_description"),
                product.get("image_links"),
                product.get("country_of_origin"),
                min_qty,
                price_clean,
                total_stock,
                json.dumps(product.get("shipper_details", [])),
                json.dumps(product.get("product_technical_specifications"))
            ))
            conn.commit()
            print("Product inserted successfully.")
    except psycopg2.Error as e:
        logging.error(f"Error inserting product: {e}")
        conn.rollback()
    except Exception as e:
        logging.error(f"Unexpected error during insertion: {e}")
        conn.rollback()

def create_table(conn):
    """
    Creates a new table named 'product_data' if it does not already exist.
    """
    if not conn:
        return

    # A cursor is used to perform database operations in Python
    with conn.cursor() as cur:
        try:
            # SQL command to create a table
            create_table_query = """
            CREATE TABLE IF NOT EXISTS product_data (
                id SERIAL PRIMARY KEY,
                url TEXT UNIQUE,
                location TEXT[],
                company_name TEXT,
                part_name TEXT,
                product_name TEXT,
                product_description TEXT,
                image_links TEXT[],
                country_of_origin TEXT[],
                minimum_order_quantity INTEGER,
                minimum_order_quantity_total_price NUMERIC,
                total_stock INTEGER,
                shipper_details JSONB,
                product_technical_specifications JSONB
            );
            """
            cur.execute(create_table_query)
            # Commit the transaction to make the changes permanent
            conn.commit()
            print("Table 'product_data' created successfully or already exists.")
        except psycopg2.Error as e:
            logging.error(f"Error creating table: {e}")
            # Rollback the transaction in case of an error
            conn.rollback()

def extract_images_urls(driver):
    all_images = []
    try:
        WebDriverWait(driver, 2).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@id, 'swiper-wrapper')]"))
        )
        # Find all image slides using XPath
        image_slides = driver.find_elements(By.XPATH, "//div[contains(@id, 'swiper-wrapper')]//li[contains(@class, 'Image-Slide')]")

        if not image_slides:
            logging.info("No Image Slides Found")

        for slide in image_slides:
            try:
                anchor = slide.find_element(By.XPATH, ".//a[contains(@class, 'Product-Summary-ImageCarousel-slide')]")
                data_large = anchor.get_attribute('data-large')
                data_image = anchor.get_attribute('data-image')
                img_element = slide.find_element(By.XPATH, ".//img")
                img_src = img_element.get_attribute('src')
                img_alt = img_element.get_attribute('alt')

                final_image_url = data_large or img_src or data_image

                if final_image_url and final_image_url.startswith('//'):
                    final_image_url = f'https:{final_image_url}'

                if final_image_url:
                    all_images.append(final_image_url)
            except Exception as e:
                logging.error(f"Error processing slide: {e}")
                continue
    except TimeoutException:
        logging.info("Single image present, so getting error for multi image component")
        try:
            image_element = WebDriverWait(driver, 2).until(
                EC.presence_of_element_located((By.XPATH, '//img[@class="Product-Summary-Image"]'))
            )
            
            image_url = (
                image_element.get_attribute('data-large') or
                image_element.get_attribute('src') or
                image_element.get_attribute('data-image')
            )
            if image_url and image_url.startswith('//'):
                image_url = f'https:{image_url}'

            if image_url:
                all_images.append(image_url)
        except TimeoutException:
            logging.warning("No images found")
        except Exception as e:
            logging.error(f"Error extracting single image: {e}")
    except Exception as e:
        logging.error(f"Error extracting images: {e}")

    return all_images


def extract_shipper_details(driver):
    all_shipping_details = []

    try:
        option_containers = driver.find_elements(By.XPATH, '//ul[@class="BuyingOptions-list ng-star-inserted"]//li[contains(@class, "BuyingOptions-option")]')
    except Exception as e:
        logging.error(f"Could not find option containers: {e}")
        return all_shipping_details

    for container in option_containers:
        option_data = {}

        # --- Option name ---
        try:
            option_data['name'] = container.find_element(By.XPATH, './/label[contains(@class, "BuyingOptions-checkboxLabel")]').text.strip()
        except NoSuchElementException:
            logging.warning("Option name label not found.")
            option_data['name'] = None

        # --- Service fee ---
        try:
            service_fee = container.find_element(By.XPATH, './/div[contains(@class, "BuyingOptions-reelFee")]//span[contains(@class, "BuyingOptions-reelFeeAmount")]')
            option_data['service_fee'] = service_fee.text.strip()
        except NoSuchElementException:
            logging.warning("Service fee element not found.")
            option_data['service_fee'] = None

        # --- Shipping information ---
        try:
            shipping_info = container.find_element(By.XPATH, './/p[contains(@class, "BuyingOptions-shipsTitle")]')
            option_data['shipping'] = shipping_info.text.strip()
        except NoSuchElementException:
            logging.warning("Shipping information not found.")
            option_data['shipping'] = None

        # --- Stock information ---
        try:
            stock_text = container.find_element(By.XPATH, './/ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong').text.strip()
            if "parts" in stock_text.lower():
                option_data['stock'] = stock_text.split(" ")[0]

        except NoSuchElementException:
            logging.warning("Stock information not found.")
            option_data['stock'] = None

        # --- Specifications (definition list) ---
        specs = {}
        try:
            dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
            for dt in dt_elements:
                try:
                    label = dt.text.strip().replace(":", "")
                    value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                    label = label.replace(" ", "_").lower()
                    specs[label] = value
                except NoSuchElementException:
                    logging.warning(f"No matching <dd> found for specification label: {label}")
                    continue
                except Exception as e:
                    logging.error(f"Error extracting specification: {e}")
                    continue
        except Exception as e:
            logging.error(f"Error extracting specifications: {e}")

        option_data['specifications'] = specs

        # --- Price tiers ---
        tiers = []
        try:
            tier_buttons = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//button')
            for button in tier_buttons:
                try:
                    qty = button.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                    price = button.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                    tiers.append({'quantity': qty, 'price': price})
                except NoSuchElementException:
                    logging.warning("One or more elements (quantity/price) missing in a price tier button.")
                    continue
                except Exception as e:
                    logging.error(f"Error extracting price tier: {e}")
                    continue
        except Exception as e:
            logging.error(f"Error extracting price tiers: {e}")
        option_data['price_tiers'] = tiers

        all_shipping_details.append(option_data)

    return all_shipping_details


def extract_technical_details(driver):
    data = {}

    try:
        specs_table = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((
                By.XPATH,
                '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'
            ))
        )
    except TimeoutException:
        logging.info("Specifications table not found within timeout.")
        return data
    except Exception as e:
        logging.error(f"Unexpected error locating specifications table: {e}")
        return data

    # Extract the base technical specifications
    try:
        technical_specs = extract_specifications_properly(driver, specs_table)
        for key, value in technical_specs.items():
            normalized_key = key.replace(" ", "_").lower()
            data[normalized_key] = value
    except Exception as e:
        logging.error(f"Error extracting base specifications: {e}")

    # Extract tooltip-based specs
    try:
        tooltip_elements = specs_table.find_elements(By.XPATH, './/span[@role="tooltip"]')
    except Exception as e:
        logging.error(f"Error finding tooltip elements: {e}")
        tooltip_elements = []

    for tooltip_element in tooltip_elements:
        spec_name = None  # Initialize to handle fallback in except
        try:
            aria_label = tooltip_element.get_attribute('aria-label')
            if aria_label and "Tooltip:" in aria_label:
                parts = aria_label.split("Tooltip:")
                spec_name = parts[0].strip().rstrip('.')
                spec_description = parts[1].strip()

                # Try to get the corresponding row and value
                try:
                    row = tooltip_element.find_element(By.XPATH, './ancestor::tr')
                    value_cell = row.find_element(By.XPATH, './td[2]')
                except NoSuchElementException:
                    logging.warning(f"Row or value cell not found for tooltip '{spec_name}'.")
                    if spec_name:
                        data[spec_name.replace(" ", "_").lower()] = None
                    continue

                try:
                    strong_element = value_cell.find_element(By.TAG_NAME, 'strong')
                    spec_value = strong_element.text.strip()
                except NoSuchElementException:
                    logging.warning(f"Hidden element technical specification for {spec_name}")
                    spec_value = None

                if spec_name:
                    normalized_key = spec_name.replace(" ", "_").lower()
                    data[normalized_key] = spec_value

        except Exception as e:
            logging.error(f"Error processing tooltip element: {e}")
            if spec_name:
                data[spec_name.replace(" ", "_").lower()] = ""

    return data

def fetch_products_to_scrape(conn):
    comp_data = ["4D Systems", "8 DEVICES", "Abracon"]
    query = """
        SELECT id, product_url
        FROM company_products_link
        WHERE flag = FALSE
        AND company_name = ANY(%s)
        LIMIT 40;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (comp_data,))  # Pass list as a tuple for %s
            return cur.fetchall()  # list of (id, product_url)
    except Exception as e:
        logging.error(f"Error fetching products from company_products_link: {e}")
        return []


def update_product_row(conn, product_id, scraped_data, success=True):
    if not success:
        return
    query = """
        UPDATE company_products_link
        SET flag = %s
        WHERE id = %s;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (
                success,
                product_id
            ))
            conn.commit()
            print(f"✅ Updated product ID {product_id}")
    except Exception as e:
        logging.error(f"❌ Update failed for ID {product_id}: {e}")
        conn.rollback()

def check_stock_availability(driver):
    """
    Check if the product has stock available or not
    Returns: True if stock available, False if no stock
    """
    try:
        no_stock_element = driver.find_elements(By.XPATH, '//h2[contains(@class, "BuyingOptions-title") and contains(text(), "No Stock Available")]')
        if no_stock_element:
            print("No Stock Available detected")
            return False
        else:
            logging.info("No stock element not present")
        
        # Check for stock information in the normal flow
        stock_elements = driver.find_elements(By.XPATH, '//li[contains(text(), "In stock:")]')
        if stock_elements:
            print("Stock Available detected")
            return True
        else:
            logging.info("Stock Element not present")
        
        # Default to assuming stock is available if we can't determine
        return True
        
    except Exception as e:
        logging.error(f"Error checking stock availability: {e}")
        return True

def extract_no_stock_data(driver):
    """
    Extract data when product has no stock available
    """
    no_stock_info = {
        'stock_info': {
            'in_stock': '0',
            'mobile_price': 'Quote Required'
        },
        'pricing_tiers': [],
        'other_options': {},
        'shipper_details': []
    }

    try:
        try:
            minimum_qty_element = driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption") and contains(text(), "Minimum")]')
            if minimum_qty_element:
                try:
                    minimum_qty = minimum_qty_element[0].text.strip().replace("Minimum", "").strip()
                    no_stock_info['minimum_quantity'] = minimum_qty
                    print(f"Minimum Quantity: {minimum_qty}")
                except Exception as e:
                    logging.error(f"Error extracting minimum quantity text: {e}")
        except Exception as e:
            logging.error(f"Error locating minimum quantity element: {e}")

        # Extract increment information
        try:
            increment_element = driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption") and contains(text(), "Increments of")]')
            if increment_element:
                try:
                    increment = increment_element[0].text.strip().replace("Increments of", "").strip()
                    no_stock_info['increment'] = increment
                    print(f"Increment: {increment}")
                except Exception as e:
                    logging.error(f"Error extracting increment text: {e}")
        except Exception as e:
            logging.error(f"Error locating increment element: {e}")

        # Extract manufacturer lead time
        try:
            lead_time_element = driver.find_elements(By.XPATH, '//dt[contains(text(), "Manufacturer Lead Time:")]/following-sibling::dd[1]')
            if lead_time_element:
                try:
                    lead_time = lead_time_element[0].text.strip()
                    no_stock_info['other_options']['manufacturer_lead_time'] = lead_time
                    print(f"Manufacturer Lead Time: {lead_time}")
                except Exception as e:
                    logging.error(f"Error extracting manufacturer lead time text: {e}")
        except Exception as e:
            logging.error(f"Error locating manufacturer lead time element: {e}")

        # Extract pricing tiers (even when no stock)
        try:
            price_tier_rows = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
            for row in price_tier_rows:
                try:
                    quantity_span = row.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                    price_span = row.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')

                    quantity_text = quantity_span.text.strip()
                    price_text = price_span.text.strip()

                    tier_info = {
                        'quantity': quantity_text,
                        'price': price_text,
                        'quantity_description': quantity_text,
                        'price_description': price_text
                    }

                    no_stock_info['pricing_tiers'].append(tier_info)
                    print(f"No Stock Price Tier - Quantity: {quantity_text} | Price: {price_text}")
                except Exception as e:
                    logging.error(f"Error processing no stock price tier row: {e}")
                    continue
        except Exception as e:
            logging.error(f"Error locating price tier rows: {e}")

        # Extract mobile price (for small screens)
        try:
            mobile_price_element = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong')
            if mobile_price_element:
                try:
                    mobile_price = mobile_price_element[0].text.strip()
                    no_stock_info['stock_info']['mobile_price'] = mobile_price
                    print(f"Mobile Price: {mobile_price}")
                except Exception as e:
                    logging.error(f"Error extracting mobile price text: {e}")
        except Exception as e: