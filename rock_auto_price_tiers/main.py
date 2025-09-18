#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RockAuto Scraper with Tor Browser Integration (XPath Version)

A web scraper for RockAuto.com that uses Tor browser for anonymity and privacy.
Combines the Tor browser automation with scraping functionality for product details,
prices, stock information, and images using XPath selectors.

Author: Updated version with Tor integration and XPath-based price/image scraping
License: AGPLv3
"""

import logging
import os
import sys
import time
import json
import re
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime
from logging.handlers import RotatingFileHandler
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from bs4.element import Tag

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

try:
    from selenium import webdriver
    from selenium.webdriver.firefox.service import Service
    from selenium.webdriver.firefox.options import Options
    from selenium.webdriver.firefox.firefox_binary import FirefoxBinary
    from selenium.webdriver.common.desired_capabilities import DesiredCapabilities
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import (
        WebDriverException, 
        TimeoutException,
        NoSuchElementException
    )
except ImportError as error:
    logger.error(f"Import error: {error}")
    logger.error("This script requires Selenium 4.x+. Install with: pip install selenium>=4.0.0")
    sys.exit(1)

try:
    from bs4 import BeautifulSoup
except ImportError as error:
    logger.error(f"Import error: {error}")
    logger.error("This script requires BeautifulSoup4. Install with: pip install beautifulsoup4")
    sys.exit(1)


class TorBrowserConfig:
    """Configuration constants for Tor Browser."""
    
    # Default paths - adjust these based on your TBB installation
    DEFAULT_TBB_PATHS = {
        'linux': [
            os.path.expanduser('~/tor-browser_en-US/Browser/firefox'),
            '/opt/tor-browser_en-US/Browser/firefox',
            './tor-browser_en-US/Browser/firefox'
        ],
        'darwin': [
            '/Applications/Tor Browser.app/Contents/MacOS/firefox',
            os.path.expanduser('~/Applications/Tor Browser.app/Contents/MacOS/firefox')
        ],
        'win32': [
            os.path.expanduser('~/Desktop/Tor Browser/Browser/firefox.exe'),
            'C:\\Users\\%USERNAME%\\Desktop\\Tor Browser\\Browser\\firefox.exe'
        ]
    }
    
    DEFAULT_PROFILE_PATHS = {
        'linux': [
            os.path.expanduser('~/tor-browser_en-US/Browser/TorBrowser/Data/Browser/profile.default'),
            './tor-browser_en-US/Browser/TorBrowser/Data/Browser/profile.default'
        ],
        'darwin': [
            os.path.expanduser('~/Library/Application Support/TorBrowser-Data/Browser/profile.default')
        ],
        'win32': [
            os.path.expanduser('~/Desktop/Tor Browser/Browser/TorBrowser/Data/Browser/profile.default')
        ]
    }
    
    CHECK_URL = 'https://check.torproject.org'
    CONNECT_URL = 'https://www.torproject.org'


class TorBrowserProfile:
    """Enhanced Firefox profile configuration for Tor Browser."""
    
    def __init__(self, profile_path: Optional[str] = None):
        """Initialize Tor Browser profile with proper settings."""
        self.profile_path = profile_path or self._find_profile_path()
        self.profile = self._create_profile()

    def _find_profile_path(self) -> Optional[str]:
        """Find the Tor Browser profile path."""
        import platform
        system = platform.system().lower()
        if system == 'darwin':
            system = 'darwin'
        elif system == 'windows':
            system = 'win32'
        else:
            system = 'linux'
        
        paths = TorBrowserConfig.DEFAULT_PROFILE_PATHS.get(system, [])
        for path in paths:
            if os.path.exists(path):
                return path
        return None

    def _create_profile(self):
        """Create Firefox profile with Tor Browser settings (Selenium 4.x compatible)."""
        # Return profile path for use with Firefox options
        return self.profile_path


class RockAutoScraper:
    """RockAuto scraper with Tor browser integration and XPath selectors."""
    
    def __init__(self, tor_binary_path: Optional[str] = None, profile_path: Optional[str] = None):
        """Initialize the scraper with Tor browser."""
        self.logger = logging.getLogger(__name__)
        self.tor_binary_path = tor_binary_path or self._find_tor_binary()
        self.profile_path = profile_path
        self.driver = None
        self.setup_logging()

    def setup_logging(self):
        """Setup logging configuration."""
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        
        handler = RotatingFileHandler(
            log_dir / "rockauto_scraper.log",
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5
        )
        handler.setFormatter(logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        ))
        self.logger.addHandler(handler)

    def _find_tor_binary(self) -> Optional[str]:
        """Find Tor Browser binary path."""
        import platform
        system = platform.system().lower()
        if system == 'darwin':
            system = 'darwin'
        elif system == 'windows':
            system = 'win32'
        else:
            system = 'linux'
        
        paths = TorBrowserConfig.DEFAULT_TBB_PATHS.get(system, [])
        for path in paths:
            if os.path.exists(path):
                return path
        return None

    def start_tor_browser(self) -> bool:
        """Start Tor browser with proper configuration (Selenium 4.x compatible)."""
        try:
            # Create Tor Browser profile
            tor_profile = TorBrowserProfile(self.profile_path)
            profile_path = tor_profile.profile
            
            # Firefox options
            options = Options()
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-gpu')
            options.add_argument('--window-size=1920,1080')
            
            # Set Firefox binary if found
            if self.tor_binary_path:
                options.binary_location = self.tor_binary_path
                self.logger.info(f"Using Tor binary: {self.tor_binary_path}")
            
            # Set up Tor proxy preferences using options
            options.set_preference("network.proxy.type", 1)
            options.set_preference("network.proxy.socks", "127.0.0.1")
            options.set_preference("network.proxy.socks_port", 9050)
            options.set_preference("network.proxy.socks_version", 5)
            options.set_preference("network.proxy.socks_remote_dns", True)
            
            # Privacy and security preferences
            options.set_preference("privacy.clearOnShutdown.cookies", True)
            options.set_preference("privacy.clearOnShutdown.history", True)
            options.set_preference("browser.privatebrowsing.autostart", True)
            options.set_preference("javascript.enabled", True)
            options.set_preference("dom.webdriver.enabled", False)
            options.set_preference("useAutomationExtension", False)
            
            # Set profile path if available
            if profile_path and os.path.exists(profile_path):
                options.add_argument(f'-profile')
                options.add_argument(profile_path)
                self.logger.info(f"Using Tor profile: {profile_path}")
            
            # Start Firefox with options
            self.driver = webdriver.Firefox(options=options)
            
            # Verify Tor connection
            if self._verify_tor_connection():
                self.logger.info("Tor browser started successfully")
                return True
            else:
                self.logger.error("Failed to verify Tor connection")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to start Tor browser: {e}")
            return False

    def _verify_tor_connection(self) -> bool:
        """Verify that we're connected through Tor."""
        try:
            self.driver.get(TorBrowserConfig.CHECK_URL)
            time.sleep(3)
            
            page_source = self.driver.page_source.lower()
            return "congratulations" in page_source and "tor" in page_source
            
        except Exception as e:
            self.logger.error(f"Error verifying Tor connection: {e}")
            return False

    def get_stock_and_pricing_info(self, url: str = None) -> Dict[str, Any]:
        """Extract stock and pricing information using XPath selectors."""
        if not self.driver:
            raise RuntimeError("Tor browser not started.")
        
        if url:
            self.driver.get(url)
            time.sleep(3)
        
        final_data = {}
        
        # Extract manufacturer using XPath
        try:
            manufacturer_xpath = "//span[@class='listing-final-manufacturer']"
            manufacturer_element = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, manufacturer_xpath))
            )
            heading = manufacturer_element.text.strip()
            final_data['manufacturer'] = heading
            self.logger.debug(f"Found manufacturer: {heading}")
        except Exception as e:
            self.logger.warning(f"Error finding manufacturer: {e}")
            final_data['manufacturer'] = ""

        # Extract part number using XPath
        try:
            part_number_xpath = "//span[@class='listing-final-partnumber as-link-if-js']"
            part_number_element = self.driver.find_element(By.XPATH, part_number_xpath)
            part_number = part_number_element.text.strip()
            final_data['part_number'] = part_number
            self.logger.debug(f"Found part number: {part_number}")
        except Exception as e:
            self.logger.warning(f"Error finding part number: {e}")
            final_data['part_number'] = ""

        # Extract current selected price using XPath
        try:
            price_xpath = "//span[@class='ra-formatted-amount listing-price']"
            price_element = self.driver.find_element(By.XPATH, price_xpath)
            price = price_element.text.strip()
            final_data['price'] = price
            self.logger.debug(f"Found price: {price}")
        except Exception as e:
            self.logger.warning(f"Error finding price: {e}")
            final_data['price'] = ""

        # Extract package info using XPath
        try:
            package_xpath = "//span[@class='pack_size_box no-text-select']"
            package_element = self.driver.find_element(By.XPATH, package_xpath)
            package = package_element.get_attribute("title").strip()
            final_data['package'] = package
            self.logger.debug(f"Found package: {package}")
        except Exception as e:
            self.logger.warning(f"Error finding package: {e}")
            final_data['package'] = ""

        # Extract total price using XPath
        try:
            total_price_xpath = "//span[@class='ra-formatted-amount listing-total']"
            total_price_element = self.driver.find_element(By.XPATH, total_price_xpath)
            total_price = total_price_element.text.strip()
            final_data['total_price'] = total_price
            self.logger.debug(f"Found total price: {total_price}")
        except Exception as e:
            self.logger.warning(f"Error finding total price: {e}")
            final_data['total_price'] = ""

        # Extract additional pricing options from dropdown
        pricing_options = self._extract_pricing_dropdown()
        final_data['pricing_options'] = pricing_options
        
        self.logger.info(f"Extracted pricing info with {len(pricing_options)} additional options")
        return final_data

    def _extract_pricing_dropdown(self) -> List[Dict[str, str]]:
        """Extract all pricing options from the dropdown menu using XPath."""
        data = []
        
        try:
            # Find and click the dropdown to expand it using XPath
            dropdown_xpath = "//span[contains(@class, 'collapsed') and contains(@class, 'input-border') and contains(@class, 'input-padding') and contains(@class, 'no-text-select') and contains(@class, 'listing-optionchoice-multiple')]"
            
            dropdown_element = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, dropdown_xpath))
            )
            dropdown_element.click()
            time.sleep(2)  # Wait for dropdown to expand
            
            # Find all list items in the dropdown using XPath
            list_items_xpath = "//ul[contains(@id, 'scroll')]/li[@class='list-item' or contains(@class, 'list-item')]"
            list_elements = WebDriverWait(self.driver, 10).until(
                EC.presence_of_all_elements_located((By.XPATH, list_items_xpath))
            )
            
            for i, list_item in enumerate(list_elements):
                # Skip the first element (header) or empty elements
                if i == 0:
                    try:
                        # Check if this is actually a header by looking for content
                        inner_content = list_item.find_element(By.XPATH, ".//div[@class='inner']")
                        if not inner_content.text.strip() or inner_content.text.strip() == "&nbsp;":
                            continue
                    except:
                        continue
                
                temp = {
                    "color": "",
                    "condition": "",
                    "warranty": "",
                    "stock_info": "",
                    "price": "",
                    "package": "",
                    "total_price": "",
                }
                
                try:
                    # Find the main content span using XPath
                    content_span_xpath = ".//span[@class='di vmiddle']"
                    content_span = list_item.find_element(By.XPATH, content_span_xpath)
                    
                    # Extract color/parameter value using XPath
                    try:
                        color_xpath = ".//span[@class='param-value-text']"
                        color_element = content_span.find_element(By.XPATH, color_xpath)
                        temp['color'] = color_element.text.strip()
                    except Exception as e:
                        self.logger.debug(f"Error finding color in list item {i}: {e}")
                        temp['color'] = ""

                    # Extract condition and warranty info using XPath
                    try:
                        # Look for condition links (Wholesaler Closeout, Regular Inventory, etc.)
                        condition_xpath = ".//a[contains(@href, 'answersTab2.html') or contains(@href, 'moreinfo.php')]"
                        condition_element = content_span.find_element(By.XPATH, condition_xpath)
                        temp['condition'] = condition_element.text.strip()
                        
                        # Extract warranty info from the surrounding text
                        full_text = content_span.text
                        if "30 Day Warranty" in full_text:
                            temp['warranty'] = "30 Day Warranty"
                        elif "warranty" in full_text.lower():
                            # Extract warranty info if present
                            warranty_match = re.search(r'(\d+\s+(?:Day|Month|Year)\s+Warranty)', full_text, re.IGNORECASE)
                            if warranty_match:
                                temp['warranty'] = warranty_match.group(1)
                    except Exception as e:
                        self.logger.debug(f"Error finding condition in list item {i}: {e}")
                        temp['condition'] = ""

                    # Extract stock information using XPath and text parsing
                    try:
                        full_text = content_span.text
                        stock_match = re.search(r'\((Only \d+ Remaining)\)', full_text)
                        if stock_match:
                            temp['stock_info'] = stock_match.group(1)
                    except Exception as e:
                        self.logger.debug(f"Error finding stock info in list item {i}: {e}")

                    # Extract price using XPath
                    try:
                        price_xpath = ".//b[contains(text(), '$')]"
                        price_element = content_span.find_element(By.XPATH, price_xpath)
                        price_text = price_element.text.strip()
                        # Remove parentheses if present
                        temp['price'] = price_text.replace('(', '').replace(')', '')
                    except Exception as e:
                        self.logger.debug(f"Error finding price in list item {i}: {e}")
                        temp['price'] = ""

                    # Extract package info using XPath
                    try:
                        package_xpath = ".//span[@class='pack_size_box no-text-select']"
                        package_element = content_span.find_element(By.XPATH, package_xpath)
                        package_title = package_element.get_attribute("title")
                        temp['package'] = package_title if package_title else ""
                    except Exception:
                        # Alternative: look for package info in text
                        try:
                            full_text = content_span.text
                            if "Private Label Pkg" in full_text:
                                temp['package'] = "Private Label Package"
                        except Exception as e:
                            self.logger.debug(f"Error finding package in list item {i}: {e}")
                            temp['package'] = ""

                    # Calculate total price (for now, same as price - could be enhanced)
                    temp['total_price'] = temp['price']

                    # Only add if we have meaningful data
                    if temp['price'] or temp['color'] or temp['condition']:
                        data.append(temp)
                        
                except Exception as e:
                    self.logger.debug(f"Error processing list item {i}: {e}")
                    continue

        except Exception as e:
            self.logger.warning(f"Error extracting pricing dropdown: {e}")
        
        return data

    def scrape_product(self, url: str) -> Dict[str, Any]:
        """Scrape complete product information from RockAuto."""
        try:
            if not self.driver:
                if not self.start_tor_browser():
                    raise RuntimeError("Failed to start Tor browser")
            
            self.logger.info(f"Scraping product from: {url}")
            
            # Navigate to the product page
            self.driver.get(url)
            time.sleep(3)
            
            # Extract pricing and stock information
            product_data = self.get_stock_and_pricing_info()
            product_data['url'] = url
            product_data['scraped_at'] = datetime.now().isoformat()
            
            return product_data
            
        except Exception as e:
            self.logger.error(f"Error scraping product: {e}")
            return {}

    def close(self):
        """Close the browser and clean up."""
        if self.driver:
            try:
                self.driver.quit()
                self.logger.info("Browser closed successfully")
            except Exception as e:
                self.logger.error(f"Error closing browser: {e}")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


