import time
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Setup Chrome
options = uc.ChromeOptions()
options.headless = False  # Set to True if you don't want the window
driver = uc.Chrome(options=options)

try:
    driver.get("https://www.arrow.com/")
    try:
        search_input = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder*='Search']"))
        )
        print("Search input found.")
    except:
        print("Search input not found.")
    
    # Print page title
    print("Title:", driver.title)

finally:
    driver.quit()
