#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Main Scraper with Tor Browser Integration

A web scraper that uses Tor Browser for anonymized data extraction.
Updated to integrate Tor Browser functionality for enhanced privacy.

Author: Updated version
License: AGPLv3
"""

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import pandas as pd
import psycopg2
import random
import logging
from typing import Optional, Dict, Any, List
import os
import sys
import re
from selenium import webdriver
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.firefox_binary import FirefoxBinary
from selenium.webdriver.common.desired_capabilities import DesiredCapabilities
from selenium.common.exceptions import (
    WebDriverException, 
    TimeoutException,
    NoSuchElementException
)

# Configure logging
logging.basicConfig(
    filename='existing_organizations.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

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

    def get(self, url: str):
        """Navigate to a URL - compatibility method for existing scraping code."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        
        try:
            self.driver.get(url)
            # Wait for page to load
            WebDriverWait(self.driver, 10).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
        except Exception as e:
            logger.error(f"Error navigating to {url}: {e}")
            raise

    def find_element(self, by, value):
        """Find element - compatibility method."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        return self.driver.find_element(by, value)

    def find_elements(self, by, value):
        """Find elements - compatibility method."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        return self.driver.find_elements(by, value)

    def execute_script(self, script, *args):
        """Execute JavaScript - compatibility method."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        return self.driver.execute_script(script, *args)

    @property
    def page_source(self):
        """Get page source - compatibility property."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        return self.driver.page_source

    @property
    def title(self):
        """Get page title - compatibility property."""
        if not self.driver:
            raise RuntimeError("Driver not started. Call start() first.")
        return self.driver.title
    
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


def extract_clean_text(element, driver):
    """
    Extract text from an element while properly handling aria-hidden spans.
    Returns the accessible text that screen readers would see.
    """
    try:
        # Check if the element has a tooltip/aria-label first
        aria_label = element.get_attribute('aria-label')

        if aria_label:
            # If aria-label exists, extract the main text from it (before "Tooltip:")
            if "Tooltip:" in aria_label:
                return aria_label.split("Tooltip:")[0].strip().rstrip('.')
            return aria_label.strip()

        # If no aria-label, get all text but exclude aria-hidden spans
        driver.execute_script("""
            var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
            for (var i = 0; i < ariaHiddenElements.length; i++) {
                ariaHiddenElements[i].style.display = 'none';
            }
        """, element)

        text = element.text.strip()

        # Restore the hidden elements
        driver.execute_script("""
            var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
            for (var i = 0; i < ariaHiddenElements.length; i++) {
                ariaHiddenElements[i].style.display = '';
            }
        """, element)

        return text

    except Exception as e:
        print(f"Error extracting text: {e}")
        return element.text.strip()
    
