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
        """
        Extract brand names and their toggle links from the catalog navigation.
        
        Returns:
            List of dictionaries containing brand information with keys:
            - name: Brand name (e.g., "ABARTH")
            - href: Link URL (e.g., "/en/catalog/abarth")
            - nav_id: Navigation ID for toggling (e.g., "2")
            - toggle_selector: CSS selector for toggle button
            - flags: List of country flags if available
        """
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []
        
        brands = []
        
        try:
            # Navigate to catalog if not already there
            if "catalog" not in self.tor_driver.driver.current_url:
                if not self.navigate_to_catalog():
                    return []
            
            self.logger.info("Extracting brand links from catalog...")
            
            # Wait for the navigation elements to load
            wait = WebDriverWait(self.tor_driver.driver, 20)
            
            # Multiple selectors to try for brand links
            brand_selectors = [
                "tr td.nlabel a.navlabellink",  # Main brand link selector
                "a.navlabellink",  # Alternative selector
                "tr[id*='navrow'] td.nlabel a",  # Another alternative
                ".nlabel a[href*='/catalog/']"  # Generic catalog link selector
            ]
            
            brand_elements = []
            
            # Try different selectors until we find brand elements
            for selector in brand_selectors:
                try:
                    brand_elements = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, selector)
                    if brand_elements:
                        self.logger.info(f"Found {len(brand_elements)} brand elements using selector: {selector}")
                        break
                except Exception as e:
                    self.logger.debug(f"Selector '{selector}' failed: {e}")
                    continue
            
            if not brand_elements:
                # Fallback: Get page source and parse with BeautifulSoup
                self.logger.warning("No brand elements found with Selenium, trying BeautifulSoup fallback...")
                return self._parse_brands_with_bs4()
            
            # Extract information from each brand element
            for element in brand_elements:
                try:
                    brand_info = self._extract_brand_info_from_element(element)
                    if brand_info:
                        brands.append(brand_info)
                        
                except StaleElementReferenceException:
                    self.logger.warning("Stale element reference, retrying...")
                    continue
                except Exception as e:
                    self.logger.warning(f"Error extracting brand info from element: {e}")
                    continue
            
            self.logger.info(f"Successfully extracted {len(brands)} brands")
            
            # Log first few brands for verification
            if brands:
                for i, brand in enumerate(brands[:5]):
                    self.logger.info(f"Brand {i+1}: {brand['name']} -> {brand['href']}")
                if len(brands) > 5:
                    self.logger.info(f"... and {len(brands) - 5} more brands")
            
            return brands
            
        except TimeoutException:
            self.logger.error("Timeout waiting for brand elements to load")
            return []
        except Exception as e:
            self.logger.error(f"Error extracting brand links: {e}")
            return []

    def _extract_brand_info_from_element(self, element) -> Optional[Dict[str, str]]:
        """Extract brand information from a single web element."""
        try:
            # Get brand name and href
            brand_name = element.text.strip().upper()
            brand_href = element.get_attribute('href')
            
            if not brand_name or not brand_href:
                return None
            
            # Extract navigation ID from various attributes
            nav_id = None
            
            # Try to get onclick attribute to extract nav ID
            onclick_attr = element.get_attribute('onclick')
            if onclick_attr:
                # Extract ID from onclick like: cataloglite.LinkIntercept_ToggleNavNode("2")
                nav_id_match = re.search(r'ToggleNavNode\(&quot;(\d+)&quot;\)', onclick_attr)
                if not nav_id_match:
                    nav_id_match = re.search(r'ToggleNavNode\("(\d+)"\)', onclick_attr)
                if nav_id_match:
                    nav_id = nav_id_match.group(1)
            
            # Try to get ID from href attribute
            if not nav_id:
                id_attr = element.get_attribute('id')
                if id_attr:
                    # Extract from id like "navhref[2]"
                    id_match = re.search(r'\[(\d+)\]', id_attr)
                    if id_match:
                        nav_id = id_match.group(1)
            
            # Try to find toggle button in the same row
            toggle_selector = None
            if nav_id:
                toggle_selector = f"#navicon\\[{nav_id}\\] a"
            
            # Look for flags in the same row (try to find parent row)
            flags = []
            try:
                # Navigate up to the row and find flag elements
                parent_row = element.find_element(By.XPATH, "./ancestor::tr[1]")
                flag_elements = parent_row.find_elements(By.CSS_SELECTOR, "img.flag-new, img[src*='flag_']")
                
                for flag_elem in flag_elements:
                    flag_src = flag_elem.get_attribute('src')
                    flag_alt = flag_elem.get_attribute('alt')
                    if flag_src:
                        flags.append({
                            'src': flag_src,
                            'alt': flag_alt or '',
                            'country': self._extract_country_from_flag(flag_src)
                        })
            except Exception:
                pass  # Flags are optional
            
            brand_info = {
                'name': brand_name,
                'href': brand_href,
                'nav_id': nav_id,
                'toggle_selector': toggle_selector,
                'flags': flags,
                'full_url': brand_href if brand_href.startswith('http') else f"{self.base_url}{brand_href}"
            }
            
            return brand_info
            
        except Exception as e:
            self.logger.debug(f"Error extracting brand info from element: {e}")
            return None

    def _parse_brands_with_bs4(self) -> List[Dict[str, str]]:
        """Fallback method to parse brands using BeautifulSoup."""
        try:
            self.logger.info("Parsing brands with BeautifulSoup...")
            
            page_source = self.tor_driver.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            brands = []
            
            # Find all brand link elements
            brand_links = soup.find_all('a', class_='navlabellink')
            
            for link in brand_links:
                try:
                    brand_name = link.get_text(strip=True).upper()
                    brand_href = link.get('href', '')
                    
                    if not brand_name or not brand_href:
                        continue
                    
                    # Extract nav ID from onclick
                    nav_id = None
                    onclick = link.get('onclick', '')
                    if onclick:
                        nav_id_match = re.search(r'ToggleNavNode.*?(\d+)', onclick)
                        if nav_id_match:
                            nav_id = nav_id_match.group(1)
                    
                    # Find flags in the same row
                    flags = []
                    parent_row = link.find_parent('tr')
                    if parent_row:
                        flag_imgs = parent_row.find_all('img', src=re.compile(r'flag_'))
                        for flag_img in flag_imgs:
                            flag_src = flag_img.get('src', '')
                            flag_alt = flag_img.get('alt', '')
                            flags.append({
                                'src': flag_src,
                                'alt': flag_alt,
                                'country': self._extract_country_from_flag(flag_src)
                            })
                    
                    brand_info = {
                        'name': brand_name,
                        'href': brand_href,
                        'nav_id': nav_id,
                        'toggle_selector': f"#navicon\\[{nav_id}\\] a" if nav_id else None,
                        'flags': flags,
                        'full_url': brand_href if brand_href.startswith('http') else f"{self.base_url}{brand_href}"
                    }
                    
                    brands.append(brand_info)
                    
                except Exception as e:
                    self.logger.debug(f"Error parsing brand link: {e}")
                    continue
            
            self.logger.info(f"BeautifulSoup parsed {len(brands)} brands")
            return brands
            
        except Exception as e:
            self.logger.error(f"Error parsing brands with BeautifulSoup: {e}")
            return []

    def _extract_country_from_flag(self, flag_src: str) -> str:
        """Extract country code from flag image source."""
        if not flag_src:
            return ''
        
        # Extract country code from patterns like "flag_us.png"
        match = re.search(r'flag_([a-z]{2})\.png', flag_src.lower())
        if match:
            return match.group(1).upper()
        
        return ''

    def toggle_brand(self, brand_info: Dict[str, str]) -> bool:
        """
        Toggle (expand/collapse) a brand to show/hide its sub-categories.
        
        Args:
            brand_info: Dictionary containing brand information with keys like 'nav_id', 'toggle_selector'
            
        Returns:
            True if toggle was successful, False otherwise
        """
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return False
            
        try:
            brand_name = brand_info.get('name', 'Unknown')
            nav_id = brand_info.get('nav_id')
            toggle_selector = brand_info.get('toggle_selector')
            
            self.logger.info(f"Toggling brand: {brand_name} (nav_id: {nav_id})")
            
            # Multiple strategies to find and click the toggle button
            toggle_clicked = False
            
            # Strategy 1: Use the toggle_selector if available
            if toggle_selector:
                try:
                    toggle_element = self.tor_driver.driver.find_element(By.CSS_SELECTOR, toggle_selector)
                    self._safe_click(toggle_element)
                    toggle_clicked = True
                    self.logger.info(f"Toggled {brand_name} using toggle_selector")
                except Exception as e:
                    self.logger.debug(f"Toggle selector failed: {e}")
            
            # Strategy 2: Use nav_id to construct selector
            if not toggle_clicked and nav_id:
                selectors_to_try = [
                    f"#navicon\\[{nav_id}\\] a",
                    f"a[onclick*='ToggleNavNode(\"{nav_id}\")']",
                    f"a[onclick*='ToggleNavNode(&quot;{nav_id}&quot;)']",
                    f"#navhref\\[{nav_id}\\]"
                ]
                
                for selector in selectors_to_try:
                    try:
                        toggle_element = self.tor_driver.driver.find_element(By.CSS_SELECTOR, selector)
                        self._safe_click(toggle_element)
                        toggle_clicked = True
                        self.logger.info(f"Toggled {brand_name} using selector: {selector}")
                        break
                    except Exception as e:
                        self.logger.debug(f"Selector {selector} failed: {e}")
                        continue
            
            # Strategy 3: Find by onclick attribute containing ToggleNavNode
            if not toggle_clicked:
                try:
                    xpath_query = f"//a[contains(@onclick, 'ToggleNavNode') and (contains(@onclick, '{nav_id}') or contains(text(), '{brand_name}'))]"
                    toggle_element = self.tor_driver.driver.find_element(By.XPATH, xpath_query)
                    self._safe_click(toggle_element)
                    toggle_clicked = True
                    self.logger.info(f"Toggled {brand_name} using XPath")
                except Exception as e:
                    self.logger.debug(f"XPath toggle failed: {e}")
            
            # Strategy 4: Click on the brand link itself (some sites toggle on brand click)
            if not toggle_clicked:
                try:
                    brand_href = brand_info.get('href', '')
                    if brand_href:
                        brand_link = self.tor_driver.driver.find_element(By.CSS_SELECTOR, f"a[href='{brand_href}']")
                        self._safe_click(brand_link)
                        toggle_clicked = True
                        self.logger.info(f"Toggled {brand_name} by clicking brand link")
                except Exception as e:
                    self.logger.debug(f"Brand link click failed: {e}")
            
            if toggle_clicked:
                # Wait for the toggle animation/content loading
                time.sleep(self.delay)
                
                # Optionally wait for new content to appear
                try:
                    wait = WebDriverWait(self.tor_driver.driver, 5)
                    # Wait for potential new elements to load after toggle
                    wait.until(lambda driver: driver.execute_script("return document.readyState") == "complete")
                except TimeoutException:
                    pass  # Continue anyway
                
                return True
            else:
                self.logger.warning(f"Could not find toggle element for brand: {brand_name}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error toggling brand {brand_info.get('name', 'Unknown')}: {e}")
            return False

    def _safe_click(self, element) -> bool:
        """
        Safely click an element using multiple strategies.
        
        Args:
            element: WebElement to click
            
        Returns:
            True if click was successful, False otherwise
        """
        try:
            # Strategy 1: Regular click
            element.click()
            return True
        except ElementClickInterceptedException:
            try:
                # Strategy 2: JavaScript click
                self.tor_driver.driver.execute_script("arguments[0].click();", element)
                return True
            except Exception as e:
                self.logger.debug(f"JavaScript click failed: {e}")
        except Exception as e:
            try:
                # Strategy 3: ActionChains click
                actions = ActionChains(self.tor_driver.driver)
                actions.move_to_element(element).click().perform()
                return True
            except Exception as e:
                self.logger.debug(f"ActionChains click failed: {e}")
        
        return False

    def get_brand_subcategories(self, brand_info: Dict[str, str]) -> List[Dict[str, str]]:
        """
        Get subcategories for a brand after toggling it.
        
        Args:
            brand_info: Brand information dictionary
            
        Returns:
            List of subcategory dictionaries with keys: name, href, full_url
        """
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []
            
        subcategories = []
        
        try:
            brand_name = brand_info.get('name', 'Unknown')
            nav_id = brand_info.get('nav_id')
            
            self.logger.info(f"Getting subcategories for brand: {brand_name}")
            
            # First toggle the brand to expand it
            if not self.toggle_brand(brand_info):
                self.logger.warning(f"Could not toggle brand {brand_name}, trying to get subcategories anyway...")
            
            # Wait a moment for content to load
            time.sleep(self.delay)
            
            # Find subcategory elements - they usually appear as child navigation items
            subcategory_selectors = [
                f"tr[id*='navrow'][style*='display: table-row'] td.nlabel a",  # Expanded subcategories
                f"tr[id*='navrow']:not([style*='display: none']) td.nlabel a",  # Visible subcategories
                ".navlabellink:not(.nnormal)",  # Alternative subcategory selector
            ]
            
            # If we have nav_id, try more specific selectors
            if nav_id:
                specific_selectors = [
                    f"tr[id^='navrow[{nav_id}.'] td.nlabel a",  # Direct children with nav_id
                    f"tr[id*='{nav_id}.'] td.nlabel a",  # Any subcategories under this nav_id
                ]
                subcategory_selectors = specific_selectors + subcategory_selectors
            
            subcategory_elements = []
            
            # Try different selectors
            for selector in subcategory_selectors:
                try:
                    elements = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        # Filter out the main brand link itself
                        filtered_elements = [elem for elem in elements 
                                           if elem.text.strip().upper() != brand_name]
                        if filtered_elements:
                            subcategory_elements = filtered_elements
                            self.logger.info(f"Found {len(subcategory_elements)} subcategories using selector: {selector}")
                            break
                except Exception as e:
                    self.logger.debug(f"Subcategory selector '{selector}' failed: {e}")
                    continue
            
            # If no subcategories found with Selenium, try BeautifulSoup
            if not subcategory_elements:
                subcategories = self._parse_subcategories_with_bs4(brand_info)
            else:
                # Extract subcategory information
                for element in subcategory_elements:
                    try:
                        subcat_info = self._extract_subcategory_info(element, brand_info)
                        if subcat_info:
                            subcategories.append(subcat_info)
                    except Exception as e:
                        self.logger.debug(f"Error extracting subcategory info: {e}")
                        continue
            
            self.logger.info(f"Found {len(subcategories)} subcategories for {brand_name}")
            
            return subcategories
            
        except Exception as e:
            self.logger.error(f"Error getting subcategories for brand {brand_info.get('name', 'Unknown')}: {e}")
            return []

    def _extract_subcategory_info(self, element, brand_info: Dict[str, str]) -> Optional[Dict[str, str]]:
        """Extract subcategory information from a web element."""
        try:
            subcat_name = element.text.strip()
            subcat_href = element.get_attribute('href')
            
            if not subcat_name or not subcat_href:
                return None
            
            # Skip if this is the same as the main brand (duplicate)
            if subcat_name.upper() == brand_info.get('name', '').upper():
                return None
            
            subcat_info = {
                'name': subcat_name,
                'href': subcat_href,
                'full_url': subcat_href if subcat_href.startswith('http') else f"{self.base_url}{subcat_href}",
                'parent_brand': brand_info.get('name', ''),
                'brand_nav_id': brand_info.get('nav_id', '')
            }
            
            return subcat_info
            
        except Exception as e:
            self.logger.debug(f"Error extracting subcategory info: {e}")
            return None

    def _parse_subcategories_with_bs4(self, brand_info: Dict[str, str]) -> List[Dict[str, str]]:
        """Fallback method to parse subcategories using BeautifulSoup."""
        try:
            self.logger.info("Parsing subcategories with BeautifulSoup...")
            
            page_source = self.tor_driver.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            subcategories = []
            
            # Find subcategory links
            subcat_links = soup.find_all('a', class_='navlabellink')
            
            for link in subcat_links:
                try:
                    subcat_name = link.get_text(strip=True)
                    subcat_href = link.get('href', '')
                    
                    if not subcat_name or not subcat_href:
                        continue
                    
                    # Skip the main brand link
                    if subcat_name.upper() == brand_info.get('name', '').upper():
                        continue
                    
                    # Try to determine if this is a subcategory of our brand
                    # This is heuristic-based since we're using BeautifulSoup
                    parent_row = link.find_parent('tr')
                    if parent_row:
                        row_id = parent_row.get('id', '')
                        # Check if row ID suggests it's a subcategory
                        if brand_info.get('nav_id', '') and f"{brand_info['nav_id']}." in row_id:
                            subcat_info = {
                                'name': subcat_name,
                                'href': subcat_href,
                                'full_url': subcat_href if subcat_href.startswith('http') else f"{self.base_url}{subcat_href}",
                                'parent_brand': brand_info.get('name', ''),
                                'brand_nav_id': brand_info.get('nav_id', '')
                            }
                            subcategories.append(subcat_info)
            
            return subcategories
            
        except Exception as e:
            self.logger.error(f"Error parsing subcategories with BeautifulSoup: {e}")
            return []

    def get_brand_years(self, brand_info: Dict[str, str]) -> List[Dict[str, str]]:
        """
        Get years for a brand after toggling it.
        
        Args:
            brand_info: Brand information dictionary
            
        Returns:
            List of year dictionaries with keys: year_id, year, year_url, nav_id
        """
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []
            
        years = []
        
        try:
            brand_name = brand_info.get('name', 'Unknown')
            nav_id = brand_info.get('nav_id')
            
            self.logger.info(f"Getting years for brand: {brand_name}")
            
            # First toggle the brand to expand it
            if not self.toggle_brand(brand_info):
                self.logger.warning(f"Could not toggle brand {brand_name}, trying to get years anyway...")
            
            # Wait a moment for content to load
            time.sleep(self.delay)
            
            # Find year elements - they appear as child navigation items under brands
            year_selectors = [
                f"tr[id*='navrow'][style*='display: table-row'] td.nlabel a",  # Expanded years
                f"tr[id*='navrow']:not([style*='display: none']) td.nlabel a",  # Visible years
                ".navlabellink.nvoffset.nnormal",  # Year-specific selector
            ]
            
            # If we have nav_id, try more specific selectors
            if nav_id:
                specific_selectors = [
                    f"tr[id^='navrow[{nav_id}.'] td.nlabel a",  # Direct children with nav_id
                    f"tr[id*='{nav_id}.'] td.nlabel a",  # Any years under this nav_id
                ]
                year_selectors = specific_selectors + year_selectors
            
            year_elements = []
            
            # Try different selectors
            for selector in year_selectors:
                try:
                    elements = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        # Filter out the main brand link itself and look for year patterns
                        filtered_elements = []
                        for elem in elements:
                            elem_text = elem.text.strip()
                            # Years are typically 4-digit numbers
                            if re.match(r'^\d{4}$', elem_text) and elem_text != brand_name:
                                filtered_elements.append(elem)
                        
                        if filtered_elements:
                            year_elements = filtered_elements
                            self.logger.info(f"Found {len(year_elements)} years using selector: {selector}")
                            break
                except Exception as e:
                    self.logger.debug(f"Year selector '{selector}' failed: {e}")
                    continue
            
            # If no years found with Selenium, try BeautifulSoup
            if not year_elements:
                years = self._parse_years_with_bs4(brand_info)
            else:
                # Extract year information
                for element in year_elements:
                    try:
                        year_info = self._extract_year_info(element, brand_info)
                        if year_info:
                            years.append(year_info)
                    except Exception as e:
                        self.logger.debug(f"Error extracting year info: {e}")
                        continue
            
            self.logger.info(f"Found {len(years)} years for {brand_name}")
            
            return years
            
        except Exception as e:
            self.logger.error(f"Error getting years for brand {brand_info.get('name', 'Unknown')}: {e}")
            return []

    def toggle_year(self, year_info: Dict[str, str]) -> bool:
        """
        Toggle (expand/collapse) a year to show/hide its models.
        
        Args:
            year_info: Dictionary containing year information
            
        Returns:
            True if toggle was successful, False otherwise
        """
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return False
            
        try:
            year_text = year_info.get('year', 'Unknown')
            year_nav_id = year_info.get('nav_id')
            year_url = year_info.get('year_url', '')
            
            self.logger.info(f"Toggling year: {year_text} (nav_id: {year_nav_id})")
            
            # Multiple strategies to find and click the toggle button
            toggle_clicked = False
            
            # Strategy 1: Use nav_id to construct selector
            if year_nav_id:
                selectors_to_try = [
                    f"#navicon\\[{year_nav_id}\\] a",
                    f"a[onclick*='ToggleNavNode(\"{year_nav_id}\")']",
                    f"a[onclick*='ToggleNavNode(&quot;{year_nav_id}&quot;)']",
                    f"#navhref\\[{year_nav_id}\\]"
                ]
                
                for selector in selectors_to_try:
                    try:
                        toggle_element = self.tor_driver.driver.find_element(By.CSS_SELECTOR, selector)
                        self._safe_click(toggle_element)
                        toggle_clicked = True
                        self.logger.info(f"Toggled {year_text} using selector: {selector}")
                        break
                    except Exception as e:
                        self.logger.debug(f"Selector {selector} failed: {e}")
                        continue
            
            # Strategy 2: Find by year URL
            if not toggle_clicked and year_url:
                try:
                    year_link = self.tor_driver.driver.find_element(By.CSS_SELECTOR, f"a[href='{year_url}']")
                    self._safe_click(year_link)
                    toggle_clicked = True
                    self.logger.info(f"Toggled {year_text} by clicking year link")
                except Exception as e:
                    self.logger.debug(f"Year link click failed: {e}")
            
            # Strategy 3: Find by XPath with year text
            if not toggle_clicked:
                try:
                    xpath_query = f"//a[text()='{year_text}' and contains(@onclick, 'ToggleNavNode')]"
                    toggle_element = self.tor_driver.driver.find_element(By.XPATH, xpath_query)
                    self._safe_click(toggle_element)
                    toggle_clicked = True
                    self.logger.info(f"Toggled {year_text} using XPath")
                except Exception as e:
                    self.logger.debug(f"XPath toggle failed: {e}")
            
            if toggle_clicked:
                # Wait for the toggle animation/content loading
                time.sleep(self.delay)
                return True
            else:
                self.logger.warning(f"Could not find toggle element for year: {year_text}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error toggling year {year_info.get('year', 'Unknown')}: {e}")
            return False

    def get_year_models(self, year_info: Dict[str, str]) -> List[Dict[str, str]]:
        """
        Get models for a specific year after toggling it.
        Enhanced to capture all models including those with numbers.
        """
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []
            
        models = []
        
        try:
            year_text = year_info.get('year', 'Unknown')
            year_nav_id = year_info.get('nav_id')
            brand_name = year_info.get('parent_brand', 'Unknown')
            
            self.logger.info(f"Getting models for {brand_name} {year_text}")
            
            # First toggle the year to expand it
            if not self.toggle_year(year_info):
                self.logger.warning(f"Could not toggle year {year_text}, trying to get models anyway...")
            
            # Wait a moment for content to load
            time.sleep(self.delay)
            
            # Enhanced model selectors to capture all types of models
            model_selectors = [
                f"tr[id*='navrow'][style*='display: table-row'] td.nlabel a",  # Expanded models
                f"tr[id*='navrow']:not([style*='display: none']) td.nlabel a",  # Visible models
                ".navlabellink.nvoffset.nnormal",  # Model-specific selector
            ]
            
            # If we have year_nav_id, try more specific selectors
            if year_nav_id:
                specific_selectors = [
                    f"tr[id^='navrow[{year_nav_id}.'] td.nlabel a",  # Direct children with nav_id
                    f"tr[id*='{year_nav_id}.'] td.nlabel a",  # Any models under this nav_id
                ]
                model_selectors = specific_selectors + model_selectors
            
            model_elements = []
            
            # Try different selectors
            for selector in model_selectors:
                try:
                    elements = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        # Enhanced filtering for models (including numeric models)
                        filtered_elements = []
                        for elem in elements:
                            elem_text = elem.text.strip()
                            elem_href = elem.get_attribute('href') or ''
                            
                            # Models can be text, numbers, or alphanumeric combinations
                            # Skip year, brand, and check URL pattern
                            if (elem_text != year_text and 
                                elem_text != brand_name and 
                                not re.match(r'^\d{4}$', elem_text) and  # Not a 4-digit year
                                len(elem_text) > 0 and  # Not empty
                                f",{year_text}," in elem_href):  # URL contains the year
                                
                                # Additional check: make sure this is a model level URL
                                url_parts = elem_href.split(',')
                                if len(url_parts) >= 3:  # brand,year,model at minimum
                                    filtered_elements.append(elem)
                        
                        if filtered_elements:
                            model_elements = filtered_elements
                            self.logger.info(f"Found {len(model_elements)} models using selector: {selector}")
                            break
                except Exception as e:
                    self.logger.debug(f"Model selector '{selector}' failed: {e}")
                    continue
            
            # If no models found with Selenium, try BeautifulSoup
            if not model_elements:
                models = self._parse_models_with_bs4(year_info)
            else:
                # Extract model information
                for element in model_elements:
                    try:
                        model_info = self._extract_model_info(element, year_info)
                        if model_info:
                            models.append(model_info)
                    except Exception as e:
                        self.logger.debug(f"Error extracting model info: {e}")
                        continue
            
            self.logger.info(f"Found {len(models)} models for {brand_name} {year_text}")
            
            return models
            
        except Exception as e:
            self.logger.error(f"Error getting models for year {year_info.get('year', 'Unknown')}: {e}")
            return []

    def toggle_model(self, model_info: Dict[str, str]) -> bool:
        """Toggle (expand/collapse) a model to show/hide its submodels."""
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return False
            
        try:
            model_name = model_info.get('model_name', 'Unknown')
            model_nav_id = model_info.get('nav_id')
            model_url = model_info.get('model_url', '')
            
            self.logger.info(f"Toggling model: {model_name} (nav_id: {model_nav_id})")
            
            toggle_clicked = False
            
            # Strategy 1: Use nav_id to construct selector
            if model_nav_id:
                selectors_to_try = [
                    f"#navicon\\[{model_nav_id}\\] a",
                    f"a[onclick*='ToggleNavNode(\"{model_nav_id}\")']",
                    f"a[onclick*='ToggleNavNode(&quot;{model_nav_id}&quot;)']",
                    f"#navhref\\[{model_nav_id}\\]"
                ]
                
                for selector in selectors_to_try:
                    try:
                        toggle_element = self.tor_driver.driver.find_element(By.CSS_SELECTOR, selector)
                        self._safe_click(toggle_element)
                        toggle_clicked = True
                        self.logger.info(f"Toggled {model_name} using selector: {selector}")
                        break
                    except Exception as e:
                        self.logger.debug(f"Selector {selector} failed: {e}")
                        continue
            
            if toggle_clicked:
                time.sleep(self.delay)
                return True
            else:
                self.logger.warning(f"Could not find toggle element for model: {model_name}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error toggling model {model_info.get('model_name', 'Unknown')}: {e}")
            return False

    def get_model_submodels(self, model_info: Dict[str, str]) -> List[Dict[str, str]]:
        """
        Get submodels for a specific model after toggling it.
        
        Args:
            model_info: Model information dictionary
            
        Returns:
            List of submodel dictionaries with keys: submodel_id, submodel_name, submodel_url, nav_id
        """
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []
            
        submodels = []
        
        try:
            model_name = model_info.get('model_name', 'Unknown')
            model_nav_id = model_info.get('nav_id')
            brand_name = model_info.get('parent_brand', 'Unknown')
            year = model_info.get('parent_year', 'Unknown')
            
            self.logger.info(f"Getting submodels for {brand_name} {year} {model_name}")
            
            # First toggle the model to expand it
            if not self.toggle_model(model_info):
                self.logger.warning(f"Could not toggle model {model_name}, trying to get submodels anyway...")
            
            # Wait a moment for content to load
            time.sleep(self.delay)
            
            # Find submodel elements - they appear as child navigation items under models
            # Based on your HTML, submodels have 3 nvlineicon cells before the nexpandedicon
            submodel_selectors = [
                f"tr[id*='navrow'][style*='display: table-row'] td.nlabel a",  # Expanded submodels
                f"tr[id*='navrow']:not([style*='display: none']) td.nlabel a",  # Visible submodels
                ".navlabellink.nvoffset.nnormal",  # Submodel-specific selector
            ]
            
            # If we have model_nav_id, try more specific selectors
            if model_nav_id:
                specific_selectors = [
                    f"tr[id^='navrow[{model_nav_id}.'] td.nlabel a",  # Direct children with nav_id
                    f"tr[id*='{model_nav_id}.'] td.nlabel a",  # Any submodels under this nav_id
                ]
                submodel_selectors = specific_selectors + submodel_selectors
            
            submodel_elements = []
            
            # Try different selectors
            for selector in submodel_selectors:
                try:
                    elements = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        # Filter out model, year and brand links, look for submodel names
                        filtered_elements = []
                        for elem in elements:
                            elem_text = elem.text.strip()
                            elem_href = elem.get_attribute('href') or ''
                            
                            # Submodels typically contain engine info and have model,year,brand in URL
                            if (elem_text != model_name and 
                                elem_text != year and 
                                elem_text != brand_name and 
                                not re.match(r'^\d{4}$', elem_text) and  # Not a year
                                f",{year}," in elem_href and 
                                f",{model_name.lower()}," in elem_href.lower()):  # URL contains the model and year
                                filtered_elements.append(elem)
                        
                        if filtered_elements:
                            submodel_elements = filtered_elements
                            self.logger.info(f"Found {len(submodel_elements)} submodels using selector: {selector}")
                            break
                except Exception as e:
                    self.logger.debug(f"Submodel selector '{selector}' failed: {e}")
                    continue
            
            # If no submodels found with Selenium, try BeautifulSoup
            if not submodel_elements:
                submodels = self._parse_submodels_with_bs4(model_info)
            else:
                # Extract submodel information
                for element in submodel_elements:
                    try:
                        submodel_info = self._extract_submodel_info(element, model_info)
                        if submodel_info:
                            submodels.append(submodel_info)
                    except Exception as e:
                        self.logger.debug(f"Error extracting submodel info: {e}")
                        continue
            
            self.logger.info(f"Found {len(submodels)} submodels for {brand_name} {year} {model_name}")
            
            return submodels
            
        except Exception as e:
            self.logger.error(f"Error getting submodels for model {model_info.get('model_name', 'Unknown')}: {e}")
            return []

    def toggle_submodel(self, submodel_info: Dict[str, str]) -> bool:
        """Toggle (expand/collapse) a submodel to show/hide its categories."""
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return False
            
        try:
            submodel_name = submodel_info.get('submodel_name', 'Unknown')
            submodel_nav_id = submodel_info.get('nav_id')
            
            self.logger.info(f"Toggling submodel: {submodel_name} (nav_id: {submodel_nav_id})")
            
            toggle_clicked = False
            
            if submodel_nav_id:
                selectors_to_try = [
                    f"#navicon\\[{submodel_nav_id}\\] a",
                    f"a[onclick*='ToggleNavNode(\"{submodel_nav_id}\")']",
                    f"a[onclick*='ToggleNavNode(&quot;{submodel_nav_id}&quot;)']",
                    f"#navhref\\[{submodel_nav_id}\\]"
                ]
                
                for selector in selectors_to_try:
                    try:
                        toggle_element = self.tor_driver.driver.find_element(By.CSS_SELECTOR, selector)
                        self._safe_click(toggle_element)
                        toggle_clicked = True
                        self.logger.info(f"Toggled {submodel_name} using selector: {selector}")
                        break
                    except Exception as e:
                        self.logger.debug(f"Selector {selector} failed: {e}")
                        continue
            
            if toggle_clicked:
                time.sleep(self.delay)
                return True
            else:
                self.logger.warning(f"Could not find toggle element for submodel: {submodel_name}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error toggling submodel {submodel_info.get('submodel_name', 'Unknown')}: {e}")
            return False

    def get_submodel_categories(self, submodel_info: Dict[str, str]) -> List[Dict[str, str]]:
        """Get categories for a specific submodel after toggling it."""
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []
            
        categories = []
        
        try:
            submodel_name = submodel_info.get('submodel_name', 'Unknown')
            submodel_nav_id = submodel_info.get('nav_id')
            brand_name = submodel_info.get('parent_brand', 'Unknown')
            
            self.logger.info(f"Getting categories for submodel: {submodel_name}")
            
            # First toggle the submodel to expand it
            if not self.toggle_submodel(submodel_info):
                self.logger.warning(f"Could not toggle submodel {submodel_name}, trying to get categories anyway...")
            
            # Wait a moment for content to load
            time.sleep(self.delay)
            
            # Find category elements - they appear as child navigation items under submodels
            # Based on your HTML, categories have 4 nvlineicon cells before the nexpandedicon
            category_selectors = [
                f"tr[id*='navrow'][style*='display: table-row'] td.nlabel a",  # Expanded categories
                f"tr[id*='navrow']:not([style*='display: none']) td.nlabel a",  # Visible categories
                ".navlabellink.nvoffset.nnormal",  # Category-specific selector
            ]
            
            if submodel_nav_id:
                specific_selectors = [
                    f"tr[id^='navrow[{submodel_nav_id}.'] td.nlabel a",
                    f"tr[id*='{submodel_nav_id}.'] td.nlabel a",
                ]
                category_selectors = specific_selectors + category_selectors
            
            category_elements = []
            
            for selector in category_selectors:
                try:
                    elements = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        filtered_elements = []
                        for elem in elements:
                            elem_text = elem.text.strip()
                            elem_href = elem.get_attribute('href') or ''
                            
                            # Categories are part names like "Brake & Wheel Hub"
                            if (elem_text != submodel_name and 
                                elem_text != brand_name and 
                                submodel_info.get('submodel_url', '') in elem_href):
                                filtered_elements.append(elem)
                        
                        if filtered_elements:
                            category_elements = filtered_elements
                            self.logger.info(f"Found {len(category_elements)} categories using selector: {selector}")
                            break
                except Exception as e:
                    self.logger.debug(f"Category selector '{selector}' failed: {e}")
                    continue
            
            if not category_elements:
                categories = self._parse_categories_with_bs4(submodel_info)
            else:
                for element in category_elements:
                    try:
                        category_info = self._extract_category_info(element, submodel_info)
                        if category_info:
                            categories.append(category_info)
                    except Exception as e:
                        self.logger.debug(f"Error extracting category info: {e}")
                        continue
            
            self.logger.info(f"Found {len(categories)} categories for {submodel_name}")
            return categories
            
        except Exception as e:
            self.logger.error(f"Error getting categories for submodel {submodel_info.get('submodel_name', 'Unknown')}: {e}")
            return []

    def _extract_category_info(self, element, submodel_info: Dict[str, str]) -> Optional[Dict[str, str]]:
        """Extract category information from a web element."""
        try:
            category_name = element.text.strip()
            category_href = element.get_attribute('href')
            
            if not category_name or not category_href:
                return None
            
            category_nav_id = None
            
            onclick_attr = element.get_attribute('onclick')
            if onclick_attr:
                nav_id_match = re.search(r'ToggleNavNode\(&quot;(\d+)&quot;\)', onclick_attr)
                if not nav_id_match:
                    nav_id_match = re.search(r'ToggleNavNode\("(\d+)"\)', onclick_attr)
                if nav_id_match:
                    category_nav_id = nav_id_match.group(1)
            
            if not category_nav_id:
                id_attr = element.get_attribute('id')
                if id_attr:
                    id_match = re.search(r'\[(\d+)\]', id_attr)
                    if id_match:
                        category_nav_id = id_match.group(1)
            
            category_info = {
                'category_id': category_nav_id or '',
                'category_name': category_name,
                'category_url': category_href,
                'full_url': category_href if category_href.startswith('http') else f"{self.base_url}{category_href}",
                'parent_submodel': submodel_info.get('submodel_name', ''),
                'parent_model': submodel_info.get('parent_model', ''),
                'parent_year': submodel_info.get('parent_year', ''),
                'parent_brand': submodel_info.get('parent_brand', ''),
                'submodel_nav_id': submodel_info.get('nav_id', ''),
                'nav_id': category_nav_id
            }
            
            return category_info
            
        except Exception as e:
            self.logger.debug(f"Error extracting category info: {e}")
            return None

    def _parse_categories_with_bs4(self, submodel_info: Dict[str, str]) -> List[Dict[str, str]]:
        """Parse categories using BeautifulSoup fallback."""
        try:
            page_source = self.tor_driver.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            categories = []
            submodel_nav_id = submodel_info.get('nav_id', '')
            submodel_name = submodel_info.get('submodel_name', '')
            
            category_links = soup.find_all('a', class_='navlabellink')
            
            for link in category_links:
                category_name = link.get_text(strip=True)
                category_href = link.get('href', '')
                
                if not category_name or not category_href:
                    continue
                
                if category_name == submodel_name:
                    continue
                
                parent_row = link.find_parent('tr')
                if parent_row:
                    row_id = parent_row.get('id', '')
                    if submodel_nav_id and f"{submodel_nav_id}." in row_id:
                        category_nav_id = None
                        onclick = link.get('onclick', '')
                        if onclick:
                            nav_id_match = re.search(r'ToggleNavNode.*?(\d+)', onclick)
                            if nav_id_match:
                                category_nav_id = nav_id_match.group(1)
                        
                        category_info = {
                            'category_id': category_nav_id or '',
                            'category_name': category_name,
                            'category_url': category_href,
                            'full_url': category_href if category_href.startswith('http') else f"{self.base_url}{category_href}",
                            'parent_submodel': submodel_name,
                            'parent_model': submodel_info.get('parent_model', ''),
                            'parent_year': submodel_info.get('parent_year', ''),
                            'parent_brand': submodel_info.get('parent_brand', ''),
                            'submodel_nav_id': submodel_nav_id,
                            'nav_id': category_nav_id
                        }
                        categories.append(category_info)
            
            return categories
            
        except Exception as e:
            self.logger.error(f"Error parsing categories with BeautifulSoup: {e}")
            return []

    def get_subcategory_products(self, subcategory_info: Dict[str, str]) -> List[Dict[str, str]]:
        """Get products for a specific subcategory by navigating to the subcategory page."""
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []
            
        products = []
        
        try:
            subcategory_name = subcategory_info.get('subcategory_name', 'Unknown')
            subcategory_url = subcategory_info.get('full_url', '')
            
            self.logger.info(f"Getting products for subcategory: {subcategory_name}")
            
            # Navigate to the subcategory page to see products
            if subcategory_url:
                self.tor_driver.driver.get(subcategory_url)
                time.sleep(self.delay)
                
                # Wait for page to load
                wait = WebDriverWait(self.tor_driver.driver, 30)
                wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
                
                # Find product elements
                product_selectors = [
                    ".listing-text-row-moreinfo-truck",  # Main product container
                    ".listing-final-manufacturer",  # Manufacturer info
                    "[id*='vew_partnumber']",  # Part number elements
                ]
                
                # Get all product containers
                product_containers = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, ".listing-text-row-moreinfo-truck")
                
                for container in product_containers:
                    try:
                        product_info = self._extract_product_info(container, subcategory_info)
                        if product_info:
                            products.append(product_info)
                    except Exception as e:
                        self.logger.debug(f"Error extracting product info: {e}")
                        continue
                
                self.logger.info(f"Found {len(products)} products for {subcategory_name}")
            
            return products
            
        except Exception as e:
            self.logger.error(f"Error getting products for subcategory {subcategory_info.get('subcategory_name', 'Unknown')}: {e}")
            return []

    def _extract_product_info(self, container, subcategory_info: Dict[str, str]) -> Optional[Dict[str, str]]:
        """Extract product information from a product container element."""
        try:
            # Extract manufacturer
            manufacturer = ""
            try:
                manufacturer_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-manufacturer")
                manufacturer = manufacturer_elem.text.strip()
            except:
                pass
            
            # Extract part number and product ID
            part_number = ""
            product_id = ""
            buyers_guide_onclick = ""
            try:
                part_number_elem = container.find_element(By.CSS_SELECTOR, "[id*='vew_partnumber']")
                part_number = part_number_elem.text.strip()
                product_id = part_number_elem.get_attribute('id')
                buyers_guide_onclick = part_number_elem.get_attribute('onclick')
            except:
                pass
            
            # Extract description
            description = ""
            try:
                desc_elem = container.find_element(By.CSS_SELECTOR, ".span-link-underline-remover")
                description = desc_elem.text.strip()
            except:
                pass
            
            # Extract more info URL
            product_url = ""
            try:
                info_link = container.find_element(By.CSS_SELECTOR, ".ra-btn-moreinfo")
                product_url = info_link.get_attribute('href')
            except:
                pass
            
            # Extract price (if available)
            price = ""
            try:
                price_elem = container.find_element(By.CSS_SELECTOR, ".listing-price, .price")
                price = price_elem.text.strip()
            except:
                pass
            
            # Extract availability
            availability = ""
            try:
                avail_elem = container.find_element(By.CSS_SELECTOR, ".listing-availability, .availability")
                availability = avail_elem.text.strip()
            except:
                pass
            
            product_info = {
                'product_id': product_id,
                'product_name': f"{manufacturer} {part_number}".strip(),
                'product_url': product_url,
                'price': price,
                'description': description,
                'availability': availability,
                'manufacturer': manufacturer,
                'part_number': part_number,
                'buyers_guide_onclick': buyers_guide_onclick,
                'parent_subcategory': subcategory_info.get('subcategory_name', ''),
                'parent_category': subcategory_info.get('parent_category', ''),
                'parent_submodel': subcategory_info.get('parent_submodel', ''),
                'parent_model': subcategory_info.get('parent_model', ''),
                'parent_year': subcategory_info.get('parent_year', ''),
                'parent_brand': subcategory_info.get('parent_brand', '')
            }
            
            return product_info
            
        except Exception as e:
            self.logger.debug(f"Error extracting product info: {e}")
            return None

    def get_buyers_guide_info(self, product_info: Dict[str, str]) -> Dict[str, Any]:
        """Get buyers guide information for a product by clicking the part number."""
        buyers_guide = {
            'applicable_vehicles': []
        }
        
        try:
            onclick_attr = product_info.get('buyers_guide_onclick', '')
            product_id = product_info.get('product_id', '')
            
            if not onclick_attr or not product_id:
                return buyers_guide
            
            # Extract the navigation ID from onclick
            nav_id_match = re.search(r'ShowBuyersGuidePopup\(&quot;(\d+)&quot;\)', onclick_attr)
            if not nav_id_match:
                nav_id_match = re.search(r'ShowBuyersGuidePopup\("(\d+)"\)', onclick_attr)
            
            if nav_id_match:
                nav_id = nav_id_match.group(1)
                
                # Find and click the part number element
                try:
                    part_number_elem = self.tor_driver.driver.find_element(By.ID, product_id)
                    self._safe_click(part_number_elem)
                    
                    # Wait for popup to appear
                    time.sleep(2)
                    
                    # Look for the buyers guide popup
                    popup_selectors = [
                        "#buyersguidepopup-outer_b",
                        ".buyersguide-nested",
                        "[id*='buyersguidepopup']"
                    ]
                    
                    popup_found = False
                    for selector in popup_selectors:
                        try:
                            popup = self.tor_driver.driver.find_element(By.CSS_SELECTOR, selector)
                            if popup.is_displayed():
                                buyers_guide = self._extract_buyers_guide_from_popup(popup)
                                popup_found = True
                                break
                        except:
                            continue
                    
                    if popup_found:
                        # Close the popup by clicking elsewhere or pressing escape
                        try:
                            self.tor_driver.driver.execute_script("document.body.click();")
                        except:
                            pass
                    
                except Exception as e:
                    self.logger.debug(f"Error clicking buyers guide for {product_info.get('part_number', '')}: {e}")
            
        except Exception as e:
            self.logger.debug(f"Error getting buyers guide info: {e}")
        
        return buyers_guide

    def _extract_buyers_guide_from_popup(self, popup_element) -> Dict[str, Any]:
        """Extract buyers guide information from the popup element."""
        buyers_guide = {
            'applicable_vehicles': []
        }
        
        try:
            # Find the table with vehicle information
            table = popup_element.find_element(By.CSS_SELECTOR, "table")
            rows = table.find_elements(By.TAG_NAME, "tr")
            
            for row in rows:
                try:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    if len(cells) >= 3:
                        brand = cells[0].text.strip()
                        model = cells[1].text.strip()
                        years = cells[2].text.strip()
                        
                        if brand and model and years:
                            vehicle_info = {
                                'brand': brand,
                                'model': model,
                                'years': years
                            }
                            buyers_guide['applicable_vehicles'].append(vehicle_info)
                except Exception as e:
                    self.logger.debug(f"Error extracting vehicle row: {e}")
                    continue
            
        except Exception as e:
            self.logger.debug(f"Error extracting buyers guide from popup: {e}")
        
        return buyers_guide

    def scrape_brand_complete_hierarchy(self, brand_info: Dict[str, str]) -> Dict[str, Any]:
        """
        Scrape complete hierarchy for a brand following the enhanced schema structure.
        Brand → Years → Models → Submodels → Categories → Subcategories → Products (with Buyers Guide)
        """
        brand_hierarchy = {
            'id': brand_info.get('nav_id', ''),
            'brand_name': brand_info.get('name', ''),
            'brand_url': brand_info.get('href', ''),
            'years': []
        }
        
        try:
            brand_name = brand_info.get('name', 'Unknown')
            self.logger.info(f"Scraping complete hierarchy for brand: {brand_name}")
            
            # Get years for this brand
            years = self.get_brand_years(brand_info)
            
            for year_info in years:
                year_data = {
                    'year_id': year_info.get('year_id', ''),
                    'year': year_info.get('year', ''),
                    'year_url': year_info.get('year_url', ''),
                    'models': []
                }
                
                # Get models for this year
                models = self.get_year_models(year_info)
                
                for model_info in models:
                    model_data = {
                        'model_id': model_info.get('model_id', ''),
                        'model_name': model_info.get('model_name', ''),
                        'model_url': model_info.get('model_url', ''),
                        'submodels': []
                    }
                    
                    # Get submodels for this model
                    submodels = self.get_model_submodels(model_info)
                    
                    for submodel_info in submodels:
                        submodel_data = {
                            'submodel_id': submodel_info.get('submodel_id', ''),
                            'submodel_name': submodel_info.get('submodel_name', ''),
                            'submodel_url': submodel_info.get('submodel_url', ''),
                            'categories': []
                        }
                        
                        # Get categories for this submodel
                        categories = self.get_submodel_categories(submodel_info)
                        
                        for category_info in categories:
                            category_data = {
                                'category_id': category_info.get('category_id', ''),
                                'category_name': category_info.get('category_name', ''),
                                'category_url': category_info.get('category_url', ''),
                                'subcategories': []
                            }
                            
                            # Get subcategories for this category
                            subcategories = self.get_category_subcategories(category_info)
                            
                            for subcategory_info in subcategories:
                                subcategory_data = {
                                    'subcategory_id': subcategory_info.get('subcategory_id', ''),
                                    'subcategory_name': subcategory_info.get('subcategory_name', ''),
                                    'subcategory_url': subcategory_info.get('subcategory_url', ''),
                                    'products': []
                                }
                                
                                # Get products for this subcategory
                                products = self.get_subcategory_products(subcategory_info)
                                
                                for product_info in products:
                                    # Get buyers guide info for each product
                                    buyers_guide = self.get_buyers_guide_info(product_info)
                                    
                                    product_data = {
                                        'product_id': product_info.get('product_id', ''),
                                        'product_name': product_info.get('product_name', ''),
                                        'product_url': product_info.get('product_url', ''),
                                        'price': product_info.get('price', ''),
                                        'description': product_info.get('description', ''),
                                        'availability': product_info.get('availability', ''),
                                        'manufacturer': product_info.get('manufacturer', ''),
                                        'part_number': product_info.get('part_number', ''),
                                        'buyers_guide': buyers_guide
                                    }
                                    subcategory_data['products'].append(product_data)
                                
                                category_data['subcategories'].append(subcategory_data)
                                
                                # Add delay between subcategories
                                time.sleep(self.delay / 5)
                            
                            submodel_data['categories'].append(category_data)
                            
                            # Add delay between categories
                            time.sleep(self.delay / 4)
                        
                        model_data['submodels'].append(submodel_data)
                        
                        # Add delay between submodels
                        time.sleep(self.delay / 3)
                    
                    year_data['models'].append(model_data)
                    
                    # Add delay between models
                    time.sleep(self.delay / 2)
                
                brand_hierarchy['years'].append(year_data)
                
                # Add delay between years
                time.sleep(self.delay)
            
            self.logger.info(f"Scraped complete hierarchy for {brand_name}")
            return brand_hierarchy
            
        except Exception as e:
            self.logger.error(f"Error scraping complete hierarchy for {brand_info.get('name', 'Unknown')}: {e}")
            brand_hierarchy['status'] = 'error'
            brand_hierarchy['error'] = str(e)
            return brand_hierarchy


# Example usage and testing
def main():
    """Main function for testing the scraper."""
    
    # Initialize scraper
    scraper = RockAutoTorScraper(
        delay=3,  # 3 second delay between requests
        headless=False,  # Set to True for headless mode
        log_file="logs/rockauto_scraper_test.log"
    )
    
    try:
        print("RockAuto Tor Scraper Test")
        print("=" * 50)
        
        # Run enhanced sample scraping with years and models
        scraper.run_enhanced_sample_scraping(num_brands=3)
        
    except KeyboardInterrupt:
        print("\nScraping interrupted by user")
    except Exception as e:
        print(f"Error in main: {e}")
    finally:
        # Ensure browser is closed
        scraper.stop_tor_browser()
        print("Scraper test completed")


if __name__ == "__main__":
    main()