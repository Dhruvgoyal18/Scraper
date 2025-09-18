#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RockAuto Scraper with Tor Browser Integration and 5MB JSON Split

A comprehensive web scraper for RockAuto.com that uses Tor browser for anonymity and privacy.
Combines advanced catalog navigation with Tor browser automation for product details,
prices, stock information, and images. Automatically splits JSON files when they exceed 5MB.

Features:
- Tor Browser integration for anonymity
- Progressive scraping with year-level checkpoints
- Automatic JSON file splitting when exceeding 5MB
- Comprehensive catalog navigation (Brand -> Year -> Model -> SubModel -> Category -> SubCategory)
- Product information extraction
- Resume functionality from existing data

Author: Enhanced version with JSON splitting
License: AGPLv3
"""

import logging
import os
import sys
import time
import json
import re
import html
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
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


# JSON Split Configuration
MAX_JSON_SIZE_MB = 5
MAX_JSON_SIZE_BYTES = MAX_JSON_SIZE_MB * 1024 * 1024  # 5MB in bytes


class JSONSplitManager:
    """Manages JSON file splitting when files exceed size limits."""
    
    def __init__(self, max_size_mb: int = 5):
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.logger = logging.getLogger(f"{__name__}.JSONSplitManager")
    
    def get_json_size(self, data: Any) -> int:
        """Get the size of data when serialized to JSON."""
        try:
            json_string = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
            return len(json_string.encode('utf-8'))
        except Exception as e:
            self.logger.error(f"Error calculating JSON size: {e}")
            return 0
    
    def should_split(self, data: Any) -> bool:
        """Check if data size exceeds the limit."""
        size = self.get_json_size(data)
        return size > self.max_size_bytes
    
    def split_brand_data(self, brand_data: Dict) -> List[Dict]:
        """Split brand data into smaller chunks."""
        chunks = []
        current_chunk = {
            "id": brand_data.get("id"),
            "brand_name": brand_data.get("brand_name"),
            "brand_url": brand_data.get("brand_url"),
            "years": [],
            "chunk_info": {
                "is_split": True,
                "chunk_number": 1,
                "total_chunks": None
            }
        }
        
        for year in brand_data.get("years", []):
            # Add year to current chunk
            temp_chunk = current_chunk.copy()
            temp_chunk["years"] = current_chunk["years"] + [year]
            
            # Check if adding this year would exceed the limit
            if self.should_split(temp_chunk):
                # If current chunk is not empty, save it
                if current_chunk["years"]:
                    chunks.append(current_chunk)
                    
                    # Start new chunk
                    current_chunk = {
                        "id": brand_data.get("id"),
                        "brand_name": brand_data.get("brand_name"),
                        "brand_url": brand_data.get("brand_url"),
                        "years": [year],
                        "chunk_info": {
                            "is_split": True,
                            "chunk_number": len(chunks) + 1,
                            "total_chunks": None
                        }
                    }
                else:
                    # Single year is too large, need to split the year itself
                    year_chunks = self.split_year_data(year)
                    for i, year_chunk in enumerate(year_chunks):
                        chunk = {
                            "id": brand_data.get("id"),
                            "brand_name": brand_data.get("brand_name"),
                            "brand_url": brand_data.get("brand_url"),
                            "years": [year_chunk],
                            "chunk_info": {
                                "is_split": True,
                                "chunk_number": len(chunks) + 1,
                                "total_chunks": None,
                                "year_split": True,
                                "year_chunk": i + 1
                            }
                        }
                        chunks.append(chunk)
                        current_chunk = {
                            "id": brand_data.get("id"),
                            "brand_name": brand_data.get("brand_name"),
                            "brand_url": brand_data.get("brand_url"),
                            "years": [],
                            "chunk_info": {
                                "is_split": True,
                                "chunk_number": len(chunks) + 1,
                                "total_chunks": None
                            }
                        }
            else:
                current_chunk["years"].append(year)
        
        # Add the last chunk if it has data
        if current_chunk["years"]:
            chunks.append(current_chunk)
        
        # Update total chunks info
        for chunk in chunks:
            chunk["chunk_info"]["total_chunks"] = len(chunks)
        
        return chunks if len(chunks) > 1 else [brand_data]
    
    def split_year_data(self, year_data: Dict) -> List[Dict]:
        """Split year data into smaller chunks if it's too large."""
        chunks = []
        current_chunk = {
            "year_id": year_data.get("year_id"),
            "year": year_data.get("year"),
            "year_url": year_data.get("year_url"),
            "models": [],
            "chunk_info": {
                "is_year_split": True,
                "chunk_number": 1,
                "total_chunks": None
            }
        }
        
        for model in year_data.get("models", []):
            temp_chunk = current_chunk.copy()
            temp_chunk["models"] = current_chunk["models"] + [model]
            
            if self.should_split(temp_chunk):
                if current_chunk["models"]:
                    chunks.append(current_chunk)
                    current_chunk = {
                        "year_id": year_data.get("year_id"),
                        "year": year_data.get("year"),
                        "year_url": year_data.get("year_url"),
                        "models": [model],
                        "chunk_info": {
                            "is_year_split": True,
                            "chunk_number": len(chunks) + 1,
                            "total_chunks": None
                        }
                    }
                else:
                    # Single model is too large, add it anyway but log warning
                    self.logger.warning(f"Single model is very large: {model.get('model_name', 'Unknown')}")
                    current_chunk["models"].append(model)
            else:
                current_chunk["models"].append(model)
        
        if current_chunk["models"]:
            chunks.append(current_chunk)
        
        # Update total chunks info
        for chunk in chunks:
            chunk["chunk_info"]["total_chunks"] = len(chunks)
        
        return chunks if len(chunks) > 1 else [year_data]
    
    def split_product_links(self, product_links: List[Dict]) -> List[List[Dict]]:
        """Split product links into smaller chunks."""
        if not product_links:
            return []
        
        chunks = []
        current_chunk = []
        
        for product in product_links:
            temp_chunk = current_chunk + [product]
            
            if self.get_json_size(temp_chunk) > self.max_size_bytes:
                if current_chunk:
                    chunks.append(current_chunk)
                    current_chunk = [product]
                else:
                    # Single product is too large, add it anyway
                    chunks.append([product])
                    current_chunk = []
            else:
                current_chunk.append(product)
        
        if current_chunk:
            chunks.append(current_chunk)
        
        return chunks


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

def extract_products_from_brand(brand):
    """Extract all product links from a brand's data structure."""
    products = []
    try:
        for year in brand.get("years", []):
            for model in year.get("models", []):
                for submodel in model.get("submodels", []):
                    for category in submodel.get("categories", []):
                        for subcategory in category.get("subcategories", []):
                            products.extend(subcategory.get("products", []))
        return products
    except Exception as e:
        logging.error(f"Error extracting products from brand: {e}")
        return []