def extract_buying_options_and_pricing(driver):
    """
    Extract comprehensive buying options including stock and pricing tiers
    """
    buying_info = {
        'stock_info': {},
        'pricing_tiers': [],
        'other_options': {}
    }
    
    try:
        # Extract stock information from ul list
        stock_elements = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues")]//li')
        
        for li in stock_elements:
            text = li.text.strip()
            if "In stock:" in text:
                try:
                    strong_element = li.find_element(By.TAG_NAME, 'strong')
                    buying_info['stock_info']['in_stock'] = strong_element.text.strip()
                except Exception as e:
                    print("In-stock <strong> element not found.", e)
                    buying_info['stock_info']['in_stock'] = None
            elif "Price:" in text:
                try:
                    strong_element = li.find_element(By.TAG_NAME, 'strong')
                    buying_info['stock_info']['mobile_price'] = strong_element.text.strip()
                except Exception as e:
                    print("Price <strong> element not found.", e)
                    buying_info['stock_info']['mobile_price'] = None
                
    except Exception as e:
        print(f"Could not extract stock information: {e}")
    
    try:
        # Extract pricing tiers from ordered list
        price_tier_buttons = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//button')
        
        for button in price_tier_buttons:
            try:
                quantity_text = price_text = quantity_aria = price_aria = None

                try:
                    quantity_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                    quantity_text = quantity_span.text.strip()
                    quantity_aria = quantity_span.get_attribute('aria-label') or quantity_text
                except Exception as e:
                    print("Quantity span not found in pricing tier button.")

                try:
                    price_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')
                    price_text = price_span.text.strip()
                    price_aria = price_span.get_attribute('aria-label') or price_text
                except Exception as e:
                    print("Price span not found in pricing tier button.")

                tier_info = {
                    'quantity': quantity_text,
                    'price': price_text,
                    'quantity_description': quantity_aria,
                    'price_description': price_aria
                }

                buying_info['pricing_tiers'].append(tier_info)

            except Exception as e:
                print(f"Error processing individual price tier: {e}")
                continue
        
        if buying_info['pricing_tiers']:
            print("\nPricing Tiers:")
            for tier in buying_info['pricing_tiers']:
                print(f"  Quantity: {tier['quantity']} | Price: {tier['price']}")
                if tier['quantity_description'] != tier['quantity']:
                    print(f"    Full Quantity Description: {tier['quantity_description']}")
                if tier['price_description'] != tier['price']:
                    print(f"    Full Price Description: {tier['price_description']}")
        
    except Exception as e:
        print(f"Could not extract pricing tiers: {e}")
    
    try:
        # Extract other buying options from dl elements (if any)
        buying_options_elements = driver.find_elements(By.XPATH, '//dl[contains(@class, "BuyingOptions-labeledValues")]')
        
        for element in buying_options_elements:
            dt_elements = element.find_elements(By.TAG_NAME, 'dt')
            dd_elements = element.find_elements(By.TAG_NAME, 'dd')
            
            for dt, dd in zip(dt_elements, dd_elements):
                try:
                    label = dt.text.strip().replace(":", "")
                    value = dd.text.strip()
                    if label and value:
                        buying_info['other_options'][label] = value
                except Exception as e:
                    print(f"Error extracting dt/dd pair: {e}")
                    continue

        if buying_info['other_options']:
            # print("\nOther Buying Options:")
            for key, value in buying_info['other_options'].items():
                print(f"  {key}: {value}")
                
    except Exception as e:
        print(f"Could not extract other buying options: {e}")
    
    return buying_info


def extract_specifications_properly(driver, specs_table):
    """
    Extract technical specifications with proper handling of aria-hidden elements
    """
    technical_specs = {}
    try:
        rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')
    except Exception as e:
        print(f"Could not find specification rows: {e}")
        return technical_specs
    
    for row in rows:
        try:
            try:
                cells = row.find_elements(By.TAG_NAME, 'td')
            except Exception as e:
                print("Row has no <td> elements.", e)
                continue

            if len(cells) >= 2:
                # --- Extract key ---
                key = None
                try:
                    key_cell = cells[0]
                    key = extract_clean_text(key_cell, driver)
                except Exception as e:
                    print(f"Could not extract key cell text: {e}")
                    key = None

                # --- Extract value ---
                value = None
                try:
                    value_cell = cells[1]
                    try:
                        strong_elements = value_cell.find_elements(By.TAG_NAME, 'strong')
                        if strong_elements:
                            value = strong_elements[0].text.strip()
                        else:
                            value = extract_clean_text(value_cell, driver)

                    except Exception as e:
                        print("No <strong> element in value cell.", e)
                        value = extract_clean_text(value_cell, driver)

                except Exception as e:
                    print(f"Could not extract value cell text: {e}")
                    value = None

                if key and value:
                    technical_specs[key] = value
                else:
                    print("Key not found, skipping entry.")

            else:
                print("Row does not contain at least two <td> elements.")

        except Exception as e:
            print(f"Error processing specification row: {e}")
            continue

    return technical_specs

def json_data_structure():
    data = {
        "product": [
            {   
                "id": "",
                "url": "",
                "location": [],
                "company_name": "",
                "part_number": "",
                "product_name": "",
                "product_description": "",
                "image_links": [],
                "country_of_origin": [],
                "minimum_order_quantity": "",
                "minimum_order_quantity_total_price": "",
                "total_stock": "",

                "shipper_details": [],
                "product_technical_specifications": {

                },
            }
        ]
    }
    return data


def connect_to_db():
    """
    Establishes a connection to the PostgreSQL database.
    Replace the placeholder values with your actual database credentials.
    These details can be found in your pgAdmin4 server settings.
    """
    try:
        conn = psycopg2.connect(
            dbname="TestDatabase",  # The name of your database
            user="postgres",          # Your PostgreSQL username
            password="12345678",      # Your PostgreSQL password
            host="localhost",              # Or the IP address of your server
            port="5432"                    # The default port for PostgreSQL
        )
        print("Database connection successful.")
        return conn
    except psycopg2.OperationalError as e:
        print(f"Could not connect to the database: {e}")
        return None

