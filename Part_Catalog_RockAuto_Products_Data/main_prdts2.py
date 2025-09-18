from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
import re
import json
import time

def extract_buyers_guide_data(driver, part_info):
    """Extract buyer's guide information by clicking on part number"""
    buyers_guide_data = {
        "status": "no_data",
        "message": "No application found",
        "vehicle_compatibility": [],
        "notes": []
    }
    
    if not part_info.get('has_buyers_guide') or not part_info.get('partnumber_id'):
        buyers_guide_data["message"] = "No buyer's guide available for this part"
        return buyers_guide_data
    
    try:
        # Find and click the part number element
        partnumber_element = driver.find_element(By.ID, part_info['partnumber_id'])
        
        # Scroll to element and click
        driver.execute_script("arguments[0].scrollIntoView(true);", partnumber_element)
        time.sleep(1)
        driver.execute_script("arguments[0].click();", partnumber_element)
        print(f"Clicked on part number: {part_info['part_number']} (ID: {part_info['partnumber_id']})")
        
        # Wait for the buyer's guide popup to appear
        time.sleep(3)
        
        try:
            # Wait for the popup to be visible
            popup_content = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[@id='buyersguidepopup-outer_b']"))
            )
            
            buyers_guide_data["status"] = "success"
            buyers_guide_data["message"] = "Buyer's guide data found"
            
            # Extract the popup title
            try:
                title_elem = driver.find_element(By.XPATH, "//div[@id='buyersguidepopup-outer_h']")
                popup_title = title_elem.text.strip()
                if popup_title:
                    buyers_guide_data['title'] = popup_title
            except NoSuchElementException:
                buyers_guide_data['title'] = "Buyer's Guide"
            
            # Parse the table data for vehicle compatibility
            try:
                table_rows = popup_content.find_elements(By.XPATH, ".//table//tr")
                vehicle_compatibility = []

                for row in table_rows:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    if not cells:
                        continue
                    row_data = [cell.text.strip() for cell in cells]

                    if any(val.lower() in ['make', 'model', 'year', 'years'] for val in row_data):
                        continue

                    # Only add if there is at least 1 non-empty value
                    if any(row_data):
                        vehicle_compatibility.append(row_data)
                
                buyers_guide_data['vehicle_compatibility'] = vehicle_compatibility
                print(f"Found {len(vehicle_compatibility)} compatible vehicle rows")

            except Exception as e:
                print(f"Error extracting table data: {e}")
            
            try:
                text_elements = popup_content.find_elements(By.XPATH, ".//div[not(.//table)]")
                notes = []
                
                for elem in text_elements:
                    text = elem.text.strip()
                    # Filter out empty text, common UI elements, and very short text
                    if (text and len(text) > 10 and 
                        'Results may be incomplete' not in text and
                        'Please refer to catalog' not in text and
                        'Buyer' not in text and
                        'Guide' not in text and
                        text not in [n for n in notes]):  # Avoid duplicates
                        notes.append(text)
                
                # Also check for any specific "no application" or similar messages
                popup_text = popup_content.text.lower()
                if ('no application' in popup_text or 
                    'not applicable' in popup_text or 
                    'no vehicles found' in popup_text or
                    'no compatibility' in popup_text):
                    buyers_guide_data["status"] = "no_application"
                    buyers_guide_data["message"] = "No application found for this part"
                
                if notes:
                    buyers_guide_data['notes'] = notes
                    
            except Exception as e:
                print(f"Error extracting notes: {e}")
            
            # If no vehicle compatibility found, check if it's explicitly stated
            if not buyers_guide_data['vehicle_compatibility']:
                popup_full_text = popup_content.text.strip()
                if popup_full_text:
                    if any(phrase in popup_full_text.lower() for phrase in [
                        'no application', 'not applicable', 'no vehicles', 
                        'no compatibility', 'not compatible']):
                        buyers_guide_data["status"] = "no_application"
                        buyers_guide_data["message"] = "No application found for this part"
                    else:
                        buyers_guide_data["message"] = popup_full_text[:200] + "..." if len(popup_full_text) > 200 else popup_full_text
            
            # Close the popup
            try:
                # Try multiple methods to close the popup
                close_elements = driver.find_elements(By.XPATH, 
                    "//div[contains(@class, 'close')] | //button[contains(text(), 'Close')] | "
                    "//span[contains(@class, 'close')] | //img[contains(@src, 'close')]")
                
                if close_elements:
                    driver.execute_script("arguments[0].click();", close_elements[0])
                else:
                    # Click outside the popup area or use escape key
                    driver.execute_script("document.body.click();")
                
                time.sleep(1)
                print("Closed buyer's guide popup")
                
            except Exception as e:
                print(f"Error closing popup: {e}")
                # Force close by executing JavaScript
                try:
                    driver.execute_script("""
                        var popup = document.getElementById('buyersguidepopup-outer_b');
                        if(popup) popup.style.display = 'none';
                        var overlay = document.getElementById('buyersguidepopup-outer_h');  
                        if(overlay) overlay.style.display = 'none';
                    """)
                except:
                    pass
                
        except TimeoutException:
            print("Buyer's guide popup did not appear")
            buyers_guide_data["status"] = "timeout"
            buyers_guide_data["message"] = "Buyer's guide popup did not load"
            
    except Exception as e:
        print(f"Error extracting buyer's guide for {part_info.get('part_number', 'unknown')}: {e}")
        buyers_guide_data["status"] = "error"
        buyers_guide_data["message"] = f"Error extracting buyer's guide: {str(e)}"
    
    return buyers_guide_data