def resume_from_existing_data_with_split(output_dir='rockauto_data'):
    """Load and consolidate all existing brand data files, handling split files."""
    try:
        if not os.path.exists(output_dir):
            return [], []
        
        all_brands = []
        all_product_links = []
        
        # Get all brand files (both single files and manifest files)
        all_files = os.listdir(output_dir)
        brand_files = [f for f in all_files if f.startswith('rockauto_brands_') and f.endswith('.json')]
        manifest_files = [f for f in brand_files if f.endswith('_manifest.json')]
        regular_brand_files = [f for f in brand_files if not f.endswith('_manifest.json') and not '_chunk_' in f]
        
        processed_brands = set()
        
        if not (manifest_files or regular_brand_files):
            return [], []
        
        print(f"Found {len(manifest_files)} split brands and {len(regular_brand_files)} regular brands. Loading...")
        
        # Process manifest files (split brands)
        for manifest_file in manifest_files:
            try:
                brand_name_match = re.search(r'rockauto_brands_(.+?)_manifest\.json', manifest_file)
                if not brand_name_match:
                    continue
                    
                safe_brand_name = brand_name_match.group(1)
                
                if safe_brand_name in processed_brands:
                    continue
                    
                filepath = os.path.join(output_dir, manifest_file)
                with open(filepath, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)
                
                # Load all chunks and merge them
                merged_brand_data = {
                    "id": None,
                    "brand_name": manifest.get("brand_name", safe_brand_name.replace('_', ' ')),
                    "brand_url": None,
                    "years": []
                }
                
                chunks_loaded = 0
                for chunk_file in manifest.get("chunk_files", []):
                    chunk_filepath = os.path.join(output_dir, chunk_file)
                    if os.path.exists(chunk_filepath):
                        with open(chunk_filepath, 'r', encoding='utf-8') as f:
                            chunk_data = json.load(f)
                        
                        # Merge chunk data
                        if not merged_brand_data["id"]:
                            merged_brand_data["id"] = chunk_data.get("id")
                            merged_brand_data["brand_url"] = chunk_data.get("brand_url")
                        
                        merged_brand_data["years"].extend(chunk_data.get("years", []))
                        chunks_loaded += 1
                    else:
                        logging.warning(f"Chunk file not found: {chunk_file}")
                
                normalized_brand = normalize_brand_data(merged_brand_data)
                if normalized_brand and chunks_loaded > 0:
                    all_brands.append(normalized_brand)
                    
                    brand_products = extract_products_from_brand(normalized_brand)
                    all_product_links.extend(brand_products)
                    
                    brand_name = normalized_brand.get('brand_name', 'Unknown Brand')
                    processed_brands.add(safe_brand_name)
                    
                    print(f"  ✓ Loaded {brand_name} (split): {len(normalized_brand.get('years', []))} years from {chunks_loaded} chunks")
                else:
                    print(f"  ✗ Failed to load split brand data from {manifest_file}")
                
            except Exception as e:
                logging.error(f"Error loading split brand file {manifest_file}: {e}")
                print(f"  ✗ Error loading {manifest_file}: {e}")
                continue
        
        # Process regular brand files
        for brand_file in regular_brand_files:
            try:
                brand_name_match = re.search(r'rockauto_brands_(.+?)\.json', brand_file)
                if not brand_name_match:
                    continue
                    
                safe_brand_name = brand_name_match.group(1)
                
                if safe_brand_name in processed_brands:
                    continue
                
                filepath = os.path.join(output_dir, brand_file)
                with open(filepath, 'r', encoding='utf-8') as f:
                    brand_data = json.load(f)
                
                normalized_brand = normalize_brand_data(brand_data)
                if normalized_brand:
                    all_brands.append(normalized_brand)
                    
                    brand_products = extract_products_from_brand(normalized_brand)
                    all_product_links.extend(brand_products)
                    
                    brand_name = normalized_brand.get('brand_name', 'Unknown Brand')
                    processed_brands.add(safe_brand_name)
                    
                    print(f"  ✓ Loaded {brand_name}: {len(normalized_brand.get('years', []))} years")
                else:
                    print(f"  ✗ Failed to normalize brand data from {brand_file}")
                
            except Exception as e:
                logging.error(f"Error loading brand file {brand_file}: {e}")
                print(f"  ✗ Error loading {brand_file}: {e}")
                continue
        
        print(f"Successfully loaded {len(all_brands)} brands with {len(all_product_links)} total product links")
        return all_brands, all_product_links
        
    except Exception as e:
        logging.error(f"Error in resume_from_existing_data_with_split: {e}")
        return [], []

# Output and utility functions
def save_catalog_data_with_split(data, filename='rockauto_catalog.json', split_manager=None):
    """Save catalog data to JSON file with automatic splitting."""
    if not split_manager:
        split_manager = JSONSplitManager()
        
    try:
        if split_manager.should_split(data):
            logging.info(f"Catalog data exceeds {MAX_JSON_SIZE_MB}MB, splitting...")
            
            # Split brands into chunks
            brand_chunks = []
            current_chunk = []
            
            for brand in data:
                temp_chunk = current_chunk + [brand]
                
                if split_manager.should_split(temp_chunk):
                    if current_chunk:
                        brand_chunks.append(current_chunk)
                        current_chunk = [brand]
                    else:
                        # Single brand is too large, add it anyway
                        logging.warning(f"Single brand is very large: {brand.get('brand_name', 'Unknown')}")
                        brand_chunks.append([brand])
                        current_chunk = []
                else:
                    current_chunk.append(brand)
            
            if current_chunk:
                brand_chunks.append(current_chunk)
            
            # Save each chunk
            base_filename = filename.replace('.json', '')
            saved_files = []
            
            for i, chunk in enumerate(brand_chunks, 1):
                chunk_filename = f'{base_filename}_chunk_{i}_of_{len(brand_chunks)}.json'
                
                with open(chunk_filename, 'w', encoding='utf-8') as f:
                    json.dump(chunk, f, indent=2, ensure_ascii=False)
                
                saved_files.append(chunk_filename)
                size_mb = split_manager.get_json_size(chunk) / (1024 * 1024)
                logging.info(f"Saved catalog chunk {i}/{len(brand_chunks)} to {chunk_filename} (size: {size_mb:.2f}MB)")
                print(f"Saved catalog chunk {i}/{len(brand_chunks)} to {chunk_filename} (size: {size_mb:.2f}MB)")
            
            # Save manifest
            manifest = {
                "is_split": True,
                "total_chunks": len(brand_chunks),
                "chunk_files": [os.path.basename(f) for f in saved_files],
                "total_brands": len(data),
                "created_at": datetime.now().isoformat()
            }
            
            manifest_filename = f'{base_filename}_manifest.json'
            with open(manifest_filename, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, indent=2, ensure_ascii=False)
            
            logging.info(f"Catalog data split and saved to {len(saved_files)} files")
            print(f"Catalog data split and saved to {len(saved_files)} files with manifest: {manifest_filename}")
        else:
            # Save normally
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            size_mb = split_manager.get_json_size(data) / (1024 * 1024)
            logging.info(f"Catalog data saved to {filename} (size: {size_mb:.2f}MB)")
            print(f"Catalog data saved to {filename} (size: {size_mb:.2f}MB)")
            
    except Exception as e:
        logging.error(f"Error saving catalog data: {e}")
        print(f"Error saving catalog data: {e}")

