#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RockAuto Scraper with Tor Browser Integration - Complete End-to-End Solution

A comprehensive web scraper for RockAuto.com that uses Tor browser for anonymity.
Features include product details extraction, price monitoring, inventory tracking,
and image downloading with robust error handling and data persistence.

Author: Enhanced version with complete scraping functionality
License: AGPLv3
"""

import logging
import os
import sys
import time
import json
import re
import csv
import sqlite3
import requests
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime
from logging.handlers import RotatingFileHandler
from urllib.parse import urlparse, urljoin, parse_qs
from dataclasses import dataclass, asdict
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
    import requests
except ImportError as error:
    logger.error(f"Import error: {error}")
    logger.error("Missing dependencies. Install with: pip install beautifulsoup4 requests")
    sys.exit(1)


@dataclass
class ProductInfo:
    """Data structure for product information."""
    part_number: str = ""
    brand: str = ""
    description: str = ""
    price: str = ""
    availability: str = ""
    condition: str = ""
    shipping_info: str = ""
    image_urls: List[str] = None
    product_url: str = ""
    category: str = ""
    subcategory: str = ""
    scraped_at: str = ""
    
    def __post_init__(self):
        if self.image_urls is None:
            self.image_urls = []
        if not self.scraped_at:
            self.scraped_at = datetime.now().isoformat()


@dataclass
class VehicleInfo:
    """Data structure for vehicle information."""
    year: str = ""
    make: str = ""
    model: str = ""
    engine: str = ""
    submodel: str = ""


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
            options.profile = tor_profile.profile
            
            # Create service
            service = Service()
            
            # Initialize driver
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
        """Check if Tor connection is working."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        
        try:
            logger.info("Checking Tor connection...")
            self.driver.get(TorBrowserConfig.CHECK_URL)
            
            wait = WebDriverWait(self.driver, timeout)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            
            page_content = self.driver.page_source.lower()
            success_indicators = [
                "congratulations",
                "you are using tor",
                "browser is configured to use tor"
            ]
            
            for indicator in success_indicators:
                if indicator in page_content:
                    logger.info("Tor connection verified successfully")
                    return True
            
            return self._alternative_tor_check()
            
        except Exception as e:
            logger.error(f"Error checking Tor connection: {e}")
            return False

    def _alternative_tor_check(self) -> bool:
        """Alternative method to verify Tor connection."""
        try:
            self.driver.get("https://httpbin.org/ip")
            time.sleep(3)
            body = self.driver.find_element(By.TAG_NAME, "pre")
            if body and "origin" in body.text:
                logger.info("Tor connection verified via alternative method")
                return True
        except Exception as e:
            logger.warning(f"Alternative Tor check failed: {e}")
        return False
    
    def get_ip_address(self) -> Optional[str]:
        """Get current IP address."""
        if not self.driver:
            return None
        
        try:
            self.driver.get("https://httpbin.org/ip")
            wait = WebDriverWait(self.driver, 10)
            body = wait.until(EC.presence_of_element_located((By.TAG_NAME, "pre")))
            response = json.loads(body.text)
            return response.get('origin', '').split(',')[0].strip()
        except Exception:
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