def insert_single_product(conn, product):
    if not conn:
        return

    insert_query = """
        INSERT INTO product_data (
            url, location, company_name, part_name, product_name, product_description,
            image_links, country_of_origin, minimum_order_quantity,
            minimum_order_quantity_total_price, total_stock, shipper_details,
            product_technical_specifications
        ) VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s,
            %s
        )
        ON CONFLICT (url) DO UPDATE SET
        location = EXCLUDED.location,
        company_name = EXCLUDED.company_name,
        part_name = EXCLUDED.part_name,
        product_name = EXCLUDED.product_name,
        product_description = EXCLUDED.product_description,
        image_links = EXCLUDED.image_links,
        country_of_origin = EXCLUDED.country_of_origin,
        minimum_order_quantity = EXCLUDED.minimum_order_quantity,
        minimum_order_quantity_total_price = EXCLUDED.minimum_order_quantity_total_price,
        total_stock = EXCLUDED.total_stock,
        shipper_details = EXCLUDED.shipper_details,
        product_technical_specifications = EXCLUDED.product_technical_specifications;
    """

    try:
        with conn.cursor() as cur:
            cur.execute(insert_query, (
                product.get("url"),
                product.get("location"),
                product.get("company_name"),
                product.get("part_number"),
                product.get("product_name"),
                product.get("product_description"),
                product.get("image_links"),
                product.get("country_of_origin"),

                # ✅ Extract only the numeric part of 'Minimum 1'
                int(''.join(filter(str.isdigit, product.get("minimum_order_quantity", ""))) or 0),

                product.get("minimum_order_quantity_total_price").replace('$', '') if product.get("minimum_order_quantity_total_price") else None,

                # ✅ Clean up total_stock as it contains comma
                int(product.get("total_stock").replace(",", "") if product.get("total_stock") else 0),

                json.dumps(product.get("shipper_details", [])),
                json.dumps(product.get("product_technical_specifications"))
            ))
            conn.commit()
            print("Product inserted successfully.")
    except psycopg2.Error as e:
        logging.info(f"Error inserting product: {e}")
        conn.rollback()

def create_table(conn):
    """
    Creates a new table named 'employees' if it does not already exist.
    """
    if not conn:
        return

    # A cursor is used to perform database operations in Python
    with conn.cursor() as cur:
        try:
            # SQL command to create a table
            create_table_query = """
            CREATE TABLE IF NOT EXISTS product_data (
                id SERIAL PRIMARY KEY,
                url TEXT UNIQUE,
                location TEXT[],
                company_name TEXT,
                part_name TEXT,
                product_name TEXT,
                product_description TEXT,
                image_links TEXT[],
                country_of_origin TEXT[],
                minimum_order_quantity INTEGER,
                minimum_order_quantity_total_price NUMERIC,
                total_stock INTEGER,
                shipper_details JSONB,
                product_technical_specifications JSONB
            );
            """
            cur.execute(create_table_query)
            # Commit the transaction to make the changes permanent
            conn.commit()
            print("Table 'employees' created successfully or already exists.")
        except psycopg2.Error as e:
            logging.info(f"Error creating table: {e}")
            # Rollback the transaction in case of an error
            conn.rollback()

def extract_images_urls(driver):
    all_images = []
    try:
        WebDriverWait(driver, 2).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@id, 'swiper-wrapper')]"))
        )
        # Find all image slides using XPath
        image_slides = driver.find_elements(By.XPATH, "//div[contains(@id, 'swiper-wrapper')]//li[contains(@class, 'Image-Slide')]")

        if not image_slides:
            logging.info("No Image Slides Found")
            raise ValueError("No image slides found")

        for slide in image_slides:
            try:
                anchor = slide.find_element(By.XPATH, ".//a[contains(@class, 'Product-Summary-ImageCarousel-slide')]")
                data_large = anchor.get_attribute('data-large')
                data_image = anchor.get_attribute('data-image')
                img_element = slide.find_element(By.XPATH, ".//img")
                img_src = img_element.get_attribute('src')
                img_alt = img_element.get_attribute('alt')

                final_image_url = data_large or img_src or data_image

                if final_image_url and final_image_url.startswith('//'):
                    final_image_url = f'https:{final_image_url}'

                if final_image_url:
                    image_info = {
                        'image_url': final_image_url,
                        'alt_text': img_alt,
                        'data_large': data_large,
                        'data_image': data_image,
                        'src': img_src
                    }
                    all_images.append(image_info['image_url'])
                    # print(f"Found image: {img_alt} - {final_image_url}")
            except Exception as e:
                logging.info(f"Error processing slide: {e}")
                continue
    except Exception as e:
        logging.info("Single image present, so getting error for multi image component")
        image_element = WebDriverWait(driver, 2).until(
            EC.presence_of_element_located((By.XPATH, '//img[@class="Product-Summary-Image"]'))
        )
        
        image_url = (
            image_element.get_attribute('data-large') or
            image_element.get_attribute('src') or
            image_element.get_attribute('data-image')
        )
        if image_url.startswith('//'):
            image_url = f'https:{image_url}'

        all_images.append(image_url)

    return all_images


