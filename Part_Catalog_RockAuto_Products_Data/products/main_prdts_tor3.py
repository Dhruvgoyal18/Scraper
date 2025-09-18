#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RockAuto Scraper with Tor Browser Integration, File Management, and Resume Functionality

A comprehensive web scraper for RockAuto.com that uses Tor browser for anonymity and privacy.
Features file size management, progressive saving, resume functionality, and comprehensive product extraction.

Features:
- Tor Browser integration for anonymity
- Progressive scraping with subcategory-level checkpoints
- File size management (splits files when > 5MB)
- Resume functionality from existing data
- Comprehensive catalog navigation and product extraction
- Smart duplicate prevention

Author: Enhanced version with Tor integration, file management, and resume functionality
License: AGPLv3
"""

import logging
import os
import sys
import time
import json
import re
import html
import glob
from pathlib import Path
from typing import Optional, Dict, Any, List, Set
from datetime import datetime
from logging.handlers import RotatingFileHandler
from urllib.parse import urlparse, urljoin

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
    from selenium.webdriver.firefox.firefox_profile import FirefoxProfile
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
            
            page_content = self.driver.page_source
            logger.info(f"Page title: {self.driver.title}")
            
            success_indicators = [
                "Congratulations. This browser is configured to use Tor.",
                "You are using Tor",
                "Your IP address appears to be",
                "Congratulations",
                "browser is configured to use Tor"
            ]
            
            for indicator in success_indicators:
                if indicator.lower() in page_content.lower():
                    logger.info(f"Tor connection verified successfully with indicator: {indicator}")
                    return True
            
            try:
                congratulations_element = self.driver.find_element(By.XPATH, "//*[contains(text(), 'Congratulations')]")
                if congratulations_element:
                    logger.info("Tor connection verified by finding congratulations element")
                    return True
            except NoSuchElementException:
                pass
            
            logger.warning("Could not verify Tor connection through text indicators")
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
            
            self.driver.get("https://icanhazip.com/")
            time.sleep(3)
            
            body_text = self.driver.find_element(By.TAG_NAME, "body").text.strip()
            
            if body_text and len(body_text.split('.')) == 4:
                logger.info(f"Successfully accessed IP check service. IP: {body_text}")
                return True
            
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
            wait = WebDriverWait(self.driver, 2)
            
            body = wait.until(EC.presence_of_element_located((By.TAG_NAME, "pre")))
            
            response = json.loads(body.text)
            ip = response.get('origin', '').split(',')[0].strip()
            
            logger.info(f"Current IP address: {ip}")
            return ip
            
        except Exception as e:
            logger.error(f"Error getting IP address: {e}")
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


class ResumeManager:
    """Manages resume functionality and tracking of processed URLs."""
    
    def __init__(self, base_output_path: str):
        """Initialize ResumeManager with base output path."""
        self.base_output_path = base_output_path
        self.output_dir = os.path.dirname(base_output_path)
        self.brand_name = self._extract_brand_name()
        self.processed_urls = set()
        self.existing_files = []
        self.total_products_found = 0
        self.total_subcategories_found = 0
        
    def _extract_brand_name(self) -> str:
        """Extract brand name from base output path."""
        filename = os.path.basename(self.base_output_path)
        return filename.replace('rockauto_brands_', '').replace('_products.json', '')
    
    def scan_existing_files(self) -> Dict[str, Any]:
        """Scan for existing product data files and collect processed URLs."""
        pattern = os.path.join(self.output_dir, f'rockauto_brands_{self.brand_name}_products_part_*.json')
        existing_files = glob.glob(pattern)
        
        # Also check for files without the part suffix (original format)
        base_file = self.base_output_path
        if os.path.exists(base_file):
            existing_files.append(base_file)
        
        self.existing_files = sorted(existing_files)
        
        logger.info(f"Found {len(self.existing_files)} existing product data files")
        
        # Process each file to collect processed URLs
        for file_path in self.existing_files:
            self._process_existing_file(file_path)
        
        resume_info = {
            'existing_files_count': len(self.existing_files),
            'processed_urls_count': len(self.processed_urls),
            'total_products_found': self.total_products_found,
            'total_subcategories_found': self.total_subcategories_found,
            'existing_files': self.existing_files
        }
        
        logger.info(f"Resume scan complete:")
        logger.info(f"  - Files found: {resume_info['existing_files_count']}")
        logger.info(f"  - URLs already processed: {resume_info['processed_urls_count']}")
        logger.info(f"  - Products found: {resume_info['total_products_found']}")
        logger.info(f"  - Subcategories found: {resume_info['total_subcategories_found']}")
        
        return resume_info
    
    def _process_existing_file(self, file_path: str):
        """Process an existing file to extract processed URLs."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Handle both old and new file formats
            subcategories = data.get('subcategories', [])
            if not subcategories and 'years' in data:
                # Old format - extract from nested structure
                subcategories = self._extract_subcategories_from_old_format(data)
            
            for subcategory in subcategories:
                if isinstance(subcategory, dict) and 'subcategory_url' in subcategory:
                    url = subcategory['subcategory_url']
                    self.processed_urls.add(url)
                    
                    # Count products
                    products = subcategory.get('products', [])
                    self.total_products_found += len(products)
                    self.total_subcategories_found += 1
                    
        except Exception as e:
            logger.error(f"Error processing existing file {file_path}: {e}")
    
    def _extract_subcategories_from_old_format(self, data: Dict) -> List[Dict]:
        """Extract subcategories from old nested format."""
        subcategories = []
        
        for year in data.get('years', []):
            for model in year.get('models', []):
                for submodel in model.get('submodels', []):
                    for category in submodel.get('categories', []):
                        for subcategory in category.get('subcategories', []):
                            if 'products' in subcategory:
                                subcategories.append(subcategory)
        
        return subcategories
    
    def get_unprocessed_urls(self, all_urls: List[str]) -> List[str]:
        """Get list of URLs that haven't been processed yet."""
        unprocessed = [url for url in all_urls if url not in self.processed_urls]
        
        logger.info(f"URL Processing Summary:")
        logger.info(f"  - Total URLs to process: {len(all_urls)}")
        logger.info(f"  - Already processed: {len(self.processed_urls)}")
        logger.info(f"  - Remaining to process: {len(unprocessed)}")
        
        if len(unprocessed) < len(all_urls):
            percentage_complete = ((len(all_urls) - len(unprocessed)) / len(all_urls)) * 100
            logger.info(f"  - Progress: {percentage_complete:.1f}% complete")
        
        return unprocessed
    
    def is_url_processed(self, url: str) -> bool:
        """Check if a specific URL has already been processed."""
        return url in self.processed_urls