def save_product_links_with_split(links, filename='rockauto_product_links.json', split_manager=None):
    """Save product links to JSON file(s) with automatic splitting."""
    if not split_manager:
        split_manager = JSONSplitManager()
        
    try:
        if split_manager.should_split(links):
            logging.info(f"Product links data exceeds {MAX_JSON_SIZE_MB}MB, splitting...")
            
            product_chunks = split_manager.split_product_links(links)
            base_filename = filename.replace('.json', '')
            saved_files = []
            
            for i, chunk in enumerate(product_chunks, 1):
                chunk_filename = f'{base_filename}_chunk_{i}_of_{len(product_chunks)}.json'
                
                with open(chunk_filename, 'w', encoding='utf-8') as f:
                    json.dump(chunk, f, indent=2, ensure_ascii=False)
                
                saved_files.append(chunk_filename)
                size_mb = split_manager.get_json_size(chunk) / (1024 * 1024)
                logging.info(f"Saved product links chunk {i}/{len(product_chunks)} to {chunk_filename} (size: {size_mb:.2f}MB)")
                print(f"Saved product links chunk {i}/{len(product_chunks)} to {chunk_filename} (size: {size_mb:.2f}MB)")
            
            # Save manifest
            manifest = {
                "is_split": True,
                "total_chunks": len(product_chunks),
                "chunk_files": [os.path.basename(f) for f in saved_files],
                "total_products": len(links),
                "created_at": datetime.now().isoformat()
            }
            
            manifest_filename = f'{base_filename}_manifest.json'
            with open(manifest_filename, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, indent=2, ensure_ascii=False)
            
            logging.info(f"Product links split and saved to {len(saved_files)} files")
            print(f"Product links split and saved to {len(saved_files)} files with manifest: {manifest_filename}")
        else:
            # Save normally
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(links, f, indent=2, ensure_ascii=False)
            size_mb = split_manager.get_json_size(links) / (1024 * 1024)
            logging.info(f"Product links saved to {filename} (size: {size_mb:.2f}MB)")
            print(f"Product links saved to {filename} (size: {size_mb:.2f}MB)")
            
    except Exception as e:
        logging.error(f"Error saving product links: {e}")
        print(f"Error saving product links: {e}")

def get_catalog_stats(data, product_links):
    """Get statistics about the scraped catalog."""
    def count_nodes_schema(nodes):
        count = len(nodes)
        products_count = 0
        
        for node in nodes:
            if "years" in node:  # Brand
                for year in node["years"]:
                    count += 1
                    for model in year.get("models", []):
                        count += 1
                        for submodel in model.get("submodels", []):
                            count += 1
                            for category in submodel.get("categories", []):
                                count += 1
                                for subcategory in category.get("subcategories", []):
                                    count += 1
                                    products_count += len(subcategory.get("products", []))
        
        return count, products_count
    
    total_nodes, embedded_products = count_nodes_schema(data)
    brands = len(data)
    
    total_years = 0
    total_models = 0
    
    try:
        total_years = sum(len(brand.get("years", [])) for brand in data)
        total_models = sum(
            len(year.get("models", []))
            for brand in data
            for year in brand.get("years", [])
        )
    except Exception as e:
        logging.error(f"Error calculating stats: {e}")
    
    return {
        'total_brands': brands,
        'total_years': total_years,
        'total_models': total_models,
        'total_nodes': total_nodes,
        'total_product_links': len(product_links),
        'embedded_products': embedded_products
    }

def print_progress_summary(data, product_links, split_manager=None):
    """Print a summary of scraping progress with size information."""
    if not split_manager:
        split_manager = JSONSplitManager()
        
    stats = get_catalog_stats(data, product_links)
    
    # Calculate sizes
    catalog_size_mb = split_manager.get_json_size(data) / (1024 * 1024)
    products_size_mb = split_manager.get_json_size(product_links) / (1024 * 1024)
    
    print(f"\n{'='*50}")
    print(f"SCRAPING PROGRESS SUMMARY")
    print(f"{'='*50}")
    print(f"Brands processed: {stats['total_brands']}")
    print(f"Years processed: {stats['total_years']}")
    print(f"Models processed: {stats['total_models']}")
    print(f"Total nodes: {stats['total_nodes']}")
    print(f"Product info links found: {stats['total_product_links']}")
    print(f"Embedded products: {stats['embedded_products']}")
    print(f"")
    print(f"Data Sizes:")
    print(f"  Catalog data: {catalog_size_mb:.2f}MB")
    print(f"  Product links: {products_size_mb:.2f}MB")
    print(f"  Total size: {(catalog_size_mb + products_size_mb):.2f}MB")
    print(f"")
    
    if catalog_size_mb > MAX_JSON_SIZE_MB:
        print(f"  ⚠️  Catalog data exceeds {MAX_JSON_SIZE_MB}MB limit - will be split")
    if products_size_mb > MAX_JSON_SIZE_MB:
        print(f"  ⚠️  Product links exceed {MAX_JSON_SIZE_MB}MB limit - will be split")
    
    print(f"\nBrand Details:")
    for i, brand in enumerate(data, 1):
        brand_name = (brand.get('brand_name') or 
                     brand.get('label') or 
                     brand.get('name') or 
                     f"Unknown Brand {i}")
        
        brand_years = len(brand.get("years", []))
        brand_models = sum(len(year.get("models", [])) for year in brand.get("years", []))
        brand_size_mb = split_manager.get_json_size(brand) / (1024 * 1024)
        size_indicator = "📦" if brand_size_mb > MAX_JSON_SIZE_MB else ""
        print(f"  {i}. {brand_name}: {brand_years} years, {brand_models} models ({brand_size_mb:.2f}MB) {size_indicator}")
    
    print(f"{'='*50}")


