#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RockAuto Scraper with Tor Browser Integration

A web scraper for RockAuto.com that uses Tor browser for anonymity and privacy.
Combines the Tor browser automation with scraping functionality for product details,
prices, stock information, and images.

Author: Updated version with Tor integration and price/image scraping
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
        """Find Tor Browser profile path automatically."""
        platform = sys.platform
        paths = TorBrowserConfig.DEFAULT_PROFILE_PATHS.get(platform, [])
        
        for path in paths:
            expanded_path = os.path.expandvars(os.path.expanduser(path))
            if os.path.exists(expanded_path):
                logger.info(f"Found profile at: {expanded_path}")
                return expanded_path
        
        logger.warning("Could not find Tor Browser profile automatically")
        return None
    
    def _create_profile(self) -> webdriver.FirefoxProfile:
        """Create and configure Firefox profile for Tor Browser."""
        if self.profile_path and os.path.exists(self.profile_path):
            profile = webdriver.FirefoxProfile(self.profile_path)
            logger.info(f"Using existing profile: {self.profile_path}")
        else:
            profile = webdriver.FirefoxProfile()
            logger.info("Created new Firefox profile")
        
        # Essential Tor Browser preferences
        tor_prefs = {
            # Security and privacy
            'network.proxy.type': 1,
            'network.proxy.socks': '127.0.0.1',
            'network.proxy.socks_port': 9150,  # Default Tor Browser SOCKS port
            'network.proxy.socks_version': 5,
            'network.proxy.socks_remote_dns': True,
            
            # Disable WebRTC to prevent IP leaks
            'media.peerconnection.enabled': False,
            'media.navigator.enabled': False,
            
            # Disable geolocation
            'geo.enabled': False,
            'geo.provider.network.url': '',
            
            # Disable telemetry and data collection
            'toolkit.telemetry.enabled': False,
            'datareporting.healthreport.uploadEnabled': False,
            'datareporting.policy.dataSubmissionEnabled': False,
            
            # Tor Browser specific
            'extensions.torbutton.inserted_button': True,
            'extensions.torbutton.launch_warning': False,
            'extensions.torlauncher.prompt_at_startup': False,
            
            # Security settings
            'security.tls.insecure_fallback_hosts': '',
            'browser.safebrowsing.enabled': False,
            'browser.safebrowsing.malware.enabled': False,
            
            # Disable automatic updates
            'app.update.enabled': False,
            'extensions.update.enabled': False,
            
            # Performance and compatibility
            'webdriver.load.strategy': 'normal',
            'dom.webdriver.enabled': False,  # Hide webdriver property
            'useAutomationExtension': False,
        }
        
        # Apply preferences
        for pref, value in tor_prefs.items():
            profile.set_preference(pref, value)
        
        profile.update_preferences()
        return profile


