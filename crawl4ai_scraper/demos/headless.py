import undetected_chromedriver as uc
from selenium.webdriver.chrome.options import Options

# Set Chrome Options
options = Options()
options.headless = True  # Enable headless (non-GUI) mode
options.add_argument('--disable-gpu')
options.add_argument('--no-sandbox')
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--blink-settings=imagesEnabled=false") # Disable images for speed

# Start undetected ChromeDriver with the specified options
driver = uc.Chrome(options=options)

try:
    driver.get("https://www.rockauto.com/en/catalog/")
    # Scrape content
    print(driver.title)
    print(driver.page_source)
finally:
    driver.quit()