def extract_detailed_part_info(driver, include_buyers_guide=True):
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

                # Extract detailed market flags information
                market_flags = []
                market_flags_detailed = []
                
                # Look for flag elements within listing-footnote-text spans
                footnote_spans = container.find_elements(By.XPATH, ".//span[contains(@class, 'listing-footnote-text')]")
                
                for footnote_span in footnote_spans:
                    try:
                        # Extract flag information from within the footnote span
                        flag_links = footnote_span.find_elements(By.XPATH, ".//a[contains(@class, 'appflag')]")
                        
                        for flag_link in flag_links:
                            flag_info = {}
                            
                            # Extract market data attribute
                            market_attr = flag_link.get_attribute('data-market')
                            if market_attr:
                                flag_info['market'] = market_attr
                                if market_attr not in market_flags:
                                    market_flags.append(market_attr)
                            
                            # Extract flag image information
                            flag_img = flag_link.find_element(By.XPATH, ".//img[contains(@src, 'flag_')]")
                            if flag_img:
                                flag_info['flag_src'] = flag_img.get_attribute('src')
                                flag_info['flag_title'] = flag_img.get_attribute('title')
                                flag_info['flag_alt'] = flag_img.get_attribute('alt')
                                
                                # Determine flag type from src
                                src = flag_info['flag_src']
                                if 'flag_us.png' in src:
                                    flag_info['flag_type'] = 'US'
                                elif 'flag_ca.png' in src:
                                    flag_info['flag_type'] = 'CA'
                                elif 'flag_mx.png' in src:
                                    flag_info['flag_type'] = 'MX'
                                else:
                                    flag_info['flag_type'] = 'Unknown'
                            
                            # Extract associated text (text that appears after the flag)
                            footnote_text = footnote_span.text.strip()
                            if footnote_text:
                                flag_info['associated_text'] = footnote_text
                            
                            # Extract link attributes
                            flag_info['href'] = flag_link.get_attribute('href')
                            flag_info['onclick'] = flag_link.get_attribute('onclick')
                            flag_info['target'] = flag_link.get_attribute('target')
                            
                            market_flags_detailed.append(flag_info)
                    
                    except NoSuchElementException:
                        continue
                
                # Fallback: Look for flag images directly if no footnote spans found
                if not market_flags_detailed:
                    flag_elements = container.find_elements(By.XPATH, ".//img[contains(@src, 'flag_')]")
                    for flag_elem in flag_elements:
                        flag_info = {}
                        src = flag_elem.get_attribute('src')
                        
                        flag_info['flag_src'] = src
                        flag_info['flag_title'] = flag_elem.get_attribute('title')
                        flag_info['flag_alt'] = flag_elem.get_attribute('alt')
                        
                        if 'flag_us.png' in src:
                            flag_info['flag_type'] = 'US'
                            flag_info['market'] = 'US'
                            market_flags.append('US')
                        elif 'flag_ca.png' in src:
                            flag_info['flag_type'] = 'CA'
                            flag_info['market'] = 'CA'
                            market_flags.append('CA')
                        elif 'flag_mx.png' in src:
                            flag_info['flag_type'] = 'MX'
                            flag_info['market'] = 'MX'
                            market_flags.append('MX')
                        else:
                            flag_info['flag_type'] = 'Unknown'
                        
                        # Try to find associated text near the flag
                        try:
                            parent_element = flag_elem.find_element(By.XPATH, "./ancestor::span[contains(@class, 'listing-footnote-text')]")
                            if parent_element:
                                flag_info['associated_text'] = parent_element.text.strip()
                        except NoSuchElementException:
                            flag_info['associated_text'] = None
                        
                        market_flags_detailed.append(flag_info)
                
                part_info['market_flags'] = list(set(market_flags))  # Remove duplicates
                part_info['market_flags_detailed'] = market_flags_detailed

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

                # Extract buyer's guide data if requested and available
                if include_buyers_guide and part_info.get('has_buyers_guide'):
                    print(f"Extracting buyer's guide for part {i+1}: {part_info['manufacturer']} {part_info['part_number']}")
                    buyers_guide_data = extract_buyers_guide_data(driver, part_info)
                    part_info['buyers_guide'] = buyers_guide_data
                else:
                    part_info['buyers_guide'] = {
                        "status": "not_requested",
                        "message": "Buyer's guide extraction not requested or not available"
                    }

                # Only add parts that have basic information
                if part_info.get('manufacturer') != "N/A" or part_info.get('part_number') != "N/A":
                    parts_info.append(part_info)
                    bg_status = part_info['buyers_guide']['status'] if include_buyers_guide else "not_requested"
                    print(f"Extracted detailed part {i+1}: {part_info['manufacturer']} {part_info['part_number']} - {part_info['category']} - ${part_info['total_price']} - BG: {bg_status}")
                
            except Exception as e:
                print(f"Error extracting from container {i}: {e}")
                continue
                
    except Exception as e:
        print(f"Error extracting parts info: {e}")
    
    return parts_info