class RockAutoTorScraper:
    """Main scraper class integrating Tor browser with RockAuto scraping and JSON splitting."""
    
    def __init__(self, 
                 base_url="https://www.rockauto.com",
                 delay=2,
                 log_file="rockauto_tor_scraper.log",
                 headless=False,
                 window_size=(1200, 800),
                 use_tor=True,
                 max_json_size_mb=5):
        """
        Initialize the RockAuto Tor Scraper with JSON splitting.
        
        Args:
            base_url: Base URL for RockAuto
            delay: Delay between requests
            log_file: Log file path
            headless: Run browser in headless mode
            window_size: Browser window size
            use_tor: Whether to use Tor browser (if False, uses regular Firefox)
            max_json_size_mb: Maximum JSON file size before splitting
        """
        self.base_url = base_url
        self.delay = delay
        self.log_file = log_file
        self.headless = headless
        self.window_size = window_size
        self.use_tor = use_tor
        self.tor_driver = None
        self.driver = None
        self.split_manager = JSONSplitManager(max_json_size_mb)
        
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
        
        file_handler = RotatingFileHandler(
            self.log_file, 
            maxBytes=10*1024*1024,
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(detailed_formatter)
        
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(console_formatter)
        
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        self.logger.info("="*60)
        self.logger.info("RockAutoTorScraper with JSON Splitting initialized")
        self.logger.info(f"Log file: {self.log_file}")
        self.logger.info(f"Base URL: {self.base_url}")
        self.logger.info(f"Request delay: {self.delay}s")
        self.logger.info(f"Headless mode: {self.headless}")
        self.logger.info(f"Using Tor: {self.use_tor}")
        self.logger.info(f"Max JSON size: {self.split_manager.max_size_bytes / (1024*1024):.1f}MB")
        self.logger.info("="*60)

    def start_browser(self) -> bool:
        """Start browser (Tor or regular Firefox)."""
        try:
            if self.use_tor:
                self.logger.info("Starting Tor Browser...")
                
                self.tor_driver = TorBrowserDriver(
                    headless=self.headless,
                    window_size=self.window_size
                )
                
                self.driver = self.tor_driver.start()
                
                tor_working = self.tor_driver.check_tor_connection()
                
                if tor_working:
                    self.logger.info("Tor is working correctly!")
                    ip = self.tor_driver.get_ip_address()
                    if ip:
                        self.logger.info(f"Your Tor IP address is: {ip}")
                else:
                    self.logger.warning("Tor connection verification failed, but continuing anyway...")
                
                return True
            else:
                self.logger.info("Starting regular Firefox browser...")
                
                options = Options()
                if self.headless:
                    options.add_argument('--headless')
                
                options.add_argument('--no-sandbox')
                options.add_argument('--disable-dev-shm-usage')
                options.add_argument(f'--window-size={self.window_size[0]},{self.window_size[1]}')
                
                service = Service()
                self.driver = webdriver.Firefox(service=service, options=options)
                self.driver.set_window_size(*self.window_size)
                
                self.logger.info("Regular Firefox browser started successfully")
                return True
                
        except Exception as e:
            self.logger.error(f"Error starting browser: {e}")
            return False

    def stop_browser(self):
        """Stop browser."""
        if self.tor_driver:
            self.tor_driver.quit()
            self.tor_driver = None
        elif self.driver:
            self.driver.quit()
            self.driver = None
        
        self.logger.info("Browser stopped")

    def scrape_catalog(self, max_brands=None, max_depth=6, resume_existing=True):
        """
        Scrape the RockAuto catalog with automatic JSON splitting.
        
        Args:
            max_brands: Maximum number of brands to scrape (None for all)
            max_depth: Maximum navigation depth
            resume_existing: Whether to resume from existing data
            
        Returns:
            Tuple of (catalog_data, product_links)
        """
        catalog_url = f"{self.base_url}/en/catalog"
        
        existing_data = []
        existing_product_links = []
        
        if resume_existing:
            self.logger.info("Checking for existing data...")
            existing_data, existing_product_links = resume_from_existing_data_with_split()
            
            if existing_data:
                print_progress_summary(existing_data, existing_product_links, self.split_manager)
                response = input("\nDo you want to continue scraping from where you left off? (y/n): ").strip().lower()
                if response != 'y':
                    self.logger.info("Scraping cancelled by user.")
                    return existing_data, existing_product_links
        
        try:
            self.logger.info(f"Opening catalog page: {catalog_url}")
            print(f"Opening catalog page: {catalog_url}")
            self.driver.get(catalog_url)
            
            time.sleep(2)
            
            print(f"\nScraping catalog with automatic JSON splitting...")
            print(f"- Max brands: {max_brands or 'all'}")
            print(f"- Max depth: {max_depth}")
            print(f"- Using Tor: {self.use_tor}")
            print(f"- Max JSON file size: {self.split_manager.max_size_bytes / (1024*1024):.1f}MB")
            print(f"- Progress saved after each year completion")
            print(f"- Files will be automatically split when they exceed size limit")
            
            new_data, new_product_links = scrape_rockauto_catalog(
                self.driver, self.base_url, 
                max_brands=max_brands, 
                max_depth=max_depth,
                split_manager=self.split_manager
            )
            
            all_data = existing_data + new_data
            all_product_links = existing_product_links + new_product_links
            
            if all_data or all_product_links:
                print_progress_summary(all_data, all_product_links, self.split_manager)
                
                print(f"\nSaving final data with automatic splitting...")
                save_catalog_data_with_split(all_data, 'rockauto_catalog_tor_final.json', self.split_manager)
                save_product_links_with_split(all_product_links, 'rockauto_product_info_links_tor_final.json', self.split_manager)
                
                save_consolidated_progress_with_split(all_data, all_product_links, split_manager=self.split_manager)
                
                print(f"\n✓ Scraping completed successfully with Tor and automatic file splitting!")
                print(f"✓ Individual brand files: rockauto_data/rockauto_brands_*.json")
                print(f"✓ Final catalog files: rockauto_catalog_tor_final*.json")
                print(f"✓ Final product files: rockauto_product_info_links_tor_final*.json")
                print(f"✓ Files are automatically split when exceeding {self.split_manager.max_size_bytes / (1024*1024):.1f}MB")
                
                return all_data, all_product_links
            else:
                self.logger.warning("No data was scraped")
                return [], []
                
        except Exception as e:
            self.logger.error(f"Error during catalog scraping: {e}")
            return existing_data, existing_product_links


def main():
    """Main function to run the Tor-enabled scraper with JSON splitting."""
    print("="*60)
    print("ROCKAUTO TOR SCRAPER WITH 5MB JSON SPLITTING")
    print("="*60)
    
    # Configuration
    MAX_BRANDS = None  # Set to None to scrape all brands, or a number to limit
    MAX_DEPTH = 6      # Brand -> Year -> Model -> SubModel -> Category -> SubCategory
    RESUME_FROM_EXISTING = True
    USE_TOR = True     # Set to False to use regular Firefox instead
    HEADLESS = False   # Set to True to run without GUI
    MAX_JSON_SIZE_MB = 5  # Maximum JSON file size in MB before splitting
    
    print(f"Configuration:")
    print(f"  Max Brands: {MAX_BRANDS or 'All'}")
    print(f"  Max Depth: {MAX_DEPTH}")
    print(f"  Resume from existing: {RESUME_FROM_EXISTING}")
    print(f"  Use Tor Browser: {USE_TOR}")
    print(f"  Headless mode: {HEADLESS}")
    print(f"  Max JSON file size: {MAX_JSON_SIZE_MB}MB")
    print(f"  Products fetched at max depth: {MAX_DEPTH}")
    print(f"  Auto-split files when exceeding size limit: ✓")
    print("="*60)
    
    # Initialize scraper
    scraper = RockAutoTorScraper(
        headless=HEADLESS,
        use_tor=USE_TOR,
        window_size=(1200, 800),
        max_json_size_mb=MAX_JSON_SIZE_MB
    )
    
    try:
        # Start browser
        if not scraper.start_browser():
            print("Failed to start browser. Exiting.")
            return
        
        print(f"\n{'Tor browser' if USE_TOR else 'Firefox browser'} started successfully!")
        
        # Scrape catalog
        catalog_data, product_links = scraper.scrape_catalog(
            max_brands=MAX_BRANDS,
            max_depth=MAX_DEPTH,
            resume_existing=RESUME_FROM_EXISTING
        )
        
        if catalog_data or product_links:
            print(f"\n✓ Scraping completed successfully!")
            print(f"✓ Total brands: {len(catalog_data)}")
            print(f"✓ Total product links: {len(product_links)}")
            
            # Final size summary
            catalog_size_mb = scraper.split_manager.get_json_size(catalog_data) / (1024 * 1024)
            products_size_mb = scraper.split_manager.get_json_size(product_links) / (1024 * 1024)
            print(f"✓ Final data sizes: Catalog {catalog_size_mb:.2f}MB, Products {products_size_mb:.2f}MB")
            
            if catalog_size_mb > MAX_JSON_SIZE_MB or products_size_mb > MAX_JSON_SIZE_MB:
                print(f"✓ Large files were automatically split into smaller chunks")
        else:
            print("No data was scraped")
            
    except KeyboardInterrupt:
        print("\n\nScraping interrupted by user")
        print("Progress has been saved. You can resume by running the script again.")
        scraper.logger.info("Scraping interrupted by user")
    except Exception as e:
        print(f"\nError during scraping: {e}")
        scraper.logger.error(f"Error during scraping: {e}")
        print("Progress has been saved. You can resume by running the script again.")
    finally:
        print("\nClosing browser...")
        scraper.stop_browser()
        print("Done!")


if __name__ == "__main__":
    main()
    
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
            time.sleep(2)
            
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
            wait = WebDriverWait(self.driver, 10)
            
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


# -- Helper Functions (from original scraper) -----------------------------------------------------------------

def _parse_jsn(node):
    """Return parsed JSON from the input[id^='jsn'] stored inside a ranavnode, or {}."""
    try:
        raw = node.find_element(By.CSS_SELECTOR, "input[id^='jsn']").get_attribute("value")
        raw = html.unescape(raw)
        return json.loads(raw)
    except Exception:
        return {}

def _node_id(node):
    """Return the raw id attribute (e.g. 'nav[323]') and the numeric index '323' if present."""
    id_attr = node.get_attribute("id") or ""
    m = re.search(r'\[(\d+)\]', id_attr)
    return id_attr, (m.group(1) if m else None)

def _click_toggle_and_wait(driver, node, timeout=5):
    """Click the toggle inside the node and wait for children to load."""
    try:
        toggle = node.find_element(By.CSS_SELECTOR,
                                   "div.ranavouter td.ncollapsedicon a, div.ranavouter td.nexpandedicon a")
    except NoSuchElementException:
        logging.debug("No toggle found for node")
        return

    _, idx = _node_id(node)
    
    try:
        driver.execute_script("arguments[0].click();", toggle)
        time.sleep(1)
        
        if idx:
            xpath = f"//div[@id='navchildren[{idx}]']//div[contains(@class,'ranavnode')]"
        else:
            xpath = ".//div[contains(@class,'nchildren')]//div[contains(@class,'ranavnode')]"
        
        WebDriverWait(driver, timeout).until(
            EC.presence_of_all_elements_located((By.XPATH, xpath))
        )
        
    except TimeoutException:
        logging.warning(f"Timeout waiting for children to load after clicking toggle")
    except Exception as e:
        logging.error(f"Error clicking toggle: {e}")

def _refind_by_id(driver, node_id):
    """Re-find node by its id, returning a fresh WebElement."""
    try:
        return driver.find_element(By.XPATH, f"//div[@id='{node_id}']")
    except NoSuchElementException:
        logging.error(f"Could not re-find node with id: {node_id}")
        return None

def is_product_listing_page(driver):
    """Check if current page contains product listings."""
    try:
        product_containers = driver.find_elements(By.CSS_SELECTOR, "tbody[id^='listingcontainer']")
        return len(product_containers) > 0
    except:
        return False

def extract_product_info_links(driver, base_url):
    """Extract all product info links from the current product listing page."""
    products = []
    
    try:
        if not is_product_listing_page(driver):
            return products
        
        WebDriverWait(driver, 2).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "tbody[id^='listingcontainer']"))
        )
        
        product_containers = driver.find_elements(By.CSS_SELECTOR, "tbody[id^='listingcontainer']")
        
        for i, container in enumerate(product_containers):
            try:
                product = {
                    "product_id": container.get_attribute("id") or f"product_{i}",
                    "product_name": None,
                    "product_url": None,
                    "price": None,
                    "description": None,
                    "availability": None,
                    "manufacturer": None,
                    "part_number": None,
                    "buyers_guide": {
                        "applicable_vehicles": []
                    }
                }
                
                # Extract manufacturer
                try:
                    manufacturer_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-manufacturer")
                    product["manufacturer"] = manufacturer_elem.text.strip()
                except:
                    pass
                
                # Extract part number
                try:
                    part_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-partnumber")
                    product["part_number"] = part_elem.text.strip()
                except:
                    pass
                
                # Extract product name
                try:
                    desc_elem = container.find_element(By.CSS_SELECTOR, ".listing-text-row, .listing-final-description")
                    product["description"] = desc_elem.text.strip()
                    product["product_name"] = product["description"][:50] + "..." if len(product["description"]) > 50 else product["description"]
                except:
                    if product["manufacturer"] and product["part_number"]:
                        product["product_name"] = f"{product['manufacturer']} {product['part_number']}"
                
                # Extract price
                try:
                    price_elem = container.find_element(By.CSS_SELECTOR, ".listing-final-price, .price")
                    product["price"] = price_elem.text.strip()
                except:
                    pass
                
                # Extract availability
                try:
                    avail_elem = container.find_element(By.CSS_SELECTOR, ".listing-availability, .availability")
                    product["availability"] = avail_elem.text.strip()
                except:
                    pass
                
                # Extract "More Info" link
                try:
                    info_link = container.find_element(By.CSS_SELECTOR, ".ra-btn-moreinfo")
                    href = info_link.get_attribute("href")
                    if href:
                        product["product_url"] = href
                except:
                    pass
                
                products.append(product)
                
            except Exception as e:
                logging.error(f"Error extracting product info from container {i}: {e}")
                continue
                
        logging.info(f"Found {len(products)} product info links on page")
        
    except Exception as e:
        logging.error(f"Error extracting product info links: {e}")
    
    return products