class FileManager:
    """Manages file operations with size limits and progressive saving after each subcategory."""
    
    MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB in bytes
    
    def __init__(self, base_output_path: str, resume_manager: Optional[ResumeManager] = None):
        """Initialize FileManager with base output path and optional resume manager."""
        self.base_output_path = base_output_path
        self.resume_manager = resume_manager
        self.current_file_index = 1
        self.current_data = []
        self.total_products_saved = 0
        self.total_subcategories_processed = 0
        self.ensure_directory_exists()
        
        # If resume manager is provided, initialize from existing data
        if resume_manager:
            self._initialize_from_resume()
        
    def _initialize_from_resume(self):
        """Initialize file manager state from resume manager data."""
        resume_info = self.resume_manager.scan_existing_files()
        
        self.total_products_saved = resume_info['total_products_found']
        self.total_subcategories_processed = resume_info['total_subcategories_found']
        
        # Find the highest part number to continue from
        if resume_info['existing_files_count'] > 0:
            highest_part = 0
            for file_path in resume_info['existing_files']:
                if '_part_' in file_path:
                    try:
                        part_match = re.search(r'_part_(\d+)\.json$', file_path)
                        if part_match:
                            part_num = int(part_match.group(1))
                            highest_part = max(highest_part, part_num)
                    except:
                        continue
            
            # Set current file index to continue from the highest part
            if highest_part > 0:
                self.current_file_index = highest_part
                logger.info(f"Resuming from file part {self.current_file_index}")
            else:
                # Check if base file exists without part suffix
                if os.path.exists(self.base_output_path):
                    self.current_file_index = 1
                    logger.info("Found existing base file, starting with part 1")
        
    def ensure_directory_exists(self):
        """Ensure output directory exists."""
        os.makedirs(os.path.dirname(self.base_output_path), exist_ok=True)
    
    def get_current_file_path(self) -> str:
        """Get current file path with index."""
        path_parts = os.path.splitext(self.base_output_path)
        return f"{path_parts[0]}_part_{self.current_file_index:03d}{path_parts[1]}"
    
    def get_file_size(self, file_path: str) -> int:
        """Get file size in bytes."""
        try:
            return os.path.getsize(file_path) if os.path.exists(file_path) else 0
        except OSError:
            return 0
    
    def estimate_data_size(self, data: dict) -> int:
        """Estimate size of data when serialized to JSON."""
        return len(json.dumps(data, ensure_ascii=False).encode('utf-8'))
    
    def save_subcategory_data(self, subcategory_data: dict) -> str:
        """
        Save subcategory data immediately after extraction, managing file size limits.
        
        Args:
            subcategory_data: Data for a single subcategory
            
        Returns:
            Path to the file where data was saved
        """
        # Check if this URL was already processed (safety check)
        url = subcategory_data.get('subcategory_url')
        if self.resume_manager and self.resume_manager.is_url_processed(url):
            logger.warning(f"URL already processed, skipping: {url}")
            return ""
        
        # Add to current data
        self.current_data.append(subcategory_data)
        
        # Update counters
        self.total_products_saved += len(subcategory_data.get('products', []))
        self.total_subcategories_processed += 1
        
        # Check if we need to start a new file due to size limit
        current_file = self.get_current_file_path()
        estimated_size = self.estimate_data_size({
            "metadata": self._get_metadata(),
            "subcategories": self.current_data
        })
        
        if estimated_size > self.MAX_FILE_SIZE and len(self.current_data) > 1:
            # Remove the latest subcategory temporarily
            latest_subcategory = self.current_data.pop()
            
            # Save current data without the latest subcategory
            saved_file = self._save_current_data()
            logger.info(f"File size limit reached. Saved to {saved_file}")
            
            # Start new file with the latest subcategory
            self.current_file_index += 1
            self.current_data = [latest_subcategory]
        
        # Save current data (always save after each subcategory)
        return self._save_current_data_immediate()
    
    def _save_current_data_immediate(self) -> str:
        """Save current data buffer to file immediately without clearing the buffer."""
        if not self.current_data:
            return ""
            
        current_file = self.get_current_file_path()
        output_data = {
            "metadata": self._get_metadata(),
            "subcategories": self.current_data
        }
        
        try:
            with open(current_file, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Updated file with {len(self.current_data)} subcategories: {current_file}")
            logger.info(f"File size: {self.get_file_size(current_file) / 1024 / 1024:.2f} MB")
            
            return current_file
            
        except Exception as e:
            logger.error(f"Error saving data to {current_file}: {e}")
            raise
    
    def _save_current_data(self) -> str:
        """Save current data buffer to file and clear the buffer (used for file splitting)."""
        if not self.current_data:
            return ""
            
        current_file = self.get_current_file_path()
        output_data = {
            "metadata": self._get_metadata(),
            "subcategories": self.current_data
        }
        
        try:
            with open(current_file, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Finalized file with {len(self.current_data)} subcategories: {current_file}")
            
            # Clear current data buffer
            self.current_data = []
            return current_file
            
        except Exception as e:
            logger.error(f"Error saving data to {current_file}: {e}")
            raise
    
    def _get_metadata(self) -> dict:
        """Get metadata for the current save operation."""
        metadata = {
            "timestamp": datetime.now().isoformat(),
            "file_part": self.current_file_index,
            "total_products_in_file": sum(len(sc.get('products', [])) for sc in self.current_data),
            "total_products_saved": self.total_products_saved,
            "total_subcategories_processed": self.total_subcategories_processed,
            "subcategories_in_file": len(self.current_data),
            "extraction_status": "in_progress"
        }
        
        # Add resume information if available
        if self.resume_manager:
            resume_info = self.resume_manager.scan_existing_files()
            metadata.update({
                "resume_mode": True,
                "existing_files_found": resume_info['existing_files_count'],
                "total_processed_urls": resume_info['processed_urls_count'],
                "cumulative_products": resume_info['total_products_found'] + metadata['total_products_in_file'],
                "cumulative_subcategories": resume_info['total_subcategories_found'] + metadata['subcategories_in_file']
            })
        
        return metadata
    
    def finalize(self) -> str:
        """Finalize the current file and mark extraction as complete."""
        if self.current_data:
            # Update metadata to mark as complete
            current_file = self.get_current_file_path()
            output_data = {
                "metadata": {
                    **self._get_metadata(),
                    "extraction_status": "completed",
                    "completion_timestamp": datetime.now().isoformat()
                },
                "subcategories": self.current_data
            }
            
            try:
                with open(current_file, 'w', encoding='utf-8') as f:
                    json.dump(output_data, f, indent=2, ensure_ascii=False)
                
                logger.info(f"Extraction completed. Final file: {current_file}")
                return current_file
                
            except Exception as e:
                logger.error(f"Error finalizing data to {current_file}: {e}")
                raise
        
        return ""


def extract_buyers_guide_data(driver, part_info):
    """Extract buyer's guide information by clicking on part number"""
    buyers_guide_data = {
        "status": "no_data",
        "message": "No application found",
        "vehicle_compatibility": [],
        "notes": []
    }
    
    if not part_info.get('has_buyers_guide') or not part_info.get('partnumber_id'):
        buyers_guide_data["message"] = "No buyer's guide available for this part"
        return buyers_guide_data
    
    try:
        # Find and click the part number element
        partnumber_element = driver.find_element(By.ID, part_info['partnumber_id'])
        
        # Scroll to element and click
        driver.execute_script("arguments[0].scrollIntoView(true);", partnumber_element)
        time.sleep(1)
        driver.execute_script("arguments[0].click();", partnumber_element)
        logger.info(f"Clicked on part number: {part_info['part_number']} (ID: {part_info['partnumber_id']})")
        
        # Wait for the buyer's guide popup to appear
        time.sleep(3)
        
        try:
            # Wait for the popup to be visible
            popup_content = WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.XPATH, "//div[@id='buyersguidepopup-outer_b']"))
            )
            
            buyers_guide_data["status"] = "success"
            buyers_guide_data["message"] = "Buyer's guide data found"
            
            # Extract the popup title
            try:
                title_elem = driver.find_element(By.XPATH, "//div[@id='buyersguidepopup-outer_h']")
                popup_title = title_elem.text.strip()
                if popup_title:
                    buyers_guide_data['title'] = popup_title
            except NoSuchElementException:
                buyers_guide_data['title'] = "Buyer's Guide"
            
            # Parse the table data for vehicle compatibility
            try:
                table_rows = popup_content.find_elements(By.XPATH, ".//table//tr")
                vehicle_compatibility = []

                for row in table_rows:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    if not cells:
                        continue
                    row_data = [cell.text.strip() for cell in cells]

                    if any(val.lower() in ['make', 'model', 'year', 'years'] for val in row_data):
                        continue

                    # Only add if there is at least 1 non-empty value
                    if any(row_data):
                        vehicle_compatibility.append(row_data)
                
                buyers_guide_data['vehicle_compatibility'] = vehicle_compatibility
                logger.info(f"Found {len(vehicle_compatibility)} compatible vehicle rows")

            except Exception as e:
                logger.error(f"Error extracting table data: {e}")
            
            try:
                text_elements = popup_content.find_elements(By.XPATH, ".//div[not(.//table)]")
                notes = []
                
                for elem in text_elements:
                    text = elem.text.strip()
                    # Filter out empty text, common UI elements, and very short text
                    if (text and len(text) > 10 and 
                        'Results may be incomplete' not in text and
                        'Please refer to catalog' not in text and
                        'Buyer' not in text and
                        'Guide' not in text and
                        text not in [n for n in notes]):  # Avoid duplicates
                        notes.append(text)
                
                # Also check for any specific "no application" or similar messages
                popup_text = popup_content.text.lower()
                if ('no application' in popup_text or 
                    'not applicable' in popup_text or 
                    'no vehicles found' in popup_text or
                    'no compatibility' in popup_text):
                    buyers_guide_data["status"] = "no_application"
                    buyers_guide_data["message"] = "No application found for this part"
                
                if notes:
                    buyers_guide_data['notes'] = notes
                    
            except Exception as e:
                logger.error(f"Error extracting notes: {e}")
            
            # If no vehicle compatibility found, check if it's explicitly stated
            if not buyers_guide_data['vehicle_compatibility']:
                popup_full_text = popup_content.text.strip()
                if popup_full_text:
                    if any(phrase in popup_full_text.lower() for phrase in [
                        'no application', 'not applicable', 'no vehicles', 
                        'no compatibility', 'not compatible']):
                        buyers_guide_data["status"] = "no_application"
                        buyers_guide_data["message"] = "No application found for this part"
                    else:
                        buyers_guide_data["message"] = popup_full_text[:200] + "..." if len(popup_full_text) > 200 else popup_full_text
            
            # Close the popup
            try:
                # Try multiple methods to close the popup
                close_elements = driver.find_elements(By.XPATH, 
                    "//div[contains(@class, 'close')] | //button[contains(text(), 'Close')] | "
                    "//span[contains(@class, 'close')] | //img[contains(@src, 'close')]")
                
                if close_elements:
                    driver.execute_script("arguments[0].click();", close_elements[0])
                else:
                    # Click outside the popup area or use escape key
                    driver.execute_script("document.body.click();")
                
                time.sleep(1)
                logger.info("Closed buyer's guide popup")
                
            except Exception as e:
                logger.error(f"Error closing popup: {e}")
                # Force close by executing JavaScript
                try:
                    driver.execute_script("""
                        var popup = document.getElementById('buyersguidepopup-outer_b');
                        if(popup) popup.style.display = 'none';
                        var overlay = document.getElementById('buyersguidepopup-outer_h');  
                        if(overlay) overlay.style.display = 'none';
                    """)
                except:
                    pass
                
        except TimeoutException:
            logger.info("Buyer's guide popup did not appear")
            buyers_guide_data["status"] = "timeout"
            buyers_guide_data["message"] = "Buyer's guide popup did not load"
            
    except Exception as e:
        logger.error(f"Error extracting buyer's guide for {part_info.get('part_number', 'unknown')}: {e}")
        buyers_guide_data["status"] = "error"
        buyers_guide_data["message"] = f"Error extracting buyer's guide: {str(e)}"
    
    return buyers_guide_data