class TorBrowserDriver:
    """Modern Selenium WebDriver for Tor Browser."""
    
    def __init__(self, 
                 binary_path: Optional[str] = None,
                 profile_path: Optional[str] = None,
                 headless: bool = False,
                 window_size: tuple = (1024, 768)):
        """
        Initialize Tor Browser WebDriver.
        
        Args:
            binary_path: Path to Tor Browser firefox binary
            profile_path: Path to Tor Browser profile directory
            headless: Run browser in headless mode
            window_size: Browser window size as (width, height)
        """
        self.binary_path = binary_path or self._find_binary_path()
        self.profile_path = profile_path
        self.headless = headless
        self.window_size = window_size
        self.driver = None
        
    def _find_binary_path(self) -> Optional[str]:
        """Find Tor Browser binary path automatically."""
        platform = sys.platform
        paths = TorBrowserConfig.DEFAULT_TBB_PATHS.get(platform, [])
        
        for path in paths:
            expanded_path = os.path.expandvars(os.path.expanduser(path))
            if os.path.exists(expanded_path):
                logger.info(f"Found Tor Browser binary at: {expanded_path}")
                return expanded_path
        
        logger.warning("Could not find Tor Browser binary automatically")
        return None
    
    def _create_options(self) -> Options:
        """Create Firefox options for Tor Browser."""
        options = Options()
        
        if self.binary_path:
            options.binary_location = self.binary_path
        
        if self.headless:
            options.add_argument('--headless')
        
        # Additional arguments for better compatibility
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument(f'--window-size={self.window_size[0]},{self.window_size[1]}')
        
        # Disable automation indicators
        options.set_preference('dom.webdriver.enabled', False)
        options.set_preference('useAutomationExtension', False)
        
        return options
    
    def start(self) -> webdriver.Firefox:
        """Start the Tor Browser WebDriver."""
        try:
            # Create profile
            tor_profile = TorBrowserProfile(self.profile_path)
            
            # Create options and set the profile
            options = self._create_options()
            options.profile = tor_profile.profile  # Set profile through options
            
            # Create service (modern Selenium 4+ approach)
            service = Service()
            
            # Initialize driver (remove firefox_profile parameter)
            self.driver = webdriver.Firefox(
                service=service,
                options=options
            )
            
            # Set window size
            self.driver.set_window_size(*self.window_size)
            
            logger.info("Tor Browser WebDriver started successfully")
            
            # Wait a moment for Tor to initialize
            time.sleep(3)
            
            return self.driver
            
        except WebDriverException as e:
            logger.error(f"Failed to start Tor Browser WebDriver: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error starting Tor Browser: {e}")
            raise
    
    def check_tor_connection(self, timeout: int = 30) -> bool:
        """
        Check if Tor connection is working by visiting check.torproject.org
        
        Args:
            timeout: Maximum time to wait for page load
            
        Returns:
            True if Tor is working, False otherwise
        """
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        
        try:
            logger.info("Checking Tor connection...")
            self.driver.get(TorBrowserConfig.CHECK_URL)
            
            # Wait for the page to load
            wait = WebDriverWait(self.driver, timeout)
            
            # First, wait for the page to load completely
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            
            # Get the page content for debugging
            page_content = self.driver.page_source
            logger.info(f"Page title: {self.driver.title}")
            
            # Look for the congratulations message (text may vary)
            success_indicators = [
                "Congratulations. This browser is configured to use Tor.",
                "You are using Tor",
                "Your IP address appears to be",
                "Congratulations",
                "browser is configured to use Tor"
            ]
            
            # Check if any success indicator is present in the page content
            for indicator in success_indicators:
                if indicator.lower() in page_content.lower():
                    logger.info(f"Tor connection verified successfully with indicator: {indicator}")
                    return True
            
            # Alternative: Check for specific elements
            try:
                # Look for common elements on the Tor check page
                congratulations_element = self.driver.find_element(By.XPATH, "//*[contains(text(), 'Congratulations')]")
                if congratulations_element:
                    logger.info("Tor connection verified by finding congratulations element")
                    return True
            except NoSuchElementException:
                pass
            
            # If we reach here, log the page content for debugging
            logger.warning("Could not verify Tor connection through text indicators")
            logger.debug(f"Page content preview: {page_content[:500]}...")
            
            # Alternative verification: Check if we can access .onion sites
            return self._alternative_tor_check()
            
        except TimeoutException:
            logger.error("Timeout while checking Tor connection")
            return False
        except Exception as e:
            logger.error(f"Error checking Tor connection: {e}")
            return False

    def _alternative_tor_check(self) -> bool:
        """Alternative method to verify Tor connection."""
        try:
            logger.info("Attempting alternative Tor verification...")
            
            # Try accessing a simple IP check service
            self.driver.get("https://icanhazip.com/")
            time.sleep(3)
            
            # Get the IP from the page
            body_text = self.driver.find_element(By.TAG_NAME, "body").text.strip()
            
            if body_text and len(body_text.split('.')) == 4:  # Basic IP format check
                logger.info(f"Successfully accessed IP check service. IP: {body_text}")
                return True
            
            # Try another service
            self.driver.get("https://httpbin.org/ip")
            time.sleep(3)
            
            body = self.driver.find_element(By.TAG_NAME, "pre")
            if body and "origin" in body.text:
                logger.info("Successfully accessed httpbin IP service")
                return True
                
        except Exception as e:
            logger.warning(f"Alternative Tor check failed: {e}")
        
        return False
    
    def get_ip_address(self) -> Optional[str]:
        """Get current IP address as seen by websites."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        
        try:
            self.driver.get("https://httpbin.org/ip")
            wait = WebDriverWait(self.driver, 10)
            
            # Wait for JSON response
            body = wait.until(EC.presence_of_element_located((By.TAG_NAME, "pre")))
            
            # Extract IP from JSON response
            response = json.loads(body.text)
            ip = response.get('origin', '').split(',')[0].strip()
            
            logger.info(f"Current IP address: {ip}")
            return ip
            
        except Exception as e:
            logger.error(f"Error getting IP address: {e}")
            return None
            
    def get_page_source(self, url: str, timeout: int = 30) -> Optional[str]:
        """Get page source for a given URL."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        
        try:
            self.driver.get(url)
            wait = WebDriverWait(self.driver, timeout)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            return self.driver.page_source
        except Exception as e:
            logger.error(f"Error getting page source for {url}: {e}")
            return None
    
    def quit(self):
        """Close the browser and clean up."""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("Tor Browser WebDriver closed")
            except Exception as e:
                logger.error(f"Error closing driver: {e}")
            finally:
                self.driver = None


