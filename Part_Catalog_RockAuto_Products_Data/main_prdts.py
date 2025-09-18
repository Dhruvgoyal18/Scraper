from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
import re
import json

def extract_detailed_part_info(driver):
    """Extract detailed information from all listing containers"""
    parts_info = []
    
    try:
        # Wait for listing containers to be present
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//tbody[contains(@id, 'listingcontainer')]"))
        )
        
        # Find all listing containers
        listing_containers = driver.find_elements(By.XPATH, "//tbody[contains(@id, 'listingcontainer')]")
        print(f"Found {len(listing_containers)} listing containers")
        
        for i, container in enumerate(listing_containers):
            try:
                part_info = {}
                
                # Extract container ID for reference
                container_id = container.get_attribute('id')
                part_info['container_id'] = container_id
                
                # Extract manufacturer
                try:
                    manufacturer_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'listing-final-manufacturer')]")
                    part_info['manufacturer'] = manufacturer_elem.text.strip()
                except NoSuchElementException:
                    part_info['manufacturer'] = "N/A"
                
                # Extract part number and buyer's guide info
                try:
                    partnumber_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'listing-final-partnumber')]")
                    part_info['part_number'] = partnumber_elem.text.strip()
                    part_info['partnumber_id'] = partnumber_elem.get_attribute('id')
                    part_info['onclick_attr'] = partnumber_elem.get_attribute('onclick')
                    
                    # Check if it has buyer's guide functionality
                    onclick_text = part_info.get('onclick_attr', '')
                    part_info['has_buyers_guide'] = 'ShowBuyersGuidePopup' in onclick_text
                    
                except NoSuchElementException:
                    part_info['part_number'] = "N/A"
                    part_info['partnumber_id'] = None
                    part_info['onclick_attr'] = None
                    part_info['has_buyers_guide'] = False
                
                # Extract description
                try:
                    desc_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'span-link-underline-remover')]")
                    part_info['description'] = desc_elem.text.strip()
                except NoSuchElementException:
                    part_info['description'] = "N/A"

                # Extract Info URL
                try:
                    url_elem = container.find_element(By.XPATH, ".//a[contains(@class, 'ra-btn-moreinfo')]")
                    part_info['info_url'] = url_elem.get_attribute('href')
                except NoSuchElementException:
                    part_info['info_url'] = None

                # Extract pricing information
                try:
                    price_elem = container.find_element(By.XPATH, ".//span[contains(@id, 'dprice')]/span/span")
                    part_info['price'] = price_elem.text.strip()
                except NoSuchElementException:
                    part_info['price'] = "N/A"

                # Extract total price
                try:
                    total_elem = container.find_element(By.XPATH, ".//span[contains(@id, 'dtotal')]/span/span")
                    part_info['total_price'] = total_elem.text.strip()
                except NoSuchElementException:
                    part_info['total_price'] = "N/A"

                # Extract pack information
                try:
                    pack_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'pack_size_box')]")
                    pack_title = pack_elem.get_attribute('title')
                    part_info['pack_info'] = pack_title
                    
                    # Extract pack size from title (e.g., "Sold in packs of 1")
                    if pack_title:
                        pack_match = re.search(r'packs of (\d+)', pack_title)
                        part_info['pack_size'] = int(pack_match.group(1)) if pack_match else 1
                    else:
                        part_info['pack_size'] = 1
                        
                except NoSuchElementException:
                    part_info['pack_info'] = None
                    part_info['pack_size'] = 1

                # Extract market flags (US, CA, MX)
                market_flags = []
                flag_elements = container.find_elements(By.XPATH, ".//img[contains(@src, 'flag_')]")
                for flag_elem in flag_elements:
                    src = flag_elem.get_attribute('src')
                    if 'flag_us.png' in src:
                        market_flags.append('US')
                    elif 'flag_ca.png' in src:
                        market_flags.append('CA')
                    elif 'flag_mx.png' in src:
                        market_flags.append('MX')
                part_info['market_flags'] = market_flags

                # Extract category/sort group information
                try:
                    # Check what sort group this part belongs to by looking at background color or other indicators
                    row_style = container.get_attribute('style')
                    if 'rgb(255, 250, 242)' in row_style:  # Economy background color
                        part_info['category'] = 'Economy'
                        part_info['category_description'] = 'Generally cheaper price and/or shorter life span intended for the budget conscious customer'
                    elif 'rgb(242, 242, 255)' in row_style:  # Standard Replacement background color
                        part_info['category'] = 'Standard Replacement'
                        part_info['category_description'] = 'Standard OE replacement intended to replicate the original design and quality'
                    else:
                        part_info['category'] = 'Unknown'
                        part_info['category_description'] = None
                except:
                    part_info['category'] = 'Unknown'
                    part_info['category_description'] = None

                # Extract shipping warehouse information
                try:
                    truck_elem = container.find_element(By.XPATH, ".//img[contains(@src, 'truck.png')]")
                    part_info['shipping_available'] = True
                    part_info['shipping_info'] = truck_elem.get_attribute('title')
                except NoSuchElementException:
                    part_info['shipping_available'] = False
                    part_info['shipping_info'] = None

                # Extract image information
                try:
                    img_elem = container.find_element(By.XPATH, ".//img[contains(@class, 'listing-inline-image')]")
                    part_info['image_url'] = img_elem.get_attribute('src')
                    part_info['has_image'] = True
                except NoSuchElementException:
                    part_info['image_url'] = None
                    part_info['has_image'] = False

                # Extract option choices if available
                try:
                    option_select = container.find_element(By.XPATH, ".//select[contains(@id, 'optionchoice')]")
                    options = option_select.find_elements(By.TAG_NAME, "option")
                    part_options = []
                    for option in options:
                        option_text = option.text.strip()
                        if option_text and option_text != " ":
                            part_options.append({
                                'value': option.get_attribute('value'),
                                'text': option_text,
                                'selected': option.is_selected()
                            })
                    part_info['options'] = part_options
                    part_info['has_multiple_options'] = len(part_options) > 1
                except NoSuchElementException:
                    part_info['options'] = []
                    part_info['has_multiple_options'] = False

                # Extract alternate/OE part numbers from hidden span
                try:
                    alt_numbers_elem = container.find_element(By.XPATH, ".//span[@style='display: none;' and @title='Replaces these Alternate/ OE Part Numbers']")
                    alt_numbers_text = alt_numbers_elem.text.strip()
                    if alt_numbers_text:
                        # Split by comma and clean up
                        alt_numbers = [num.strip() for num in alt_numbers_text.split(',') if num.strip()]
                        part_info['alternate_part_numbers'] = alt_numbers
                        part_info['alternate_count'] = len(alt_numbers)
                    else:
                        part_info['alternate_part_numbers'] = []
                        part_info['alternate_count'] = 0
                except NoSuchElementException:
                    part_info['alternate_part_numbers'] = []
                    part_info['alternate_count'] = 0

                # Extract essential listing data from hidden input
                try:
                    essential_data_elem = container.find_element(By.XPATH, ".//input[@name='listing_data_essential[{}]']".format(container_id.split('[')[1].split(']')[0]))
                    essential_data_value = essential_data_elem.get_attribute('value')
                    if essential_data_value:
                        try:
                            essential_data = json.loads(essential_data_value)
                            part_info['essential_data'] = essential_data
                            part_info['part_key'] = essential_data.get('partkey')
                            part_info['car_code'] = essential_data.get('carcode')
                            part_info['part_type'] = essential_data.get('parttype')
                        except json.JSONDecodeError:
                            part_info['essential_data'] = None
                except NoSuchElementException:
                    part_info['essential_data'] = None

                # Extract quantity information
                try:
                    qty_input = container.find_element(By.XPATH, ".//input[contains(@name, 'raquantity')]")
                    part_info['default_quantity'] = int(qty_input.get_attribute('value'))
                except (NoSuchElementException, ValueError):
                    part_info['default_quantity'] = 1

                # Check if part can be added to cart
                try:
                    add_to_cart_btn = container.find_element(By.XPATH, ".//input[contains(@name, 'addpart')]")
                    part_info['can_add_to_cart'] = not add_to_cart_btn.get_attribute('disabled')
                    part_info['add_to_cart_text'] = add_to_cart_btn.get_attribute('value')
                except NoSuchElementException:
                    part_info['can_add_to_cart'] = False
                    part_info['add_to_cart_text'] = None

                # Only add parts that have basic information
                if part_info.get('manufacturer') != "N/A" or part_info.get('part_number') != "N/A":
                    parts_info.append(part_info)
                    print(f"Extracted detailed part {i+1}: {part_info['manufacturer']} {part_info['part_number']} - {part_info['category']} - ${part_info['total_price']}")
                
            except Exception as e:
                print(f"Error extracting from container {i}: {e}")
                continue
                
    except Exception as e:
        print(f"Error extracting parts info: {e}")
    
    return parts_info