def check_for_products_at_max_depth(driver, node, base_url, max_depth, current_depth):
    """Check for products only when we've reached max depth by clicking the link."""
    products = []
    
    try:
        label_el = node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
        href = label_el.get_attribute("href")
        label = label_el.text.strip()
        
        if not href:
            return products
            
        logging.info(f"{'  ' * current_depth}Checking for products at max depth: {label}")
        
        current_url = driver.current_url
        target_url = urljoin(base_url, href)
        
        driver.get(target_url)
        time.sleep(1)
        
        if is_product_listing_page(driver):
            logging.info(f"{'  ' * current_depth}Found product listing page at max depth: {label}")
            products = extract_product_info_links(driver, base_url)
            
            if products:
                logging.info(f"{'  ' * current_depth}Collected {len(products)} product links from {label}")
        else:
            logging.info(f"{'  ' * current_depth}No products found at max depth for: {label}")
        
        driver.get(current_url)
        time.sleep(1)
        
    except Exception as e:
        logging.error(f"Error checking for products at max depth in {label}: {e}")
        try:
            driver.get(current_url)
            time.sleep(1)
        except:
            pass
    
    return products

def convert_to_schema_format(data, depth):
    """Convert scraped data to the required schema format."""
    if not data:
        return None
        
    label = data.get("label", "")
    url = data.get("url", None)
    node_id = data.get("meta", {}).get("id") or f"node_{depth}_{hash(label) % 10000}"
    
    if depth == 0:  # Brand
        return {
            "id": str(node_id),
            "brand_name": label,
            "brand_url": url,
            "years": []
        }
    elif depth == 1:  # Year
        return {
            "year_id": str(node_id),
            "year": label,
            "year_url": url,
            "models": []
        }
    elif depth == 2:  # Model
        return {
            "model_id": str(node_id),
            "model_name": label,
            "model_url": url,
            "submodels": []
        }
    elif depth == 3:  # Submodel
        return {
            "submodel_id": str(node_id),
            "submodel_name": label,
            "submodel_url": url,
            "categories": []
        }
    elif depth == 4:  # Category
        return {
            "category_id": str(node_id),
            "category_name": label,
            "category_url": url,
            "subcategories": []
        }
    elif depth == 5:  # Subcategory
        return {
            "subcategory_id": str(node_id),
            "subcategory_name": label,
            "subcategory_url": url,
            "products": data.get("product_links", [])
        }
    
    return None

