# pip3 install seleniumbase
from seleniumbase import Driver
import time
import os

# Create a directory to save screenshots
output_folder = "screenshots"
os.makedirs(output_folder, exist_ok=True)

driver = Driver(uc=True, headless=True)

url = "https://www.arrow.com/en/products/1258.7041/mentor-gmbh-co"

try:
    # Open URL
    driver.uc_open_with_reconnect(url, reconnect_time=10)
    
    # Wait for page to load
    time.sleep(20)

    # --- Enhanced privacy banner handling ---
    print("Looking for the privacy banner to accept...")
    
    # Multiple strategies to find and click the accept button
    accept_clicked = False
    
    # Strategy 1: Try SeleniumBase selectors
    accept_selectors = [
        "button:contains('ACCEPT TERMS')",
        "button:contains('Accept Terms')",
        "button:contains('ACCEPT')",
        "button:contains('Accept')",
        "*:contains('ACCEPT TERMS')",
        "*:contains('Accept Terms')"
    ]
    
    for selector in accept_selectors:
        try:
            if driver.is_element_present(selector):
                driver.click(selector)
                print(f"✅ Privacy banner accepted using selector: {selector}")
                accept_clicked = True
                break
        except Exception as e:
            print(f"Selector {selector} failed: {e}")
            continue
    
    # Strategy 2: Try XPath selectors
    if not accept_clicked:
        xpath_selectors = [
            "//button[contains(text(), 'ACCEPT TERMS')]",
            "//button[contains(text(), 'Accept Terms')]",
            "//button[contains(text(), 'ACCEPT')]",
            "//button[contains(text(), 'Accept')]",
            "//input[@type='button' and contains(@value, 'ACCEPT')]",
            "//*[contains(text(), 'ACCEPT TERMS')]",
            "//*[contains(text(), 'Accept Terms')]"
        ]
        
        for xpath in xpath_selectors:
            try:
                if driver.is_element_present(xpath):
                    driver.click(xpath)
                    print(f"✅ Privacy banner accepted using XPath: {xpath}")
                    accept_clicked = True
                    break
            except Exception as e:
                print(f"XPath {xpath} failed: {e}")
                continue
    
    # Strategy 3: JavaScript approach to find and click
    if not accept_clicked:
        try:
            js_script = """
            var buttons = document.querySelectorAll('button, input[type="button"], input[type="submit"], a');
            for (var i = 0; i < buttons.length; i++) {
                var buttonText = (buttons[i].textContent || buttons[i].value || '').trim().toUpperCase();
                if (buttonText.includes('ACCEPT TERMS') || 
                    buttonText.includes('ACCEPT') ||
                    buttonText.includes('AGREE')) {
                    buttons[i].click();
                    return 'clicked: ' + buttonText;
                }
            }
            return 'no button found';
            """
            result = driver.execute_script(js_script)
            if 'clicked:' in result:
                print(f"✅ Privacy banner accepted via JavaScript: {result}")
                accept_clicked = True
                
        except Exception as e:
            print(f"JavaScript strategy failed: {e}")
    
    if not accept_clicked:
        print("⚠️  Could not find privacy banner accept button. Continuing anyway...")
    
    # Wait for banner to disappear and page to settle
    time.sleep(3)
    
    # --- End of enhanced banner handling ---

    # Wait for the page to load completely after banner interaction
    driver.execute_script("return document.readyState === 'complete'")
    time.sleep(2)

    # Get the dimensions
    viewport_height = driver.execute_script("return window.innerHeight;")
    total_page_height = driver.execute_script("return document.body.scrollHeight;")
    scrolled_height = 0
    screenshot_count = 1

    print(f"Total page height: {total_page_height}px, Viewport height: {viewport_height}px")

    # Take initial screenshot at top of page
    screenshot_path = os.path.join(output_folder, f"screenshot_part_{screenshot_count}.png")
    driver.save_screenshot(screenshot_path)
    print(f"✅ Captured {screenshot_path}")

    # Loop through the page and take screenshots
    while scrolled_height < total_page_height:
        # Scroll down by viewport height
        driver.execute_script(f"window.scrollBy(0, {viewport_height});")
        scrolled_height += viewport_height
        screenshot_count += 1
        
        # Wait for content to load after scrolling
        time.sleep(2)
        
        # Take screenshot
        screenshot_path = os.path.join(output_folder, f"screenshot_part_{screenshot_count}.png")
        driver.save_screenshot(screenshot_path)
        print(f"✅ Captured {screenshot_path}")
        
        # Check if we've reached the bottom (sometimes scrollHeight changes after loading)
        new_total_height = driver.execute_script("return document.body.scrollHeight;")
        if new_total_height > total_page_height:
            total_page_height = new_total_height
            print(f"Page height updated to: {total_page_height}px")

except Exception as e:
    print(f"❌ An error occurred: {e}")
    
finally:
    # Close the browser and end the session
    driver.quit()
    print(f"\nProcess complete. {screenshot_count} screenshots saved in the 'screenshots' folder.")