def extract_shipper_details(driver):
    all_shipping_details = []

    try:
        option_containers = driver.find_elements(By.XPATH, '//ul[@class="BuyingOptions-list ng-star-inserted"]//li[contains(@class, "BuyingOptions-option")]')
    except Exception as e:
        print(f"Could not find option containers: {e}")
        return all_shipping_details

    for container in option_containers:
        option_data = {}

        # --- Option name ---
        try:
            option_data['name'] = container.find_element(By.XPATH, './/label[contains(@class, "BuyingOptions-checkboxLabel")]').text.strip()
        except Exception as e:
            print("Option name label not found.")
            option_data['name'] = None

        # --- Service fee ---
        try:
            service_fee = container.find_element(By.XPATH, './/div[contains(@class, "BuyingOptions-reelFee")]//span[contains(@class, "BuyingOptions-reelFeeAmount")]')
            option_data['service_fee'] = service_fee.text.strip()
        except Exception as e:
            logging.info(f"Service fee element not found: {e}")
            option_data['service_fee'] = None

        # --- Shipping information ---
        try:
            shipping_info = container.find_element(By.XPATH, './/p[contains(@class, "BuyingOptions-shipsTitle")]')
            option_data['shipping'] = shipping_info.text.strip()
        except Exception as e:
            logging.info(f"Shipping information not found: {e}")
            option_data['shipping'] = None

        # --- Stock information ---
        try:
            stock_text = container.find_element(By.XPATH, './/ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong').text.strip()
            if "parts" in stock_text.lower():
                option_data['stock'] = stock_text.split(" ")[0]

        except Exception as e:
            print("Stock information not found.", e)
            option_data['stock'] = None

        # --- Specifications (definition list) ---
        specs = {}
        try:
            dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
            for dt in dt_elements:
                try:
                    label = dt.text.strip().replace(":", "")
                    value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                    label = label.replace(" ", "_").lower()
                    specs[label] = value
                except Exception as e:
                    print(f"No matching <dd> found for specification label: ", e)
                    continue
        except Exception as e:
            print(f"Error extracting specifications: {e}")

        option_data['specifications'] = specs

        # --- Price tiers ---
        tiers = []
        try:
            tier_buttons = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//button')
            for button in tier_buttons:
                try:
                    qty = button.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                    price = button.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                    tiers.append({'quantity': qty, 'price': price})
                except Exception as e:
                    print("One or more elements (quantity/price) missing in a price tier button.", e)
                    continue
        except Exception as e:
            print(f"Error extracting price tiers: {e}")
        option_data['price_tiers'] = tiers

        all_shipping_details.append(option_data)

    return all_shipping_details