class RockAutoTorScraper:
    """RockAuto scraper using Tor browser for anonymity."""
    
    def __init__(self, base_url="https://www.rockauto.com", delay=2, log_file="rockauto_tor_scraper.log", 
                 headless=False, window_size=(1200, 800)):
        self.base_url = base_url
        self.delay = delay  # Delay between requests to be respectful
        self.log_file = log_file
        self.headless = headless
        self.window_size = window_size
        self.tor_driver = None
        
        # Setup enhanced logging
        self._setup_logging()

    def _setup_logging(self):
        """Setup comprehensive logging with both file and console output."""
        # Create logs directory if it doesn't exist
        log_dir = os.path.dirname(self.log_file) if os.path.dirname(self.log_file) else 'logs'
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        # If no directory specified, put log file in logs folder
        if not os.path.dirname(self.log_file):
            self.log_file = os.path.join('logs', self.log_file)
        
        # Configure root logger
        self.logger = logging.getLogger('RockAutoTorScraper')
        self.logger.setLevel(logging.DEBUG)
        
        # Clear any existing handlers
        self.logger.handlers.clear()
        
        # Create formatters
        detailed_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
        )
        console_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s'
        )
        
        # File handler with rotation (max 10MB, keep 5 files)
        file_handler = RotatingFileHandler(
            self.log_file, 
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(detailed_formatter)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(console_formatter)
        
        # Add handlers to logger
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        # Log initialization
        self.logger.info("="*60)
        self.logger.info("RockAutoTorScraper initialized")
        self.logger.info(f"Log file: {self.log_file}")
        self.logger.info(f"Base URL: {self.base_url}")
        self.logger.info(f"Request delay: {self.delay}s")
        self.logger.info(f"Headless mode: {self.headless}")
        self.logger.info("="*60)

    def start_tor_browser(self) -> bool:
        """Start Tor browser and verify connection."""
        try:
            self.logger.info("Starting Tor Browser...")
            
            # Initialize Tor Browser
            self.tor_driver = TorBrowserDriver(
                headless=self.headless,
                window_size=self.window_size
            )
            
            # Start the browser
            driver = self.tor_driver.start()
            
            # Check Tor connection (but continue even if it fails)
            tor_working = self.tor_driver.check_tor_connection()
            
            if tor_working:
                self.logger.info("Tor is working correctly!")
                
                # Get and display IP address
                ip = self.tor_driver.get_ip_address()
                if ip:
                    self.logger.info(f"Your Tor IP address is: {ip}")
                    
                return True
            else:
                self.logger.warning("Tor connection verification failed, but continuing anyway...")
                return True  # Continue even if verification fails
                
        except Exception as e:
            self.logger.error(f"Error starting Tor browser: {e}")
            return False

    def stop_tor_browser(self):
        """Stop Tor browser."""
        if self.tor_driver:
            self.tor_driver.quit()
            self.tor_driver = None
            self.logger.info("Tor browser stopped")

    def get_stock_and_pricing_info(self):
        """Extract stock and pricing information using Selenium."""
        if not self.tor_driver or not self.tor_driver.driver:
            raise RuntimeError("Tor browser not started.")
        
        driver = self.tor_driver.driver
        final_data = {}
        
        # Extract manufacturer
        try:
            heading = driver.find_element(By.CLASS_NAME, "listing-final-manufacturer").text.strip()
            final_data['manufacturer'] = heading
            self.logger.debug(f"Found manufacturer: {heading}")
        except Exception as e:
            self.logger.warning(f"Error finding manufacturer: {e}")
            final_data['manufacturer'] = ""

        # Extract part number
        try:
            part_number_el = driver.find_element(By.CSS_SELECTOR, ".listing-final-partnumber.as-link-if-js")
            partNumber = part_number_el.text.strip()
            final_data['part_number'] = partNumber
            self.logger.debug(f"Found part number: {partNumber}")
        except Exception as e:
            self.logger.warning(f"Error finding part number: {e}")
            final_data['part_number'] = ""

        # Extract price
        try:
            price_el = driver.find_element(By.CSS_SELECTOR, ".ra-formatted-amount.listing-price")
            price = price_el.text.strip()
            final_data['price'] = price
            self.logger.debug(f"Found price: {price}")
        except Exception as e:
            self.logger.warning(f"Error finding price: {e}")
            final_data['price'] = ""

        # Extract package info
        try:
            package_el = driver.find_element(By.CSS_SELECTOR, ".pack_size_box.no-text-select")
            package = package_el.get_attribute("title").strip()
            final_data['package'] = package
            self.logger.debug(f"Found package: {package}")
        except Exception as e:
            self.logger.warning(f"Error finding package: {e}")
            final_data['package'] = ""

        # Extract total price
        try:
            total_price_el = driver.find_element(By.CSS_SELECTOR, ".ra-formatted-amount.listing-total")
            total_price = total_price_el.text.strip()
            final_data['total_price'] = total_price
            self.logger.debug(f"Found total price: {total_price}")
        except Exception as e:
            self.logger.warning(f"Error finding total price: {e}")
            final_data['total_price'] = ""

        # Extract additional pricing options
        data = []
        try:
            # Click on dropdown to show more options
            element = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, ".collapsed.input-border.input-padding.no-text-select.listing-optionchoice-multiple"))
            )
            element.click()
            time.sleep(2)  # Wait for dropdown to expand
            
            list_elements = driver.find_elements(By.CLASS_NAME, 'list-item')
            
            for i, el in enumerate(list_elements):
                if i == 0:  # Skip first element (header)
                    continue
                
                temp = {
                    "price": "",
                    "package": "",
                    "total_price": "",
                }
                
                try:
                    parent_span = el.find_element(By.CSS_SELECTOR, '.di.vmiddle')
                    
                    # Extract price
                    try:
                        price_text = parent_span.find_element(By.TAG_NAME, "b").text.strip()
                        temp['price'] = price_text
                    except Exception as e:
                        self.logger.debug(f"Error finding price in list item {i}: {e}")
                        temp['price'] = ""

                    # Extract package info
                    try:
                        package_span = parent_span.find_element(By.CSS_SELECTOR, ".pack_size_box.no-text-select")
                        package_title = package_span.get_attribute("title")
                        temp['package'] = package_title
                    except Exception:
                        try:
                            package_span = parent_span.find_element(By.CLASS_NAME, 'param-value-text')
                            package_title = package_span.text.strip()
                            temp['package'] = package_title
                        except Exception as e:
                            self.logger.debug(f"Error finding package in list item {i}: {e}")
                            temp['package'] = ""

                    # Extract total price
                    try:
                        full_text = parent_span.get_attribute("innerText").strip()
                        text_parts = full_text.split()
                        temp['total_price'] = text_parts[-1] if text_parts else ""
                    except Exception as e:
                        self.logger.debug(f"Error finding total price in list item {i}: {e}")
                        temp['total_price'] = ""

                    data.append(temp)
                except Exception as e:
                    self.logger.debug(f"Error processing list item {i}: {e}")
                    continue

        except Exception as e:
            self.logger.warning(f"Error extracting additional pricing options: {e}")
        
        final_data['pricing_options'] = data
        self.logger.info(f"Extracted pricing info with {len(data)} additional options")
        return final_data

    def get_images(self):
        """Extract product images using Selenium."""
        if not self.tor_driver or not self.tor_driver.driver:
            raise RuntimeError("Tor browser not started.")
        
        driver = self.tor_driver.driver
        images = []
        
        try:
            # Check if there's an image counter
            try:
                number_of_image_el = driver.find_element(By.CLASS_NAME, "listing-image-counter")
                number_of_image = number_of_image_el.text.strip()
                
                if not number_of_image:
                    self.logger.info("Single image found, no counter available.")
                    image_element = driver.find_element(By.CLASS_NAME, "inlineimg_containersizer")
                    img_link = image_element.find_element(By.TAG_NAME, "img").get_attribute("src")
                    return [img_link]
                
                # Extract total number of images
                number_of_image = int(number_of_image.split("/")[1].strip())
                self.logger.info(f"Number of images found: {number_of_image}")
                
            except Exception as e:
                self.logger.debug(f"Error finding image counter: {e}")
                # Fallback: try to get single image
                try:
                    image_element = driver.find_element(By.CLASS_NAME, "inlineimg_containersizer")
                    img_link = image_element.find_element(By.TAG_NAME, "img").get_attribute("src")
                    return [img_link]
                except Exception as e2:
                    self.logger.warning(f"Error finding any images: {e2}")
                    return []

            # Get first image
            try:
                image_element = driver.find_element(By.CLASS_NAME, "inlineimg_containersizer")
                img_link = image_element.find_element(By.TAG_NAME, "img").get_attribute("src")
                images.append(img_link)
                self.logger.debug(f"First image: {img_link}")
            except Exception as e:
                self.logger.warning(f"Error getting first image: {e}")
                return []

            # Get remaining images by clicking next button
            for i in range(1, number_of_image):
                try:
                    click_element = driver.find_element(By.CSS_SELECTOR, ".listing-image-prevnext-image-moreinfo.show-if-js.remove-for-print")
                    click_element.click()
                    time.sleep(1)  # Wait for image to load
                    
                    image_element = driver.find_element(By.CLASS_NAME, "inlineimg_containersizer")
                    img_link = image_element.find_element(By.TAG_NAME, "img").get_attribute("src")
                    images.append(img_link)
                    self.logger.debug(f"Image {i+1}: {img_link}")
                    
                except Exception as e:
                    self.logger.warning(f"Error clicking next image {i+1}: {e}")
                    break

        except Exception as e:
            self.logger.error(f"Error extracting images: {e}")
        
        self.logger.info(f"Extracted {len(images)} images")
        return images

    def extract_header(self, soup):
        """Extract header information from soup."""
        try:
            header = soup.find('title')
            if header:
                clean_header = header.get_text(strip=True).replace("More Information for ", "")
                parts = clean_header.split()
                if len(parts) >= 2:
                    brand = parts[-2]
                    part_number = parts[-1]
                    result = {"brand": brand, "part_number": part_number}
                    self.logger.debug(f"Extracted header: {result}")
                    return result
        except Exception as e:
            self.logger.error(f"Error extracting header: {e}", exc_info=True)
        return None

    def extract_header_description(self, soup):
        """Extract header description from soup."""
        try:
            header = soup.find('table', class_='bdydesc')
            if header:
                description = header.get_text(strip=True)
                self.logger.debug(f"Extracted header description: {description[:100]}...")
                return description
        except Exception as e:
            self.logger.error(f"Error extracting header description: {e}", exc_info=True)
        return None

    def extract_product_description(self, soup):
        """Extract product description from soup."""
        try:
            section = soup.find('section', {'aria-label': lambda x: x and x.startswith('More Information for')})
            if section:
                description_parts = []
                for elem in section.contents:
                    if isinstance(elem, Tag) and elem.get('class') == ['mil-spacer']:
                        break

                    if isinstance(elem, str):
                        description_parts.append(elem.strip())
                    elif hasattr(elem, 'get_text'):
                        description_parts.append(elem.get_text(strip=True))
                
                result = ' '.join(filter(None, description_parts)).strip()
                self.logger.debug(f"Extracted product description: {len(result)} characters")
                return result
        except Exception as e:
            self.logger.error(f"Error extracting product description: {e}", exc_info=True)
        return None

    def extract_comparison_chart(self, soup):
        """Extract comparison chart from soup."""
        try:
            table = soup.find('table', {'border': '1'})
            if not table:
                self.logger.debug("No comparison chart table found")
                return []

            headers = []
            header_row = table.find('tr')
            if not header_row:
                self.logger.debug("No header row found in comparison chart")
                return []

            for th in header_row.find_all(['td', 'th']):
                headers.append(th.get_text(strip=True))

            data = []
            for row in table.find_all('tr')[1:]:
                if not row.find_all('td'):
                    continue

                cells = row.find_all('td')
                if len(cells) != len(headers):
                    continue

                row_data = {}
                for header, cell in zip(headers, cells):
                    row_data[header] = cell.get_text(strip=True)
                data.append(row_data)

            self.logger.debug(f"Extracted comparison chart with {len(data)} rows")
            return data
        except Exception as e:
            self.logger.error(f"Error extracting comparison chart: {e}", exc_info=True)
            return []

    def extract_part_information_changed(self, soup):
        """Extract part information from soup."""
        try:
            comparison_table = soup.find('table', {'border': '1'})
            if not comparison_table:
                self.logger.debug("No comparison table found for part information")
                return None

            first_spacer = comparison_table.find_next('div', class_='mil-spacer')
            second_spacer = first_spacer.find_next('div', class_='mil-spacer') if first_spacer else None

            if not first_spacer or not second_spacer:
                self.logger.debug("Required spacers not found for part information")
                return None

            current = first_spacer.find_next_sibling()
            title = ""
            description = ""
            points = []
            note = ""

            while current and current != second_spacer:
                if isinstance(current, Tag):
                    if current.name == 'div' and not title:
                        title = current.get_text(separator=' ', strip=True)
                    elif current.name == 'ul':
                        for li in current.find_all('li'):
                            text = li.get_text(separator=' ', strip=True)
                            if text:
                                points.append(text)
                    elif current.name == 'i':
                        note = current.get_text(strip=True)
                    else:
                        text = current.get_text(separator=' ', strip=True)
                        if text and not description and text != title:
                            description = text

                current = current.find_next_sibling()

            result = {
                "title": title,
                "description": description,
                "points": points,
                "note": note
            }
            self.logger.debug(f"Extracted part information: {len(points)} points")
            return result
        except Exception as e:
            self.logger.error(f"Error extracting part information: {e}", exc_info=True)
            return None

    def extract_warning_information(self, soup):
        """Extract warning information from soup."""
        try:
            all_spacers = soup.find_all('div', class_='mil-spacer')
            warnings = []

            for i in range(len(all_spacers) - 1):
                first = all_spacers[i]
                second = all_spacers[i + 1]

                current = first.find_next_sibling()
                while current and current != second:
                    if isinstance(current, Tag) and current.name == 'i':
                        text = current.get_text(strip=True)
                        if text.startswith("Attention California Customers"):
                            warnings.append(text)
                    current = current.find_next_sibling()

            if warnings:
                self.logger.debug(f"Extracted {len(warnings)} warnings")
            return warnings if warnings else None
        except Exception as e:
            self.logger.error(f"Error extracting California warnings: {e}", exc_info=True)
            return None

    def extract_oem_numbers(self, soup):
        """Extract OEM numbers from soup."""
        try:
            oem_section = soup.find('section', attrs={'aria-label': 'Alternate/OEM Part Number(s)'})
            if not oem_section:
                self.logger.debug("No OEM numbers section found")
                return None

            visible_text = ''
            hidden_text = ''
            for elem in oem_section.contents:
                if isinstance(elem, str):
                    visible_text += elem
                elif isinstance(elem, Tag) and elem.name == "span" and "altpartsshowhidealternate" in elem.get("class", []):
                    if "ra-hide" in elem.get("class", []):
                        hidden_text += elem.get_text(" ", strip=True)
            
            combined_text = (visible_text + ' ' + hidden_text).strip()

            if "OEM / Interchange Numbers:" in combined_text:
                combined_text = combined_text.replace("OEM / Interchange Numbers:", "").strip()

            oem_numbers = [num.strip() for num in combined_text.split(',') if num.strip()]
            if oem_numbers:
                self.logger.debug(f"Extracted {len(oem_numbers)} OEM numbers")
            return oem_numbers if oem_numbers else None
        except Exception as e:
            self.logger.error(f"Error extracting OEM numbers: {e}", exc_info=True)
            return None

    def extract_warranty_info(self, soup):
        """Extract warranty information from soup."""
        try:
            section = soup.find("section", attrs={"aria-label": "Warranty Information"})
            if not section:
                self.logger.debug("No warranty information section found")
                return None

            for br in section.find_all("br"):
                br.insert_after("\n")

            raw_text = section.get_text(separator="\n")
            lines = [line.strip() for line in raw_text.split("\n") if line.strip()]

            warranty_data = {}

            for line in lines:
                if "warranty information" in line.lower():
                    warranty_data["provider"] = line.split("Warranty")[0].strip()
                    break

            for line in lines:
                if any(x in line.lower() for x in ["month", "months", "year", "years", "lifetime", "limited"]):
                    warranty_data["duration"] = line.strip()
                    break

            if warranty_data:
                self.logger.debug(f"Extracted warranty info: {warranty_data}")
            return warranty_data if warranty_data else None
        except Exception as e:
            self.logger.error(f"Error extracting warranty info: {e}", exc_info=True)
            return None

    def extract_all_image_links(self, soup):
        """Extract all image links from soup."""
        try:
            first_img_tag = soup.find("img", class_="listing-inline-image")
            if not first_img_tag:
                self.logger.debug("No product images found")
                return []

            first_img_src = first_img_tag.get("src")
            if not first_img_src:
                return []

            counter_tag = soup.find("div", id=re.compile(r"imagecounterdisplay\[\d+\]"))
            if counter_tag:
                counter_text = counter_tag.get_text(strip=True)
                match = re.search(r"\d+\s*/\s*(\d+)", counter_text)
                if match:
                    total_images = int(match.group(1))
                else:
                    total_images = 1
            else:
                total_images = 1

            base_path_match = re.match(r"(/info/[^/]+/[^_]+_)\d+\.(jpg|png)", first_img_src)
            
            if not base_path_match:
                return [self.base_url + first_img_src]

            base_image_path = base_path_match.group(1)
            extension = base_path_match.group(2)

            all_images = [
                f"{self.base_url}{base_image_path}{str(i).zfill(2)}.{extension}"
                for i in range(1, total_images + 1)
            ]
            self.logger.debug(f"Extracted {len(all_images)} image links")
            return all_images
        except Exception as e:
            self.logger.error(f"Error extracting image links: {e}", exc_info=True)
            return []

    def extract_product_specifications(self, soup):
        """Extract product specifications from soup."""
        try:
            specs_table = soup.find("table", class_="moreinfotable")
            if not specs_table:
                self.logger.debug("No specifications table found")
                return None
            
            product_name = None
            first_row = specs_table.find("tr")
            if first_row and first_row.find("th"):
                product_name = first_row.get_text(strip=True).replace("Specifications", "").strip()

            specifications = {}
            rows = specs_table.find_all("tr")

            for row in rows:
                cells = row.find_all("td")
                if len(cells) == 2:
                    key = cells[0].get_text(strip=True)
                    value = cells[1].get_text(strip=True)
                    specifications[key] = value
            
            if not specifications:
                return None
            
            result = {
                "product_name": product_name if product_name else "Unknown Product",
                "specifications": specifications
            }
            self.logger.debug(f"Extracted {len(specifications)} specifications")
            return result
        except Exception as e:
            self.logger.error(f"Error extracting specifications: {e}", exc_info=True)
            return None

    def scrape_product(self, url):
        """Scrape a single product URL and return structured data including pricing and images."""
        start_time = time.time()
        try:
            self.logger.info(f"Starting scrape: {url}")
            
            if not self.tor_driver:
                raise RuntimeError("Tor browser not started. Call start_tor_browser() first.")
            
            # Navigate to the URL
            self.tor_driver.driver.get(url)
            wait = WebDriverWait(self.tor_driver.driver, 30)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            
            # Get page source for BeautifulSoup extraction
            page_source = self.tor_driver.driver.page_source
            if not page_source:
                raise Exception("Failed to get page source")
            
            soup = BeautifulSoup(page_source, 'html.parser')
            
            # Extract stock and pricing info using Selenium
            stock_pricing_info = self.get_stock_and_pricing_info()
            
            # Extract images using Selenium
            images = self.get_images()
            
            # Extract all other data using BeautifulSoup
            product_data = {
                "url": url,
                "scraped_at": datetime.now().isoformat(),
                "status": "success",
                "response_time": round(time.time() - start_time, 2),
                "data": {
                    "header": self.extract_header(soup),
                    "header_description": self.extract_header_description(soup),
                    "product_description": self.extract_product_description(soup),
                    "comparison_chart": self.extract_comparison_chart(soup),
                    "part_information": self.extract_part_information_changed(soup),
                    "warnings": self.extract_warning_information(soup),
                    "oem_numbers": self.extract_oem_numbers(soup),
                    "warranty_info": self.extract_warranty_info(soup),
                    "images": images,  # Use Selenium-extracted images
                    "stock_and_pricing_info": stock_pricing_info,  # Add pricing info
                    "specifications": self.extract_product_specifications(soup)
                }
            }
            
            self.logger.info(f"Successfully scraped: {url} (took {product_data['response_time']}s)")
            return product_data
            
        except Exception as e:
            error_msg = f"Error scraping {url}: {e}"
            self.logger.error(error_msg, exc_info=True)
            return {
                "url": url,
                "scraped_at": datetime.now().isoformat(),
                "status": "error",
                "error_type": "scraping_error",
                "error": str(e),
                "response_time": round(time.time() - start_time, 2),
                "data": None
            }

    def save_results_to_file(self, results, output_file):
        """Save results to JSON file with error handling."""
        try:
            # Create backup of existing file if it exists
            if os.path.exists(output_file):
                backup_file = f"{output_file}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                os.rename(output_file, backup_file)
                self.logger.info(f"Created backup: {backup_file}")
            
            # Save new results
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            self.logger.info(f"Results saved to {output_file}")
            
        except Exception as e:
            self.logger.error(f"Error saving results to {output_file}: {e}", exc_info=True)

    def load_existing_results(self, output_file):
        """Load existing results from file if it exists."""
        if os.path.exists(output_file):
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    existing_results = json.load(f)
                self.logger.info(f"Loaded existing results from {output_file}")
                return existing_results
            except Exception as e:
                self.logger.error(f"Error loading existing results from {output_file}: {e}", exc_info=True)
        return None

    def scrape_multiple_urls(self, urls, output_file=None, save_interval=5, resume=True):
        """
        Scrape multiple URLs and save structured data with incremental saves.
        
        Args:
            urls: List of URLs to scrape
            output_file: Output JSON file path
            save_interval: Save results after every N URLs (default: 5 for Tor)
            resume: Whether to resume from existing file if it exists (default: True)
        """
        self.logger.info(f"Starting batch scrape of {len(urls)} URLs through Tor")
        
        # Start Tor browser
        if not self.start_tor_browser():
            raise RuntimeError("Failed to start Tor browser")
        
        try:
            # Initialize results structure
            results = {
                "scrape_session": {
                    "timestamp": datetime.now().isoformat(),
                    "total_urls": len(urls),
                    "base_url": self.base_url,
                    "save_interval": save_interval,
                    "delay": self.delay,
                    "log_file": self.log_file,
                    "tor_enabled": True,
                    "headless": self.headless,
                    "includes_pricing": True,
                    "includes_images": True
                },
                "products": []
            }
            
            # Load existing results if resuming
            start_index = 0
            if resume and output_file:
                existing_results = self.load_existing_results(output_file)
                if existing_results:
                    results = existing_results
                    start_index = len(results["products"])
                    self.logger.info(f"Resuming from index {start_index} (already scraped {start_index} URLs)")
                    
                    # Update session info for resumed session
                    results["scrape_session"]["resumed_at"] = datetime.now().isoformat()
                    results["scrape_session"]["total_urls"] = len(urls)
            
            successful_scrapes = sum(1 for p in results["products"] if p["status"] == "success")
            failed_scrapes = sum(1 for p in results["products"] if p["status"] == "error")
            
            # Process remaining URLs
            urls_to_process = urls[start_index:]
            self.logger.info(f"Processing {len(urls_to_process)} remaining URLs")
            
            for i, url in enumerate(urls_to_process, start=start_index + 1):
                self.logger.info(f"Processing {i}/{len(urls)}: {url}")
                
                product_data = self.scrape_product(url)
                results["products"].append(product_data)
                
                if product_data["status"] == "success":
                    successful_scrapes += 1
                else:
                    failed_scrapes += 1
                    self.logger.warning(f"Failed to scrape URL {i}: {product_data.get('error', 'Unknown error')}")
                
                # Update session statistics
                results["scrape_session"]["successful_scrapes"] = successful_scrapes
                results["scrape_session"]["failed_scrapes"] = failed_scrapes
                results["scrape_session"]["processed_urls"] = len(results["products"])
                results["scrape_session"]["last_updated"] = datetime.now().isoformat()
                
                # Save results at specified intervals
                if output_file and (i % save_interval == 0 or i == len(urls)):
                    self.logger.info(f"Saving progress after {i} URLs...")
                    self.save_results_to_file(results, output_file)
                    self.logger.info(f"Progress saved! Processed: {i}/{len(urls)} URLs (Success: {successful_scrapes}, Failed: {failed_scrapes})")
                
                # Add delay between requests (except for last URL)
                if i < len(urls):
                    self.logger.info(f"Waiting {self.delay}s before next request...")
                    time.sleep(self.delay)
            
            # Final save if not already saved
            if output_file and len(urls) % save_interval != 0:
                self.save_results_to_file(results, output_file)
            
            # Final session update
            results["scrape_session"]["completed_at"] = datetime.now().isoformat()
            results["scrape_session"]["final_status"] = "completed"
            
            self.logger.info("="*60)
            self.logger.info("SCRAPING COMPLETED")
            self.logger.info(f"Total URLs processed: {len(urls)}")
            self.logger.info(f"Successful: {successful_scrapes}")
            self.logger.info(f"Failed: {failed_scrapes}")
            self.logger.info(f"Success rate: {(successful_scrapes/len(urls)*100):.1f}%")
            self.logger.info("="*60)
            
            return results
            
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def restart_tor_browser_with_delay(self, delay_minutes=3):
        """
        Restart Tor browser after a specified delay to avoid bot detection.
        
        Args:
            delay_minutes: Minutes to wait before restarting (default: 3)
        """
        delay_seconds = delay_minutes * 60
        
        self.logger.info(f"Initiating Tor browser restart cycle...")
        self.logger.info(f"Waiting {delay_minutes} minutes ({delay_seconds} seconds) to avoid detection...")
        
        # Stop current Tor browser
        self.stop_tor_browser()
        
        # Wait for the specified delay
        for remaining in range(delay_seconds, 0, -30):
            minutes_left = remaining // 60
            seconds_left = remaining % 60
            self.logger.info(f"Restart countdown: {minutes_left}m {seconds_left}s remaining...")
            time.sleep(30)  # Log every 30 seconds
        
        self.logger.info("Delay completed. Restarting Tor browser...")
        
        # Start fresh Tor browser
        if not self.start_tor_browser():
            raise RuntimeError("Failed to restart Tor browser")
        
        self.logger.info("Tor browser successfully restarted with new circuit")

    def scrape_multiple_urls_with_restart(self, urls, output_file=None, save_interval=5, 
                                        restart_interval=20, restart_delay_minutes=3, resume=True):
        """
        Scrape multiple URLs with periodic Tor browser restarts to avoid detection.
        
        Args:
            urls: List of URLs to scrape
            output_file: Output JSON file path
            save_interval: Save results after every N URLs (default: 5)
            restart_interval: Restart Tor browser after every N URLs (default: 20)
            restart_delay_minutes: Minutes to wait during restart (default: 3)
            resume: Whether to resume from existing file if it exists (default: True)
        """
        self.logger.info(f"Starting batch scrape of {len(urls)} URLs with Tor browser restarts")
        self.logger.info(f"Restart schedule: Every {restart_interval} URLs with {restart_delay_minutes}min delay")
        
        # Start initial Tor browser
        if not self.start_tor_browser():
            raise RuntimeError("Failed to start Tor browser")
        
        try:
            # Initialize results structure
            results = {
                "scrape_session": {
                    "timestamp": datetime.now().isoformat(),
                    "total_urls": len(urls),
                    "base_url": self.base_url,
                    "save_interval": save_interval,
                    "restart_interval": restart_interval,
                    "restart_delay_minutes": restart_delay_minutes,
                    "delay": self.delay,
                    "log_file": self.log_file,
                    "tor_enabled": True,
                    "headless": self.headless,
                    "includes_pricing": True,
                    "includes_images": True,
                    "anti_detection_enabled": True
                },
                "products": []
            }
            
            # Load existing results if resuming
            start_index = 0
            if resume and output_file:
                existing_results = self.load_existing_results(output_file)
                if existing_results:
                    results = existing_results
                    start_index = len(results["products"])
                    self.logger.info(f"Resuming from index {start_index} (already scraped {start_index} URLs)")
                    
                    # Update session info for resumed session
                    results["scrape_session"]["resumed_at"] = datetime.now().isoformat()
                    results["scrape_session"]["total_urls"] = len(urls)
        
            successful_scrapes = sum(1 for p in results["products"] if p["status"] == "success")
            failed_scrapes = sum(1 for p in results["products"] if p["status"] == "error")
            
            # Process remaining URLs
            urls_to_process = urls[start_index:]
            self.logger.info(f"Processing {len(urls_to_process)} remaining URLs")
            
            for i, url in enumerate(urls_to_process, start=start_index + 1):
                self.logger.info(f"Processing {i}/{len(urls)}: {url}")
                
                # Check if we need to restart Tor browser
                if i > 1 and (i - start_index) % restart_interval == 0:
                    self.logger.info(f"Reached restart interval ({restart_interval} URLs). Restarting Tor browser...")
                    try:
                        self.restart_tor_browser_with_delay(restart_delay_minutes)
                    except Exception as e:
                        self.logger.error(f"Failed to restart Tor browser: {e}")
                        # Try to continue with current browser
                        if not self.tor_driver:
                            self.logger.error("No active Tor browser. Attempting emergency restart...")
                            if not self.start_tor_browser():
                                raise RuntimeError("Emergency Tor browser restart failed")
            
                # Scrape the product
                product_data = self.scrape_product(url)
                results["products"].append(product_data)
                
                if product_data["status"] == "success":
                    successful_scrapes += 1
                else:
                    failed_scrapes += 1
                    self.logger.warning(f"Failed to scrape URL {i}: {product_data.get('error', 'Unknown error')}")
                
                # Update session statistics
                results["scrape_session"]["successful_scrapes"] = successful_scrapes
                results["scrape_session"]["failed_scrapes"] = failed_scrapes
                results["scrape_session"]["processed_urls"] = len(results["products"])
                results["scrape_session"]["last_updated"] = datetime.now().isoformat()
                
                # Save results at specified intervals
                if output_file and (i % save_interval == 0 or i == len(urls)):
                    self.logger.info(f"Saving progress after {i} URLs...")
                    self.save_results_to_file(results, output_file)
                    self.logger.info(f"Progress saved! Processed: {i}/{len(urls)} URLs (Success: {successful_scrapes}, Failed: {failed_scrapes})")
                
                # Add delay between requests (except for last URL)
                if i < len(urls):
                    self.logger.info(f"Waiting {self.delay}s before next request...")
                    time.sleep(self.delay)
        
            # Final save if not already saved
            if output_file and len(urls) % save_interval != 0:
                self.save_results_to_file(results, output_file)
            
            # Final session update
            results["scrape_session"]["completed_at"] = datetime.now().isoformat()
            results["scrape_session"]["final_status"] = "completed"
            
            self.logger.info("="*60)
            self.logger.info("SCRAPING COMPLETED")
            self.logger.info(f"Total URLs processed: {len(urls)}")
            self.logger.info(f"Successful: {successful_scrapes}")
            self.logger.info(f"Failed: {failed_scrapes}")
            self.logger.info(f"Success rate: {(successful_scrapes/len(urls)*100):.1f}%")
            self.logger.info(f"Tor browser restarts: {len(urls_to_process) // restart_interval}")
            self.logger.info("="*60)
            
            return results
            
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def get_product_summary(self, product_data):
        """Get a summary of a single product's data."""
        if product_data["status"] != "success":
            return f"Failed to scrape: {product_data.get('error', 'Unknown error')}"
        
        data = product_data["data"]
        summary = []
        
        if data["header"]:
            summary.append(f"Brand: {data['header']['brand']}, Part: {data['header']['part_number']}")
        
        if data["stock_and_pricing_info"]:
            pricing = data["stock_and_pricing_info"]
            if pricing.get("price"):
                summary.append(f"Price: {pricing['price']}")
            if pricing.get("manufacturer"):
                summary.append(f"Manufacturer: {pricing['manufacturer']}")
        
        if data["images"]:
            summary.append(f"Images: {len(data['images'])} available")
        
        if data["specifications"]:
            summary.append(f"Specifications: {len(data['specifications']['specifications'])} items")
        
        return " | ".join(summary)

    def get_scraping_progress(self, output_file):
        """Get current scraping progress from existing results file."""
        if not os.path.exists(output_file):
            return {"status": "not_started", "processed": 0, "total": 0}
        
        try:
            with open(output_file, 'r', encoding='utf-8') as f:
                results = json.load(f)
            
            processed = len(results.get("products", []))
            total = results.get("scrape_session", {}).get("total_urls", 0)
            successful = results.get("scrape_session", {}).get("successful_scrapes", 0)
            failed = results.get("scrape_session", {}).get("failed_scrapes", 0)
            
            return {
                "status": "in_progress" if processed < total else "completed",
                "processed": processed,
                "total": total,
                "successful": successful,
                "failed": failed,
                "completion_percentage": (processed / total * 100) if total > 0 else 0
            }
        except Exception as e:
            self.logger.error(f"Error reading progress from {output_file}: {e}")
            return {"status": "error", "error": str(e)}

