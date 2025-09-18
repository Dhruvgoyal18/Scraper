from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

def initialize_driver(headless=True):
    """
    Initializes and returns an undetected Chrome Selenium driver.

    Args:
        headless (bool): Whether to run the browser in headless mode.

    Returns:
        Driver: The SeleniumBase driver instance.
    """
    return Driver(uc=True, headless=headless)

def navigate_to_url(driver, url):
    """
    Navigates to the specified URL and waits for the page to load completely.

    Args:
        driver (Driver): The Selenium driver instance.
        url (str): The URL to navigate to.
    """
    print(f"Navigating to: {url}")
    driver.uc_open_with_reconnect(url, reconnect_time=10)
    WebDriverWait(driver, 20).until(
        lambda d: d.execute_script('return document.readyState') == 'complete'
    )
    time.sleep(2)  # Allow extra time for dynamic content to render

def extract_clean_text(driver, element):
    """
    Extracts accessible text from a web element, handling aria-hidden content.

    This function prioritizes the 'aria-label' for clean text. If not available,
    it temporarily hides elements marked as 'aria-hidden' to scrape the visible text,
    mimicking what a screen reader would capture.

    Args:
        driver (Driver): The Selenium driver instance.
        element (WebElement): The web element to extract text from.

    Returns:
        str: The cleaned, accessible text of the element.
    """
    try:
        # Prioritize aria-label for cleaner text, especially for tooltips
        aria_label = element.get_attribute('aria-label')
        if aria_label:
            if "Tooltip:" in aria_label:
                return aria_label.split("Tooltip:")[0].strip().rstrip('.')
            return aria_label.strip()

        # If no aria-label, hide non-accessible elements and then extract text
        driver.execute_script("""
            var hiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
            for (var i = 0; i < hiddenElements.length; i++) {
                hiddenElements[i].style.display = 'none';
            }
        """, element)

        text = element.text.strip()

        # Restore the visibility of the hidden elements
        driver.execute_script("""
            var hiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
            for (var i = 0; i < hiddenElements.length; i++) {
                hiddenElements[i].style.display = '';
            }
        """, element)

        return text
    except Exception as e:
        print(f"Error extracting clean text: {e}")
        return element.text.strip() # Fallback to regular text extraction

def extract_product_summary(driver):
    """
    Extracts the main product details like name, ID, and description.

    Args:
        driver (Driver): The Selenium driver instance.

    Returns:
        dict: A dictionary containing the product's company name, ID,
              name, and description.
    """
    summary = {}
    try:
        summary['company_name'] = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located(
                (By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]')
            )
        ).text
        summary['product_id'] = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
        ).text
        summary['product_name'] = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
        ).text
        summary['product_description'] = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
        ).text
    except Exception as e:
        print(f"Could not extract one or more product summary fields: {e}")
    return summary

def extract_buying_options(driver):
    """
    Extracts all buying options, including stock levels, pricing tiers,
    and other miscellaneous details.

    Args:
        driver (Driver): The Selenium driver instance.

    Returns:
        dict: A dictionary containing stock information, a list of pricing
              tiers, and other buying options.
    """
    buying_info = {
        'stock_info': {},
        'pricing_tiers': [],
        'other_options': {}
    }

    # Extract stock and basic price info
    try:
        stock_elements = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues")]//li')
        for li in stock_elements:
            text = li.text.strip()
            if "In stock:" in text:
                buying_info['stock_info']['in_stock'] = li.find_element(By.TAG_NAME, 'strong').text.strip()
            elif "Price:" in text:
                buying_info['stock_info']['price'] = li.find_element(By.TAG_NAME, 'strong').text.strip()
    except Exception as e:
        print(f"Could not extract stock information: {e}")

    # Extract detailed pricing tiers
    try:
        price_tier_buttons = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//button')
        for button in price_tier_buttons:
            quantity_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
            price_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')
            buying_info['pricing_tiers'].append({
                'quantity': quantity_span.text.strip(),
                'price': price_span.text.strip(),
                'quantity_description': quantity_span.get_attribute('aria-label') or '',
                'price_description': price_span.get_attribute('aria-label') or ''
            })
    except Exception as e:
        print(f"Could not extract pricing tiers: {e}")

    # Extract other labeled buying options
    try:
        other_options_elements = driver.find_elements(By.XPATH, '//dl[contains(@class, "BuyingOptions-labeledValues")]')
        for element in other_options_elements:
            dt_elements = element.find_elements(By.TAG_NAME, 'dt')
            dd_elements = element.find_elements(By.TAG_NAME, 'dd')
            for dt, dd in zip(dt_elements, dd_elements):
                label = dt.text.strip().replace(":", "")
                value = dd.text.strip()
                if label and value:
                    buying_info['other_options'][label] = value
    except Exception as e:
        print(f"Could not extract other buying options: {e}")

    return buying_info

def extract_technical_specifications(driver):
    """
    Extracts the technical specifications table from the product page.

    Args:
        driver (Driver): The Selenium driver instance.

    Returns:
        dict: A dictionary of the product's technical specifications.
    """
    technical_specs = {}
    try:
        specs_table = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.XPATH, '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'))
        )
        rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')
        for row in rows:
            try:
                cells = row.find_elements(By.TAG_NAME, 'td')
                if len(cells) >= 2:
                    key = extract_clean_text(driver, cells[0])
                    value_element = cells[1].find_element(By.TAG_NAME, 'strong') if cells[1].find_elements(By.TAG_NAME, 'strong') else cells[1]
                    value = value_element.text.strip()
                    if key and value:
                        technical_specs[key] = value
            except Exception as e:
                print(f"Error processing a specification row: {e}")
                continue
    except Exception as e:
        print(f"Could not find or process specifications table: {e}")
    return technical_specs

def main():
    """
    Main function to run the web scraping process.
    """
    driver = initialize_driver(headless=True)
    try:
        url = "https://www.arrow.com/en/products/1258.7041/mentor-gmbh-co"
        navigate_to_url(driver, url)

        print("\n--- Product Summary ---")
        product_summary = extract_product_summary(driver)
        for key, value in product_summary.items():
            print(f"{key.replace('_', ' ').title()}: {value}")

        print("\n--- Buying Options ---")
        buying_options = extract_buying_options(driver)
        if buying_options['stock_info']:
            print("Stock Information:")
            for key, value in buying_options['stock_info'].items():
                print(f"  {key.replace('_', ' ').title()}: {value}")
        if buying_options['pricing_tiers']:
            print("Pricing Tiers:")
            for tier in buying_options['pricing_tiers']:
                print(f"  {tier['quantity']}: {tier['price']}")
        if buying_options['other_options']:
            print("Other Options:")
            for key, value in buying_options['other_options'].items():
                print(f"  {key}: {value}")

        print("\n--- Technical Specifications ---")
        technical_specs = extract_technical_specifications(driver)
        for key, value in technical_specs.items():
            print(f"{key}: {value}")

    finally:
        print("\nClosing the driver.")
        driver.quit()

if __name__ == "__main__":
    main()