def print_part_summary(parts_info, include_buyers_guide=True):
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
        
        # Print detailed market flags information
        detailed_flags = part.get('market_flags_detailed', [])
        if detailed_flags:
            print(f"Market Flags Details:")
            for j, flag_detail in enumerate(detailed_flags, 1):
                print(f"  Flag {j}:")
                print(f"    Market: {flag_detail.get('market', 'N/A')}")
                print(f"    Type: {flag_detail.get('flag_type', 'N/A')}")
                print(f"    Associated Text: {flag_detail.get('associated_text', 'N/A')}")
                if flag_detail.get('flag_title'):
                    print(f"    Title: {flag_detail['flag_title'][:100]}{'...' if len(flag_detail['flag_title']) > 100 else ''}")
        else:
            print(f"Market Flags Details: None found")
        print(f"Has Multiple Options: {part.get('has_multiple_options')}")
        print(f"Alternate Part Numbers Count: {part.get('alternate_count')}")
        print(f"Has Image: {part.get('has_image')}")
        print(f"Info URL Available: {part.get('info_url') is not None}")
        print(f"Buyer's Guide Available: {part.get('has_buyers_guide')}")
        
        if include_buyers_guide and 'buyers_guide' in part:
            bg = part['buyers_guide']
            print(f"Buyer's Guide Status: {bg.get('status')}")
            if bg.get('status') == 'success':
                print(f"  - Title: {bg.get('title', 'N/A')}")
                print(f"  - Compatible Vehicles: {len(bg.get('vehicle_compatibility', []))} entries")
                print(f"  - Notes: {len(bg.get('notes', []))} entries")
                if bg.get('vehicle_compatibility'):
                    print(f"  - First compatibility entry: {bg['vehicle_compatibility'][0] if bg['vehicle_compatibility'] else 'None'}")
            else:
                print(f"  - Message: {bg.get('message')}")