def scrape_node(driver, node, base_url, max_depth=6, depth=0, all_product_links=None):
    """Recursively scrape a ranavnode and its children."""
    if all_product_links is None:
        all_product_links = []
    
    if not node:
        return None
        
    try:
        id_attr, idx = _node_id(node)
        meta = _parse_jsn(node)
        
        label_el = node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
        label = label_el.text.strip()
        href = label_el.get_attribute("href")
        
        logging.info(f"{'  ' * depth}Processing: {label} (depth: {depth}/{max_depth})")
        
    except NoSuchElementException as e:
        logging.warning(f"Missing required elements in node: {e}")
        return None
    except StaleElementReferenceException:
        logging.warning("Stale element reference, skipping node")
        return None

    result = {
        "label": label,
        "url": urljoin(base_url, href) if href else None,
        "meta": meta,
        "children": [],
        "product_links": []
    }

    # Check for products ONLY when we've reached the maximum depth
    if depth >= max_depth:
        logging.info(f"{'  ' * depth}Reached max depth ({max_depth}) for {label}, checking for products...")
        
        if href:
            product_links = check_for_products_at_max_depth(driver, node, base_url, max_depth, depth)
            
            if product_links:
                result["product_links"] = product_links
                all_product_links.extend(product_links)
                logging.info(f"{'  ' * depth}Collected {len(product_links)} product links from {label}")
        
        return result

    # Continue navigation if we haven't reached max depth yet
    try:
        child_container = node.find_element(By.CSS_SELECTOR, "div.nchildren")
    except NoSuchElementException:
        if href:
            logging.info(f"{'  ' * depth}Leaf node before max depth, checking for products: {label}")
            product_links = check_for_products_at_max_depth(driver, node, base_url, max_depth, depth)
            
            if product_links:
                result["product_links"] = product_links
                all_product_links.extend(product_links)
                logging.info(f"{'  ' * depth}Collected {len(product_links)} product links from leaf node {label}")
        
        return result

    # Check if children need to be expanded
    loaded = meta.get("loaded", False)
    expanded = meta.get("expanded", False)
    
    if (not loaded) or (not expanded):
        logging.info(f"{'  ' * depth}Expanding {label}...")
        try:
            _click_toggle_and_wait(driver, node, timeout=5)
            
            if id_attr:
                node = _refind_by_id(driver, id_attr)
                if node:
                    meta = _parse_jsn(node)
                    result["meta"] = meta
                    child_container = node.find_element(By.CSS_SELECTOR, "div.nchildren")
                else:
                    logging.error(f"Could not re-find node {id_attr} after expanding")
                    return result
            
        except TimeoutException:
            logging.warning(f"Timeout while expanding node {id_attr} / {label}")
            return result
        except Exception as e:
            logging.error(f"Error expanding node {label}: {e}")
            return result

    # Gather child ranavnodes
    try:
        child_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
        child_ids = [cd.get_attribute("id") for cd in child_divs if cd.get_attribute("id")]
        
        logging.info(f"{'  ' * depth}Found {len(child_ids)} children for {label}")
        
        for child_id in child_ids:
            try:
                child_node = _refind_by_id(driver, child_id)
                if child_node:
                    child_data = scrape_node(driver, child_node, base_url, 
                                           max_depth=max_depth, depth=depth+1, 
                                           all_product_links=all_product_links)
                    if child_data:
                        result["children"].append(child_data)
                else:
                    logging.warning(f"Could not find child node: {child_id}")
                    
            except Exception as e:
                logging.error(f"Error processing child {child_id}: {e}")
                continue
                
    except Exception as e:
        logging.error(f"Error gathering children for {label}: {e}")

    return result

def transform_to_schema_recursive(data, depth=0):
    """Transform scraped data to schema format recursively."""
    if not data:
        return None
    
    schema_node = convert_to_schema_format(data, depth)
    if not schema_node:
        return None
    
    if depth == 0 and "years" in schema_node:  # Brand
        for child in data.get("children", []):
            year_node = transform_to_schema_recursive(child, depth + 1)
            if year_node:
                schema_node["years"].append(year_node)
    elif depth == 1 and "models" in schema_node:  # Year
        for child in data.get("children", []):
            model_node = transform_to_schema_recursive(child, depth + 1)
            if model_node:
                schema_node["models"].append(model_node)
    elif depth == 2 and "submodels" in schema_node:  # Model
        for child in data.get("children", []):
            submodel_node = transform_to_schema_recursive(child, depth + 1)
            if submodel_node:
                schema_node["submodels"].append(submodel_node)
    elif depth == 3 and "categories" in schema_node:  # Submodel
        for child in data.get("children", []):
            category_node = transform_to_schema_recursive(child, depth + 1)
            if category_node:
                schema_node["categories"].append(category_node)
    elif depth == 4 and "subcategories" in schema_node:  # Category
        for child in data.get("children", []):
            subcategory_node = transform_to_schema_recursive(child, depth + 1)
            if subcategory_node:
                schema_node["subcategories"].append(subcategory_node)
    
    return schema_node

def sanitize_filename(name):
    """Sanitize brand name for use as filename."""
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        name = name.replace(char, '_')
    name = re.sub(r'\s+', '_', name.strip())
    return name[:50]