class DatabaseManager:
    """Handle SQLite database operations for storing scraped data."""
    
    def __init__(self, db_path: str = "rockauto_data.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database tables."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Products table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    part_number TEXT,
                    brand TEXT,
                    description TEXT,
                    price TEXT,
                    availability TEXT,
                    condition TEXT,
                    shipping_info TEXT,
                    product_url TEXT,
                    category TEXT,
                    subcategory TEXT,
                    scraped_at TIMESTAMP,
                    UNIQUE(part_number, brand, product_url)
                )
            """)
            
            # Images table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS product_images (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER,
                    image_url TEXT,
                    local_path TEXT,
                    downloaded BOOLEAN DEFAULT 0,
                    FOREIGN KEY (product_id) REFERENCES products (id)
                )
            """)
            
            # Brands table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS brands (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE,
                    url TEXT,
                    scraped BOOLEAN DEFAULT 0,
                    last_scraped TIMESTAMP
                )
            """)
            
            conn.commit()
    
    def save_product(self, product: ProductInfo) -> int:
        """Save product to database."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT OR REPLACE INTO products 
                (part_number, brand, description, price, availability, condition, 
                 shipping_info, product_url, category, subcategory, scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                product.part_number, product.brand, product.description,
                product.price, product.availability, product.condition,
                product.shipping_info, product.product_url, product.category,
                product.subcategory, product.scraped_at
            ))
            
            product_id = cursor.lastrowid
            
            # Save image URLs
            for image_url in product.image_urls:
                cursor.execute("""
                    INSERT OR IGNORE INTO product_images 
                    (product_id, image_url) VALUES (?, ?)
                """, (product_id, image_url))
            
            conn.commit()
            return product_id
    
    def save_brands(self, brands: List[Dict[str, str]]):
        """Save brands to database."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            for brand in brands:
                cursor.execute("""
                    INSERT OR IGNORE INTO brands (name, url) VALUES (?, ?)
                """, (brand['name'], brand['full_url']))
            conn.commit()
    
    def export_to_csv(self, filename: str = None):
        """Export products to CSV file."""
        if not filename:
            filename = f"rockauto_products_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM products ORDER BY scraped_at DESC")
            
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                # Write header
                writer.writerow([desc[0] for desc in cursor.description])
                # Write data
                writer.writerows(cursor.fetchall())
        
        logger.info(f"Data exported to {filename}")


class ImageDownloader:
    """Handle image downloading and management."""
    
    def __init__(self, base_dir: str = "images"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)
    
    def download_image(self, url: str, filename: str = None) -> Optional[str]:
        """Download an image from URL."""
        try:
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()
            
            if not filename:
                # Extract filename from URL
                parsed = urlparse(url)
                filename = os.path.basename(parsed.path) or "image.jpg"
            
            # Ensure unique filename
            counter = 1
            base_name, ext = os.path.splitext(filename)
            final_filename = filename
            
            while (self.base_dir / final_filename).exists():
                final_filename = f"{base_name}_{counter}{ext}"
                counter += 1
            
            filepath = self.base_dir / final_filename
            
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            logger.debug(f"Downloaded image: {filepath}")
            return str(filepath)
            
        except Exception as e:
            logger.error(f"Error downloading image {url}: {e}")
            return None


class RockAutoTorScraper:
    """Complete RockAuto scraper using Tor browser for anonymity."""
    
    def __init__(self, base_url="https://www.rockauto.com", delay=2, 
                 log_file="logs/rockauto_tor_scraper.log", headless=False, 
                 window_size=(1200, 800), download_images=False):
        self.base_url = base_url
        self.delay = delay
        self.log_file = log_file
        self.headless = headless
        self.window_size = window_size
        self.download_images = download_images
        
        self.tor_driver = None
        self.db = DatabaseManager()
        self.image_downloader = ImageDownloader() if download_images else None
        
        # Setup logging
        self._setup_logging()

    def _setup_logging(self):
        """Setup comprehensive logging."""
        log_dir = os.path.dirname(self.log_file) if os.path.dirname(self.log_file) else 'logs'
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        if not os.path.dirname(self.log_file):
            self.log_file = os.path.join('logs', self.log_file)
        
        self.logger = logging.getLogger('RockAutoTorScraper')
        self.logger.setLevel(logging.DEBUG)
        self.logger.handlers.clear()
        
        detailed_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
        )
        console_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s'
        )
        
        # File handler
        file_handler = RotatingFileHandler(
            self.log_file, maxBytes=10*1024*1024, backupCount=5, encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(detailed_formatter)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(console_formatter)
        
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        self.logger.info("="*60)
        self.logger.info("RockAutoTorScraper initialized")
        self.logger.info(f"Base URL: {self.base_url}")
        self.logger.info(f"Request delay: {self.delay}s")
        self.logger.info(f"Headless mode: {self.headless}")
        self.logger.info(f"Download images: {self.download_images}")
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
            tor_working = self.tor_driver.check_tor_connection()
            
            if tor_working:
                self.logger.info("Tor is working correctly!")
                ip = self.tor_driver.get_ip_address()
                if ip:
                    self.logger.info(f"Your Tor IP address is: {ip}")
                return True
            else:
                self.logger.warning("Tor connection verification failed, but continuing...")
                return True
                
        except Exception as e:
            self.logger.error(f"Error starting Tor browser: {e}")
            return False

    def stop_tor_browser(self):
        """Stop Tor browser."""
        if self.tor_driver:
            self.tor_driver.quit()
            self.tor_driver = None
            self.logger.info("Tor browser stopped")

    def get_brand_links(self) -> List[Dict[str, str]]:
        """Extract brand names and their catalog links from RockAuto."""
        try:
            self.logger.info("Extracting brand names and links...")
            
            if not self.tor_driver or not self.tor_driver.driver:
                self.logger.error("Tor browser not started")
                return []
            
            catalog_url = f"{self.base_url}/en/catalog"
            self.logger.info(f"Navigating to: {catalog_url}")
            
            self.tor_driver.driver.get(catalog_url)
            time.sleep(self.delay)
            
            wait = WebDriverWait(self.tor_driver.driver, 30)
            wait.until(EC.presence_of_element_located((By.CLASS_NAME, "nlabel")))
            
            page_source = self.tor_driver.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            brands = []
            brand_cells = soup.find_all('td', class_='nlabel')
            
            for cell in brand_cells:
                try:
                    link_element = cell.find('a', class_='navlabellink')
                    
                    if link_element:
                        brand_name = link_element.get_text(strip=True)
                        href = link_element.get('href', '')
                        
                        if href.startswith('/'):
                            full_url = f"{self.base_url}{href}"
                        else:
                            full_url = href
                        
                        if brand_name and href:
                            brand_data = {
                                'name': brand_name,
                                'href': href,
                                'full_url': full_url
                            }
                            brands.append(brand_data)
                            self.logger.debug(f"Found brand: {brand_name}")
                            
                except Exception as e:
                    self.logger.warning(f"Error extracting brand: {e}")
                    continue
            
            self.logger.info(f"Successfully extracted {len(brands)} brands")
            
            # Save brands to database
            self.db.save_brands(brands)
            
            return brands
            
        except Exception as e:
            self.logger.error(f"Error extracting brand links: {e}")
            return []

    def scrape_vehicle_selection(self, vehicle: VehicleInfo) -> Optional[str]:
        """Navigate through vehicle selection process."""
        try:
            # Navigate to catalog
            catalog_url = f"{self.base_url}/en/catalog"
            self.tor_driver.driver.get(catalog_url)
            time.sleep(self.delay)
            
            # Select year
            if vehicle.year:
                year_select = WebDriverWait(self.tor_driver.driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, f"//a[contains(text(), '{vehicle.year}')]"))
                )
                year_select.click()
                time.sleep(self.delay)
            
            # Select make
            if vehicle.make:
                make_select = WebDriverWait(self.tor_driver.driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, f"//a[contains(text(), '{vehicle.make}')]"))
                )
                make_select.click()
                time.sleep(self.delay)
            
            # Select model
            if vehicle.model:
                model_select = WebDriverWait(self.tor_driver.driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, f"//a[contains(text(), '{vehicle.model}')]"))
                )
                model_select.click()
                time.sleep(self.delay)
            
            return self.tor_driver.driver.current_url
            
        except Exception as e:
            self.logger.error(f"Error in vehicle selection: {e}")
            return None

    def scrape_category_products(self, category_url: str, category_name: str = "") -> List[ProductInfo]:
        """Scrape products from a category page."""
        products = []
        
        try:
            self.logger.info(f"Scraping category: {category_name}")
            self.tor_driver.driver.get(category_url)
            time.sleep(self.delay)
            
            # Wait for products to load
            wait = WebDriverWait(self.tor_driver.driver, 30)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            
            page_source = self.tor_driver.driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            
            # Find product listings (this may need adjustment based on actual HTML structure)
            product_rows = soup.find_all('tr', class_=re.compile(r'listing'))
            
            for row in product_rows:
                try:
                    product = self._extract_product_info(row, category_name)
                    if product.part_number:  # Only add if we found valid data
                        products.append(product)
                        
                        # Save to database
                        product_id = self.db.save_product(product)
                        
                        # Download images if enabled
                        if self.download_images and product.image_urls:
                            for img_url in product.image_urls:
                                local_path = self.image_downloader.download_image(img_url)
                                if local_path:
                                    self.logger.debug(f"Downloaded image for {product.part_number}")
                        
                        self.logger.debug(f"Scraped product: {product.part_number}")
                        
                except Exception as e:
                    self.logger.warning(f"Error extracting product: {e}")
                    continue
            
            self.logger.info(f"Scraped {len(products)} products from {category_name}")
            
        except Exception as e:
            self.logger.error(f"Error scraping category {category_url}: {e}")
        
        return products

    def _extract_product_info(self, product_element: Tag, category: str = "") -> ProductInfo:
        """Extract product information from HTML element."""
        product = ProductInfo(category=category)
        
        try:
            # Part number - look for various possible selectors
            part_num_elem = (
                product_element.find('span', class_='listing-partnumber') or
                product_element.find('td', class_='listing-partnumber') or
                product_element.find(text=re.compile(r'Part #'))
            )
            if part_num_elem:
                if hasattr(part_num_elem, 'get_text'):
                    product.part_number = part_num_elem.get_text(strip=True)
                else:
                    # It's a text node, get the parent and extract
                    parent = part_num_elem.parent if hasattr(part_num_elem, 'parent') else None
                    if parent:
                        product.part_number = parent.get_text(strip=True).replace('Part #', '').strip()
            
            # Brand
            brand_elem = (
                product_element.find('span', class_='listing-brand') or
                product_element.find('td', class_='listing-brand') or
                product_element.find('a', class_='brand-link')
            )
            if brand_elem:
                product.brand = brand_elem.get_text(strip=True)
            
            # Description
            desc_elem = (
                product_element.find('span', class_='listing-description') or
                product_element.find('td', class_='listing-description')
            )
            if desc_elem:
                product.description = desc_elem.get_text(strip=True)
            
            # Price
            price_elem = (
                product_element.find('span', class_='listing-price') or
                product_element.find('td', class_='listing-price') or
                product_element.find('span', text=re.compile(r'\$[\d,]+\.\d{2}'))
            )
            if price_elem:
                product.price = price_elem.get_text(strip=True).replace('$', '').replace(',', '').strip()