def main():
    """
    Main function demonstrating Tor-based scraping with pricing and image extraction
    """
    # Initialize scraper with custom log file
    log_file = f"logs/rockauto_tor_complete_scraper_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    scraper = RockAutoTorScraper(
        delay=3,  # Increased delay for Tor
        log_file=log_file,
        headless=False,  # Set to True for headless mode
        window_size=(1200, 800)
    )

    try:
        # Load URLs from existing data file
        with open('rockauto_categories_final.json', 'r', encoding='utf-8') as file:
            final_data = json.load(file)

        final_data = final_data['primary_info']

        data = []
        for manufacturer in final_data:
            for sec_cat in manufacturer['secondary_categories']:
                for ter_cat in sec_cat['tertiary_categories']:
                    for prod in ter_cat['products']:
                        temp = {}
                        temp['url'] = prod
                        data.append(temp)

        # Save URLs to a file for reference
        with open('rockauto_urls_tor_complete.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)

        urls = [item['url'] for item in data]
        scraper.logger.info(f"Loaded {len(urls)} URLs from rockauto_categories_final.json")

    except FileNotFoundError:
        scraper.logger.warning("rockauto_categories_final.json not found. Using example URLs.")
        urls = [
            "https://www.rockauto.com/en/moreinfo.php?pk=10671829&cc=0&pt=131",
            "https://www.rockauto.com/en/moreinfo.php?pk=15108557&cc=0&pt=131",
            # Add more example URLs as needed
        ]
    
    output_file = "rockauto_products_tor_complete.json"
    
    # Check current progress
    progress = scraper.get_scraping_progress(output_file)
    scraper.logger.info(f"Current Progress - Status: {progress['status']}, "
                       f"Processed: {progress.get('processed', 0)}/{progress.get('total', 0)} URLs")
    if 'completion_percentage' in progress:
        scraper.logger.info(f"Completion: {progress['completion_percentage']:.1f}%")
    
    # Scrape multiple URLs with incremental saves every 5 URLs (reduced for Tor)
    results = scraper.scrape_multiple_urls(
        urls, 
        output_file=output_file, 
        save_interval=5,  # More frequent saves for Tor
        resume=True  # Resume from existing file if it exists
    )
    
    # Show last few product summaries
    scraper.logger.info("Last 5 Product Summaries:")
    for i, product in enumerate(results['products'][-5:], 1):
        summary = scraper.get_product_summary(product)
        scraper.logger.info(f"{len(results['products']) - 5 + i}. {summary}")
    
    return results


if __name__ == "__main__":
    results = main()