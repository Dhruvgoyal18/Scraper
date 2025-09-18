from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import json
import os
import time


def scrape_sections(driver, url):
    """
    Scrape section names and URLs from the carparts-cat page.
    """
    driver.uc_open_with_reconnect(url, reconnect_time=5)

    try:
        # Wait until at least one panel is visible
        WebDriverWait(driver, 15).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".panel_baugru"))
        )
        time.sleep(2)  # give time for full rendering
    except Exception as e:
        print(f"Page did not load properly: {e}")
        return []

    sections = []

    # Loop through each section block
    panel_blocks = driver.find_elements(By.CSS_SELECTOR, ".panel_baugru")
    for block in panel_blocks:
        try:
            header = block.find_element(By.CSS_SELECTOR, ".baugr_header_1 span").text.strip()
        except:
            header = "Unknown"

        links = block.find_elements(By.CSS_SELECTOR, ".panel_baugru_data_1 a")
        for link in links:
            name = link.text.strip()
            href = link.get_attribute("href")
            if name and href:
                sections.append({"section": header, "name": name, "url": href})

    return sections


if __name__ == "__main__":
    # SeleniumBase driver
    driver = Driver(uc=True, incognito=True, headless=False)  # headless=True for background

    base_url = "https://web2.carparts-cat.com/default.aspx?10=5B042EE7A8444792BC4A0B5BB1F27CD7348004&14=4&32=28251&12=110&1277=9997"

    print(f"Scraping: {base_url}")
    scraped_data = scrape_sections(driver, base_url)

    driver.quit()

    # Save results to JSON
    os.makedirs("scraped_output", exist_ok=True)
    output_file = os.path.join("scraped_output", "sections.json")

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(scraped_data, f, indent=4, ensure_ascii=False)

    print(f"✅ Scraped {len(scraped_data)} entries. Saved to {output_file}")