def extract_technical_details(driver):
    data = {}

    try:
        specs_table = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((
                By.XPATH,
                '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'
            ))
        )
    except TimeoutException:
        logging.info("Specifications table not found within timeout.")
        return data
    except Exception as e:
        logging.info(f"Unexpected error locating specifications table: {e}")
        return data

    # Extract the base technical specifications
    try:
        technical_specs = extract_specifications_properly(driver, specs_table)
        for key, value in technical_specs.items():
            normalized_key = key.replace(" ", "_").lower()
            data[normalized_key] = value
    except Exception as e:
        logging.info(f"Error extracting base specifications: {e}")

    # Extract tooltip-based specs
    try:
        tooltip_elements = specs_table.find_elements(By.XPATH, './/span[@role="tooltip"]')
    except Exception as e:
        logging.info(f"Error finding tooltip elements: {e}")
        tooltip_elements = []

    for tooltip_element in tooltip_elements:
        spec_name = None  # Initialize to handle fallback in except
        try:
            aria_label = tooltip_element.get_attribute('aria-label')
            if aria_label and "Tooltip:" in aria_label:
                parts = aria_label.split("Tooltip:")
                spec_name = parts[0].strip().rstrip('.')
                spec_description = parts[1].strip()

                # Try to get the corresponding row and value
                try:
                    row = tooltip_element.find_element(By.XPATH, './ancestor::tr')
                    value_cell = row.find_element(By.XPATH, './td[2]')
                except Exception as e:
                    logging.info(f"Row or value cell not found for tooltip '{e}'.")
                    data[spec_name.replace(" ", "_").lower()] = None
                    continue

                try:
                    strong_element = value_cell.find_element(By.TAG_NAME, 'strong')
                    spec_value = strong_element.text.strip()
                except Exception as e:
                    logging.info(f"Hiddent element technical specification: {e}")
                    spec_value = None

                normalized_key = spec_name.replace(" ", "_").lower()
                data[normalized_key] = spec_value

        except Exception as e:
            logging.info(f"Error processing tooltip element : {e}")
            if spec_name:
                data[spec_name.replace(" ", "_").lower()] = ""

    return data

def fetch_products_to_scrape(conn):
    comp_name = ['Aeroflex', 'Aiconics', 'Aker Technology', 'Aker Technology']
    query = """
        SELECT id, product_url
        FROM company_products_link
        WHERE flag = FALSE
        AND company_name = Any(%s);
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (comp_name,))  # Pass list as a tuple for %s
            return cur.fetchall()  # list of (id, product_url)
    except Exception as e:
        logging.info(f"Error fetching products from company_products_link: {e}")
        return []


def update_product_row(conn, product_id, scraped_data, success=True):
    if not success:
        return
    query = """
        UPDATE company_products_link
        SET flag = %s
        WHERE id = %s;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (
                success,
                product_id
            ))
            conn.commit()
            print(f"✅ Updated product ID {product_id}")
    except Exception as e:
        logging.info(f"❌ Update failed for ID {product_id}: {e}")
        conn.rollback()

def check_stock_availability(driver):
    """
    Check if the product has stock available or not
    Returns: True if stock available, False if no stock
    """
    try:
        no_stock_element = driver.find_elements(By.XPATH, '//h2[contains(@class, "BuyingOptions-title") and contains(text(), "No Stock Available")]')
        if no_stock_element:
            print("No Stock Available detected")
            return False
        else:
            logging.info(f"No stock element no present: {no_stock_element}")
        
        # Check for stock information in the normal flow
        stock_elements = driver.find_elements(By.XPATH, '//li[contains(text(), "In stock:")]')
        if stock_elements:
            print("Stock Available detected")
            return True
        else:
            logging.info(f"Stock Element not presented: {stock_elements}")
        
        # Default to assuming stock is available if we can't determine
        return True
        
    except Exception as e:
        logging.info(f"Error checking stock availability: {e}")
        return True

