import os
import time
from urllib.parse import urlparse
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException
import undetected_chromedriver as uc
from selenium_stealth import stealth

options = uc.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--disable-blink-features=AutomationControlled")

driver = uc.Chrome(options=options, use_subprocess=True)

stealth(driver,
        languages=["en-US", "en"],
        vendor="Google Inc.",
        platform="Win32",
        webgl_vendor="Intel Inc.",
        renderer="Intel Iris OpenGL Engine",
        fix_hairline=True)


def scroll_to_bottom():
    last_height = driver.execute_script("return document.body.scrollHeight")
    while True:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(1.5)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height


def get_all_manufacturer_links():
    driver.get("https://www.arrow.com/en/manufacturers")
    time.sleep(3)

    try:
        show_all_tab = driver.find_element(By.ID, "tab_showAll")
        driver.execute_script("arguments[0].click();", show_all_tab)
        time.sleep(2)
    except:
        print("Could not click 'Show All'")
        return []

    scroll_to_bottom()
    elements = driver.find_elements(By.XPATH, "//a[contains(@href, '/en/manufacturers/') and not(contains(@href, '?tab='))]")
    links = list(set([el.get_attribute("href") + "/view-all" for el in elements if el.get_attribute("href")]))
    print(f"🔗 Found {len(links)} manufacturers.")
    return links


def get_all_product_links():
    links = set()

    while True:

        scroll_to_bottom()
        time.sleep(2)

        for el in driver.find_elements(By.XPATH, "//a[contains(@href, '/en/products/')]"):
            href = el.get_attribute("href")
            if href:
                links.add(href.split('?')[0])
        try:
            next_btn = driver.find_element(By.XPATH, "//a[@aria-label='Next']")
            if "disabled" in next_btn.get_attribute("class"):
                break
            driver.execute_script("arguments[0].scrollIntoView(true);", next_btn)
            time.sleep(1)
            next_btn.click()
            time.sleep(3)
        except NoSuchElementException:
            break
    return list(links)


def save_manufacturer_links(manufacturer_links):
    master_file = os.path.join("links", "all_manufacturers.txt")
    with open(master_file, "w", encoding="utf-8") as f:
        for link in manufacturer_links:
            f.write(link + "\n")
    print(f"📝 Saved {len(manufacturer_links)} manufacturer links to {master_file}")


def extract_company_name(manufacturer_url):
    """Extract company name from manufacturer URL"""
    parsed = urlparse(manufacturer_url)
    path_parts = parsed.path.strip("/").split("/")
    if len(path_parts) >= 2:
        return path_parts[1]  # Get the manufacturer name part
    return "unknown"


def save_product_links(company_name, product_links):
    """Save product links for a specific manufacturer"""
    if not product_links:
        print(f"   ⚠️  No product links found for {company_name}")
        return
    
    txt_path = os.path.join("links", f"{company_name}_products.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        for link in product_links:
            f.write(link + "\n")
    print(f"   💾 Saved {len(product_links)} product links to {txt_path}")



def main():
    """Main function to orchestrate the scraping process"""
    # Create output directory
    os.makedirs("links", exist_ok=True)
    
    # Get all manufacturer links
    print("🚀 Starting manufacturer link collection...")
    all_manufacturer_links = get_all_manufacturer_links()
    
    if not all_manufacturer_links:
        print("❌ No manufacturer links found. Exiting.")
        driver.quit()
        return
    
    # Save manufacturer links to master file
    save_manufacturer_links(all_manufacturer_links)
    
    # Process each manufacturer
    print(f"\n🔄 Processing {len(all_manufacturer_links)} manufacturers...")
    successful_count = 0
    failed_count = 0
    
    for i, mlink in enumerate(all_manufacturer_links, 1):
        try:
            company_name = extract_company_name(mlink)
            print(f"\n📂 [{i}/{len(all_manufacturer_links)}] Processing manufacturer: {company_name}")
            print(f"   🔗 URL: {mlink}")
            
            driver.get(mlink)
            time.sleep(5)
            
            # Get all product links for this manufacturer
            product_links = get_all_product_links()
            
            # Save product links to separate file
            save_product_links(company_name, product_links)
            
            successful_count += 1
            print(f"   ✅ Successfully processed {company_name}")
            
        except Exception as e:
            failed_count += 1
            print(f"   ❌ Failed processing {mlink}: {e}")
            continue
    
    # Print summary
    print(f"\n📊 SUMMARY:")
    print(f"   ✅ Successfully processed: {successful_count} manufacturers")
    print(f"   ❌ Failed: {failed_count} manufacturers")
    print(f"   📁 Files created in 'links' directory")
    
    driver.quit()
    print("\n🎉 Done collecting all product links.")

if __name__ == "__main__":
    main()



    
# os.makedirs("links", exist_ok=True)
# all_manufacturer_links = get_all_manufacturer_links()

# for mlink in all_manufacturer_links:
#     try:
#         print(f"\n📂 Visiting manufacturer: {mlink}")
#         driver.get(mlink)
#         time.sleep(5)

#         parsed = urlparse(mlink)
#         company = parsed.path.strip("/").split("/")[1]
#         product_links = get_all_product_links()
#         print(f"🧾 Found {len(product_links)} products for {company}")

#         # Save to txt file
#         txt_path = os.path.join("links", f"{company}.txt")
#         with open(txt_path, "w", encoding="utf-8") as f:
#             for pl in product_links:
#                 f.write(pl + "\n")

#     except Exception as e:
#         print(f"Failed processing {mlink}: {e}")

# driver.quit()
# print("\n Done collecting all product links.")