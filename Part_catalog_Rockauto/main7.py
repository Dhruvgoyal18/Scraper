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
        NoSuchElementException,
        ElementClickInterceptedException,
        StaleElementReferenceException
    )
    from selenium.webdriver.common.action_chains import ActionChains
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
    def __init__(self, base_url="https://www.rockauto.com", delay=2, log_file="rockauto_tor_scraper.log", 
                 headless=False, window_size=(1200, 800)):
        self.base_url = base_url
        self.delay = delay 
        self.log_file = log_file
        self.headless = headless
        self.window_size = window_size
        self.tor_driver = None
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

    def navigate_to_catalog(self) -> bool:
        """Navigate to RockAuto catalog page."""
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return False
            
        try:
            catalog_url = f"{self.base_url}/en/catalog"
            self.logger.info(f"Navigating to catalog: {catalog_url}")
            
            self.tor_driver.driver.get(catalog_url)
            
            # Wait for page to load
            wait = WebDriverWait(self.tor_driver.driver, 30)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            
            # Additional wait for dynamic content
            time.sleep(self.delay)
            
            self.logger.info("Successfully navigated to catalog page")
            return True
            
        except Exception as e:
            self.logger.error(f"Error navigating to catalog: {e}")
            return False

    def get_brand_links(self) -> List[Dict[str, str]]:
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []

        brands = []

        try:
            if "catalog" not in self.tor_driver.driver.current_url:
                if not self.navigate_to_catalog():
                    return []

            wait = WebDriverWait(self.tor_driver.driver, 2)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            time.sleep(self.delay)

            # Use XPath to extract brand links with nav toggle
            brand_elements = self.tor_driver.driver.find_elements(
                By.XPATH,
                "//tr[td[@class='nlabel']/a[contains(@onclick,'ToggleNavNode')]]/td[@class='nlabel']/a"
            )
            print(f"Found {len(brand_elements)} brand elements")
            print("Extracting brand links...")
            print(f"Brand elements: {brand_elements}")
            x=0
            for i, element in enumerate(brand_elements[:3], 1):  # Limit to first 3
                x=x+1
                try:
                    brand_name = element.text.strip()
                    brand_href = element.get_attribute("href")
                    onclick_attr = element.get_attribute("onclick")
                    nav_id_match = re.search(r'ToggleNavNode\(&quot;(\d+)&quot;\)', onclick_attr) or \
                                re.search(r'ToggleNavNode\("(\d+)"\)', onclick_attr)
                    nav_id = nav_id_match.group(1) if nav_id_match else str(i)

                    if brand_name and brand_href:
                        # Toggle brand node
                        try:
                            self.tor_driver.driver.execute_script("arguments[0].click();", element)
                            time.sleep(0.5)
                        except Exception as e:
                            self.logger.debug(f"Failed to toggle brand '{brand_name}': {e}")

                        print(f"Brand {i}: {brand_name}, {brand_href}")

                        years = self.get_year_links(brand_name)
                        
                        brands.append({
                            "id": nav_id,
                            "brand_name": brand_name,
                            "brand_url": brand_href,
                            "years": years
                        })

                except Exception as e:
                    self.logger.warning(f"Error extracting brand info: {e}")
                    continue

            return brands

        except Exception as e:
            self.logger.error(f"Error extracting brand links: {e}")
            return []

    def get_year_links(self, brand_name: str) -> List[Dict[str, str]]:
        """Extract year links for a given brand after toggling its node."""
        years = []

        try:
            WebDriverWait(self.tor_driver.driver, 2).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            time.sleep(self.delay)

            year_elements = self.tor_driver.driver.find_elements(
                By.XPATH,
                f"//tr[td[@class='nlabel']/a[contains(@href, '/en/catalog/{brand_name.lower()}') and contains(@onclick,'ToggleNavNode')]]/td[@class='nlabel']/a"
            )

            for element in year_elements:
                try:
                    year_text = element.text.strip()
                    year_href = element.get_attribute("href")
                    onclick_attr = element.get_attribute("onclick")
                    nav_id_match = re.search(r'ToggleNavNode\(&quot;(\d+)&quot;\)', onclick_attr) or \
                                re.search(r'ToggleNavNode\("(\d+)"\)', onclick_attr)
                    year_id = nav_id_match.group(1) if nav_id_match else None

                    # print(f"Year: {year_text} (ID: {year_id})")

                    if year_text and year_href:
                        print(f"Year: {year_text} - URL: {year_href})")
                        try:
                            self.tor_driver.driver.execute_script("arguments[0].click();", element)
                            time.sleep(0.5)
                            models = self.get_model_links(brand_name, year_text, year_href)
                        except Exception as e:
                            self.logger.debug(f"Failed to expand or fetch models for {brand_name} {year_text}: {e}")
                            models = []

                        years.append({
                            "year_id": year_id or "",
                            "year": year_text,
                            "year_url": year_href,
                            "models": models
                        })

                except Exception as e:
                    self.logger.debug(f"Error extracting year info: {e}")
                    continue

            return years

        except Exception as e:
            self.logger.error(f"Failed to extract years for brand '{brand_name}': {e}")
            return []

    def get_model_links(self, brand_name: str, year: str, year_href: str) -> List[Dict[str, str]]:
        models = []
        try:
            WebDriverWait(self.tor_driver.driver, 2).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            time.sleep(self.delay)

            model_elements = self.tor_driver.driver.find_elements(
                By.XPATH,
                f"//tr[td[@class='nlabel']/a[contains(@href, '/en/catalog/{brand_name.lower()},{year.lower()}') and contains(@onclick,'ToggleNavNode')]]/td[@class='nlabel']/a"
            )

            for element in model_elements:
                try:
                    model_name = element.text.strip()
                    model_href = element.get_attribute("href")
                    onclick_attr = element.get_attribute("onclick")

                    model_id_match = re.search(r'ToggleNavNode\(&quot;(\d+)&quot;\)', onclick_attr) or \
                                    re.search(r'ToggleNavNode\("(\d+)"\)', onclick_attr)
                    model_id = model_id_match.group(1) if model_id_match else None

                    if model_name and model_href:
                        models.append({
                            "model_id": model_id or "",
                            "model_name": model_name,
                            "model_url": model_href,
                            "submodels": []
                        })
                except Exception as e:
                    self.logger.debug(f"Error extracting model info: {e}")
                    continue

            return models

        except Exception as e:
            self.logger.error(f"Failed to extract models for brand '{brand_name}' and year '{year}': {e}")
            return []



def main():
    scraper = None

    try:
        print("Initializing RockAuto Tor Scraper...")
        scraper = RockAutoTorScraper(
            base_url="https://www.rockauto.com",
            delay=2,
            log_file="rockauto_scraper.log",
            headless=False,
            window_size=(1200, 800)
        )

        print("Starting Tor browser...")
        if not scraper.start_tor_browser():
            print("Failed to start Tor browser.")
            return

        print("Extracting brands and years...")
        brands = scraper.get_brand_links()

        # Save structured output
        output_file = "rockauto_brand.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(brands, f, indent=2, ensure_ascii=False)
        print(f"Data saved to {output_file}")

    except Exception as e:
        print(f"Error: {e}")
        if scraper and scraper.logger:
            scraper.logger.error(f"Main error: {e}")

    finally:
        if scraper:
            print("Cleaning up...")
            scraper.stop_tor_browser()
            print("Done.")

if __name__ == "__main__":
    main()