def extract_detailed_part_info(driver, include_buyers_guide=True):
    """Extract detailed information from all listing containers"""
    parts_info = []
    
    try:
        # Wait for listing containers to be present
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.XPATH, "//tbody[contains(@id, 'listingcontainer')]"))
        )
        
        # Find all listing containers
        listing_containers = driver.find_elements(By.XPATH, "//tbody[contains(@id, 'listingcontainer')]")
        logger.info(f"Found {len(listing_containers)} listing containers")
        
        for i, container in enumerate(listing_containers):
            try:
                part_info = {}
                
                # Extract container ID for reference
                container_id = container.get_attribute('id')
                part_info['container_id'] = container_id
                
                # Extract manufacturer
                try:
                    manufacturer_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'listing-final-manufacturer')]")
                    part_info['manufacturer'] = manufacturer_elem.text.strip()
                except NoSuchElementException:
                    part_info['manufacturer'] = "N/A"
                
                # Extract part number and buyer's guide info
                try:
                    partnumber_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'listing-final-partnumber')]")
                    part_info['part_number'] = partnumber_elem.text.strip()
                    part_info['partnumber_id'] = partnumber_elem.get_attribute('id')
                    part_info['onclick_attr'] = partnumber_elem.get_attribute('onclick')
                    
                    # Check if it has buyer's guide functionality
                    onclick_text = part_info.get('onclick_attr', '')
                    part_info['has_buyers_guide'] = 'ShowBuyersGuidePopup' in onclick_text
                    
                except NoSuchElementException:
                    part_info['part_number'] = "N/A"
                    part_info['partnumber_id'] = None
                    part_info['onclick_attr'] = None
                    part_info['has_buyers_guide'] = False
                
                # Extract description
                try:
                    desc_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'span-link-underline-remover')]")
                    part_info['description'] = desc_elem.text.strip()
                except NoSuchElementException:
                    part_info['description'] = "N/A"

                # Extract Info URL
                try:
                    url_elem = container.find_element(By.XPATH, ".//a[contains(@class, 'ra-btn-moreinfo')]")
                    part_info['info_url'] = url_elem.get_attribute('href')
                except NoSuchElementException:
                    part_info['info_url'] = None

                # Extract pricing information
                try:
                    price_elem = container.find_element(By.XPATH, ".//span[contains(@id, 'dprice')]/span/span")
                    part_info['price'] = price_elem.text.strip()
                except NoSuchElementException:
                    part_info['price'] = "N/A"

                # Extract total price
                try:
                    total_elem = container.find_element(By.XPATH, ".//span[contains(@id, 'dtotal')]/span/span")
                    part_info['total_price'] = total_elem.text.strip()
                except NoSuchElementException:
                    part_info['total_price'] = "N/A"

                # Extract pack information
                try:
                    pack_elem = container.find_element(By.XPATH, ".//span[contains(@class, 'pack_size_box')]")
                    pack_title = pack_elem.get_attribute('title')
                    part_info['pack_info'] = pack_title
                    
                    # Extract pack size from title (e.g., "Sold in packs of 1")
                    if pack_title:
                        pack_match = re.search(r'packs of (\d+)', pack_title)
                        part_info['pack_size'] = int(pack_match.group(1)) if pack_match else 1
                    else:
                        part_info['pack_size'] = 1
                        
                except NoSuchElementException:
                    part_info['pack_info'] = None
                    part_info['pack_size'] = 1

                # Extract detailed market flags information
                market_flags = []
                market_flags_detailed = []
                
                # Look for flag elements within listing-footnote-text spans
                footnote_spans = container.find_elements(By.XPATH, ".//span[contains(@class, 'listing-footnote-text')]")
                
                for footnote_span in footnote_spans:
                    try:
                        # Extract flag information from within the footnote span
                        flag_links = footnote_span.find_elements(By.XPATH, ".//a[contains(@class, 'appflag')]")
                        
                        for flag_link in flag_links:
                            flag_info = {}
                            
                            # Extract market data attribute
                            market_attr = flag_link.get_attribute('data-market')
                            if market_attr:
                                flag_info['market'] = market_attr
                                if market_attr not in market_flags:
                                    market_flags.append(market_attr)
                            
                            # Extract flag image information
                            flag_img = flag_link.find_element(By.XPATH, ".//img[contains(@src, 'flag_')]")
                            if flag_img:
                                flag_info['flag_src'] = flag_img.get_attribute('src')
                                flag_info['flag_title'] = flag_img.get_attribute('title')
                                flag_info['flag_alt'] = flag_img.get_attribute('alt')
                                
                                # Determine flag type from src
                                src = flag_info['flag_src']
                                if 'flag_us.png' in src:
                                    flag_info['flag_type'] = 'US'
                                elif 'flag_ca.png' in src:
                                    flag_info['flag_type'] = 'CA'
                                elif 'flag_mx.png' in src:
                                    flag_info['flag_type'] = 'MX'
                                else:
                                    flag_info['flag_type'] = 'Unknown'
                            
                            # Extract associated text (text that appears after the flag)
                            footnote_text = footnote_span.text.strip()
                            if footnote_text:
                                flag_info['associated_text'] = footnote_text
                            
                            # Extract link attributes
                            flag_info['href'] = flag_link.get_attribute('href')
                            flag_info['onclick'] = flag_link.get_attribute('onclick')
                            flag_info['target'] = flag_link.get_attribute('target')
                            
                            market_flags_detailed.append(flag_info)
                    
                    except NoSuchElementException:
                        continue
                
                # Fallback: Look for flag images directly if no footnote spans found
                if not market_flags_detailed:
                    flag_elements = container.find_elements(By.XPATH, ".//img[contains(@src, 'flag_')]")
                    for flag_elem in flag_elements:
                        flag_info = {}
                        src = flag_elem.get_attribute('src')
                        
                        flag_info['flag_src'] = src
                        flag_info['flag_title'] = flag_elem.get_attribute('title')
                        flag_info['flag_alt'] = flag_elem.get_attribute('alt')
                        
                        if 'flag_us.png' in src:
                            flag_info['flag_type'] = 'US'
                            flag_info['market'] = 'US'
                            market_flags.append('US')
                        elif 'flag_ca.png' in src:
                            flag_info['flag_type'] = 'CA'
                            flag_info['market'] = 'CA'
                            market_flags.append('CA')
                        elif 'flag_mx.png' in src:
                            flag_info['flag_type'] = 'MX'
                            flag_info['market'] = 'MX'
                            market_flags.append('MX')
                        else:
                            flag_info['flag_type'] = 'Unknown'
                        
                        # Try to find associated text near the flag
                        try:
                            parent_element = flag_elem.find_element(By.XPATH, "./ancestor::span[contains(@class, 'listing-footnote-text')]")
                            if parent_element:
                                flag_info['associated_text'] = parent_element.text.strip()
                        except NoSuchElementException:
                            flag_info['associated_text'] = None
                        
                        market_flags_detailed.append(flag_info)
                
                part_info['market_flags'] = list(set(market_flags))  # Remove duplicates
                part_info['market_flags_detailed'] = market_flags_detailed

                # Extract category/sort group information
                try:
                    # Check what sort group this part belongs to by looking at background color or other indicators
                    row_style = container.get_attribute('style')
                    if 'rgb(255, 250, 242)' in row_style:  # Economy background color
                        part_info['category'] = 'Economy'
                        part_info['category_description'] = 'Generally cheaper price and/or shorter life span intended for the budget conscious customer'
                    elif 'rgb(242, 242, 255)' in row_style:  # Standard Replacement background color
                        part_info['category'] = 'Standard Replacement'
                        part_info['category_description'] = 'Standard OE replacement intended to replicate the original design and quality'
                    else:
                        part_info['category'] = 'Unknown'
                        part_info['category_description'] = None
                except:
                    part_info['category'] = 'Unknown'
                    part_info['category_description'] = None

                # Extract shipping warehouse information
                try:
                    truck_elem = container.find_element(By.XPATH, ".//img[contains(@src, 'truck.png')]")
                    part_info['shipping_available'] = True
                    part_info['shipping_info'] = truck_elem.get_attribute('title')
                except NoSuchElementException:
                    part_info['shipping_available'] = False
                    part_info['shipping_info'] = None

                # Extract image information
                try:
                    img_elem = container.find_element(By.XPATH, ".//img[contains(@class, 'listing-inline-image')]")
                    part_info['image_url'] = img_elem.get_attribute('src')
                    part_info['has_image'] = True
                except NoSuchElementException:
                    part_info['image_url'] = None
                    part_info['has_image'] = False

                # Extract option choices if available
                try:
                    option_select = container.find_element(By.XPATH, ".//select[contains(@id, 'optionchoice')]")
                    options = option_select.find_elements(By.TAG_NAME, "option")
                    part_options = []
                    for option in options:
                        option_text = option.text.strip()
                        if option_text and option_text != " ":
                            part_options.append({
                                'value': option.get_attribute('value'),
                                'text': option_text,
                                'selected': option.is_selected()
                            })
                    part_info['options'] = part_options
                    part_info['has_multiple_options'] = len(part_options) > 1
                except NoSuchElementException:
                    part_info['options'] = []
                    part_info['has_multiple_options'] = False

                # Extract alternate/OE part numbers from hidden span
                try:
                    alt_numbers_elem = container.find_element(By.XPATH, ".//span[@style='display: none;' and @title='Replaces these Alternate/ OE Part Numbers']")
                    alt_numbers_text = alt_numbers_elem.text.strip()
                    if alt_numbers_text:
                        # Split by comma and clean up
                        alt_numbers = [num.strip() for num in alt_numbers_text.split(',') if num.strip()]
                        part_info['alternate_part_numbers'] = alt_numbers
                        part_info['alternate_count'] = len(alt_numbers)
                    else:
                        part_info['alternate_part_numbers'] = []
                        part_info['alternate_count'] = 0
                except NoSuchElementException:
                    part_info['alternate_part_numbers'] = []
                    part_info['alternate_count'] = 0

                # Extract essential listing data from hidden input
                try:
                    essential_data_elem = container.find_element(By.XPATH, ".//input[@name='listing_data_essential[{}]']".format(container_id.split('[')[1].split(']')[0]))
                    essential_data_value = essential_data_elem.get_attribute('value')
                    if essential_data_value:
                        try:
                            essential_data = json.loads(essential_data_value)
                            part_info['essential_data'] = essential_data
                            part_info['part_key'] = essential_data.get('partkey')
                            part_info['car_code'] = essential_data.get('carcode')
                            part_info['part_type'] = essential_data.get('parttype')
                        except json.JSONDecodeError:
                            part_info['essential_data'] = None
                except NoSuchElementException:
                    part_info['essential_data'] = None

                # Extract quantity information
                try:
                    qty_input = container.find_element(By.XPATH, ".//input[contains(@name, 'raquantity')]")
                    part_info['default_quantity'] = int(qty_input.get_attribute('value'))
                except (NoSuchElementException, ValueError):
                    part_info['default_quantity'] = 1

                # Check if part can be added to cart
                try:
                    add_to_cart_btn = container.find_element(By.XPATH, ".//input[contains(@name, 'addpart')]")
                    part_info['can_add_to_cart'] = not add_to_cart_btn.get_attribute('disabled')
                    part_info['add_to_cart_text'] = add_to_cart_btn.get_attribute('value')
                except NoSuchElementException:
                    part_info['can_add_to_cart'] = False
                    part_info['add_to_cart_text'] = None

                # Extract buyer's guide data if requested and available
                if include_buyers_guide and part_info.get('has_buyers_guide'):
                    logger.info(f"Extracting buyer's guide for part {i+1}: {part_info['manufacturer']} {part_info['part_number']}")
                    buyers_guide_data = extract_buyers_guide_data(driver, part_info)
                    part_info['buyers_guide'] = buyers_guide_data
                else:
                    part_info['buyers_guide'] = {
                        "status": "not_requested",
                        "message": "Buyer's guide extraction not requested or not available"
                    }

                # Only add parts that have basic information
                if part_info.get('manufacturer') != "N/A" or part_info.get('part_number') != "N/A":
                    parts_info.append(part_info)
                    bg_status = part_info['buyers_guide']['status'] if include_buyers_guide else "not_requested"
                    logger.info(f"Extracted detailed part {i+1}: {part_info['manufacturer']} {part_info['part_number']} - {part_info['category']} - ${part_info['total_price']} - BG: {bg_status}")
                
            except Exception as e:
                logger.error(f"Error extracting from container {i}: {e}")
                continue
                
    except Exception as e:
        logger.error(f"Error extracting parts info: {e}")
    
    return parts_info


