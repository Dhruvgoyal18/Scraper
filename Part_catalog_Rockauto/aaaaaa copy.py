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
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []
        
        brands = []
        
        try:
            if "catalog" not in self.tor_driver.driver.current_url:
                if not self.navigate_to_catalog():
                    return []
            
            self.logger.info("Extracting brand links from catalog...")
            
            # Wait for page to fully load
            wait = WebDriverWait(self.tor_driver.driver, 10)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            
            # Additional wait for dynamic content
            time.sleep(self.delay)
            
            # Try multiple selector strategies to find brand elements
            brand_selectors = [
                "tr td.nlabel a.navlabellink", 
                "a.navlabellink", 
                "tr[id*='navrow'] td.nlabel a",  
                ".nlabel a[href*='/catalog/']",
                "a[href*='/catalog/'][class*='nav']",
                "table a[href*='/catalog/']"
            ]
            
            brand_elements = []
            successful_selector = None
            
            for selector in brand_selectors:
                try:
                    elements = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        # Filter to get only brand-level links (not sub-elements)
                        filtered_elements = []
                        for element in elements:
                            try:
                                href = element.get_attribute('href')
                                text = element.text.strip()
                                
                                # Check if this looks like a brand link
                                if (href and text and 
                                    '/catalog/' in href and 
                                    len(text) > 0 and
                                    not text.isdigit() and  # Not a year
                                    len(href.split(',')) <= 2):  # Brand level URLs have fewer commas
                                    filtered_elements.append(element)
                            except:
                                continue
                        
                        if filtered_elements:
                            brand_elements = filtered_elements
                            successful_selector = selector
                            self.logger.info(f"Found {len(brand_elements)} brand elements using selector: {selector}")
                            break
                            
                except Exception as e:
                    self.logger.debug(f"Selector '{selector}' failed: {e}")
                    continue
            
            if not brand_elements:
                self.logger.error("No brand elements found with any selector")
                return []
            
            # Extract information from each brand element
            for i, element in enumerate(brand_elements):
                try:
                    brand_info = self._extract_brand_info_from_element(element)
                    if brand_info:
                        brands.append(brand_info)
                        
                except StaleElementReferenceException:
                    self.logger.warning(f"Stale element reference at index {i}, retrying...")
                    try:
                        # Re-find elements and try again
                        fresh_elements = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, successful_selector)
                        if i < len(fresh_elements):
                            brand_info = self._extract_brand_info_from_element(fresh_elements[i])
                            if brand_info:
                                brands.append(brand_info)
                    except:
                        continue
                except Exception as e:
                    self.logger.warning(f"Error extracting brand info from element {i}: {e}")
                    continue
            
            # Remove duplicates based on brand name
            unique_brands = []
            seen_names = set()
            for brand in brands:
                brand_name = brand.get('name', '').upper()
                if brand_name and brand_name not in seen_names:
                    seen_names.add(brand_name)
                    unique_brands.append(brand)
            
            brands = unique_brands
            self.logger.info(f"Successfully extracted {len(brands)} unique brands")
            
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
        try:
            brand_name = element.text.strip().upper()
            brand_href = element.get_attribute('href')
            
            if not brand_name or not brand_href:
                return None
            nav_id = None
            onclick_attr = element.get_attribute('onclick')
            if onclick_attr:
                nav_id_match = re.search(r'ToggleNavNode\(&quot;(\d+)&quot;\)', onclick_attr)
                if not nav_id_match:
                    nav_id_match = re.search(r'ToggleNavNode\("(\d+)"\)', onclick_attr)
                if nav_id_match:
                    nav_id = nav_id_match.group(1)
            if not nav_id:
                id_attr = element.get_attribute('id')
                if id_attr:
                    id_match = re.search(r'\[(\d+)\]', id_attr)
                    if id_match:
                        nav_id = id_match.group(1)
        
            toggle_selector = None
            if nav_id:
                toggle_selector = f"#navicon\\[{nav_id}\\] a"
            
            flags = []
            try:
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
                pass 
            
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
        """Parse subcategories using BeautifulSoup fallback."""
        try:
            page_source = self.tor_driver.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            subcategories = []
            nav_id = brand_info.get('nav_id', '')
            brand_name = brand_info.get('name', '')
            
            # Find subcategory links
            subcat_links = soup.find_all('a', class_='navlabellink')
            
            for link in subcat_links:
                subcat_name = link.get_text(strip=True)
                subcat_href = link.get('href', '')
                
                if not subcat_name or not subcat_href:
                    continue
                
                # Skip the main brand link
                if subcat_name.upper() == brand_name.upper():
                    continue
                
                # Try to determine if this is a subcategory of our brand
                # This is heuristic-based since we're using BeautifulSoup
                parent_row = link.find_parent('tr')
                if parent_row:
                    row_id = parent_row.get('id', '')
                    # Check if row ID suggests it's a subcategory
                    if nav_id and f"{nav_id}." in row_id:
                        subcat_info = {
                            'name': subcat_name,
                            'href': subcat_href,
                            'full_url': subcat_href if subcat_href.startswith('http') else f"{self.base_url}{subcat_href}",
                            'parent_brand': brand_name,
                            'brand_nav_id': nav_id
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

    def _extract_year_info(self, element, brand_info: Dict[str, str]) -> Optional[Dict[str, str]]:
        """Extract year information from a web element."""
        try:
            year_text = element.text.strip()
            year_href = element.get_attribute('href')
            
            if not year_text or not year_href:
                return None
            
            # Extract year nav ID from onclick or id attributes
            year_nav_id = None
            
            # Try to get onclick attribute to extract nav ID
            onclick_attr = element.get_attribute('onclick')
            if onclick_attr:
                nav_id_match = re.search(r'ToggleNavNode\(&quot;(\d+)&quot;\)', onclick_attr)
                if not nav_id_match:
                    nav_id_match = re.search(r'ToggleNavNode\("(\d+)"\)', onclick_attr)
                if nav_id_match:
                    year_nav_id = nav_id_match.group(1)
            
            # Try to get ID from href attribute
            if not year_nav_id:
                id_attr = element.get_attribute('id')
                if id_attr:
                    id_match = re.search(r'\[(\d+)\]', id_attr)
                    if id_match:
                        year_nav_id = id_match.group(1)
            
            year_info = {
                'year_id': year_nav_id or '',
                'year': year_text,
                'year_url': year_href,
                'full_url': year_href if year_href.startswith('http') else f"{self.base_url}{year_href}",
                'parent_brand': brand_info.get('name', ''),
                'brand_nav_id': brand_info.get('nav_id', ''),
                'nav_id': year_nav_id
            }
            
            return year_info
            
        except Exception as e:
            self.logger.debug(f"Error extracting year info: {e}")
            return None

    def _parse_years_with_bs4(self, brand_info: Dict[str, str]) -> List[Dict[str, str]]:
        """Parse years using BeautifulSoup fallback."""
        try:
            page_source = self.tor_driver.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            years = []
            nav_id = brand_info.get('nav_id', '')
            brand_name = brand_info.get('name', '')
            
            # Find year links
            year_links = soup.find_all('a', class_='navlabellink')
            
            for link in year_links:
                year_text = link.get_text(strip=True)
                year_href = link.get('href', '')
                
                if not year_text or not year_href:
                    continue
                
                # Check if this looks like a year (4 digits)
                if not re.match(r'^\d{4}$', year_text):
                    continue
                
                # Try to determine if this is a year under our brand
                parent_row = link.find_parent('tr')
                if parent_row:
                    row_id = parent_row.get('id', '')
                    # Check if row ID suggests it's a year under this brand
                    if nav_id and f"{nav_id}." in row_id:
                        # Extract year nav ID from onclick
                        year_nav_id = None
                        onclick = link.get('onclick', '')
                        if onclick:
                            nav_id_match = re.search(r'ToggleNavNode.*?(\d+)', onclick)
                            if nav_id_match:
                                year_nav_id = nav_id_match.group(1)
                        
                        year_info = {
                            'year_id': year_nav_id or '',
                            'year': year_text,
                            'year_url': year_href,
                            'full_url': year_href if year_href.startswith('http') else f"{self.base_url}{year_href}",
                            'parent_brand': brand_name,
                            'brand_nav_id': nav_id,
                            'nav_id': year_nav_id
                        }
                        years.append(year_info)
            
            return years
            
        except Exception as e:
            self.logger.error(f"Error parsing years with BeautifulSoup: {e}")
            return []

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

    def get_category_subcategories(self, category_info: Dict[str, str]) -> List[Dict[str, str]]:
        """Get subcategories for a specific category after toggling it."""
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return []
            
        subcategories = []
        
        try:
            category_name = category_info.get('category_name', 'Unknown')
            category_nav_id = category_info.get('nav_id')
            
            self.logger.info(f"Getting subcategories for category: {category_name}")
            
            # First toggle the category to expand it
            if not self.toggle_category(category_info):
                self.logger.warning(f"Could not toggle category {category_name}, trying to get subcategories anyway...")
            
            # Wait a moment for content to load
            time.sleep(self.delay)
            
            # Find subcategory elements - they appear as child navigation items under categories
            # Based on your HTML, subcategories have 5 nvlineicon cells before the nexpandedicon
            subcategory_selectors = [
                f"tr[id*='navrow'][style*='display: table-row'] td.nlabel a",  # Expanded subcategories
                f"tr[id*='navrow']:not([style*='display: none']) td.nlabel a",  # Visible subcategories
                ".navlabellink.nvoffset.nimportant",  # Subcategory-specific selector
            ]
            
            if category_nav_id:
                specific_selectors = [
                    f"tr[id^='navrow[{category_nav_id}.'] td.nlabel a",
                    f"tr[id*='{category_nav_id}.'] td.nlabel a",
                ]
                subcategory_selectors = specific_selectors + subcategory_selectors
            
            subcategory_elements = []
            
            for selector in subcategory_selectors:
                try:
                    elements = self.tor_driver.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        filtered_elements = []
                        for elem in elements:
                            elem_text = elem.text.strip()
                            elem_href = elem.get_attribute('href') or ''
                            
                            # Subcategories are specific part types under categories
                            if (elem_text != category_name and 
                                category_info.get('category_url', '') in elem_href):
                                filtered_elements.append(elem)
                        
                        if filtered_elements:
                            subcategory_elements = filtered_elements
                            self.logger.info(f"Found {len(subcategory_elements)} subcategories using selector: {selector}")
                            break
                except Exception as e:
                    self.logger.debug(f"Subcategory selector '{selector}' failed: {e}")
                    continue
            
            if not subcategory_elements:
                subcategories = self._parse_subcategories_with_bs4(category_info)
            else:
                for element in subcategory_elements:
                    try:
                        subcategory_info = self._extract_subcategory_info(element, category_info)
                        if subcategory_info:
                            subcategories.append(subcategory_info)
                    except Exception as e:
                        self.logger.debug(f"Error extracting subcategory info: {e}")
                        continue
            
            self.logger.info(f"Found {len(subcategories)} subcategories for {category_name}")
            return subcategories
            
        except Exception as e:
            self.logger.error(f"Error getting subcategories for category {category_info.get('category_name', 'Unknown')}: {e}")
            return []

    def toggle_category(self, category_info: Dict[str, str]) -> bool:
        """Toggle (expand/collapse) a category to show/hide its subcategories."""
        if not self.tor_driver or not self.tor_driver.driver:
            self.logger.error("Tor browser not started")
            return False
            
        try:
            category_name = category_info.get('category_name', 'Unknown')
            category_nav_id = category_info.get('nav_id')
            
            self.logger.info(f"Toggling category: {category_name} (nav_id: {category_nav_id})")
            
            toggle_clicked = False
            
            if category_nav_id:
                selectors_to_try = [
                    f"#navicon\\[{category_nav_id}\\] a",
                    f"a[onclick*='ToggleNavNode(\"{category_nav_id}\")']",
                    f"a[onclick*='ToggleNavNode(&quot;{category_nav_id}&quot;)']",
                    f"#navhref\\[{category_nav_id}\\]"
                ]
                
                for selector in selectors_to_try:
                    try:
                        toggle_element = self.tor_driver.driver.find_element(By.CSS_SELECTOR, selector)
                        self._safe_click(toggle_element)
                        toggle_clicked = True
                        self.logger.info(f"Toggled {category_name} using selector: {selector}")
                        break
                    except Exception as e:
                        self.logger.debug(f"Selector {selector} failed: {e}")
                        continue
            
            if toggle_clicked:
                time.sleep(self.delay)
                return True
            else:
                self.logger.warning(f"Could not find toggle element for category: {category_name}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error toggling category {category_info.get('category_name', 'Unknown')}: {e}")
            return False

    def _extract_subcategory_info(self, element, category_info: Dict[str, str]) -> Optional[Dict[str, str]]:
        """Extract subcategory information from a web element."""
        try:
            subcategory_name = element.text.strip()
            subcategory_href = element.get_attribute('href')
            
            if not subcategory_name or not subcategory_href:
                return None
            
            subcategory_nav_id = None
            
            onclick_attr = element.get_attribute('onclick')
            if onclick_attr:
                nav_id_match = re.search(r'ToggleNavNode\(&quot;(\d+)&quot;\)', onclick_attr)
                if not nav_id_match:
                    nav_id_match = re.search(r'ToggleNavNode\("(\d+)"\)', onclick_attr)
                if nav_id_match:
                    subcategory_nav_id = nav_id_match.group(1)
            
            if not subcategory_nav_id:
                id_attr = element.get_attribute('id')
                if id_attr:
                    id_match = re.search(r'\[(\d+)\]', id_attr)
                    if id_match:
                        subcategory_nav_id = id_match.group(1)
            
            subcategory_info = {
                'subcategory_id': subcategory_nav_id or '',
                'subcategory_name': subcategory_name,
                'subcategory_url': subcategory_href,
                'full_url': subcategory_href if subcategory_href.startswith('http') else f"{self.base_url}{subcategory_href}",
                'parent_category': category_info.get('category_name', ''),
                'parent_submodel': category_info.get('parent_submodel', ''),
                'parent_model': category_info.get('parent_model', ''),
                'parent_year': category_info.get('parent_year', ''),
                'parent_brand': category_info.get('parent_brand', ''),
                'category_nav_id': category_info.get('nav_id', ''),
                'nav_id': subcategory_nav_id
            }
            
            return subcategory_info
            
        except Exception as e:
            self.logger.debug(f"Error extracting subcategory info: {e}")
            return None

    def _parse_subcategories_with_bs4(self, category_info: Dict[str, str]) -> List[Dict[str, str]]:
        """Parse subcategories using BeautifulSoup fallback."""
        try:
            page_source = self.tor_driver.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            subcategories = []
            category_nav_id = category_info.get('nav_id', '')
            category_name = category_info.get('category_name', '')
            
            subcategory_links = soup.find_all('a', class_='navlabellink')
            
            for link in subcategory_links:
                subcategory_name = link.get_text(strip=True)
                subcategory_href = link.get('href', '')
                
                if not subcategory_name or not subcategory_href:
                    continue
                
                if subcategory_name == category_name:
                    continue
                
                parent_row = link.find_parent('tr')
                if parent_row:
                    row_id = parent_row.get('id', '')
                    if category_nav_id and f"{category_nav_id}." in row_id:
                        subcategory_nav_id = None
                        onclick = link.get('onclick', '')
                        if onclick:
                            nav_id_match = re.search(r'ToggleNavNode.*?(\d+)', onclick)
                            if nav_id_match:
                                subcategory_nav_id = nav_id_match.group(1)
                        
                        subcategory_info = {
                            'subcategory_id': subcategory_nav_id or '',
                            'subcategory_name': subcategory_name,
                            'subcategory_url': subcategory_href,
                            'full_url': subcategory_href if subcategory_href.startswith('http') else f"{self.base_url}{subcategory_href}",
                            'parent_category': category_name,
                            'parent_submodel': category_info.get('parent_submodel', ''),
                            'parent_model': category_info.get('parent_model', ''),
                            'parent_year': category_info.get('parent_year', ''),
                            'parent_brand': category_info.get('parent_brand', ''),
                            'category_nav_id': category_nav_id,
                            'nav_id': subcategory_nav_id
                        }
                        subcategories.append(subcategory_info)
            
            return subcategories
            
        except Exception as e:
            self.logger.error(f"Error parsing subcategories with BeautifulSoup: {e}")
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
                self.logger.warning(f"Could not find toggle element for model: {model_name}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error toggling model {model_info.get('model_name', 'Unknown')}: {e}")
            return False

    def _extract_submodel_info(self, element, model_info: Dict[str, str]) -> Optional[Dict[str, str]]:
        """Extract submodel information from a web element."""
        try:
            submodel_name = element.text.strip()
            submodel_href = element.get_attribute('href')
            
            if not submodel_name or not submodel_href:
                return None
            
            # Extract submodel nav ID from onclick or id attributes
            submodel_nav_id = None
            
            onclick_attr = element.get_attribute('onclick')
            if onclick_attr:
                nav_id_match = re.search(r'ToggleNavNode\(&quot;(\d+)&quot;\)', onclick_attr)
                if not nav_id_match:
                    nav_id_match = re.search(r'ToggleNavNode\("(\d+)"\)', onclick_attr)
                if nav_id_match:
                    submodel_nav_id = nav_id_match.group(1)
            
            if not submodel_nav_id:
                id_attr = element.get_attribute('id')
                if id_attr:
                    id_match = re.search(r'\[(\d+)\]', id_attr)
                    if id_match:
                        submodel_nav_id = id_match.group(1)
            
            submodel_info = {
                'submodel_id': submodel_nav_id or '',
                'submodel_name': submodel_name,
                'submodel_url': submodel_href,
                'full_url': submodel_href if submodel_href.startswith('http') else f"{self.base_url}{submodel_href}",
                'parent_model': model_info.get('model_name', ''),
                'parent_year': model_info.get('parent_year', ''),
                'parent_brand': model_info.get('parent_brand', ''),
                'model_nav_id': model_info.get('nav_id', ''),
                'nav_id': submodel_nav_id
            }
            
            return submodel_info
            
        except Exception as e:
            self.logger.debug(f"Error extracting submodel info: {e}")
            return None

    def _parse_submodels_with_bs4(self, model_info: Dict[str, str]) -> List[Dict[str, str]]:
        """Parse submodels using BeautifulSoup fallback."""
        try:
            page_source = self.tor_driver.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            submodels = []
            model_nav_id = model_info.get('nav_id', '')
            model_name = model_info.get('model_name', '')
            year = model_info.get('parent_year', '')
            brand_name = model_info.get('parent_brand', '')
            
            # Find submodel links
            submodel_links = soup.find_all('a', class_='navlabellink')
            
            for link in submodel_links:
                submodel_name = link.get_text(strip=True)
                submodel_href = link.get('href', '')
                
                if not submodel_name or not submodel_href:
                    continue
                
                # Skip if this is the model, year or brand itself
                if (submodel_name == model_name or 
                    submodel_name == year or 
                    submodel_name == brand_name or 
                    re.match(r'^\d{4}$', submodel_name)):
                    continue
                
                # Check if URL contains the expected pattern
                if not (f",{year}," in submodel_href and 
                       f",{model_name.lower()}," in submodel_href.lower() and 
                       brand_name.lower() in submodel_href.lower()):
                    continue
                
                # Try to determine if this is a submodel under our model
                parent_row = link.find_parent('tr')
                if parent_row:
                    row_id = parent_row.get('id', '')
                    if model_nav_id and f"{model_nav_id}." in row_id:
                        submodel_nav_id = None
                        onclick = link.get('onclick', '')
                        if onclick:
                            nav_id_match = re.search(r'ToggleNavNode.*?(\d+)', onclick)
                            if nav_id_match:
                                submodel_nav_id = nav_id_match.group(1)
                        
                        submodel_info = {
                            'submodel_id': submodel_nav_id or '',
                            'submodel_name': submodel_name,
                            'submodel_url': submodel_href,
                            'full_url': submodel_href if submodel_href.startswith('http') else f"{self.base_url}{submodel_href}",
                            'parent_model': model_name,
                            'parent_year': year,
                            'parent_brand': brand_name,
                            'model_nav_id': model_nav_id,
                            'nav_id': submodel_nav_id
                        }
                        submodels.append(submodel_info)
            
            return submodels
            
        except Exception as e:
            self.logger.error(f"Error parsing submodels with BeautifulSoup: {e}")
            return []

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

    def scrape_brand_complete_hierarchy(self, brand_info: Dict[str, str]) -> Dict[str, Any]:
        """
        Scrape complete hierarchy for a brand following the schema structure.
        Brand → Years → Models → Submodels → Categories → Subcategories → Products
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
                                'subcategories': []  # Can be expanded further if needed
                            }
                            submodel_data['categories'].append(category_data)
                        
                        model_data['submodels'].append(submodel_data)
                        
                        # Add delay between submodels
                        time.sleep(self.delay / 4)
                    
                    year_data['models'].append(model_data)
                    
                    # Add delay between models
                    time.sleep(self.delay / 3)
                
                brand_hierarchy['years'].append(year_data)
                
                # Add delay between years
                time.sleep(self.delay / 2)
            
            self.logger.info(f"Scraped complete hierarchy for {brand_name}")
            return brand_hierarchy
            
        except Exception as e:
            self.logger.error(f"Error scraping complete hierarchy for {brand_info.get('name', 'Unknown')}: {e}")
            brand_hierarchy['status'] = 'error'
            brand_hierarchy['error'] = str(e)
            return brand_hierarchy

    def run_enhanced_sample_scraping(self, num_brands: int = 1):
        """
        Run enhanced sample scraping with complete hierarchy extraction.
        
        Args:
            num_brands: Number of brands to scrape for testing
        """
        try:
            self.logger.info(f"Starting enhanced sample scraping session ({num_brands} brands)")
            
            # Start Tor browser
            if not self.start_tor_browser():
                self.logger.error("Failed to start Tor browser")
                return
            
            # Navigate to catalog
            if not self.navigate_to_catalog():
                self.logger.error("Failed to navigate to catalog")
                return
            
            # Get and display some brand information
            brand_links = self.get_brand_links()
            
            if not brand_links:
                self.logger.error("No brands found")
                return
            
            self.logger.info(f"Found {len(brand_links)} total brands")
            
            # Sample a few brands
            sample_brands = brand_links[:num_brands]
            all_hierarchies = []
            
            for i, brand in enumerate(sample_brands, 1):
                self.logger.info(f"\n--- Brand {i}: {brand['name']} ---")
                
                # Scrape complete hierarchy
                hierarchy = self.scrape_brand_complete_hierarchy(brand)
                all_hierarchies.append(hierarchy)
                
                # Display summary
                years_count = len(hierarchy.get('years', []))
                total_models = sum(len(year.get('models', [])) for year in hierarchy.get('years', []))
                total_submodels = sum(
                    len(model.get('submodels', [])) 
                    for year in hierarchy.get('years', []) 
                    for model in year.get('models', [])
                )
                total_categories = sum(
                    len(submodel.get('categories', [])) 
                    for year in hierarchy.get('years', []) 
                    for model in year.get('models', [])
                    for submodel in model.get('submodels', [])
                )
                
                self.logger.info(f"Found {years_count} years, {total_models} models, {total_submodels} submodels, {total_categories} categories")
                
                # Add delay between brands
                if i < len(sample_brands):
                    time.sleep(self.delay)
            
            # Save results
            self._save_hierarchies_to_file(all_hierarchies)
            
            self.logger.info("\nEnhanced sample scraping completed successfully!")
            
        except Exception as e:
            self.logger.error(f"Error in enhanced sample scraping: {e}")
        finally:
            # Always stop the browser
            self.stop_tor_browser()

    def _save_hierarchies_to_file(self, hierarchies: List[Dict[str, Any]]) -> bool:
        """Save brand hierarchies to JSON file following the schema."""
        try:
            # Create output directory if it doesn't exist
            output_dir = "output"
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)
            
            # Generate filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"rockauto_complete_hierarchy_{timestamp}.json"
            filepath = os.path.join(output_dir, filename)
            
            # Transform to match exact schema format
            schema_formatted_data = []
            
            for hierarchy in hierarchies:
                formatted_brand = {
                    "id": hierarchy.get('id', ''),
                    "brand_name": hierarchy.get('brand_name', ''),
                    "brand_url": hierarchy.get('brand_url', ''),
                    "years": []
                }
                
                for year in hierarchy.get('years', []):
                    formatted_year = {
                        "year_id": year.get('year_id', ''),
                        "year": year.get('year', ''),
                        "year_url": year.get('year_url', ''),
                        "models": []
                    }
                    
                    for model in year.get('models', []):
                        formatted_model = {
                            "model_id": model.get('model_id', ''),
                            "model_name": model.get('model_name', ''),
                            "model_url": model.get('model_url', ''),
                            "submodels": []
                        }
                        
                        for submodel in model.get('submodels', []):
                            formatted_submodel = {
                                "submodel_id": submodel.get('submodel_id', ''),
                                "submodel_name": submodel.get('submodel_name', ''),
                                "submodel_url": submodel.get('submodel_url', ''),
                                "categories": []
                            }
                            
                            for category in submodel.get('categories', []):
                                formatted_category = {
                                    "category_id": category.get('category_id', ''),
                                    "category_name": category.get('category_name', ''),
                                    "category_url": category.get('category_url', ''),
                                    "subcategories": [
                                        {
                                            "subcategory_id": "",
                                            "subcategory_name": "",
                                            "subcategory_url": "",
                                            "products": [
                                                {
                                                    "product_id": "",
                                                    "product_name": "",
                                                    "product_url": "",
                                                    "price": "",
                                                    "description": "",
                                                    "availability": ""
                                                }
                                            ]
                                        }
                                    ]
                                }
                                formatted_submodel['categories'].append(formatted_category)
                        
                            formatted_model['submodels'].append(formatted_submodel)
                        
                        formatted_year['models'].append(formatted_model)
                    
                    formatted_brand['years'].append(formatted_year)
                
                schema_formatted_data.append(formatted_brand)
            
            # Save to JSON file
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(schema_formatted_data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Saved brand hierarchies to: {filepath}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error saving hierarchies to file: {e}")
            return False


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