def main():
    """Main function to demonstrate the scraper."""
    # Test URL
    test_url = "https://www.rockauto.com/en/moreinfo.php?pk=15789944&cc=0&pt=1001362"
    
    try:
        with RockAutoScraper() as scraper:
            # Scrape the product
            product_data = scraper.scrape_product(test_url)
            
            if product_data:
                print("\n=== Product Information ===")
                print(f"Manufacturer: {product_data.get('manufacturer', 'N/A')}")
                print(f"Part Number: {product_data.get('part_number', 'N/A')}")
                print(f"Current Price: {product_data.get('price', 'N/A')}")
                print(f"Package: {product_data.get('package', 'N/A')}")
                print(f"Total Price: {product_data.get('total_price', 'N/A')}")
                
                print(f"\n=== Pricing Options ({len(product_data.get('pricing_options', []))}) ===")
                for i, option in enumerate(product_data.get('pricing_options', []), 1):
                    print(f"\nOption {i}:")
                    print(f"  Color: {option.get('color', 'N/A')}")
                    print(f"  Condition: {option.get('condition', 'N/A')}")
                    print(f"  Warranty: {option.get('warranty', 'N/A')}")
                    print(f"  Stock Info: {option.get('stock_info', 'N/A')}")
                    print(f"  Price: {option.get('price', 'N/A')}")
                    print(f"  Package: {option.get('package', 'N/A')}")
                
                # Save to JSON file
                output_file = f"rockauto_product_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(product_data, f, indent=2, ensure_ascii=False)
                print(f"\nData saved to: {output_file}")
            else:
                print("Failed to scrape product data")
                
    except Exception as e:
        logger.error(f"Error in main: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())