def extract_no_stock_data(driver):
    """
    Extract data when product has no stock available
    """
    no_stock_info = {
        'stock_info': {
            'in_stock': '0',
            'mobile_price': 'Quote Required'
        },
        'pricing_tiers': [],
        'other_options': {},
        'shipper_details': []
    }

    try:
        try:
            minimum_qty_element = driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption") and contains(text(), "Minimum")]')
            if minimum_qty_element:
                try:
                    minimum_qty = minimum_qty_element[0].text.strip().replace("Minimum", "").strip()
                    no_stock_info['minimum_quantity'] = minimum_qty
                    print(f"Minimum Quantity: {minimum_qty}")
                except Exception as e:
                    logging.info(f"Error extracting minimum quantity text: {e}")
        except Exception as e:
            logging.info(f"Error locating minimum quantity element: {e}")

        # Extract increment information
        try:
            increment_element = driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption") and contains(text(), "Increments of")]')
            if increment_element:
                try:
                    increment = increment_element[0].text.strip().replace("Increments of", "").strip()
                    no_stock_info['increment'] = increment
                    print(f"Increment: {increment}")
                except Exception as e:
                    logging.info(f"Error extracting increment text: {e}")
        except Exception as e:
            logging.info(f"Error locating increment element: {e}")

        # Extract manufacturer lead time
        try:
            lead_time_element = driver.find_elements(By.XPATH, '//dt[contains(text(), "Manufacturer Lead Time:")]/following-sibling::dd[1]')
            if lead_time_element:
                try:
                    lead_time = lead_time_element[0].text.strip()
                    no_stock_info['other_options']['manufacturer_lead_time'] = lead_time
                    print(f"Manufacturer Lead Time: {lead_time}")
                except Exception as e:
                    logging.info(f"Error extracting manufacturer lead time text: {e}")
        except Exception as e:
            logging.info(f"Error locating manufacturer lead time element: {e}")

        # Extract pricing tiers (even when no stock)
        try:
            price_tier_rows = driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
            for row in price_tier_rows:
                try:
                    quantity_span = row.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                    price_span = row.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')

                    quantity_text = quantity_span.text.strip()
                    price_text = price_span.text.strip()

                    tier_info = {
                        'quantity': quantity_text,
                        'price': price_text,
                        'quantity_description': quantity_text,
                        'price_description': price_text
                    }

                    no_stock_info['pricing_tiers'].append(tier_info)
                    print(f"No Stock Price Tier - Quantity: {quantity_text} | Price: {price_text}")
                except Exception as e:
                    logging.info(f"Error processing no stock price tier row: {e}")
                    continue
        except Exception as e:
            logging.info(f"Error locating price tier rows: {e}")

        # Extract mobile price (for small screens)
        try:
            mobile_price_element = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong')
            if mobile_price_element:
                try:
                    mobile_price = mobile_price_element[0].text.strip()
                    no_stock_info['stock_info']['mobile_price'] = mobile_price
                    print(f"Mobile Price: {mobile_price}")
                except Exception as e:
                    logging.info(f"Error extracting mobile price text: {e}")
        except Exception as e:
            logging.info(f"Error locating mobile price element: {e}")

        # Create a shipper detail entry for no stock scenario
        try:
            no_stock_shipper = {
                'name': 'No Stock Available',
                'service_fee': '',
                'shipping': 'Quote Required',
                'stock': '0',
                'specifications': {
                    'manufacturer_lead_time': no_stock_info['other_options'].get('manufacturer_lead_time', ''),
                    'availability': 'Out of Stock'
                },
                'price_tiers': no_stock_info['pricing_tiers']
            }

            no_stock_info['shipper_details'].append(no_stock_shipper)
        except Exception as e:
            logging.info(f"Error creating no stock shipper details: {e}")

    except Exception as e:
        logging.info(f"Error extracting no stock data: {e}")

    return no_stock_info


def extract_no_stock_shipper_details(driver):
    """
    Extract shipper details when no stock is available
    """
    all_shipping_details = []
    try:
        # Look for the no stock buying options container
        try:
            option_containers = driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-list")]//li[contains(@class, "BuyingOptions-option")]')
        except Exception as e:
            logging.info(f"Error finding option containers: {e}")
            return all_shipping_details

        for container in option_containers:
            option_data = {}
            option_data['name'] = "No Stock Available"
            option_data['service_fee'] = ""
            option_data['shipping'] = ""
            option_data['stock'] = "0"

            # Specifications from definition list
            specs = {}
            try:
                dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
                for dt in dt_elements:
                    try:
                        label = dt.text.strip().replace(":", "").replace(" ", "_").lower()
                        value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                        specs[label] = value
                    except Exception as e:
                        logging.info(f"Error extracting specification: {e}")
                        continue
            except Exception as e:
                logging.info(f"Error extracting specification elements: {e}")
            option_data['specifications'] = specs

            # Price tiers for no stock scenario
            tiers = []
            try:
                tier_rows = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
                for row in tier_rows:
                    try:
                        qty = row.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                        price = row.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                        tiers.append({'quantity': qty, 'price': price})
                    except Exception as e:
                        logging.info(f"Error extracting price tier: {e}")
                        continue
            except Exception as e:
                logging.info(f"Error extracting price tier elements: {e}")

            option_data['price_tiers'] = tiers
            all_shipping_details.append(option_data)

        return all_shipping_details

    except Exception as e:
        logging.info(f"No stock shipper details extraction failed: {e}")
        return all_shipping_details

