from selenium import webdriver
from selenium.webdriver.common.by import By
from bs4 import BeautifulSoup
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
from selenium.webdriver.chrome.options import Options

def get_stock_and_pricing_info(driver):
    final_data = {}
    heading = ""
    try:
        heading = driver.find_element(By.CLASS_NAME, "listing-final-manufacturer").text.strip()
    except Exception as e:
        print(f"Error finding manufacturer: {e}")

    final_data['manufacturer'] = heading

    partNumber = ""
    try:
        part_number_el = driver.find_element(By.CSS_SELECTOR, ".listing-final-partnumber.as-link-if-js")
        partNumber = part_number_el.text.strip()
    except Exception as e:
        print(f"Error finding part number: {e}")

    final_data['part_number'] = partNumber

    price = ""
    try:
        price_el = driver.find_element(By.CSS_SELECTOR, ".ra-formatted-amount.listing-price")
        price = price_el.text.strip()
    except Exception as e:
        print(f"Error finding price: {e}")

    final_data['price'] = price

    package = ""
    try:
        package_el = driver.find_element(By.CSS_SELECTOR, ".pack_size_box.no-text-select")
        package = package_el.get_attribute("title").strip()
    except Exception as e:
        print(f"Error finding package: {e}")

    final_data['package'] = package

    total_price = ""
    try:
        total_price_el = driver.find_element(By.CSS_SELECTOR, ".ra-formatted-amount.listing-total")
        total_price = total_price_el.text.strip()
    except Exception as e:
        print(f"Error finding total price: {e}")

    final_data['total_price'] = total_price

    data = []
    try:
        element = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, ".collapsed.input-border.input-padding.no-text-select.listing-optionchoice-multiple"))
        )
        element.click()
        elements = driver.find_elements(By.CSS_SELECTOR, '.scroll.scroll-off')
        list_elements = driver.find_elements(By.CLASS_NAME, 'list-item')
        i = 0
        data = []
        for el in list_elements:
            if(i==0):
                i += 1
                continue
            temp = {
                "price": "",
                "package": "",
                "total_price": "",
            }
            parent_span = el.find_element(By.CSS_SELECTOR, '.di.vmiddle')
            try:
                price_text = parent_span.find_element(By.TAG_NAME, "b").text.strip()
                temp['price'] = price_text
            except Exception as e:
                print(f"Error finding price in list item: {e}")
                temp['price'] = ""

            try:
                package_span = parent_span.find_element(By.CSS_SELECTOR, ".pack_size_box.no-text-select")
                print("Package span found")
                package_title = package_span.get_attribute("title")
                temp['package'] = package_title
            except Exception as e:
                print(f"Error finding package in list item: {e}")
                try:
                    package_span = parent_span.find_element(By.CLASS_NAME, 'param-value-text')
                    package_title = package_span.text.strip()
                    temp['package'] = package_title
                except Exception as e:
                    print(f"Error finding package in list item: {e}")
                    temp['package'] = ""

            try:
                full_text = parent_span.get_attribute("innerText").strip()
                text_parts = full_text.split()
                temp['total_price'] = text_parts[-1] if text_parts else ""
            except Exception as e:
                print(f"Error finding total price in list item: {e}")
                temp['total_price'] = ""

            data.append(temp)

        
            
    except Exception as e:
        print(f"Error clicking on element: {e}")
    
    final_data['data'] = data
    print("Final data collected:", final_data)
    return final_data

def get_image(driver):
    images = []
    try:
        number_of_image = driver.find_element(By.CLASS_NAME, "listing-image-counter").text.strip()
        if not number_of_image:
            print("Single image found, no counter available.")
            image_element = driver.find_element(By.CLASS_NAME, "inlineimg_containersizer")
            img_link = image_element.find_element(By.TAG_NAME, "img").get_attribute("src")
            return [img_link]
        number_of_image = int(number_of_image.split("/")[1].strip())  # Extract the number from
        print(f"Number of images found: {number_of_image}")
        image_element = driver.find_element(By.CLASS_NAME, "inlineimg_containersizer")
        img_link = image_element.find_element(By.TAG_NAME, "img").get_attribute("src")
        images.append(img_link)
        for i in range(1, number_of_image):
            try:
                click_element = driver.find_element(By.CSS_SELECTOR, ".listing-image-prevnext-image-moreinfo.show-if-js.remove-for-print")
                click_element.click()
                time.sleep(1)
                image_element = driver.find_element(By.CLASS_NAME, "inlineimg_containersizer")
                img_link = image_element.find_element(By.TAG_NAME, "img").get_attribute("src")
                images.append(img_link)
            except Exception as e:
                print(f"Error clicking next image: {e}")
                break

    except Exception as e:
        print(f"Error finding image: {e}")
    return images

# if __name__ == "__main__":
#     driver = webdriver.Chrome()
#     final_data = {}
#     with open('rockauto_categories_final.json', 'r', encoding='utf-8') as file:
#         final_data = json.load(file)
#     final_data = final_data['primary_info']
#     data = []
#     for manufacturer in final_data:
#         for sec_cat in manufacturer['secondary_categories']:
#             for ter_cat in sec_cat['tertiary_categories']:
#                 for prod in ter_cat['products']:
#                     temp = {}
#                     temp['url'] = prod
#                     driver.get(prod)
#                     stock_and_pricing_info = get_stock_and_pricing_info(driver)
#                     temp['stock_and_pricing_info'] = stock_and_pricing_info
#                     images = get_image(driver)
#                     temp['images'] = images
#                     data.append(temp)
#                 with open('test.json', 'w', encoding='utf-8') as f:
#                     json.dump(data, f, indent=4)


import multiprocessing

def process_product(prod_url):
    options = Options()
    options.add_argument('--headless')
    options.add_argument('--disable-gpu')
    options.add_argument('--no-sandbox')
    local_driver = webdriver.Chrome(options=options)
    local_driver.implicitly_wait(5)

    temp = {}
    temp['url'] = prod_url
    try:
        local_driver.get(prod_url)
        temp['stock_and_pricing_info'] = get_stock_and_pricing_info(local_driver)
        temp['images'] = get_image(local_driver)
    except Exception as e:
        print(f"Error processing URL {prod_url}: {e}")
    finally:
        local_driver.quit()
    return temp

if __name__ == "__main__":
    # Read your input JSON
    with open('rockauto_categories_final.json', 'r', encoding='utf-8') as file:
        final_data = json.load(file)
    final_data = final_data['primary_info']

    # Gather all product URLs
    product_urls = []
    for manufacturer in final_data:
        for sec_cat in manufacturer['secondary_categories']:
            for ter_cat in sec_cat['tertiary_categories']:
                for prod in ter_cat['products']:
                    product_urls.append(prod)
                try:
                    with multiprocessing.Pool(processes=4) as pool:  # Adjust number of processes based on your CPU
                        results = pool.map(process_product, product_urls)
                    product_urls = []
                except KeyboardInterrupt:
                    print("\n🛑 Ctrl+C detected. Terminating gracefully...")
                    pool.terminate()
                    pool.join()
                    print("✅ Saved all completed results to 'output.jsonl'")

                with open('test.json', 'a', encoding='utf-8') as f:
                    for temp in results:
                        json.dump(temp, f)
                        f.write('\n')