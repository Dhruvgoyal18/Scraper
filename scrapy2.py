from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import pandas as pd
import random
import logging
from selenium.common.exceptions import TimeoutException, WebDriverException

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class RobustScraper:
    def __init__(self):
        self.driver = None
        self.iteration_count = 0
        self.max_iterations_per_driver = 5  # Reduced to 5 iterations per driver
        self.failed_urls = []
        self.success_count = 0
        
    def create_new_driver(self):
        """Create a new driver instance"""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("Previous driver closed")
            except Exception as e:
                logger.warning(f"Error closing previous driver: {e}")
        
        # Random delays between driver creation
        delay = random.uniform(3, 7)
        logger.info(f"Waiting {delay:.2f} seconds before creating new driver")
        time.sleep(delay)
        
        try:
            # Create new driver with basic configuration
            self.driver = Driver(
                uc=True, 
                headless=True
            )
            self.iteration_count = 0
            logger.info("Created new driver successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to create new driver: {e}")
            return False
    
    def should_rotate_driver(self):
        """Check if driver should be rotated"""
        return self.iteration_count >= self.max_iterations_per_driver
    
    def random_delay(self, min_seconds=2, max_seconds=6):
        """Add random delay to avoid detection"""
        delay = random.uniform(min_seconds, max_seconds)
        time.sleep(delay)
        logger.info(f"Random delay: {delay:.2f} seconds")
    
    def extract_clean_text(self, element):
        """Extract text from an element while properly handling aria-hidden spans."""
        try:
            aria_label = element.get_attribute('aria-label')
            if aria_label:
                if "Tooltip:" in aria_label:
                    return aria_label.split("Tooltip:")[0].strip().rstrip('.')
                return aria_label.strip()
            
            self.driver.execute_script("""
                var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
                for (var i = 0; i < ariaHiddenElements.length; i++) {
                    ariaHiddenElements[i].style.display = 'none';
                }
            """, element)
            
            text = element.text.strip()
            
            self.driver.execute_script("""
                var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
                for (var i = 0; i < ariaHiddenElements.length; i++) {
                    ariaHiddenElements[i].style.display = '';
                }
            """, element)
            
            return text
        except Exception as e:
            logger.warning(f"Error extracting text: {e}")
            return element.text.strip() if element else ""

    def extract_buying_options_and_pricing(self):
        """Extract comprehensive buying options including stock and pricing tiers"""
        buying_info = {
            'stock_info': {},
            'pricing_tiers': [],
            'other_options': {}
        }
        
        try:
            stock_elements = self.driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues")]//li')
            
            for li in stock_elements:
                text = li.text.strip()
                if "In stock:" in text:
                    strong_element = li.find_element(By.TAG_NAME, 'strong')
                    stock_value = strong_element.text.strip()
                    buying_info['stock_info']['in_stock'] = stock_value
                elif "Price:" in text:
                    strong_element = li.find_element(By.TAG_NAME, 'strong')
                    price_value = strong_element.text.strip()
                    buying_info['stock_info']['mobile_price'] = price_value
                    
        except Exception as e:
            logger.warning(f"Could not extract stock information: {e}")
        
        try:
            price_tier_buttons = self.driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//button')
            
            for button in price_tier_buttons:
                try:
                    quantity_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                    price_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')
                    
                    quantity_text = quantity_span.text.strip()
                    price_text = price_span.text.strip()
                    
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
                    logger.warning(f"Error processing individual price tier: {e}")
                    continue
        
        except Exception as e:
            logger.warning(f"Could not extract pricing tiers: {e}")
        
        return buying_info

    def extract_specifications_properly(self, specs_table):
        """Extract technical specifications with proper handling of aria-hidden elements"""
        technical_specs = {}
        rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')
        
        for row in rows:
            try:
                cells = row.find_elements(By.TAG_NAME, 'td')
                if len(cells) >= 2:
                    key_cell = cells[0]
                    key = self.extract_clean_text(key_cell)
                    
                    value_cell = cells[1]
                    strong_element = value_cell.find_element(By.TAG_NAME, 'strong') if value_cell.find_elements(By.TAG_NAME, 'strong') else None
                    
                    if strong_element:
                        value = strong_element.text.strip()
                    else:
                        value = self.extract_clean_text(value_cell)
                    
                    if key and value:
                        technical_specs[key] = value
                        
            except Exception as e:
                logger.warning(f"Error processing row: {e}")
                continue
        
        return technical_specs

    def json_data_structure(self):
        """Create JSON data structure template"""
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

    def extract_images_urls(self):
        """Extract product images URLs"""
        all_images = []
        try:
            WebDriverWait(self.driver, 5).until(
                EC.presence_of_element_located((By.XPATH, "//div[contains(@id, 'swiper-wrapper')]"))
            )
            image_slides = self.driver.find_elements(By.XPATH, "//div[contains(@id, 'swiper-wrapper')]//li[contains(@class, 'Image-Slide')]")

            if not image_slides:
                raise ValueError("No image slides found.")
                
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
                    logger.warning(f"Error processing slide: {e}")
                    continue
                    
        except Exception as e:
            try:
                image_element = WebDriverWait(self.driver, 5).until(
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
            except Exception as e2:
                logger.warning(f"Could not extract any images: {e2}")
                
        return all_images

    def extract_shipper_details(self):
        """Extract shipper details and options"""
        all_shipping_details = []
        try:
            option_containers = self.driver.find_elements(By.XPATH, '//ul[@class="BuyingOptions-list ng-star-inserted"]//li[contains(@class, "BuyingOptions-option")]')
            for container in option_containers:
                option_data = {}
                
                try:
                    option_data['name'] = container.find_element(By.XPATH, './/label[contains(@class, "BuyingOptions-checkboxLabel")]').text
                except:
                    option_data['name'] = ""

                try:
                    service_fee_xpath = './/div[contains(@class, "BuyingOptions-reelFee")]//span[contains(@class, "BuyingOptions-reelFeeAmount")]'
                    option_data['service_fee'] = container.find_element(By.XPATH, service_fee_xpath).text.strip()
                except:
                    option_data['service_fee'] = ""

                try:
                    option_data['shipping'] = container.find_element(By.XPATH, './/p[contains(@class, "BuyingOptions-shipsTitle")]').text.strip()
                except:
                    option_data['shipping'] = ""

                try:
                    stock_text = container.find_element(By.XPATH, './/ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong').text
                    if "parts" in stock_text.lower():
                        option_data['stock'] = stock_text.strip().split(" ")[0]
                except:
                    option_data['stock'] = ""
                    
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

        except Exception as e:
            logger.warning(f"Shipper details extraction failed: {e}")
            
        return all_shipping_details

    def extract_technical_details(self):
        """Extract technical specifications"""
        try:
            specs_table = WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.XPATH, '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'))
            )

            technical_specs = self.extract_specifications_properly(specs_table)

            data = {}
            
            for key, value in technical_specs.items():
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

                        row = tooltip_element.find_element(By.XPATH, './ancestor::tr')
                        value_cell = row.find_element(By.XPATH, './td[2]')
                        strong_element = value_cell.find_element(By.TAG_NAME, 'strong') if value_cell.find_elements(By.TAG_NAME, 'strong') else None
                        
                        if strong_element:
                            spec_value = strong_element.text.strip()
                            spec_name = spec_name.replace(" ", "_").lower()
                            data[spec_name] = spec_value
                except Exception as e:
                    logger.warning(f"Error processing tooltip element: {e}")
                    
            return data
            
        except Exception as e:
            logger.error(f"Could not extract technical details: {e}")
            return {}

    def process_single_url(self, url, url_index):
        """Process a single URL with error handling"""
        product_data = self.json_data_structure()
        product_data['product'][0]['id'] = url_index
        product_data['product'][0]['url'] = url
        
        try:
            # Navigate to URL with retry mechanism
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    self.driver.uc_open_with_reconnect(url, reconnect_time=5)
                    break
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise e
                    logger.warning(f"Attempt {attempt + 1} failed for URL {url}: {e}")
                    time.sleep(random.uniform(3, 6))

            # Wait for page load
            WebDriverWait(self.driver, 5).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
            self.random_delay(2, 4)

            # Extract location/breadcrumb
            try:
                list_items = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_all_elements_located(
                        (By.XPATH, '//li[contains(@class, "Breadcrumb-item")]')
                    )
                )
                scraped_data = [item.text for item in list_items]
                product_data["product"][0]["location"] = scraped_data
            except TimeoutException:
                logger.warning(f"Could not extract location for URL {url}")
                product_data["product"][0]["location"] = []

            # Extract company name
            try:
                company_name_element = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located(
                        (By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]')
                    )
                )
                company_name = company_name_element.text
                product_data['product'][0]['company_name'] = company_name
            except TimeoutException:
                logger.warning(f"Could not extract company name for URL {url}")
                product_data['product'][0]['company_name'] = ""

            # Extract part number
            try:
                part_number = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
                ).text
                product_data['product'][0]['part_number'] = part_number
            except TimeoutException:
                logger.warning(f"Could not extract part number for URL {url}")
                product_data['product'][0]['part_number'] = ""

            # Extract product name
            try:
                product_name = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
                ).text
                product_data['product'][0]['product_name'] = product_name
            except TimeoutException:
                logger.warning(f"Could not extract product name for URL {url}")
                product_data['product'][0]['product_name'] = ""

            # Extract product description
            try:
                product_description = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
                ).text
                product_data['product'][0]['product_description'] = product_description
            except TimeoutException:
                logger.warning(f"Could not extract product description for URL {url}")
                product_data['product'][0]['product_description'] = ""

            # Extract images
            product_data['product'][0]['image_links'] = self.extract_images_urls()

            # Extract minimum order quantity
            try:
                minimum_order_quantity = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located((
                        By.XPATH,
                        '(//label[contains(@class, "BuyingOptions-label")]//span[contains(@class, "BuyingOptions-caption")])[2]'
                    ))
                ).text
                minimum_order_quantity = minimum_order_quantity.split()[-1]
                product_data['product'][0]['minimum_order_quantity'] = minimum_order_quantity
            except TimeoutException:
                logger.warning(f"Could not extract minimum order quantity for URL {url}")
                product_data['product'][0]['minimum_order_quantity'] = ""

            # Extract price at minimum quantity
            try:
                minimum_order_quantity_total_price = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located((
                        By.XPATH,
                        '(//p[contains(@class, "BuyingOptions-subTitle BuyingOptions-total is-visible")]//span[contains(@class, "BuyingOptions-total-price ng-star-inserted")])[1]'
                    ))
                ).text
                product_data['product'][0]['minimum_order_quantity_total_price'] = minimum_order_quantity_total_price
            except TimeoutException:
                logger.warning(f"Could not extract minimum order quantity total price for URL {url}")
                product_data['product'][0]['minimum_order_quantity_total_price'] = ""
            
            # Extract total stock
            try:
                total_stock = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located((By.XPATH, '//li[contains(text(), "In stock:")]'))
                )
                stock_value = total_stock.find_element(By.TAG_NAME, 'strong').text.strip()
                product_data['product'][0]['total_stock'] = stock_value.strip().split(" ")[0]
            except TimeoutException:
                logger.warning(f"Could not extract total stock for URL {url}")
                product_data['product'][0]['total_stock'] = ""

            # Extract shipper details
            product_data['product'][0]['shipper_details'] = self.extract_shipper_details()
            
            # Extract country of origin
            country_list = []
            for item in product_data["product"][0]["shipper_details"]:
                if "country_of_origin" in item.get("specifications", {}):
                    country_list.append(item["specifications"]["country_of_origin"])
            country_list = pd.unique(pd.Series(country_list)) if country_list else []
            product_data['product'][0]['country_of_origin'] = country_list.tolist()

            # Extract technical specifications
            product_data['product'][0]['product_technical_specifications'] = self.extract_technical_details()
            
            logger.info(f"Successfully processed URL {url_index}: {url}")
            return product_data
            
        except Exception as e:
            logger.error(f"Failed to process URL {url_index} ({url}): {e}")
            self.failed_urls.append({'index': url_index, 'url': url, 'error': str(e)})
            return None

    def run_scraping(self, csv_file="Arrow_data_extract.csv", output_file="urls_data.json"):
        """Main scraping function with driver rotation"""
        try:
            data = pd.read_csv(csv_file)
            output_json_list = []
            
            # Create initial driver
            if not self.create_new_driver():
                logger.error("Failed to create initial driver")
                return
            
            total_urls = len(data)
            logger.info(f"Starting to process {total_urls} URLs")
            
            for url_index in range(total_urls):
                # Check if driver needs rotation
                if self.should_rotate_driver():
                    logger.info(f"Rotating driver after {self.iteration_count} iterations")
                    if not self.create_new_driver():
                        logger.error("Failed to create new driver, stopping")
                        break
                    # Longer delay after driver rotation
                    self.random_delay(3, 6)
                
                url = data["Urls"][url_index]
                logger.info(f"Processing URL {url_index + 1}/{total_urls}: {url}")
                
                # Process URL
                result = self.process_single_url(url, url_index)
                if result:
                    output_json_list.append(result)
                    self.success_count += 1
                
                self.iteration_count += 1
                
                # Random delay between URLs
                self.random_delay(3, 6)
                
                # Save progress periodically
                if (url_index + 1) % 5 == 0:
                    self.save_progress(output_json_list, f"progress_{url_index + 1}_{output_file}")
                    logger.info(f"Progress saved at URL {url_index + 1}")
            
            # Final save
            self.save_results(output_json_list, output_file)
            
        except Exception as e:
            logger.error(f"Fatal error in run_scraping: {e}")
        finally:
            if self.driver:
                try:
                    self.driver.quit()
                except:
                    pass
            self.print_summary()

    def save_progress(self, data, filename):
        """Save progress to file"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            logger.error(f"Failed to save progress: {e}")

    def save_results(self, data, filename):
        """Save final results"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
            logger.info(f"Final data successfully saved to '{filename}'")
        except Exception as e:
            logger.error(f"Failed to save final results: {e}")

    def print_summary(self):
        """Print scraping summary"""
        logger.info("=== SCRAPING SUMMARY ===")
        logger.info(f"Successfully processed: {self.success_count} URLs")
        logger.info(f"Failed URLs: {len(self.failed_urls)}")
        
        if self.failed_urls:
            logger.info("Failed URLs details:")
            for failed in self.failed_urls[:5]:  # Show first 5 failed URLs
                logger.info(f"  Index {failed['index']}: {failed['url']} - {failed['error'][:50]}")
            
            # Save failed URLs for retry
            with open("failed_urls.json", 'w') as f:
                json.dump(self.failed_urls, f, indent=4)
            logger.info("Failed URLs saved to 'failed_urls.json'")

if __name__ == "__main__":
    scraper = RobustScraper()
    scraper.run_scraping()