def scrap_product_data(conn, item_data, tor_driver):
    """
    This function processes a single data item using Tor Browser.
    """
    try:
        product_id, url = item_data
        print(f"🚀 Worker starting for URL: {url}")
    
        product_data = json_data_structure()
        
        # Set basic product information
        product_data['product'][0]['id'] = product_id
        product_data['product'][0]['url'] = url
        
        # Navigate to the URL using Tor Browser
        tor_driver.get(url)
        time.sleep(2)

        # Extract breadcrumb/location data
        try:
            list_items = WebDriverWait(tor_driver, 10).until(
                EC.visibility_of_all_elements_located(
                    (By.XPATH, '//li[contains(@class, "Breadcrumb-item")]')
                )
            )
            scraped_data = [item.text for item in list_items]
            product_data["product"][0]["location"] = scraped_data
        except Exception as e:
            logging.info(f"Error in category and subcategory part: {e}")
            product_data['product'][0]['location'] = []
        
        # Extract company name
        try:
            company_name_element = WebDriverWait(tor_driver, 3).until(
                EC.visibility_of_element_located(
                    (By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]')
                )
            )
            company_name = company_name_element.text
            product_data['product'][0]['company_name'] = company_name
        except Exception as e:
            logging.info(f"Error in company name: {e}")
            product_data['product'][0]['company_name'] = ""

        # Extract part number
        try:
            part_number = WebDriverWait(tor_driver, 3).until(
                EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
            ).text
            print(f"Product ID: {part_number}")
            product_data['product'][0]['part_number'] = part_number
        except Exception as e:
            logging.info(f"Error in part number: {e}")
            product_data['product'][0]['part_number'] = None

        # Extract product name
        try:
            product_name = WebDriverWait(tor_driver, 3).until(
                EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
            ).text
            product_data['product'][0]['product_name'] = product_name
        except Exception as e:
            logging.info(f"Error in product name: {e}")
            product_data['product'][0]['product_name'] = ""

        # Extract product description
        try:
            product_description = WebDriverWait(tor_driver, 3).until(
                EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
            ).text
            product_data['product'][0]['product_description'] = product_description
        except Exception as e:
            logging.info(f"Error in description: {e}")
            product_data['product'][0]['product_description'] = ""

        # Extract product images
        product_data['product'][0]['image_links'] = extract_images_urls(tor_driver)
        
        # Check stock availability
        has_stock = check_stock_availability(tor_driver)

        if has_stock:
            # Extract data for products with stock
            try:
                minimum_order_quantity = WebDriverWait(tor_driver, 3).until(
                    EC.visibility_of_element_located((
                        By.XPATH,
                        '(//label[contains(@class, "BuyingOptions-label")]//span[contains(@class, "BuyingOptions-caption")])[2]'
                    ))
                ).text
                print(f"Minimum Order Quantity: {minimum_order_quantity}")
                product_data['product'][0]['minimum_order_quantity'] = minimum_order_quantity
            except Exception as e:
                logging.info(f"Here we have stock but error in fetching minimum_order_quantity: {e}")
                product_data['product'][0]['minimum_order_quantity'] = "Minimum -1"

            # Extract minimum order quantity total price
            try:
                minimum_order_quantity_total_price = WebDriverWait(tor_driver, 3).until(
                    EC.visibility_of_element_located((
                        By.XPATH,
                        '(//p[contains(@class, "BuyingOptions-subTitle BuyingOptions-total is-visible")]//span[contains(@class, "BuyingOptions-total-price ng-star-inserted")])[1]'
                    ))
                ).text
                product_data['product'][0]['minimum_order_quantity_total_price'] = minimum_order_quantity_total_price
            except Exception as e:
                logging.info(f"Here we have stock but error in fetching minimum_order_quantity_total_price: {e}")
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$-1"

            # Extract total stock
            try:
                total_stock = WebDriverWait(tor_driver, 3).until(
                    EC.visibility_of_element_located((By.XPATH, '//li[contains(text(), "In stock:")]'))
                )
                stock_value = total_stock.find_element(By.TAG_NAME, 'strong').text.strip()
                product_data['product'][0]['total_stock'] = stock_value.strip().split(" ")[0]
                print("product_data['product'][0]['total_stock']: ", product_data['product'][0]['total_stock'])
            except Exception as e:
                logging.info(f"Error in getting total stocks: {e}")
                product_data['product'][0]['total_stock'] = "-1"

            # Extract shipper details
            product_data['product'][0]['shipper_details'] = extract_shipper_details(tor_driver)
            
            # Extract country of origin
            try:
                country_list = []
                for item in product_data["product"][0].get("shipper_details", []):
                    country = item.get("specifications", {}).get("country_of_origin")
                    if country:
                        country_list.append(country)
                    else:
                        print("Key not found, skipping entry.")
                
                country_list = pd.unique(pd.Series(country_list))
                product_data['product'][0]['country_of_origin'] = country_list.tolist()

            except Exception as e:
                logging.info(f"Error in getting country of origin: {e}")
                product_data['product'][0]['country_of_origin'] = []

            # Extract technical specifications
            product_data['product'][0]['product_technical_specifications'] = extract_technical_details(tor_driver)
        else:
            # Extract data for products with no stock
            print("=== EXTRACTING DATA FOR PRODUCT WITH NO STOCK ===")
            
            try:
                no_stock_data = extract_no_stock_data(tor_driver)
                try:
                    product_data['product'][0]['minimum_order_quantity'] = no_stock_data.get('minimum_quantity')
                except Exception as e:
                    logging.info(f"Error in extracting no_stock_data_function: {e}")
                    product_data['product'][0]['minimum_order_quantity'] = "Minimum -1"
                
                product_data['product'][0]['minimum_order_quantity_total_price'] = "$-2"
                product_data['product'][0]['total_stock'] = '0'
                
                # Use no stock shipper details extraction
                product_data['product'][0]['shipper_details'] = extract_no_stock_shipper_details(tor_driver)
                
                print(f"No Stock - Minimum Order Quantity: {product_data['product'][0]['minimum_order_quantity']}")
                print(f"No Stock - Total Stock: {product_data['product'][0]['total_stock']}")

                product_data['product'][0]['country_of_origin'] = []
                product_data['product'][0]['product_technical_specifications'] = extract_technical_details(tor_driver)
            except Exception as e:
                logging.info(f"error in no stocks: {e}")

        # Insert data into database
        insert_single_product(conn, product_data['product'][0])
        update_product_row(conn, product_id, product_data, True)
        print(f"✅ Worker finished successfully for URL: {url}")

    except Exception as e:
        product_id = item_data[0]
        url = item_data[1]
        logging.info(f"❌ Worker failed for URL: {url}. Error: {e}")


