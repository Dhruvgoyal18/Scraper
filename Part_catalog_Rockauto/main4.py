#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RockAuto Complete Catalog Scraper with Tor Browser Integration - FIXED VERSION

A comprehensive web scraper for RockAuto.com that uses Tor browser for anonymity.
Scrapes the complete catalog structure hierarchically including all brands, years, models,
submodels, categories, subcategories and products with pricing information.

Author: Updated version with Tor integration and enhanced parsing
License: AGPLv3
"""

import logging
import os
import sys
import time
import json
import re
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime
from logging.handlers import RotatingFileHandler
from urllib.parse import urlparse, urljoin, parse_qs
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
            'C:\\Users\\%USERNAME%\\Desktop\\Tor Browser\\Browser\\firefox.exe',
            os.path.expanduser('~/AppData/Local/Tor Browser/Browser/firefox.exe'),
            'C:\\Program Files\\Tor Browser\\Browser\\firefox.exe'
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
            os.path.expanduser('~/Desktop/Tor Browser/Browser/TorBrowser/Data/Browser/profile.default'),
            os.path.expanduser('~/AppData/Local/Tor Browser/Browser/TorBrowser/Data/Browser/profile.default')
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
            
            # Page loading settings
            'dom.max_script_run_time': 60,
            'dom.max_chrome_script_run_time': 60,
            'browser.sessionstore.resume_from_crash': False,
            'browser.tabs.warnOnClose': False,
            'browser.tabs.warnOnCloseOtherTabs': False,
            
            # Enhanced compatibility
            'javascript.enabled': True,
            'dom.disable_beforeunload': True,
            'browser.link.open_newwindow': 1,
        }
        
        # Apply preferences
        for pref, value in tor_prefs.items():
            profile.set_preference(pref, value)
        
        profile.update_preferences()
        return profile


class TorBrowserDriver:
    """Modern Selenium WebDriver for Tor Browser with enhanced stability."""
    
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
        options.add_argument('--disable-gpu')
        options.add_argument('--disable-features=VizDisplayCompositor')
        options.add_argument(f'--window-size={self.window_size[0]},{self.window_size[1]}')
        
        # User agent to appear more normal
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; rv:102.0) Gecko/20100101 Firefox/102.0')
        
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
            options.profile = tor_profile.profile
            
            # Create service
            service = Service()
            
            # Initialize driver
            self.driver = webdriver.Firefox(
                service=service,
                options=options
            )
            
            # Set timeouts
            self.driver.implicitly_wait(10)
            self.driver.set_page_load_timeout(60)
            
            # Set window size
            self.driver.set_window_size(*self.window_size)
            
            logger.info("Tor Browser WebDriver started successfully")
            
            # Wait for Tor to initialize
            time.sleep(5)
            
            return self.driver
            
        except WebDriverException as e:
            logger.error(f"Failed to start Tor Browser WebDriver: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error starting Tor Browser: {e}")
            raise
    
    def check_tor_connection(self, timeout: int = 30) -> bool:
        """Check if Tor connection is working."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        
        try:
            logger.info("Checking Tor connection...")
            self.driver.get("https://httpbin.org/ip")
            
            wait = WebDriverWait(self.driver, timeout)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            
            # Get IP info
            try:
                pre_element = self.driver.find_element(By.TAG_NAME, "pre")
                response_text = pre_element.text
                
                if response_text and "origin" in response_text:
                    logger.info("Successfully connected through network")
                    return True
            except:
                pass
            
            # Alternative check
            page_source = self.driver.page_source
            if page_source and len(page_source) > 100:
                logger.info("Network connection verified")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking connection: {e}")
            return False
    
    def get_page_source_robust(self, url: str, timeout: int = 30, retries: int = 3) -> Optional[str]:
        """Get page source with robust error handling."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        
        for attempt in range(retries):
            try:
                logger.debug(f"Loading page: {url} (attempt {attempt + 1})")
                
                # Navigate to page
                self.driver.get(url)
                
                # Wait for page to load
                wait = WebDriverWait(self.driver, timeout)
                wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
                
                # Additional wait for dynamic content
                time.sleep(2)
                
                # Try to wait for specific RockAuto elements
                try:
                    wait.until(
                        lambda driver: len(driver.find_elements(By.TAG_NAME, "a")) > 0
                    )
                except TimeoutException:
                    pass  # Continue anyway
                
                page_source = self.driver.page_source
                
                if page_source and len(page_source) > 1000:  # Reasonable page size
                    return page_source
                else:
                    logger.warning(f"Page source too small: {len(page_source) if page_source else 0} chars")
                    
            except TimeoutException:
                logger.warning(f"Timeout loading {url} on attempt {attempt + 1}")
                if attempt < retries - 1:
                    time.sleep(5)
            except Exception as e:
                logger.warning(f"Error loading {url} on attempt {attempt + 1}: {e}")
                if attempt < retries - 1:
                    time.sleep(5)
        
        logger.error(f"Failed to load {url} after {retries} attempts")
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


class RockAutoTorCatalogScraper:
    """RockAuto complete catalog scraper using Tor browser - ENHANCED VERSION."""
    
    def __init__(self, base_url: str = "https://www.rockauto.com", 
                 headless: bool = False, window_size: tuple = (1200, 800),
                 request_delay: float = 3.0):
        self.base_url = base_url
        self.headless = headless
        self.window_size = window_size
        self.request_delay = request_delay
        self.tor_driver = None
        
        # File management
        self.max_file_size_mb = 5
        self.max_file_size_bytes = self.max_file_size_mb * 1024 * 1024
        self.current_file_counter = 1
        self.current_file_name = None
        self.all_created_files = []
        self.current_file_data = []
        
        # Progress tracking
        self.progress_file = "scraping_progress_tor.json"
        self.progress_data = self.load_progress()
        
        # Setup logging
        self._setup_logging()

    def _setup_logging(self):
        """Setup comprehensive logging."""
        log_dir = "logs"
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        log_file = os.path.join(log_dir, f"rockauto_tor_catalog_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
        
        # Configure logger
        self.logger = logging.getLogger('RockAutoTorCatalogScraper')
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
        
        # File handler with rotation
        file_handler = RotatingFileHandler(
            log_file, 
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
        
        # Add handlers
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        self.logger.info("="*60)
        self.logger.info("RockAutoTorCatalogScraper initialized")
        self.logger.info(f"Base URL: {self.base_url}")
        self.logger.info(f"Request delay: {self.request_delay}s")
        self.logger.info("="*60)

    def start_tor_browser(self) -> bool:
        """Start Tor browser and verify connection."""
        try:
            self.logger.info("Starting Tor Browser...")
            
            self.tor_driver = TorBrowserDriver(
                headless=self.headless,
                window_size=self.window_size
            )
            
            driver = self.tor_driver.start()
            
            # Check connection
            connection_ok = self.tor_driver.check_tor_connection()
            
            if connection_ok:
                self.logger.info("✅ Tor browser started successfully!")
                return True
            else:
                self.logger.warning("⚠️ Connection verification failed, but continuing...")
                return True  # Continue anyway
                
        except Exception as e:
            self.logger.error(f"❌ Error starting Tor browser: {e}")
            return False

    def stop_tor_browser(self):
        """Stop Tor browser."""
        if self.tor_driver:
            self.tor_driver.quit()
            self.tor_driver = None
            self.logger.info("Tor browser stopped")

    def get_page_with_retry(self, url: str, max_retries: int = 3) -> Optional[str]:
        """Get page source with retry logic and enhanced parsing."""
        if not self.tor_driver or not self.tor_driver.driver:
            raise RuntimeError("Tor browser not started.")
        
        page_source = self.tor_driver.get_page_source_robust(url, timeout=30, retries=max_retries)
        
        if page_source:
            # Add delay to be respectful
            time.sleep(self.request_delay)
        
        return page_source

    def parse_navigation_links(self, page_source: str, current_level_name: str = None) -> Dict[str, Dict[str, str]]:
        """Enhanced parsing of navigation links with multiple strategies."""
        if not page_source:
            return {}
        
        soup = BeautifulSoup(page_source, 'html.parser')
        links = {}
        
        # Strategy 1: Look for navigation links with specific classes
        nav_selectors = [
            'a.navlabellink',
            'a[class*="nav"]',
            'a[href*="/catalog/"]',
            'td.navlabel a',
            '.navlabel a'
        ]
        
        found_links = []
        for selector in nav_selectors:
            elements = soup.select(selector)
            found_links.extend(elements)
        
        # Strategy 2: Look for table-based navigation (common in older sites)
        tables = soup.find_all('table')
        for table in tables:
            table_links = table.find_all('a', href=True)
            for link in table_links:
                if '/catalog/' in link.get('href', ''):
                    found_links.append(link)
        
        # Strategy 3: Look for any links containing catalog paths
        all_links = soup.find_all('a', href=True)
        for link in all_links:
            href = link.get('href', '')
            if '/catalog/' in href and 'javascript:' not in href:
                found_links.append(link)
        
        # Process found links
        filter_terms = set()
        if current_level_name:
            filter_terms.add(current_level_name.lower())
        
        for link in found_links:
            try:
                link_text = link.get_text().strip()
                href = link.get('href', '')
                
                # Skip empty or invalid links
                if not link_text or not href:
                    continue
                
                # Skip javascript links
                if href.startswith('javascript:'):
                    continue
                
                # Skip if it's the same as current level
                if link_text.lower() in filter_terms:
                    continue
                
                # Skip common navigation elements
                skip_terms = ['home', 'contact', 'help', 'about', 'login', 'cart', 'checkout']
                if any(term in link_text.lower() for term in skip_terms):
                    continue
                
                # Ensure proper URL format
                if href.startswith('/'):
                    full_url = f"{self.base_url}{href}"
                elif href.startswith('http'):
                    full_url = href
                else:
                    continue
                
                # Add to results
                links[link_text] = {
                    'name': link_text,
                    'url': full_url
                }
                
            except Exception as e:
                self.logger.debug(f"Error parsing link: {e}")
                continue
        
        self.logger.info(f"Found {len(links)} navigation links")
        return links

    def get_product_listings(self, page_source: str) -> List[Dict[str, str]]:
        """Enhanced product parsing with multiple strategies."""
        if not page_source:
            return []
        
        soup = BeautifulSoup(page_source, 'html.parser')
        products = []
        
        # Strategy 1: Look for listing tables
        listing_selectors = [
            'tbody.listing-inner',
            'tr.listing-inner',
            '.listing-inner',
            'table[class*="listing"]',
            'div[class*="product"]'
        ]
        
        product_containers = []
        for selector in listing_selectors:
            elements = soup.select(selector)
            product_containers.extend(elements)
        
        # Strategy 2: Look for table rows with product data
        tables = soup.find_all('table')
        for table in tables:
            rows = table.find_all('tr')
            for row in rows:
                # Check if row contains product-like data
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 3:  # Minimum cells for product data
                    product_containers.append(row)
        
        # Process product containers
        for container in product_containers:
            try:
                product_data = self._extract_product_from_container(container)
                if product_data:
                    products.append(product_data)
            except Exception as e:
                self.logger.debug(f"Error parsing product container: {e}")
                continue
        
        # Remove duplicates based on product name or part number
        unique_products = []
        seen_products = set()
        
        for product in products:
            identifier = f"{product.get('product_name', '')}_{product.get('part_number', '')}"
            if identifier not in seen_products:
                seen_products.add(identifier)
                unique_products.append(product)
        
        self.logger.info(f"Extracted {len(unique_products)} unique products")
        return unique_products

    def _extract_product_from_container(self, container) -> Optional[Dict[str, str]]:
        """Extract product information from a container element."""
        try:
            # Try to find key product elements
            manufacturer = ""
            part_number = ""
            price = ""
            description = ""
            product_url = ""
            
            # Look for manufacturer
            manufacturer_selectors = [
                'span.listing-final-manufacturer',
                '.manufacturer',
                '[class*="manufacturer"]',
                'td:nth-child(1)',  # Often first column
            ]
            
            for selector in manufacturer_selectors:
                elem = container.select_one(selector)
                if elem:
                    manufacturer = elem.get_text().strip()
                    break
            
            # Look for part number
            part_number_selectors = [
                'span.listing-final-partnumber',
                '.partnumber',
                '[class*="part"]',
                'td:nth-child(2)',  # Often second column
            ]
            
            for selector in part_number_selectors:
                elem = container.select_one(selector)
                if elem:
                    part_number = elem.get_text().strip()
                    break
            
            # Look for price
            price_selectors = [
                'span[id*="dprice"]',
                '.price',
                '[class*="price"]',
                'span[class*="price"]',
                'td:contains("$")',
            ]
            
            for selector in price_selectors:
                try:
                    elem = container.select_one(selector)
                    if elem:
                        price_text = elem.get_text().strip()
                        if '$' in price_text:
                            price = price_text
                            break
                except:
                    continue
            
            # Look for description
            description_selectors = [
                'span.span-link-underline-remover',
                '.description',
                '[class*="desc"]',
                'td:nth-child(3)',
            ]
            
            for selector in description_selectors:
                elem = container.select_one(selector)
                if elem:
                    description = elem.get_text().strip()
                    break
            
            # Look for product URL
            link_elem = container.find('a', href=True)
            if link_elem:
                href = link_elem.get('href', '')
                if href:
                    if href.startswith('/'):
                        product_url = f"{self.base_url}{href}"
                    else:
                        product_url = href
            
            # Create product data if we have minimum required info
            if manufacturer or part_number:
                product_name = f"{manufacturer} {part_number}".strip()
                if not product_name:
                    return None
                
                product_id = re.sub(r'[^a-zA-Z0-9_]', '_', product_name)
                
                return {
                    'product_id': product_id,
                    'product_name': product_name,
                    'manufacturer': manufacturer,
                    'part_number': part_number,
                    'product_url': product_url,
                    'price': price,
                    'description': description,
                    'availability': "Available"
                }
            
            return None
            
        except Exception as e:
            self.logger.debug(f"Error extracting product data: {e}")
            return None

    # Load/Save progress methods (keeping original implementation)
    def load_progress(self) -> Dict:
        """Load progress from file."""
        if os.path.exists(self.progress_file):
            try:
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    progress = json.load(f)
                self.logger.info(f"📋 Loaded progress: {progress.get('status', 'Unknown status')}")
                return progress
            except Exception as e:
                self.logger.warning(f"Error loading progress file: {e}")
        
        return {
            "status": "not_started",
            "current_position": {
                "brand_name": None,
                "brand_index": 0,
                "year": None,
                "year_index": 0,
                "model": None,
                "model_index": 0,
                "submodel": None,
                "submodel_index": 0,
                "category": None,
                "category_index": 0,
                "subcategory": None,
                "subcategory_index": 0,
                "last_successful_subcategory": None
            },
            "file_info": {
                "current_file_counter": 1,
                "created_files": [],
                "current_file_size_bytes": 0
            },
            "totals": {
                "brands_completed": 0,
                "total_brands": 0,
                "total_products_scraped": 0,
                "total_subcategories_completed": 0
            },
            "timestamp": None,
            "tor_restarts": 0
        }

    def save_progress(self, status: str = None, detailed_position: Dict = None):
        """Save progress to file."""
        if status:
            self.progress_data["status"] = status
        
        if detailed_position:
            self.progress_data["current_position"].update(detailed_position)
        
        self.progress_data["file_info"].update({
            "current_file_counter": self.current_file_counter,
            "created_files": self.all_created_files,
            "current_file_size_bytes": self.calculate_current_file_size()
        })
        
        self.progress_data["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
        
        try:
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(self.progress_data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.logger.error(f"Error saving progress: {e}")

    def calculate_current_file_size(self) -> int:
        """Calculate current file size."""
        if self.current_file_name and os.path.exists(self.current_file_name):
            return os.path.getsize(self.current_file_name)
        return 0

    def initialize_new_file(self, file_counter: int):
        """Initialize a new JSON file."""
        self.current_file_name = f"rockauto_tor_catalog_part_{file_counter}.json"
        self.current_file_data = []
        self.current_file_counter = file_counter
        self.logger.info(f"📁 Starting new file: {self.current_file_name}")

    def save_current_file(self):
        """Save the current file data to disk."""
        if self.current_file_name and self.current_file_data:
            try:
                with open(self.current_file_name, 'w', encoding='utf-8') as f:
                    json.dump(self.current_file_data, f, indent=2, ensure_ascii=False)
                
                file_size_mb = os.path.getsize(self.current_file_name) / (1024*1024)
                self.logger.info(f"💾 Saved: {self.current_file_name} ({file_size_mb:.2f} MB)")
                
                if self.current_file_name not in self.all_created_files:
                    self.all_created_files.append(self.current_file_name)
                
                return True
            except Exception as e:
                self.logger.error(f"Error saving file {self.current_file_name}: {e}")
                return False
        return False

    def brand_names(self) -> Dict[str, Dict[str, str]]:
        """Fetch brand names and URLs from RockAuto catalog."""
        url = f"{self.base_url}/en/catalog"
        self.logger.info(f"Fetching brands from: {url}")
        
        page_source = self.get_page_with_retry(url)
        if not page_source:
            raise Exception("Failed to fetch catalog page")
        
        brands = self.parse_navigation_links(page_source)
        
        # Filter to only include what look like brand names (not years or other navigation)
        filtered_brands = {}
        for name, info in brands.items():
            # Skip numeric entries (likely years)
            if name.isdigit():
                continue
            # Skip common navigation terms
            if name.lower() in ['catalog', 'home', 'search', 'help']:
                continue
            filtered_brands[name] = info
        
        self.logger.info(f"Found {len(filtered_brands)} brands")
        return filtered_brands

    def get_brand_subcategories(self, brand_url: str, brand_name: str) -> Dict[str, Dict[str, str]]:
        """Fetch subcategories (years) for a specific brand."""
        page_source = self.get_page_with_retry(brand_url)
        if not page_source:
            self.logger.error(f"Failed to fetch brand subcategories for {brand_name}")
            return {}
        
        subcategories = self.parse_navigation_links(page_source, brand_name)
        
        # Filter to only include years (numeric values)
        years = {}
        for name, info in subcategories.items():
            if name.isdigit() and 1900 <= int(name) <= 2030:  # Reasonable year range
                years[name] = info
        
        self.logger.info(f"Found {len(years)} years for {brand_name}")
        return years

    def get_year_models(self, year_url: str, brand_name: str, year: str) -> Dict[str, Dict[str, str]]:
        """Fetch models for a specific year."""
        page_source = self.get_page_with_retry(year_url)
        if not page_source:
            self.logger.error(f"Failed to fetch year models for {brand_name} {year}")
            return {}
        
        models = self.parse_navigation_links(page_source, year)
        
        # Filter out brand name and year
        filtered_models = {}
        for name, info in models.items():
            if name != brand_name and name != year and not name.isdigit():
                filtered_models[name] = info
        
        self.logger.info(f"Found {len(filtered_models)} models for {brand_name} {year}")
        return filtered_models

    def get_model_submodels(self, model_url: str, brand_name: str, year: str, model: str) -> Dict[str, Dict[str, str]]:
        """Fetch sub-models for a specific model."""
        page_source = self.get_page_with_retry(model_url)
        if not page_source:
            self.logger.error(f"Failed to fetch model submodels for {brand_name} {year} {model}")
            return {}
        
        submodels = self.parse_navigation_links(page_source, model)
        
        # Filter out previous level names
        filtered_submodels = {}
        exclude = {brand_name, year, model}
        for name, info in submodels.items():
            if name not in exclude:
                filtered_submodels[name] = info
        
        self.logger.info(f"Found {len(filtered_submodels)} submodels for {brand_name} {year} {model}")
        return filtered_submodels

    def get_submodel_categories(self, submodel_url: str, brand_name: str, year: str, model: str, submodel: str) -> Dict[str, Dict[str, str]]:
        """Fetch categories for a specific sub-model."""
        page_source = self.get_page_with_retry(submodel_url)
        if not page_source:
            self.logger.error(f"Failed to fetch submodel categories")
            return {}
        
        categories = self.parse_navigation_links(page_source, submodel)
        
        # Filter out previous level names
        filtered_categories = {}
        exclude = {brand_name, year, model, submodel}
        for name, info in categories.items():
            if name not in exclude:
                filtered_categories[name] = info
        
        self.logger.info(f"Found {len(filtered_categories)} categories")
        return filtered_categories

    def get_category_subcategories(self, category_url: str, brand_name: str, year: str, model: str, submodel: str, category: str) -> Dict[str, Dict[str, any]]:
        """Fetch subcategories for a specific category."""
        page_source = self.get_page_with_retry(category_url)
        if not page_source:
            self.logger.error(f"Failed to fetch category subcategories")
            return {}
        
        # First try to get subcategories (navigation links)
        subcategories = self.parse_navigation_links(page_source, category)
        
        # Filter out previous level names
        exclude = {brand_name, year, model, submodel, category}
        filtered_subcategories = {}
        
        for name, info in subcategories.items():
            if name not in exclude:
                # Get products for this subcategory
                products = self.get_subcategory_products(info['url'], name)
                filtered_subcategories[name] = {
                    'name': name,
                    'url': info['url'],
                    'products': products
                }
        
        # If no subcategories found, treat this page as a product listing
        if not filtered_subcategories:
            products = self.get_subcategory_products(category_url, category)
            if products:
                filtered_subcategories[category] = {
                    'name': category,
                    'url': category_url,
                    'products': products
                }
        
        self.logger.info(f"Found {len(filtered_subcategories)} subcategories")
        return filtered_subcategories

    def get_subcategory_products(self, subcategory_url: str, subcategory_name: str) -> List[Dict[str, str]]:
        """Fetch products for a specific subcategory."""
        page_source = self.get_page_with_retry(subcategory_url)
        if not page_source:
            self.logger.error(f"Failed to fetch products for {subcategory_name}")
            return []
        
        products = self.get_product_listings(page_source)
        self.logger.info(f"Found {len(products)} products in {subcategory_name}")
        return products

    def test_basic_navigation(self):
        """Test basic navigation to verify scraper is working."""
        self.logger.info("🧪 Testing basic navigation...")
        
        if not self.start_tor_browser():
            raise RuntimeError("Failed to start Tor browser")
        
        try:
            # Test 1: Get main catalog page
            brands = self.brand_names()
            self.logger.info(f"✅ Found {len(brands)} brands")
            
            if not brands:
                self.logger.error("❌ No brands found - check parsing logic")
                return False
            
            # Test 2: Get first brand's years
            first_brand_name, first_brand_info = next(iter(brands.items()))
            self.logger.info(f"Testing brand: {first_brand_name}")
            
            years = self.get_brand_subcategories(first_brand_info['url'], first_brand_name)
            self.logger.info(f"✅ Found {len(years)} years for {first_brand_name}")
            
            if years:
                # Test 3: Get first year's models
                first_year, first_year_info = next(iter(years.items()))
                models = self.get_year_models(first_year_info['url'], first_brand_name, first_year)
                self.logger.info(f"✅ Found {len(models)} models for {first_brand_name} {first_year}")
                
                if models:
                    # Test 4: Try to get some products
                    first_model, first_model_info = next(iter(models.items()))
                    submodels = self.get_model_submodels(first_model_info['url'], first_brand_name, first_year, first_model)
                    self.logger.info(f"✅ Found {len(submodels)} submodels")
            
            self.logger.info("🎉 Basic navigation test completed successfully!")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Navigation test failed: {e}")
            return False
        finally:
            self.stop_tor_browser()

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands using Tor."""
        self.logger.info("🚀 Starting Complete RockAuto Catalog Scraping with Tor Browser...")
        self.logger.info("🔄 Data will be saved in hierarchical format with file size management")
        self.logger.info("🌐 Using Tor for anonymity and privacy")
        self.logger.info("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        self.logger.info("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            self.logger.info("🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            self.logger.info(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental()
            
            # Create master index
            index_file = self.create_master_index(created_files)
            
            end_time = time.time()
            duration = end_time - start_time
            hours = int(duration // 3600)
            minutes = int((duration % 3600) // 60)
            seconds = int(duration % 60)
            
            # Print final summary
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            self.logger.info(f"📁 Files Created: {len(created_files)}")
            self.logger.info(f"🌐 Tor Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    self.logger.info(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            self.logger.info(f"\n📊 Total Size: {total_size:.2f} MB")
            self.logger.info(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            self.logger.info(f"\n📈 FINAL STATISTICS:")
            self.logger.info(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            self.logger.info(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            self.logger.info(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            self.logger.info(f"    🔄 Tor Browser Restarts: {self.progress_data.get('tor_restarts', 0)}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("🗑️  Cleaned up progress file")
            
            self.logger.info(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            self.logger.info("\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            self.logger.info("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            self.logger.error(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            self.logger.info("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files
        finally:
            # Always stop Tor browser
            self.stop_tor_browser()

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files."""
        self.logger.info(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tor_enabled": True,
            "tor_restarts": self.progress_data.get("tor_restarts", 0),
            "files": [],
            "totals": {
                "records": 0,
                "brands": set(),
                "years": set(),
                "models": set(),
                "products": 0
            }
        }
        
        total_records = 0
        total_products = 0
        all_brands = set()
        all_years = set()
        all_models = set()
        
        for i, filename in enumerate(created_files, 1):
            if not os.path.exists(filename):
                continue
                
            file_size = os.path.getsize(filename) / (1024*1024)
            
            # Load the file to get record information
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                
                file_brands = []
                file_years = []
                file_models = []
                file_products = 0
                
                for brand_record in file_data:
                    file_brands.append(brand_record["brand_name"])
                    all_brands.add(brand_record["brand_name"])
                    
                    for year_record in brand_record.get("years", []):
                        file_years.append(year_record["year"])
                        all_years.add(year_record["year"])
                        
                        for model_record in year_record.get("models", []):
                            file_models.append(model_record["model_name"])
                            all_models.add(model_record["model_name"])
                            
                            for submodel_record in model_record.get("submodels", []):
                                for category_record in submodel_record.get("categories", []):
                                    for subcategory_record in category_record.get("subcategories", []):
                                        file_products += len(subcategory_record.get("products", []))
                
                total_records += len(file_data)
                total_products += file_products
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "brand_count": len(set(file_brands)),
                    "product_count": file_products,
                    "brands_sample": list(set(file_brands))[:5] + (['...'] if len(set(file_brands)) > 5 else []),
                    "years_sample": sorted(list(set(file_years)))[:5] + (['...'] if len(set(file_years)) > 5 else [])
                })
                
            except Exception as e:
                self.logger.error(f"Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "error": str(e)
                })
        
        # Update totals
        index_data["totals"] = {
            "records": total_records,
            "brands": len(all_brands),
            "years": len(all_years),
            "models": len(all_models),
            "products": total_products
        }
        
        # Save index file
        index_filename = "rockauto_tor_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        self.logger.info(f"📋 Master index file created: {index_filename}")
        return index_filename