def extract_subcategory_urls_from_brand_file(brand_file_path):
    """Extract all subcategory URLs from a brand JSON file"""
    subcategory_urls = []
    
    try:
        with open(brand_file_path, 'r', encoding='utf-8') as f:
            brand_data = json.load(f)
        
        # Navigate through the nested structure to find all subcategory URLs
        for year in brand_data.get('years', []):
            for model in year.get('models', []):
                for submodel in model.get('submodels', []):
                    for category in submodel.get('categories', []):
                        for subcategory in category.get('subcategories', []):
                            if subcategory.get('subcategory_url'):
                                subcategory_urls.append(subcategory['subcategory_url'])

    except Exception as e:
        logger.error(f"Error reading brand file {brand_file_path}: {e}")
    
    return subcategory_urls


def process_brand_file_with_tor_resume(brand_file_path, include_buyers_guide=True, delay_between_requests=3, 
                                      headless=False, tor_binary_path=None, tor_profile_path=None, 
                                      force_restart=False):
    """
    Process a brand file and extract products for all subcategories using Tor Browser with resume functionality.
    
    Args:
        brand_file_path: Path to the brand JSON file
        include_buyers_guide: Whether to extract buyer's guide data
        delay_between_requests: Delay between requests in seconds
        headless: Run browser in headless mode
        tor_binary_path: Path to Tor Browser binary
        tor_profile_path: Path to Tor Browser profile
        force_restart: If True, ignore existing data and start fresh
    """
    
    # Extract brand name from file path
    brand_name = os.path.basename(brand_file_path).replace('rockauto_brands_', '').replace('.json', '')
    
    # Set up output directory and file path
    output_dir = os.path.join(os.path.dirname(os.path.dirname(brand_file_path)), 'Product_Data')
    base_output_file_path = os.path.join(output_dir, f'rockauto_brands_{brand_name}_products.json')
    
    logger.info(f"Processing brand file: {brand_file_path}")
    logger.info(f"Output will be saved to: {base_output_file_path}")
    logger.info(f"Force restart mode: {force_restart}")
    
    # Initialize resume manager
    resume_manager = None if force_restart else ResumeManager(base_output_file_path)
    
    # Initialize file manager
    file_manager = FileManager(base_output_file_path, resume_manager)
    
    # Extract all subcategory URLs
    all_subcategory_urls = extract_subcategory_urls_from_brand_file(brand_file_path)
    logger.info(f"Found {len(all_subcategory_urls)} total subcategory URLs in brand file")
    
    if not all_subcategory_urls:
        logger.warning("No subcategory URLs found in the brand file")
        return
    
    # Get unprocessed URLs
    if resume_manager and not force_restart:
        subcategory_urls = resume_manager.get_unprocessed_urls(all_subcategory_urls)
        
        if not subcategory_urls:
            logger.info("🎉 All subcategories have already been processed!")
            logger.info("Use force_restart=True to reprocess all URLs")
            return {
                'brand_name': brand_name,
                'total_subcategories': len(all_subcategory_urls),
                'successful_extractions': 0,
                'failed_extractions': 0,
                'total_products': file_manager.total_products_saved,
                'files_created': file_manager.current_file_index,
                'base_output_path': base_output_file_path,
                'extraction_completed': True,
                'already_complete': True
            }
        
        logger.info(f"📋 Resume Summary:")
        logger.info(f"   Total URLs: {len(all_subcategory_urls)}")
        logger.info(f"   Already processed: {len(all_subcategory_urls) - len(subcategory_urls)}")
        logger.info(f"   Remaining to process: {len(subcategory_urls)}")
        logger.info(f"   Existing products: {file_manager.total_products_saved}")
        logger.info(f"   Existing subcategories: {file_manager.total_subcategories_processed}")
    else:
        subcategory_urls = all_subcategory_urls
        logger.info("Starting fresh extraction (no resume)")
    
    # Initialize Tor Browser
    tor_driver_instance = TorBrowserDriver(
        binary_path=tor_binary_path,
        profile_path=tor_profile_path,
        headless=headless,
        window_size=(1024, 768)
    )
    
    try:
        # Start Tor Browser
        logger.info("Starting Tor Browser...")
        driver = tor_driver_instance.start()
        
        # Verify Tor connection
        logger.info("Verifying Tor connection...")
        if not tor_driver_instance.check_tor_connection():
            logger.error("Failed to verify Tor connection. Proceeding anyway...")
        else:
            # Get and log current IP
            current_ip = tor_driver_instance.get_ip_address()
            logger.info(f"Connected through Tor. Current IP: {current_ip}")
        
        # Process each remaining subcategory
        successful_extractions = 0
        failed_extractions = 0
        start_time = datetime.now()
        
        for i, subcategory_url in enumerate(subcategory_urls, 1):
            current_overall_progress = len(all_subcategory_urls) - len(subcategory_urls) + i
            logger.info(f"\n=== Processing subcategory {current_overall_progress}/{len(all_subcategory_urls)} (remaining: {i}/{len(subcategory_urls)}) ===")
            logger.info(f"URL: {subcategory_url}")
            
            try:
                # Double check if URL was already processed (extra safety)
                if resume_manager and resume_manager.is_url_processed(subcategory_url):
                    logger.info("⚠️  URL already processed, skipping...")
                    continue
                
                # Navigate to the subcategory page
                logger.info("Loading page...")
                driver.get(subcategory_url)
                
                # Wait for page to load
                time.sleep(3)
                
                # Check if products are available on this page
                try:
                    WebDriverWait(driver, 5).until(
                        EC.presence_of_element_located((By.XPATH, "//tbody[contains(@id, 'listingcontainer')]"))
                    )
                    
                    # Extract products from this subcategory
                    logger.info("Extracting product information...")
                    products = extract_detailed_part_info(driver, include_buyers_guide=include_buyers_guide)
                    
                    if products:
                        subcategory_data = {
                            "subcategory_url": subcategory_url,
                            "extraction_timestamp": datetime.now().isoformat(),
                            "products_count": len(products),
                            "products": products
                        }
                        
                        # Save data immediately after each subcategory extraction
                        saved_file = file_manager.save_subcategory_data(subcategory_data)
                        
                        # Calculate progress and ETA
                        elapsed_time = datetime.now() - start_time
                        avg_time_per_url = elapsed_time.total_seconds() / i
                        remaining_urls = len(subcategory_urls) - i
                        eta_seconds = remaining_urls * avg_time_per_url
                        eta_hours = eta_seconds / 3600
                        
                        logger.info(f"✅ Extracted and saved {len(products)} products")
                        logger.info(f"📄 Updated file: {os.path.basename(saved_file)}")
                        logger.info(f"📊 Overall Progress: {current_overall_progress}/{len(all_subcategory_urls)} ({(current_overall_progress/len(all_subcategory_urls)*100):.1f}%)")
                        logger.info(f"🔢 Total products saved: {file_manager.total_products_saved}")
                        logger.info(f"⏱️  ETA: {eta_hours:.1f} hours ({avg_time_per_url:.1f}s per URL)")
                        
                        successful_extractions += 1
                    else:
                        logger.warning("No products found on this page")
                        # Still save an entry to mark this URL as processed
                        subcategory_data = {
                            "subcategory_url": subcategory_url,
                            "extraction_timestamp": datetime.now().isoformat(),
                            "products_count": 0,
                            "products": [],
                            "note": "No products found on this page"
                        }
                        file_manager.save_subcategory_data(subcategory_data)
                        failed_extractions += 1
                
                except TimeoutException:
                    logger.warning("No product listings found on this page - might be empty or different structure")
                    # Save an entry to mark this URL as processed
                    subcategory_data = {
                        "subcategory_url": subcategory_url,
                        "extraction_timestamp": datetime.now().isoformat(),
                        "products_count": 0,
                        "products": [],
                        "note": "Page timeout or no product listings found"
                    }
                    file_manager.save_subcategory_data(subcategory_data)
                    failed_extractions += 1
                
                # Add delay between requests to be respectful
                if i < len(subcategory_urls):
                    logger.info(f"Waiting {delay_between_requests} seconds before next request...")
                    time.sleep(delay_between_requests)
                
                # Periodic connection check and progress report every 25 requests
                if i % 25 == 0:
                    logger.info("🔄 Performing periodic Tor connection check...")
                    try:
                        current_ip = tor_driver_instance.get_ip_address()
                        logger.info(f"Tor connection still active. Current IP: {current_ip}")
                    except Exception as e:
                        logger.warning(f"Could not verify Tor connection: {e}")
                    
                    # Progress checkpoint
                    total_elapsed = datetime.now() - start_time
                    logger.info(f"📈 Checkpoint - Processed {i} URLs in {total_elapsed}")
                
            except Exception as e:
                logger.error(f"Error processing subcategory {subcategory_url}: {e}")
                # Still save an entry to mark this URL as processed
                try:
                    subcategory_data = {
                        "subcategory_url": subcategory_url,
                        "extraction_timestamp": datetime.now().isoformat(),
                        "products_count": 0,
                        "products": [],
                        "error": str(e)
                    }
                    file_manager.save_subcategory_data(subcategory_data)
                except:
                    pass
                failed_extractions += 1
                continue
    
    except Exception as e:
        logger.error(f"An error occurred during processing: {e}")
    
    finally:
        # Close the browser
        logger.info("Closing Tor Browser...")
        tor_driver_instance.quit()
        logger.info("Browser closed.")
    
    # Finalize file manager (save any remaining data and mark as complete)
    final_file = file_manager.finalize()
    if final_file:
        logger.info(f"✅ Extraction completed. Final file: {final_file}")
    
    # Calculate total statistics including existing data
    total_existing_products = 0
    total_existing_subcategories = 0
    if resume_manager:
        resume_info = resume_manager.scan_existing_files()
        total_existing_products = resume_info['total_products_found']
        total_existing_subcategories = resume_info['total_subcategories_found']
    
    # Print comprehensive summary
    logger.info(f"\n{'='*60}")
    logger.info(f"🎯 EXTRACTION SUMMARY")
    logger.info(f"{'='*60}")
    logger.info(f"📂 Brand: {brand_name}")
    logger.info(f"📋 Total subcategories in brand: {len(all_subcategory_urls)}")
    
    if resume_manager and not force_restart:
        logger.info(f"🔄 Resume mode was active:")
        logger.info(f"   - Previously processed: {len(all_subcategory_urls) - len(subcategory_urls)}")
        logger.info(f"   - Processed this session: {len(subcategory_urls)}")
        logger.info(f"   - Existing products: {total_existing_products}")
        logger.info(f"   - New products this session: {file_manager.total_products_saved - total_existing_products}")
        logger.info(f"   - Total products now: {file_manager.total_products_saved}")
    else:
        logger.info(f"🆕 Fresh extraction (no resume):")
        logger.info(f"   - URLs processed this session: {successful_extractions + failed_extractions}")
        logger.info(f"   - Total products: {file_manager.total_products_saved}")
    
    logger.info(f"✅ Successful extractions this session: {successful_extractions}")
    logger.info(f"❌ Failed extractions this session: {failed_extractions}")
    logger.info(f"📄 Files created/updated: {file_manager.current_file_index}")
    logger.info(f"💾 Base output path: {base_output_file_path}")
    
    # Completion status
    if len(all_subcategory_urls) == (len(all_subcategory_urls) - len(subcategory_urls)) + successful_extractions + failed_extractions:
        logger.info(f"🎉 EXTRACTION COMPLETE - All subcategories processed!")
    else:
        remaining = len(all_subcategory_urls) - ((len(all_subcategory_urls) - len(subcategory_urls)) + successful_extractions + failed_extractions)
        logger.info(f"⚠️  EXTRACTION INCOMPLETE - {remaining} subcategories remaining")
    
    logger.info(f"{'='*60}")
    
    # Count products with successful buyer's guide extraction if applicable
    if include_buyers_guide:
        logger.info("🔍 Buyer's guide extraction was enabled")
    
    return {
        'brand_name': brand_name,
        'total_subcategories': len(all_subcategory_urls),
        'successful_extractions': successful_extractions,
        'failed_extractions': failed_extractions,
        'total_products': file_manager.total_products_saved,
        'files_created': file_manager.current_file_index,
        'base_output_path': base_output_file_path,
        'extraction_completed': (successful_extractions + failed_extractions) == len(subcategory_urls),
        'resume_mode_used': resume_manager is not None,
        'urls_processed_this_session': successful_extractions + failed_extractions,
        'urls_remaining': max(0, len(all_subcategory_urls) - ((len(all_subcategory_urls) - len(subcategory_urls)) + successful_extractions + failed_extractions))
    }