def main():
    """Main execution function with Tor Browser integration."""
    # Connect to database
    conn = connect_to_db()
    if not conn:
        logging.info("Database is not able to connect")
        exit()
    
    create_table(conn)

    batch_number = 1
    tor_browser = None
    
    try:
        while True:
            print(f"Batch number: {batch_number}")
            data_to_scrape = fetch_products_to_scrape(conn)
            
            if not data_to_scrape:
                print("No more products to scrape")
                break
            
            # Initialize Tor Browser
            tor_browser = TorBrowserDriver(
                headless=False,  # Set to True for headless mode
                window_size=(1200, 800)
            )
            
            try:
                # Start Tor Browser
                driver = tor_browser.start()
                print("Tor Browser started successfully")
                
                # Optional: Check Tor connection
                tor_working = tor_browser.check_tor_connection()
                if tor_working:
                    logger.info("Tor is working correctly!")
                else:
                    logger.warning("Tor connection verification failed, but continuing anyway...")
                
                # Optional: Get current IP
                try:
                    ip = tor_browser.get_ip_address()
                    if ip:
                        logger.info(f"Current IP address: {ip}")
                except Exception as e:
                    logger.warning(f"Could not get IP address: {e}")
                
                # Process each product
                for k, d in enumerate(data_to_scrape, 1):
                    logging.info(f"\n\nProcessing URL {k}: {d[1]}\n")
                    
                    # Restart browser every 40 requests to avoid issues
                    if k % 40 == 0:
                        print("Restarting Tor Browser after 40 requests...")
                        tor_browser.quit()
                        time.sleep(2)
                        
                        tor_browser = TorBrowserDriver(
                            headless=False,
                            window_size=(1200, 800)
                        )
                        driver = tor_browser.start()
                        time.sleep(random.uniform(3, 5))
                    
                    print(f"Scraping link number: {k}")
                    scrap_product_data(conn, d, tor_browser)
                    
                    # Add random delay between requests
                    time.sleep(random.uniform(2, 4))
                
            finally:
                # Ensure browser is closed
                if tor_browser:
                    tor_browser.quit()
            
            batch_number += 1
            
    except KeyboardInterrupt:
        logging.info("\nKeyboardInterrupt received. Stopping scraper gracefully.")
    except Exception as e:
        logging.error(f"Unexpected error in main loop: {e}")
    finally:
        # Clean up
        if tor_browser:
            tor_browser.quit()
        if conn:
            conn.close()
        print("Script completed successfully")


if __name__ == "__main__":
    main()