def save_brand_data_with_split(brand_data, brand_name, output_dir='rockauto_data', split_manager=None):
    """Save brand data with automatic splitting if it exceeds size limit."""
    if not split_manager:
        split_manager = JSONSplitManager()
    
    try:
        os.makedirs(output_dir, exist_ok=True)
        safe_brand_name = sanitize_filename(brand_name)
        
        if split_manager.should_split(brand_data):
            logging.info(f"Brand data for {brand_name} exceeds {MAX_JSON_SIZE_MB}MB, splitting into chunks...")
            
            chunks = split_manager.split_brand_data(brand_data)
            logging.info(f"Split {brand_name} into {len(chunks)} chunks")
            
            saved_files = []
            for i, chunk in enumerate(chunks, 1):
                filename = f"rockauto_brands_{safe_brand_name}_chunk_{i}_of_{len(chunks)}.json"
                filepath = os.path.join(output_dir, filename)
                
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(chunk, f, indent=2, ensure_ascii=False)
                
                saved_files.append(filepath)
                size_mb = split_manager.get_json_size(chunk) / (1024 * 1024)
                logging.info(f"Saved chunk {i}/{len(chunks)} to {filename} (size: {size_mb:.2f}MB)")
            
            # Also save a manifest file
            manifest = {
                "brand_name": brand_name,
                "is_split": True,
                "total_chunks": len(chunks),
                "chunk_files": [os.path.basename(f) for f in saved_files],
                "created_at": datetime.now().isoformat(),
                "total_size_mb": sum(split_manager.get_json_size(chunk) for chunk in chunks) / (1024 * 1024)
            }
            
            manifest_filename = f"rockauto_brands_{safe_brand_name}_manifest.json"
            manifest_filepath = os.path.join(output_dir, manifest_filename)
            
            with open(manifest_filepath, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, indent=2, ensure_ascii=False)
            
            logging.info(f"Saved manifest to {manifest_filename}")
            return saved_files[0]  # Return first chunk file as main reference
        else:
            # Save normally if size is acceptable
            filename = f"rockauto_brands_{safe_brand_name}.json"
            filepath = os.path.join(output_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(brand_data, f, indent=2, ensure_ascii=False)
            
            size_mb = split_manager.get_json_size(brand_data) / (1024 * 1024)
            logging.info(f"Saved brand data to {filename} (size: {size_mb:.2f}MB)")
            return filepath
            
    except Exception as e:
        logging.error(f"Error saving brand data with split: {e}")
        return None

def load_existing_brand_data(brand_name, output_dir='rockauto_data'):
    """Load existing brand data, handling both split and non-split files."""
    try:
        safe_brand_name = sanitize_filename(brand_name)
        
        # Check for manifest file first (indicates split data)
        manifest_filename = f"rockauto_brands_{safe_brand_name}_manifest.json"
        manifest_filepath = os.path.join(output_dir, manifest_filename)
        
        if os.path.exists(manifest_filepath):
            logging.info(f"Found manifest file for {brand_name}, loading split data...")
            
            with open(manifest_filepath, 'r', encoding='utf-8') as f:
                manifest = json.load(f)
            
            # Load all chunks and merge them
            merged_brand_data = {
                "id": None,
                "brand_name": brand_name,
                "brand_url": None,
                "years": []
            }
            
            for chunk_file in manifest.get("chunk_files", []):
                chunk_filepath = os.path.join(output_dir, chunk_file)
                if os.path.exists(chunk_filepath):
                    with open(chunk_filepath, 'r', encoding='utf-8') as f:
                        chunk_data = json.load(f)
                    
                    # Merge chunk data
                    if not merged_brand_data["id"]:
                        merged_brand_data["id"] = chunk_data.get("id")
                        merged_brand_data["brand_url"] = chunk_data.get("brand_url")
                    
                    merged_brand_data["years"].extend(chunk_data.get("years", []))
                else:
                    logging.warning(f"Chunk file not found: {chunk_file}")
            
            normalized_data = normalize_brand_data(merged_brand_data)
            if normalized_data:
                logging.info(f"Loaded split brand data from {len(manifest.get('chunk_files', []))} chunks")
                return normalized_data, manifest_filepath
            else:
                logging.warning(f"Failed to normalize split brand data for {brand_name}")
                return None, manifest_filepath
        else:
            # Check for single file
            filename = f"rockauto_brands_{safe_brand_name}.json"
            filepath = os.path.join(output_dir, filename)
            
            if os.path.exists(filepath):
                with open(filepath, 'r', encoding='utf-8') as f:
                    raw_data = json.load(f)
                
                normalized_data = normalize_brand_data(raw_data)
                if normalized_data:
                    logging.info(f"Loaded existing brand data from {filepath}")
                    return normalized_data, filepath
                else:
                    logging.warning(f"Failed to normalize existing brand data from {filepath}")
                    return None, filepath
            else:
                logging.info(f"No existing brand data found for {brand_name}")
                return None, None
                
    except Exception as e:
        logging.error(f"Error loading existing brand data: {e}")
        return None, None

def save_brand_progress(brand_data, brand_name, output_dir='rockauto_data', split_manager=None):
    """Save brand progress after each year is processed with automatic splitting."""
    return save_brand_data_with_split(brand_data, brand_name, output_dir, split_manager)

def save_consolidated_progress_with_split(all_brands_data, all_product_links, output_dir='rockauto_data', split_manager=None):
    """Save consolidated progress with automatic splitting for large files."""
    if not split_manager:
        split_manager = JSONSplitManager()
    
    try:
        os.makedirs(output_dir, exist_ok=True)
        
        # Handle catalog data
        catalog_filepath = os.path.join(output_dir, 'rockauto_catalog_consolidated.json')
        
        if split_manager.should_split(all_brands_data):
            logging.info(f"Consolidated catalog data exceeds {MAX_JSON_SIZE_MB}MB, splitting...")
            
            # Split brands into chunks
            brand_chunks = []
            current_chunk = []
            
            for brand in all_brands_data:
                temp_chunk = current_chunk + [brand]
                
                if split_manager.should_split(temp_chunk):
                    if current_chunk:
                        brand_chunks.append(current_chunk)
                        current_chunk = [brand]
                    else:
                        # Single brand is too large, add it anyway but log warning
                        logging.warning(f"Single brand is very large: {brand.get('brand_name', 'Unknown')}")
                        brand_chunks.append([brand])
                        current_chunk = []
                else:
                    current_chunk.append(brand)
            
            if current_chunk:
                brand_chunks.append(current_chunk)
            
            # Save each chunk
            saved_files = []
            for i, chunk in enumerate(brand_chunks, 1):
                chunk_filename = f'rockauto_catalog_consolidated_chunk_{i}_of_{len(brand_chunks)}.json'
                chunk_filepath = os.path.join(output_dir, chunk_filename)
                
                with open(chunk_filepath, 'w', encoding='utf-8') as f:
                    json.dump(chunk, f, indent=2, ensure_ascii=False)
                
                saved_files.append(chunk_filepath)
                size_mb = split_manager.get_json_size(chunk) / (1024 * 1024)
                logging.info(f"Saved catalog chunk {i}/{len(brand_chunks)} (size: {size_mb:.2f}MB)")
            
            # Save catalog manifest
            catalog_manifest = {
                "is_split": True,
                "total_chunks": len(brand_chunks),
                "chunk_files": [os.path.basename(f) for f in saved_files],
                "total_brands": len(all_brands_data),
                "created_at": datetime.now().isoformat()
            }
            
            catalog_manifest_filepath = os.path.join(output_dir, 'rockauto_catalog_consolidated_manifest.json')
            with open(catalog_manifest_filepath, 'w', encoding='utf-8') as f:
                json.dump(catalog_manifest, f, indent=2, ensure_ascii=False)
                
        else:
            # Save catalog normally
            with open(catalog_filepath, 'w', encoding='utf-8') as f:
                json.dump(all_brands_data, f, indent=2, ensure_ascii=False)
            size_mb = split_manager.get_json_size(all_brands_data) / (1024 * 1024)
            logging.info(f"Saved consolidated catalog (size: {size_mb:.2f}MB)")
        
        # Handle product links
        products_filepath = os.path.join(output_dir, 'rockauto_product_links_consolidated.json')
        
        if split_manager.should_split(all_product_links):
            logging.info(f"Product links data exceeds {MAX_JSON_SIZE_MB}MB, splitting...")
            
            product_chunks = split_manager.split_product_links(all_product_links)
            
            saved_product_files = []
            for i, chunk in enumerate(product_chunks, 1):
                chunk_filename = f'rockauto_product_links_consolidated_chunk_{i}_of_{len(product_chunks)}.json'
                chunk_filepath = os.path.join(output_dir, chunk_filename)
                
                with open(chunk_filepath, 'w', encoding='utf-8') as f:
                    json.dump(chunk, f, indent=2, ensure_ascii=False)
                
                saved_product_files.append(chunk_filepath)
                size_mb = split_manager.get_json_size(chunk) / (1024 * 1024)
                logging.info(f"Saved product links chunk {i}/{len(product_chunks)} (size: {size_mb:.2f}MB)")
            
            # Save product links manifest
            products_manifest = {
                "is_split": True,
                "total_chunks": len(product_chunks),
                "chunk_files": [os.path.basename(f) for f in saved_product_files],
                "total_products": len(all_product_links),
                "created_at": datetime.now().isoformat()
            }
            
            products_manifest_filepath = os.path.join(output_dir, 'rockauto_product_links_consolidated_manifest.json')
            with open(products_manifest_filepath, 'w', encoding='utf-8') as f:
                json.dump(products_manifest, f, indent=2, ensure_ascii=False)
                
        else:
            # Save product links normally
            with open(products_filepath, 'w', encoding='utf-8') as f:
                json.dump(all_product_links, f, indent=2, ensure_ascii=False)
            size_mb = split_manager.get_json_size(all_product_links) / (1024 * 1024)
            logging.info(f"Saved consolidated product links (size: {size_mb:.2f}MB)")
        
        logging.info(f"Consolidated data saved with automatic splitting")
        return catalog_filepath, products_filepath
        
    except Exception as e:
        logging.error(f"Error saving consolidated progress with split: {e}")
        return None, None

def scrape_brand_with_year_progress(driver, brand_node, base_url, max_depth=6, all_product_links=None, split_manager=None):
    """Scrape a single brand with year-level progress saving and automatic splitting."""
    if all_product_links is None:
        all_product_links = []
    if not split_manager:
        split_manager = JSONSplitManager()
    
    try:
        label_el = brand_node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
        brand_name = label_el.text.strip()
        brand_href = label_el.get_attribute("href")
        id_attr, idx = _node_id(brand_node)
        meta = _parse_jsn(brand_node)
        
        logging.info(f"Starting scrape for brand: {brand_name}")
        
        existing_brand_data, brand_filepath = load_existing_brand_data(brand_name)
        
        if existing_brand_data:
            logging.info(f"Found existing data for {brand_name}, continuing from where we left off")
            brand_schema = existing_brand_data
            existing_years = {year['year']: year for year in brand_schema.get('years', [])}
        else:
            brand_schema = {
                "id": str(meta.get("id") or f"brand_{hash(brand_name) % 10000}"),
                "brand_name": brand_name,
                "brand_url": urljoin(base_url, brand_href) if brand_href else None,
                "years": []
            }
            existing_years = {}
        
        try:
            child_container = brand_node.find_element(By.CSS_SELECTOR, "div.nchildren")
        except NoSuchElementException:
            logging.warning(f"No children container found for brand {brand_name}")
            return brand_schema
        
        loaded = meta.get("loaded", False)
        expanded = meta.get("expanded", False)
        
        if (not loaded) or (not expanded):
            logging.info(f"Expanding brand: {brand_name}")
            try:
                _click_toggle_and_wait(driver, brand_node, timeout=10)
                
                if id_attr:
                    brand_node = _refind_by_id(driver, id_attr)
                    if brand_node:
                        child_container = brand_node.find_element(By.CSS_SELECTOR, "div.nchildren")
                    else:
                        logging.error(f"Could not re-find brand node {id_attr} after expanding")
                        return brand_schema
                
            except TimeoutException:
                logging.warning(f"Timeout while expanding brand node {brand_name}")
                return brand_schema
            except Exception as e:
                logging.error(f"Error expanding brand node {brand_name}: {e}")
                return brand_schema
        
        try:
            year_divs = child_container.find_elements(By.CSS_SELECTOR, "div.ranavnode")
            year_ids = [yd.get_attribute("id") for yd in year_divs if yd.get_attribute("id")]
            
            logging.info(f"Found {len(year_ids)} years for brand {brand_name}")
            
            for i, year_id in enumerate(year_ids, 1):
                try:
                    year_node = _refind_by_id(driver, year_id)
                    if not year_node:
                        logging.warning(f"Could not find year node: {year_id}")
                        continue
                    
                    year_label_el = year_node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                    year_label = year_label_el.text.strip()
                    
                    if year_label in existing_years:
                        logging.info(f"  Year {year_label} already exists, skipping")
                        continue
                    
                    logging.info(f"  Processing year {i}/{len(year_ids)}: {year_label} for brand {brand_name}")
                    
                    year_data = scrape_node(driver, year_node, base_url, 
                                          max_depth=max_depth, depth=1, 
                                          all_product_links=all_product_links)
                    
                    if year_data:
                        year_schema = transform_to_schema_recursive(year_data, depth=1)
                        if year_schema:
                            brand_schema["years"].append(year_schema)
                            
                            # Save with automatic splitting
                            save_brand_progress(brand_schema, brand_name, split_manager=split_manager)
                            
                            logging.info(f"  ✓ Completed year {year_label} for brand {brand_name}")
                            print(f"    ✓ Year {year_label} completed ({i}/{len(year_ids)})")
                            
                            # Check if brand data is getting large
                            current_size_mb = split_manager.get_json_size(brand_schema) / (1024 * 1024)
                            if current_size_mb > MAX_JSON_SIZE_MB * 0.8:  # Warn at 80% of limit
                                logging.info(f"  Brand {brand_name} data size: {current_size_mb:.2f}MB (approaching split threshold)")
                        else:
                            logging.warning(f"Failed to transform year data for {year_label}")
                    else:
                        logging.warning(f"Failed to scrape year data for {year_label}")
                        
                except Exception as e:
                    logging.error(f"Error processing year {year_id}: {e}")
                    continue
                    
        except Exception as e:
            logging.error(f"Error gathering year children for brand {brand_name}: {e}")
        
        return brand_schema
        
    except Exception as e:
        logging.error(f"Error in scrape_brand_with_year_progress: {e}")
        return None

def scrape_rockauto_catalog(driver, base_url, max_brands=None, max_depth=6, split_manager=None):
    """Scrape the RockAuto catalog with Tor browser and automatic file splitting."""
    if not split_manager:
        split_manager = JSONSplitManager()
        
    all_data = []
    all_product_links = []

    try:
        WebDriverWait(driver, 2.5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.ranavouter"))
        )
        logging.info("Catalog page loaded successfully")

        brand_divs = driver.find_elements(By.CSS_SELECTOR, "div.ranavnode")
        logging.info(f"Found {len(brand_divs)} total nodes on page")

        brand_nodes = []
        for div in brand_divs:
            try:
                label_el = div.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                parent_div = div.find_element(By.XPATH, "./parent::*")
                
                if "navchildren" not in parent_div.get_attribute("class"):
                    brand_nodes.append(div)
            except NoSuchElementException:
                continue

        logging.info(f"Identified {len(brand_nodes)} brand nodes")

        if max_brands:
            brand_nodes = brand_nodes[:max_brands]
            logging.info(f"Limited to {max_brands} brands")

        for i, brand_node in enumerate(brand_nodes, 1):
            try:
                try:
                    label_el = brand_node.find_element(By.CSS_SELECTOR, "td.nlabel a.navlabellink")
                    brand_name = label_el.text.strip()
                    logging.info(f"Processing brand {i}/{len(brand_nodes)}: {brand_name}")
                    print(f"\nProcessing brand {i}/{len(brand_nodes)}: {brand_name}")
                except:
                    brand_name = f"Unknown_Brand_{i}"
                    logging.warning(f"Could not get brand name for node {i}")
                
                brand_data = scrape_brand_with_year_progress(driver, brand_node, base_url, 
                                                           max_depth=max_depth, 
                                                           all_product_links=all_product_links,
                                                           split_manager=split_manager)
                
                if brand_data:
                    all_data.append(brand_data)
                    
                    # Save consolidated progress with splitting
                    save_consolidated_progress_with_split(all_data, all_product_links, split_manager=split_manager)
                    
                    print(f"✓ Completed brand {i}/{len(brand_nodes)}: {brand_data['brand_name']}")
                    print(f"  Total years processed: {len(brand_data.get('years', []))}")
                    logging.info(f"Successfully scraped brand: {brand_data['brand_name']}")
                    
                    # Log current data sizes
                    catalog_size_mb = split_manager.get_json_size(all_data) / (1024 * 1024)
                    products_size_mb = split_manager.get_json_size(all_product_links) / (1024 * 1024)
                    print(f"  Current data sizes - Catalog: {catalog_size_mb:.2f}MB, Products: {products_size_mb:.2f}MB")
                else:
                    logging.warning(f"Failed to scrape brand {i}: {brand_name}")
                    
            except Exception as e:
                logging.error(f"Error processing brand {i}: {e}")
                print(f"✗ Error processing brand {i}: {e}")
                continue

    except TimeoutException:
        logging.error("Timeout waiting for catalog page to load")
    except Exception as e:
        logging.error(f"Error during catalog scraping: {e}")

    return all_data, all_product_links

def normalize_brand_data(brand_data):
    """Normalize brand data to ensure consistent structure."""
    try:
        if not brand_data:
            return None
        
        normalized = {
            "id": brand_data.get("id", ""),
            "brand_name": (brand_data.get("brand_name") or 
                          brand_data.get("label") or 
                          brand_data.get("name") or 
                          "Unknown Brand"),
            "brand_url": brand_data.get("brand_url") or brand_data.get("url"),
            "years": []
        }
        
        years_data = brand_data.get("years", [])
        for year_data in years_data:
            if year_data and isinstance(year_data, dict):
                normalized_year = {
                    "year_id": year_data.get("year_id", ""),
                    "year": year_data.get("year", year_data.get("label", "")),
                    "year_url": year_data.get("year_url", year_data.get("url")),
                    "models": year_data.get("models", [])
                }
                normalized["years"].append(normalized_year)
        
        return normalized
        
    except Exception as e:
        logging.error(f"Error normalizing brand data: {e}")
        return None