def create_progress_report(brand_file_path, output_dir=None):
    """Create a progress report for a brand showing what's been scraped and what remains."""
    
    brand_name = os.path.basename(brand_file_path).replace('rockauto_brands_', '').replace('.json', '')
    
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(os.path.dirname(brand_file_path)), 'Product_Data')
    
    base_output_file_path = os.path.join(output_dir, f'rockauto_brands_{brand_name}_products.json')
    
    logger.info(f"Creating progress report for brand: {brand_name}")
    
    # Initialize resume manager to scan existing files
    resume_manager = ResumeManager(base_output_file_path)
    
    # Extract all subcategory URLs from brand file
    all_urls = extract_subcategory_urls_from_brand_file(brand_file_path)
    
    # Get processed and unprocessed URLs
    unprocessed_urls = resume_manager.get_unprocessed_urls(all_urls)
    
    # Create report
    report = {
        "brand_name": brand_name,
        "report_timestamp": datetime.now().isoformat(),
        "total_subcategories": len(all_urls),
        "processed_subcategories": len(all_urls) - len(unprocessed_urls),
        "remaining_subcategories": len(unprocessed_urls),
        "completion_percentage": ((len(all_urls) - len(unprocessed_urls)) / len(all_urls) * 100) if all_urls else 0,
        "total_products_found": resume_manager.total_products_found,
        "existing_files": resume_manager.existing_files,
        "processed_urls": list(resume_manager.processed_urls),
        "remaining_urls": unprocessed_urls[:10],  # First 10 remaining URLs as sample
        "sample_note": "Only first 10 remaining URLs shown" if len(unprocessed_urls) > 10 else "All remaining URLs shown"
    }
    
    # Save report
    report_path = os.path.join(output_dir, f'progress_report_{brand_name}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
    
    try:
        os.makedirs(output_dir, exist_ok=True)
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Progress report saved: {report_path}")
        
        # Print summary
        logger.info(f"\n📊 PROGRESS REPORT - {brand_name}")
        logger.info(f"{'='*50}")
        logger.info(f"Total subcategories: {report['total_subcategories']}")
        logger.info(f"Processed: {report['processed_subcategories']}")
        logger.info(f"Remaining: {report['remaining_subcategories']}")
        logger.info(f"Progress: {report['completion_percentage']:.1f}%")
        logger.info(f"Products found: {report['total_products_found']}")
        logger.info(f"Files created: {len(report['existing_files'])}")
        logger.info(f"{'='*50}")
        
        return report
        
    except Exception as e:
        logger.error(f"Error creating progress report: {e}")
        return None


def main():
    """Main function to process brand files with Tor Browser and resume functionality"""
    
    # Configuration
    config = {
        'brands_data_dir': r"C:\Scraper\Part_Catalog_RockAuto_Products_Data\products\Brands_Data",
        'brand_file_name': "rockauto_brands_ACURA.json",
        'include_buyers_guide': True,
        'delay_between_requests': 3,
        'headless': False,  # Set to True for headless operation
        'tor_binary_path': None,  # Will auto-detect if None
        'tor_profile_path': None,  # Will auto-detect if None
        'force_restart': False,  # Set to True to ignore existing data and start fresh
        'create_report_only': False,  # Set to True to only create progress report without scraping
    }
    
    brand_file_path = os.path.join(config['brands_data_dir'], config['brand_file_name'])
    
    # Check if the brand file exists
    if not os.path.exists(brand_file_path):
        logger.error(f"Brand file not found: {brand_file_path}")
        logger.error("Please ensure the file exists in the Brands_Data directory")
        return
    
    # If only creating a progress report
    if config['create_report_only']:
        logger.info("Creating progress report only...")
        report = create_progress_report(brand_file_path)
        if report:
            logger.info("Progress report created successfully!")
        return
    
    logger.info("Starting RockAuto scraper with Tor Browser integration and resume functionality")
    logger.info(f"Processing brand file: {brand_file_path}")
    logger.info(f"Resume mode: {'Disabled (force restart)' if config['force_restart'] else 'Enabled'}")
    
    # Create progress report first
    logger.info("Creating initial progress report...")
    create_progress_report(brand_file_path)
    
    # Process the brand file
    try:
        results = process_brand_file_with_tor_resume(
            brand_file_path=brand_file_path,
            include_buyers_guide=config['include_buyers_guide'],
            delay_between_requests=config['delay_between_requests'],
            headless=config['headless'],
            tor_binary_path=config['tor_binary_path'],
            tor_profile_path=config['tor_profile_path'],
            force_restart=config['force_restart']
        )
        
        logger.info("Scraping completed successfully!")
        logger.info(f"Final results: {results}")
        
        # Create final progress report
        logger.info("Creating final progress report...")
        create_progress_report(brand_file_path)
        
    except KeyboardInterrupt:
        logger.info("Scraping interrupted by user. Progress has been saved.")
        logger.info("You can resume later by running the script again.")
        
        # Create interrupt progress report
        logger.info("Creating interrupt progress report...")
        create_progress_report(brand_file_path)
        
    except Exception as e:
        logger.error(f"Scraping failed with error: {e}")
        
        # Create error progress report
        logger.info("Creating error progress report...")
        create_progress_report(brand_file_path)
        raise


if __name__ == "__main__":
    main()