def print_part_summary(parts_info):
    """Print a summary of extracted parts information"""
    print(f"\n=== PARTS EXTRACTION SUMMARY ===")
    print(f"Total parts found: {len(parts_info)}")
    
    for i, part in enumerate(parts_info, 1):
        print(f"\n--- Part {i} ---")
        print(f"Manufacturer: {part.get('manufacturer')}")
        print(f"Part Number: {part.get('part_number')}")
        print(f"Description: {part.get('description')}")
        print(f"Category: {part.get('category')}")
        print(f"Price: {part.get('price')}")
        print(f"Total: {part.get('total_price')}")
        print(f"Pack Size: {part.get('pack_size')}")
        print(f"Market Flags: {', '.join(part.get('market_flags', []))}")
        print(f"Has Multiple Options: {part.get('has_multiple_options')}")
        print(f"Alternate Part Numbers Count: {part.get('alternate_count')}")
        print(f"Has Image: {part.get('has_image')}")
        print(f"Info URL Available: {part.get('info_url') is not None}")
        print(f"Buyer's Guide Available: {part.get('has_buyers_guide')}")

# Usage example:
def main():
    """Main function to demonstrate usage"""
    # Assuming you have a WebDriver instance
    driver = webdriver.Chrome()  # or your preferred driver
    driver.get("https://www.rockauto.com/en/catalog/acura,2025,adx,1.5l+l4+turbocharged,3458284,engine,oil+filter,5340")
    
    parts = extract_detailed_part_info(driver)
    print_part_summary(parts)
    
    with open('rockauto_parts.json', 'w') as f:
        json.dump(parts, f, indent=2)
    
    pass

if __name__ == "__main__":
    main()