def save_to_files(parts_info, base_filename="rockauto_parts"):
    """Save the extracted data to both JSON and a readable text file"""
    
    # Save complete JSON data
    json_filename = f"{base_filename}.json"
    with open(json_filename, 'w', encoding='utf-8') as f:
        json.dump(parts_info, f, indent=2, ensure_ascii=False)
    print(f"Complete data saved to {json_filename}")
    
    # Save readable summary
    txt_filename = f"{base_filename}_summary.txt"
    with open(txt_filename, 'w', encoding='utf-8') as f:
        f.write("RockAuto Parts Extraction Summary\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Total parts found: {len(parts_info)}\n\n")
        
        for i, part in enumerate(parts_info, 1):
            f.write(f"--- Part {i} ---\n")
            f.write(f"Manufacturer: {part.get('manufacturer')}\n")
            f.write(f"Part Number: {part.get('part_number')}\n")
            f.write(f"Description: {part.get('description')}\n")
            f.write(f"Category: {part.get('category')}\n")
            f.write(f"Price: {part.get('price')}\n")
            f.write(f"Total: {part.get('total_price')}\n")
            f.write(f"Pack Size: {part.get('pack_size')}\n")
            f.write(f"Market Flags: {', '.join(part.get('market_flags', []))}\n")
            
            # Write detailed market flags information
            detailed_flags = part.get('market_flags_detailed', [])
            if detailed_flags:
                f.write(f"Market Flags Details:\n")
                for j, flag_detail in enumerate(detailed_flags, 1):
                    f.write(f"  Flag {j}:\n")
                    f.write(f"    Market: {flag_detail.get('market', 'N/A')}\n")
                    f.write(f"    Type: {flag_detail.get('flag_type', 'N/A')}\n")
                    f.write(f"    Associated Text: {flag_detail.get('associated_text', 'N/A')}\n")
                    if flag_detail.get('flag_title'):
                        f.write(f"    Title: {flag_detail['flag_title'][:100]}{'...' if len(flag_detail['flag_title']) > 100 else ''}\n")
            else:
                f.write(f"Market Flags Details: None found\n")
            
            if 'buyers_guide' in part:
                bg = part['buyers_guide']
                f.write(f"Buyer's Guide Status: {bg.get('status')}\n")
                if bg.get('status') == 'success':
                    f.write(f"  Title: {bg.get('title', 'N/A')}\n")
                    f.write(f"  Compatible Vehicles: {len(bg.get('vehicle_compatibility', []))} entries\n")
                    
                    if bg.get('vehicle_compatibility'):
                        f.write("  Vehicle Compatibility:\n")
                        for j, vehicle in enumerate(bg['vehicle_compatibility'][:5], 1):  # Show first 5
                            f.write(f"    {j}. {' | '.join(vehicle)}\n")
                        if len(bg['vehicle_compatibility']) > 5:
                            f.write(f"    ... and {len(bg['vehicle_compatibility']) - 5} more entries\n")
                    
                    if bg.get('notes'):
                        f.write("  Notes:\n")
                        for note in bg['notes']:
                            f.write(f"    - {note}\n")
                else:
                    f.write(f"  Message: {bg.get('message')}\n")
            
            f.write("\n")
    
    print(f"Summary saved to {txt_filename}")

# Usage example:
def main():
    """Main function to demonstrate usage"""
    # Set up Chrome options for better performance
    from selenium.webdriver.chrome.options import Options
    
    chrome_options = Options()
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    
    # Initialize WebDriver
    driver = webdriver.Chrome(options=chrome_options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    
    try:
        # Navigate to the RockAuto page
        url = "https://www.rockauto.com/en/catalog/ac,1969,428,7.0l+v8,1436035,brake+&+wheel+hub,brake+pad,1684"
        print(f"Navigating to: {url}")
        driver.get(url)
        
        # Wait for page to load
        time.sleep(5)
        
        # Extract parts with buyer's guide data
        print("Starting extraction with buyer's guide data...")
        parts = extract_detailed_part_info(driver, include_buyers_guide=True)
        
        # Print summary
        print_part_summary(parts, include_buyers_guide=True)
        
        # Save to files
        save_to_files(parts, "rockauto_parts_with_buyers_guide")
        
        print(f"\nExtraction completed successfully!")
        print(f"Total parts extracted: {len(parts)}")
        
        # Count parts with successful buyer's guide extraction
        bg_success_count = sum(1 for part in parts if part.get('buyers_guide', {}).get('status') == 'success')
        print(f"Parts with buyer's guide data: {bg_success_count}")
        
    except Exception as e:
        print(f"An error occurred during extraction: {e}")
    
    finally:
        # Close the browser
        driver.quit()
        print("Browser closed.")

if __name__ == "__main__":
    main()