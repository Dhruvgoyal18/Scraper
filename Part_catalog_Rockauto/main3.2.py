import requests
from bs4 import BeautifulSoup
import json
import time
import re
import os
import random
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse, parse_qs
from fake_useragent import UserAgent
import cloudscraper

class RockAutoScraperPartCatalog:
    def __init__(self, base_url: str):
        self.base_url = base_url
        
        # Use CloudScraper instead of regular requests for Cloudflare bypass
        self.session = cloudscraper.create_scraper(
            browser={
                'browser': 'chrome',
                'platform': 'windows',
                'desktop': True
            }
        )
        
        # Initialize UserAgent for rotating user agents
        self.ua = UserAgent()
        
        # Enhanced session configuration
        self.setup_session()
        
        # Request timing and rate limiting
        self.min_delay = 2.0  # Minimum delay between requests (increased)
        self.max_delay = 8.0  # Maximum delay between requests (increased)
        self.request_count = 0
        self.max_requests_per_session = 50  # Reset session after this many requests
        self.last_request_time = 0
        
        # Retry configuration
        self.max_retries = 5
        self.retry_backoff_factor = 2
        self.timeout = 30
        
        # File management
        self.max_file_size_mb = 5
        self.max_file_size_bytes = self.max_file_size_mb * 1024 * 1024
        self.current_file_counter = 1
        self.current_file_name = None
        self.all_created_files = []
        self.current_file_data = []
        
        # Progress tracking with detailed state
        self.progress_file = "scraping_progress.json"
        self.progress_data = self.load_progress()
        
        # Current processing state for hierarchical structure
        self.current_brand_data = None
        self.current_year_data = None
        self.current_model_data = None
        self.current_submodel_data = None
        self.current_category_data = None

    def setup_session(self):
        """Configure session with headers and settings to mimic real browser behavior."""
        # Set a random user agent
        self.session.headers.update({
            'User-Agent': self.ua.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'max-age=0',
        })
        
        # Configure session settings
        self.session.max_redirects = 10

    def rotate_user_agent(self):
        """Rotate user agent for the session."""
        self.session.headers.update({'User-Agent': self.ua.random})

    def reset_session(self):
        """Create a new session with fresh configuration."""
        print("🔄 Resetting session to avoid detection...")
        
        # Create new scraper session
        self.session = cloudscraper.create_scraper(
            browser={
                'browser': random.choice(['chrome', 'firefox', 'safari']),
                'platform': random.choice(['windows', 'darwin', 'linux']),
                'desktop': True
            }
        )
        
        # Setup new session
        self.setup_session()
        self.request_count = 0
        
        # Wait a bit longer after session reset
        time.sleep(random.uniform(5, 12))

    def smart_delay(self):
        """Implement intelligent delay between requests."""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        # Calculate delay based on recent request frequency
        base_delay = random.uniform(self.min_delay, self.max_delay)
        
        # Add extra delay if requests are too frequent
        if time_since_last < 2:
            base_delay *= 2
        
        # Progressive delay - increase delay as more requests are made
        progressive_factor = 1 + (self.request_count / 100)
        final_delay = base_delay * progressive_factor
        
        print(f"⏱️  Waiting {final_delay:.1f}s before next request...")
        time.sleep(final_delay)
        
        self.last_request_time = time.time()

    def make_request(self, url: str, max_retries: int = None) -> requests.Response:
        """Make a request with retry logic and anti-detection measures."""
        if max_retries is None:
            max_retries = self.max_retries
        
        # Reset session periodically
        if self.request_count >= self.max_requests_per_session:
            self.reset_session()
        
        # Smart delay between requests
        self.smart_delay()
        
        # Rotate user agent occasionally
        if random.random() < 0.1:  # 10% chance
            self.rotate_user_agent()
        
        for attempt in range(max_retries + 1):
            try:
                print(f"🌐 Making request to: {url[:80]}..." + ("..." if len(url) > 80 else ""))
                
                # Add some randomization to headers
                headers = {
                    'Referer': self.base_url + '/catalog',
                    'Sec-CH-UA': '"Google Chrome";v="119", "Chromium";v="119", "Not?A_Brand";v="24"',
                    'Sec-CH-UA-Mobile': '?0',
                    'Sec-CH-UA-Platform': '"Windows"',
                }
                
                response = self.session.get(
                    url, 
                    headers=headers,
                    timeout=self.timeout,
                    allow_redirects=True
                )
                
                # Check for common anti-bot responses
                if self.is_blocked_response(response):
                    print(f"🚫 Detected blocking response (attempt {attempt + 1})")
                    if attempt < max_retries:
                        backoff_time = (self.retry_backoff_factor ** attempt) * random.uniform(3, 8)
                        print(f"⏳ Backing off for {backoff_time:.1f}s...")
                        time.sleep(backoff_time)
                        
                        # Reset session on blocking
                        if attempt > 1:
                            self.reset_session()
                        continue
                    else:
                        raise Exception("Max retries exceeded due to blocking")
                
                response.raise_for_status()
                self.request_count += 1
                
                print(f"✅ Request successful (status: {response.status_code})")
                return response
                
            except requests.exceptions.Timeout:
                print(f"⏰ Request timeout (attempt {attempt + 1})")
                if attempt < max_retries:
                    time.sleep(random.uniform(5, 15))
                    continue
                else:
                    raise
                    
            except requests.exceptions.ConnectionError as e:
                print(f"🔌 Connection error (attempt {attempt + 1}): {str(e)[:100]}")
                if attempt < max_retries:
                    backoff_time = (self.retry_backoff_factor ** attempt) * random.uniform(5, 15)
                    time.sleep(backoff_time)
                    
                    # Reset session on connection errors
                    if attempt > 0:
                        self.reset_session()
                    continue
                else:
                    raise
                    
            except requests.exceptions.HTTPError as e:
                status_code = e.response.status_code if e.response else None
                print(f"🚨 HTTP error {status_code} (attempt {attempt + 1})")
                
                if status_code in [429, 503, 520, 521, 522, 524]:  # Rate limit or server errors
                    if attempt < max_retries:
                        backoff_time = (self.retry_backoff_factor ** attempt) * random.uniform(10, 30)
                        print(f"⏳ Server busy, backing off for {backoff_time:.1f}s...")
                        time.sleep(backoff_time)
                        self.reset_session()
                        continue
                    else:
                        raise
                elif status_code in [403, 406]:  # Forbidden or Not Acceptable
                    print("🚫 Access denied - rotating session and user agent")
                    self.reset_session()
                    if attempt < max_retries:
                        time.sleep(random.uniform(15, 30))
                        continue
                    else:
                        raise
                else:
                    raise
                    
            except Exception as e:
                print(f"❌ Unexpected error (attempt {attempt + 1}): {str(e)[:100]}")
                if attempt < max_retries:
                    time.sleep(random.uniform(3, 8))
                    continue
                else:
                    raise
        
        raise Exception(f"Failed to make request after {max_retries + 1} attempts")

    def is_blocked_response(self, response: requests.Response) -> bool:
        """Check if the response indicates we're being blocked."""
        # Check status code
        if response.status_code in [403, 406, 429, 503, 520, 521, 522, 524]:
            return True
        
        # Check content for common blocking indicators
        content_lower = response.text.lower()
        blocking_indicators = [
            'access denied',
            'blocked',
            'captcha',
            'cloudflare',
            'please enable javascript',
            'checking your browser',
            'ddos protection',
            'security check',
            'temporarily unavailable',
            'rate limit'
        ]
        
        for indicator in blocking_indicators:
            if indicator in content_lower:
                return True
        
        # Check if response is suspiciously small (might be an error page)
        if len(response.text) < 1000 and response.status_code == 200:
            return True
        
        return False

    def load_progress(self) -> Dict:
        """Load detailed progress from the progress file."""
        if os.path.exists(self.progress_file):
            try:
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    progress = json.load(f)
                print(f"📋 Loaded progress: {progress.get('status', 'Unknown status')}")
                return progress
            except Exception as e:
                print(f"⚠️  Error loading progress file: {e}")
        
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
            "timestamp": None
        }
    
    def save_progress(self, status: str = None, detailed_position: Dict = None):
        """Save detailed progress to file."""
        if status:
            self.progress_data["status"] = status
        
        if detailed_position:
            self.progress_data["current_position"].update(detailed_position)
        
        # Update file info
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
            print(f"⚠️  Error saving progress: {e}")

    def calculate_current_file_size(self) -> int:
        """Calculate current file size if it exists."""
        if self.current_file_name and os.path.exists(self.current_file_name):
            return os.path.getsize(self.current_file_name)
        return 0

    def calculate_json_size(self, data) -> int:
        """Calculate the size of JSON data in bytes."""
        json_string = json.dumps(data, ensure_ascii=False, indent=2)
        return len(json_string.encode('utf-8'))

    def will_exceed_file_size(self, new_subcategory_data: Dict) -> bool:
        """Check if adding new subcategory will exceed file size limit."""
        if not self.current_file_data:
            return False
        
        # Create a temporary copy and add the new subcategory
        temp_data = json.loads(json.dumps(self.current_file_data))  # Deep copy
        
        # Find the right place to add this subcategory in the hierarchical structure
        brand_name = new_subcategory_data.get("brand_name")
        year = new_subcategory_data.get("year")
        model = new_subcategory_data.get("model")
        submodel = new_subcategory_data.get("submodel")
        category = new_subcategory_data.get("category")
        
        # Find or create the brand in temp_data
        brand_found = False
        for brand_data in temp_data:
            if brand_data["brand_name"] == brand_name:
                brand_found = True
                # Find or create year
                year_found = False
                for year_data in brand_data["years"]:
                    if year_data["year"] == year:
                        year_found = True
                        # Find or create model
                        model_found = False
                        for model_data in year_data["models"]:
                            if model_data["model_name"] == model:
                                model_found = True
                                # Find or create submodel
                                submodel_found = False
                                for submodel_data in model_data["submodels"]:
                                    if submodel_data["submodel_name"] == submodel:
                                        submodel_found = True
                                        # Find or create category
                                        category_found = False
                                        for category_data in submodel_data["categories"]:
                                            if category_data["category_name"] == category:
                                                category_found = True
                                                # Add the new subcategory
                                                category_data["subcategories"].append({
                                                    "subcategory_id": new_subcategory_data["subcategory_id"],
                                                    "subcategory_name": new_subcategory_data["subcategory_name"],
                                                    "subcategory_url": new_subcategory_data["subcategory_url"],
                                                    "products": new_subcategory_data["products"]
                                                })
                                                break
                                        if not category_found:
                                            submodel_data["categories"].append({
                                                "category_id": new_subcategory_data["category_id"],
                                                "category_name": category,
                                                "category_url": new_subcategory_data["category_url"],
                                                "subcategories": [{
                                                    "subcategory_id": new_subcategory_data["subcategory_id"],
                                                    "subcategory_name": new_subcategory_data["subcategory_name"],
                                                    "subcategory_url": new_subcategory_data["subcategory_url"],
                                                    "products": new_subcategory_data["products"]
                                                }]
                                            })
                                        break
                                break
                        break
                break
        
        # Calculate size of temp_data
        temp_size = self.calculate_json_size(temp_data)
        return temp_size > self.max_file_size_bytes

    def initialize_new_file(self, file_counter: int):
        """Initialize a new JSON file with proper schema structure."""
        self.current_file_name = f"rockauto_complete_catalog_part_{file_counter}.json"
        self.current_file_data = []
        self.current_file_counter = file_counter
        print(f"    📁 Starting new file: {self.current_file_name}")

    def find_or_create_brand(self, brand_name: str, brand_url: str) -> Dict:
        """Find existing brand or create new one in current file data."""
        for brand_data in self.current_file_data:
            if brand_data["brand_name"] == brand_name:
                return brand_data
        
        # Create new brand
        new_brand = {
            "id": str(len(self.current_file_data) + 1),
            "brand_name": brand_name,
            "brand_url": brand_url,
            "years": []
        }
        self.current_file_data.append(new_brand)
        return new_brand

    def find_or_create_year(self, brand_data: Dict, year: str, year_url: str) -> Dict:
        """Find existing year or create new one."""
        for year_data in brand_data["years"]:
            if year_data["year"] == year:
                return year_data
        
        new_year = {
            "year_id": f"{brand_data['brand_name']}_{year}".replace(' ', '_'),
            "year": year,
            "year_url": year_url,
            "models": []
        }
        brand_data["years"].append(new_year)
        return new_year

    def find_or_create_model(self, year_data: Dict, model: str, model_url: str) -> Dict:
        """Find existing model or create new one."""
        for model_data in year_data["models"]:
            if model_data["model_name"] == model:
                return model_data
        
        new_model = {
            "model_id": f"{year_data['year_id']}_{model}".replace(' ', '_'),
            "model_name": model,
            "model_url": model_url,
            "submodels": []
        }
        year_data["models"].append(new_model)
        return new_model

    def find_or_create_submodel(self, model_data: Dict, submodel: str, submodel_url: str) -> Dict:
        """Find existing submodel or create new one."""
        for submodel_data in model_data["submodels"]:
            if submodel_data["submodel_name"] == submodel:
                return submodel_data
        
        new_submodel = {
            "submodel_id": f"{model_data['model_id']}_{submodel}".replace(' ', '_'),
            "submodel_name": submodel,
            "submodel_url": submodel_url,
            "categories": []
        }
        model_data["submodels"].append(new_submodel)
        return new_submodel

    def find_or_create_category(self, submodel_data: Dict, category: str, category_url: str) -> Dict:
        """Find existing category or create new one."""
        for category_data in submodel_data["categories"]:
            if category_data["category_name"] == category:
                return category_data
        
        new_category = {
            "category_id": f"{submodel_data['submodel_id']}_{category}".replace(' ', '_'),
            "category_name": category,
            "category_url": category_url,
            "subcategories": []
        }
        submodel_data["categories"].append(new_category)
        return new_category

    def add_subcategory_to_structure(self, subcategory_data: Dict):
        """Add subcategory data to the proper hierarchical structure."""
        # Check if adding this subcategory would exceed file size
        if self.will_exceed_file_size(subcategory_data):
            # Save current file and start new one
            self.save_current_file()
            self.current_file_counter += 1
            self.initialize_new_file(self.current_file_counter)
        
        # Find or create the hierarchical structure
        brand_data = self.find_or_create_brand(
            subcategory_data["brand_name"], 
            subcategory_data["brand_url"]
        )
        
        year_data = self.find_or_create_year(
            brand_data, 
            subcategory_data["year"], 
            subcategory_data["year_url"]
        )
        
        model_data = self.find_or_create_model(
            year_data, 
            subcategory_data["model"], 
            subcategory_data["model_url"]
        )
        
        submodel_data = self.find_or_create_submodel(
            model_data, 
            subcategory_data["submodel"], 
            subcategory_data["submodel_url"]
        )
        
        category_data = self.find_or_create_category(
            submodel_data, 
            subcategory_data["category"], 
            subcategory_data["category_url"]
        )
        
        # Add the subcategory
        new_subcategory = {
            "subcategory_id": subcategory_data["subcategory_id"],
            "subcategory_name": subcategory_data["subcategory_name"],
            "subcategory_url": subcategory_data["subcategory_url"],
            "products": subcategory_data["products"]
        }
        
        category_data["subcategories"].append(new_subcategory)

    def save_current_file(self):
        """Save the current file data to disk."""
        if self.current_file_name and self.current_file_data:
            try:
                with open(self.current_file_name, 'w', encoding='utf-8') as f:
                    json.dump(self.current_file_data, f, indent=2, ensure_ascii=False)
                
                file_size_mb = os.path.getsize(self.current_file_name) / (1024*1024)
                
                print(f"    💾 Saved: {self.current_file_name} ({file_size_mb:.2f} MB)")
                
                if self.current_file_name not in self.all_created_files:
                    self.all_created_files.append(self.current_file_name)
                
                return True
            except Exception as e:
                print(f"    ⚠️  Error saving file {self.current_file_name}: {e}")
                return False
        return False

    def should_resume_from_position(self, brand_name: str, year: str = None, 
                                   model: str = None, submodel: str = None, 
                                   category: str = None, subcategory: str = None) -> bool:
        """Check if we should skip to resume from exact position."""
        if self.progress_data.get("status") != "interrupted":
            return False
        
        pos = self.progress_data.get("current_position", {})
        
        # If we haven't reached the last brand yet
        if brand_name != pos.get("brand_name"):
            return True
        
        # We're at the right brand, check deeper levels
        if year and pos.get("year") and year != pos.get("year"):
            return True
        if model and pos.get("model") and model != pos.get("model"):
            return True
        if submodel and pos.get("submodel") and submodel != pos.get("submodel"):
            return True
        if category and pos.get("category") and category != pos.get("category"):
            return True
        if subcategory and pos.get("subcategory") and subcategory != pos.get("subcategory"):
            return True
        
        return False

    def brand_names(self) -> Dict[str, Dict[str, str]]:
        """Fetches the list of brand names and their URLs from the Rock Auto catalog."""
        response = self.make_request(f"{self.base_url}/en/catalog")
        
        soup = BeautifulSoup(response.content, 'html.parser')
        brand_links = soup.find_all('a', class_='navlabellink')
        
        brands = {}
        for link in brand_links:
            brand_name = link.get_text().strip()
            href = link.get('href')
            if brand_name and href: 
                brands[brand_name] = {
                    'name': brand_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return brands

    def get_brand_subcategories(self, brand_url: str, brand_name: str) -> Dict[str, Dict[str, str]]:
        """Fetches subcategories (like years) for a specific brand using the actual URL."""
        full_url = f"{self.base_url}{brand_url}" if brand_url.startswith('/') else brand_url
        response = self.make_request(full_url)
        
        soup = BeautifulSoup(response.content, 'html.parser')
        subcategory_links = soup.find_all('a', class_='navlabellink')
        
        subcategories = {}
        for link in subcategory_links:
            subcategory_name = link.get_text().strip()
            href = link.get('href')
            # Filter out the brand name itself and only include years (numeric values)
            if subcategory_name and subcategory_name != brand_name and subcategory_name.isdigit() and href:
                subcategories[subcategory_name] = {
                    'name': subcategory_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return subcategories

    def get_year_models(self, year_url: str, brand_name: str, year: str) -> Dict[str, Dict[str, str]]:
        """Fetches model IDs for a specific year using the actual URL."""
        full_url = f"{self.base_url}{year_url}" if year_url.startswith('/') else year_url
        response = self.make_request(full_url)
        
        soup = BeautifulSoup(response.content, 'html.parser')
        model_links = soup.find_all('a', class_='navlabellink')
        
        models = {}
        for link in model_links:
            model_name = link.get_text().strip()
            href = link.get('href')
            # Filter out brand name and year, get all model IDs (both numeric and text)
            if (model_name and 
                model_name != brand_name and 
                model_name != year and 
                href):
                models[model_name] = {
                    'name': model_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return models

    def get_model_submodels(self, model_url: str, brand_name: str, year: str, model: str) -> Dict[str, Dict[str, str]]:
        """Fetches sub-models (like engine specifications) for a specific model using the actual URL."""
        full_url = f"{self.base_url}{model_url}" if model_url.startswith('/') else model_url
        response = self.make_request(full_url)
        
        soup = BeautifulSoup(response.content, 'html.parser')
        submodel_links = soup.find_all('a', class_='navlabellink')
        
        submodels = {}
        for link in submodel_links:
            submodel_name = link.get_text().strip()
            href = link.get('href')
            # Filter out brand name, year, and model name, get all sub-models (engine specs, etc.)
            if (submodel_name and 
                submodel_name != brand_name and 
                submodel_name != year and 
                submodel_name != model and 
                href):
                submodels[submodel_name] = {
                    'name': submodel_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return submodels

    def get_submodel_categories(self, submodel_url: str, brand_name: str, year: str, model: str, submodel: str) -> Dict[str, Dict[str, str]]:
        """Fetches categories (like Brake & Wheel Hub, Engine, etc.) for a specific sub-model using the actual URL."""
        full_url = f"{self.base_url}{submodel_url}" if submodel_url.startswith('/') else submodel_url
        response = self.make_request(full_url)
        
        soup = BeautifulSoup(response.content, 'html.parser')
        category_links = soup.find_all('a', class_='navlabellink')
        
        categories = {}
        for link in category_links:
            category_name = link.get_text().strip()
            href = link.get('href')
            # Filter out brand name, year, model, and submodel name, get all categories
            if (category_name and 
                category_name != brand_name and 
                category_name != year and 
                category_name != model and 
                category_name != submodel and 
                href):
                categories[category_name] = {
                    'name': category_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return categories

    def get_category_subcategories(self, category_url: str, brand_name: str, year: str, model: str, submodel: str, category: str) -> Dict[str, Dict[str, any]]:
        """Fetches subcategories (like Brake Pad, Brake Rotor, etc.) for a specific category using the actual URL."""
        full_url = f"{self.base_url}{category_url}" if category_url.startswith('/') else category_url
        response = self.make_request(full_url)
        
        soup = BeautifulSoup(response.content, 'html.parser')
        subcategory_links = soup.find_all('a', class_='navlabellink')
        
        subcategories = {}
        filter_terms = {brand_name, year, model, submodel, category}
        
        for link in subcategory_links:
            subcategory_name = link.get_text().strip()
            href = link.get('href')
            # Filter out previous level names, get all subcategories
            if (subcategory_name and 
                subcategory_name not in filter_terms and 
                href):
                # Check if this subcategory has products or more subcategories
                subcategory_url = f'https://www.rockauto.com{href}'
                products = self.get_subcategory_products(subcategory_url, subcategory_name)
                
                subcategories[subcategory_name] = {
                    'name': subcategory_name,
                    'url': subcategory_url,
                    'products': products
                }
    
        return subcategories

    def get_subcategory_products(self, subcategory_url: str, subcategory_name: str) -> List[Dict[str, str]]:
        """Fetches products for a specific subcategory."""
        full_url = f"{self.base_url}{subcategory_url}" if subcategory_url.startswith('/') else subcategory_url
        
        try:
            response = self.make_request(full_url)
            
            soup = BeautifulSoup(response.content, 'html.parser')
            products = []
            
            # Look for product listings in the HTML
            product_containers = soup.find_all('tbody', class_='listing-inner')
            
            for container in product_containers:
                try:
                    # Extract manufacturer and part number
                    manufacturer_elem = container.find('span', class_='listing-final-manufacturer')
                    part_number_elem = container.find('span', class_='listing-final-partnumber')
                    
                    # Extract price
                    price_elem = container.find('span', id=lambda x: x and 'dprice' in x and '[v]' in x)
                    
                    # Extract description
                    description_elem = container.find('span', class_='span-link-underline-remover')
                    
                    # Extract more info link for product URL and detailed information
                    info_link = container.find('a', class_='ra-btn-moreinfo')
                    
                    if manufacturer_elem and part_number_elem:
                        manufacturer = manufacturer_elem.get_text().strip()
                        part_number = part_number_elem.get_text().strip()
                        price = price_elem.get_text().strip() if price_elem else ""
                        description = description_elem.get_text().strip() if description_elem else ""
                        product_url = info_link.get('href') if info_link else ""
                        
                        # Create unique product ID
                        product_id = f"{manufacturer}_{part_number}".replace(' ', '_').replace('/', '_').replace('&', 'and').replace('+', 'plus')
                        
                        product_data = {
                            'product_id': product_id,
                            'product_name': f"{manufacturer} {part_number}",
                            'product_url': f"https://www.rockauto.com{product_url}" if product_url.startswith('/') else product_url,
                            'price': price,
                            'description': description,
                            'availability': "In Stock"
                        }
                        
                        products.append(product_data)
                
                except Exception as e:
                    print(f"Error parsing product in {subcategory_name}: {e}")
                    continue
            
            return products
            
        except Exception as e:
            print(f"Error fetching products for {subcategory_name}: {e}")
            return []

    def get_complete_catalog_for_all_brands_incremental(self) -> List[str]:
        """Fetches catalog structure for ALL brands with hierarchical structure and proper batching."""
        brands = self.brand_names()
        
        # Update progress with total brands
        self.progress_data["totals"]["total_brands"] = len(brands)
        
        print(f"Found {len(brands)} total brands. Processing all brands with hierarchical structure...")
        print(f"Data will be saved in schema.json format with proper file size management.")
        print(f"Maximum file size: {self.max_file_size_mb} MB")
        print(f"🛡️  Anti-bot protection enabled with smart delays and session rotation")
        
        # Resume from last position if interrupted
        if self.progress_data.get("status") == "interrupted":
            print(f"🔄 Resuming from previous session...")
            pos = self.progress_data.get("current_position", {})
            print(f"   Last position: Brand={pos.get('brand_name')}, Subcategory={pos.get('last_successful_subcategory')}")
            self.current_file_counter = self.progress_data.get("file_info", {}).get("current_file_counter", 1)
            self.all_created_files = self.progress_data.get("file_info", {}).get("created_files", [])
        
        # Initialize first file if needed
        if not self.current_file_name:
            self.initialize_new_file(self.current_file_counter)
        
        brands_list = list(brands.items())
        
        for brand_index, (brand_name, brand_info) in enumerate(brands_list, 1):
            # Skip if resuming and haven't reached the right brand
            if self.should_resume_from_position(brand_name):
                print(f"⏭️  Skipping brand: {brand_name} (resuming)")
                continue
            
            print(f"\n{'='*60}")
            print(f"Processing Brand {brand_index}/{len(brands)}: {brand_name}")
            print(f"{'='*60}")
            
            try:
                self.save_progress("processing_brand", {
                    "brand_name": brand_name,
                    "brand_index": brand_index
                })
                
                years = self.get_brand_subcategories(brand_info['url'], brand_name)
                years_list = list(years.items())
                
                for year_index, (year, year_info) in enumerate(years_list, 1):
                    # Skip if resuming and haven't reached the right year
                    if self.should_resume_from_position(brand_name, year):
                        print(f"  ⏭️  Skipping year {year} (resuming)")
                        continue
                    
                    print(f"  📅 Processing year {year_index}/{len(years)}: {brand_name} {year}...")
                    
                    try:
                        self.save_progress("processing_year", {
                            "brand_name": brand_name,
                            "brand_index": brand_index,
                            "year": year,
                            "year_index": year_index
                        })
                        
                        models = self.get_year_models(year_info['url'], brand_name, year)
                        models_list = list(models.items())
                        
                        for model_index, (model, model_info) in enumerate(models_list, 1):
                            # Skip if resuming and haven't reached the right model
                            if self.should_resume_from_position(brand_name, year, model):
                                print(f"    ⏭️  Skipping model {model} (resuming)")
                                continue
                            
                            print(f"    🚗 Processing model {model_index}/{len(models)}: {model}...")
                            
                            try:
                                self.save_progress("processing_model", {
                                    "brand_name": brand_name,
                                    "brand_index": brand_index,
                                    "year": year,
                                    "year_index": year_index,
                                    "model": model,
                                    "model_index": model_index
                                })
                                
                                submodels = self.get_model_submodels(model_info['url'], brand_name, year, model)
                                submodels_list = list(submodels.items())
                                
                                for submodel_index, (submodel, submodel_info) in enumerate(submodels_list, 1):
                                    # Skip if resuming and haven't reached the right submodel
                                    if self.should_resume_from_position(brand_name, year, model, submodel):
                                        print(f"      ⏭️  Skipping submodel {submodel} (resuming)")
                                        continue
                                    
                                    print(f"      🔧 Processing submodel {submodel_index}/{len(submodels)}: {submodel}...")
                                    
                                    try:
                                        self.save_progress("processing_submodel", {
                                            "brand_name": brand_name,
                                            "brand_index": brand_index,
                                            "year": year,
                                            "year_index": year_index,
                                            "model": model,
                                            "model_index": model_index,
                                            "submodel": submodel,
                                            "submodel_index": submodel_index
                                        })
                                        
                                        categories = self.get_submodel_categories(submodel_info['url'], brand_name, year, model, submodel)
                                        categories_list = list(categories.items())
                                        
                                        for category_index, (category, category_info) in enumerate(categories_list, 1):
                                            # Skip if resuming and haven't reached the right category
                                            if self.should_resume_from_position(brand_name, year, model, submodel, category):
                                                print(f"        ⏭️  Skipping category {category} (resuming)")
                                                continue
                                            
                                            print(f"        📂 Processing category {category_index}/{len(categories)}: {category}...")
                                            
                                            try:
                                                self.save_progress("processing_category", {
                                                    "brand_name": brand_name,
                                                    "brand_index": brand_index,
                                                    "year": year,
                                                    "year_index": year_index,
                                                    "model": model,
                                                    "model_index": model_index,
                                                    "submodel": submodel,
                                                    "submodel_index": submodel_index,
                                                    "category": category,
                                                    "category_index": category_index
                                                })
                                                
                                                subcategories = self.get_category_subcategories(category_info['url'], brand_name, year, model, submodel, category)
                                                subcategories_list = list(subcategories.items())
                                                
                                                for subcategory_index, (subcategory, subcategory_info) in enumerate(subcategories_list, 1):
                                                    # Skip if resuming and haven't reached the right subcategory
                                                    if self.should_resume_from_position(brand_name, year, model, submodel, category, subcategory):
                                                        print(f"          ⏭️  Skipping subcategory {subcategory} (resuming)")
                                                        continue
                                                    
                                                    print(f"          🛒 Processing subcategory {subcategory_index}/{len(subcategories)}: {subcategory}...")
                                                    
                                                    # Create subcategory data structure
                                                    subcategory_data = {
                                                        "subcategory_id": f"{brand_name}_{year}_{model}_{submodel}_{category}_{subcategory}".replace(' ', '_').replace('&', 'and').replace('+', 'plus'),
                                                        "subcategory_name": subcategory,
                                                        "subcategory_url": subcategory_info['url'],
                                                        "products": subcategory_info['products'],
                                                        "brand_name": brand_name,
                                                        "brand_url": brand_info['url'],
                                                        "year": year,
                                                        "year_url": year_info['url'],
                                                        "model": model,
                                                        "model_url": model_info['url'],
                                                        "submodel": submodel,
                                                        "submodel_url": submodel_info['url'],
                                                        "category": category,
                                                        "category_url": category_info['url'],
                                                        "category_id": f"{brand_name}_{year}_{model}_{submodel}_{category}".replace(' ', '_').replace('&', 'and').replace('+', 'plus')
                                                    }
                                                    
                                                    # Add to hierarchical structure (handles file size limits)
                                                    self.add_subcategory_to_structure(subcategory_data)
                                                    
                                                    # Save progress with detailed position
                                                    self.save_progress("processing_subcategory", {
                                                        "brand_name": brand_name,
                                                        "brand_index": brand_index,
                                                        "year": year,
                                                        "year_index": year_index,
                                                        "model": model,
                                                        "model_index": model_index,
                                                        "submodel": submodel,
                                                        "submodel_index": submodel_index,
                                                        "category": category,
                                                        "category_index": category_index,
                                                        "subcategory": subcategory,
                                                        "subcategory_index": subcategory_index,
                                                        "last_successful_subcategory": subcategory
                                                    })
                                                    
                                                    # Save file after each subcategory to prevent data loss
                                                    self.save_current_file()
                                                    
                                                    products_count = len(subcategory_info['products'])
                                                    print(f"          ✅ Saved {subcategory} with {products_count} products")
                                                    
                                                    # Update totals
                                                    self.progress_data["totals"]["total_products_scraped"] += products_count
                                                    self.progress_data["totals"]["total_subcategories_completed"] += 1
                                                
                                            except Exception as e:
                                                print(f"        ❌ Error processing category {category}: {e}")
                                                continue
                                    except Exception as e:
                                        print(f"      ❌ Error processing submodel {submodel}: {e}")
                                        continue
                            except Exception as e:
                                print(f"    ❌ Error processing model {model}: {e}")
                                continue
                        
                        print(f"    ✅ Completed year {year}")
                        
                    except Exception as e:
                        print(f"  ❌ Error processing year {year}: {e}")
                        continue
                
                # Mark brand as completed
                self.progress_data["totals"]["brands_completed"] += 1
                print(f"  🎉 Completed brand: {brand_name}")
                
            except Exception as e:
                print(f"❌ Error processing brand {brand_name}: {e}")
                continue
        
        # Final save and mark as completed
        self.save_current_file()
        self.save_progress("completed")
        
        return self.all_created_files

    def create_master_index(self, created_files: List[str]):
        """Create a master index file listing all created files and their content."""
        print(f"\n📊 Creating master index for {len(created_files)} files...")
        
        index_data = {
            "total_files": len(created_files),
            "max_file_size_mb": self.max_file_size_mb,
            "creation_date": time.strftime("%Y-%m-%d %H:%M:%S"),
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
                print(f"    ⚠️  Error reading file {filename} for index: {e}")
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
        index_filename = "rockauto_complete_catalog_index.json"
        with open(index_filename, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False, default=list)
        
        print(f"    📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self):
        """Main method to save complete catalog for all brands with hierarchical structure."""
        print("🚀 Starting Complete Rock Auto Catalog Scraping for ALL BRANDS...")
        print("🔄 Data will be saved in hierarchical format (schema.json) with proper file size management")
        print("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
        print("🛡️  Enhanced anti-bot protection with CloudScraper, smart delays, and session rotation")
        print("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            print(f"🔄 RESUMING from previous session...")
            pos = self.progress_data.get("current_position", {})
            print(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
        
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
            print(f"\n{'='*80}")
            print("🎉 SCRAPING COMPLETED SUCCESSFULLY!")
            print(f"{'='*80}")
            print(f"⏱️  Total time taken: {hours}h {minutes}m {seconds}s")
            print(f"📁 Files Created: {len(created_files)}")
            
            total_size = 0
            for i, filename in enumerate(created_files, 1):
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename) / (1024*1024)
                    total_size += file_size
                    print(f"    {i}. {filename} ({file_size:.2f} MB)")
            
            print(f"\n📊 Total Size: {total_size:.2f} MB")
            print(f"📋 Index File: {index_file}")
            
            # Display final statistics
            totals = self.progress_data.get("totals", {})
            print(f"\n📈 FINAL STATISTICS:")
            print(f"    🏢 Brands Completed: {totals.get('brands_completed', 0)}")
            print(f"    📦 Subcategories Completed: {totals.get('total_subcategories_completed', 0)}")
            print(f"    🛒 Total Products Scraped: {totals.get('total_products_scraped', 0)}")
            print(f"    🌐 Total Requests Made: {self.request_count}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                print(f"🗑️  Cleaned up progress file")
            
            print(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            print(f"\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            self.save_current_file()  # Save current work
            print("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            print(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            self.save_current_file()  # Save current work
            print("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files


def main():
    print("🚀 Starting Enhanced Rock Auto Complete Catalog Scraper for ALL BRANDS...")
    print("🛡️  Enhanced with anti-bot protection features:")
    print("   • CloudScraper for Cloudflare bypass")
    print("   • Rotating user agents")
    print("   • Smart delay system (2-8 seconds + progressive delays)")
    print("   • Session rotation every 50 requests")
    print("   • Automatic retry with exponential backoff")
    print("   • Blocking detection and recovery")
    print("⚠️  WARNING: This will scrape the ENTIRE Rock Auto catalog!")
    print("📁 Data will be saved in hierarchical format matching schema.json")
    print("📝 Detailed progress tracking enabled - can resume at exact subcategory level")
    print("⏱️  This process may take several hours to complete.")
    
    # Check if there's a previous session to resume
    progress_file = "scraping_progress.json"
    if os.path.exists(progress_file):
        try:
            with open(progress_file, 'r') as f:
                progress = json.load(f)
            if progress.get("status") == "interrupted":
                print(f"\n🔄 Previous session found!")
                pos = progress.get("current_position", {})
                print(f"   Last position: {pos.get('brand_name')} -> {pos.get('last_successful_subcategory')}")
                resume = input("Do you want to resume from where you left off? (yes/no): ").lower().strip()
                if resume not in ['yes', 'y']:
                    # Remove progress file to start fresh
                    os.remove(progress_file)
                    print("🗑️  Starting fresh session...")
        except Exception as e:
            print(f"⚠️  Error reading progress file: {e}")
    
    response = input("\nDo you want to proceed? (yes/no): ").lower().strip()
    if response not in ['yes', 'y']:
        print("❌ Operation cancelled.")
        return
    
    # Check for required packages
    try:
        import cloudscraper
        from fake_useragent import UserAgent
        print("✅ Required anti-bot packages found")
    except ImportError as e:
        print(f"❌ Missing required packages. Please install:")
        print("   pip install cloudscraper fake-useragent")
        return
    
    url = "https://www.rockauto.com"
    scraper = RockAutoScraperPartCatalog(url)
    
    print(f"\n📏 Maximum file size per JSON: {scraper.max_file_size_mb} MB")
    print("🔄 Files will be created in hierarchical format when size limit is reached")
    print("💾 Each subcategory's data will be saved immediately to prevent data loss")
    print("📝 Progress will be tracked at subcategory level for precise resumption")
    print("🛡️  Smart delays: 2-8 seconds base + progressive increases")
    print("-" * 80)
    
    try:
        created_files = scraper.save_complete_catalog_all_brands_incremental()
        
        print(f"\n🎉 Scraping completed successfully!")
        print(f"📁 {len(created_files)} files were created")
        print(f"🌐 Total requests made: {scraper.request_count}")
        
        # Show sample data if files exist
        if created_files:
            try:
                with open(created_files[0], 'r', encoding='utf-8') as f:
                    sample_data = json.load(f)
                
                if sample_data and len(sample_data) > 0:
                    brand_record = sample_data[0]
                    print(f"\n📋 Sample hierarchical structure:")
                    print(f"    🏢 Brand: {brand_record['brand_name']}")
                    
                    if brand_record.get('years'):
                        year_record = brand_record['years'][0]
                        print(f"    📅 Year: {year_record['year']}")
                        
                        if year_record.get('models'):
                            model_record = year_record['models'][0]
                            print(f"    🚗 Model: {model_record['model_name']}")
                            
                            if model_record.get('submodels'):
                                submodel_record = model_record['submodels'][0]
                                print(f"    🔧 Submodel: {submodel_record['submodel_name']}")
                                
                                if submodel_record.get('categories'):
                                    category_record = submodel_record['categories'][0]
                                    print(f"    📂 Category: {category_record['category_name']}")
                                    
                                    if category_record.get('subcategories'):
                                        subcategory_record = category_record['subcategories'][0]
                                        print(f"    📦 Subcategory: {subcategory_record['subcategory_name']}")
                                        print(f"    🛒 Products: {len(subcategory_record.get('products', []))}")
                                        
                                        if subcategory_record.get('products'):
                                            sample_product = subcategory_record['products'][0]
                                            print(f"    🛒 Sample Product: {sample_product['product_name']} - {sample_product['price']}")
                            
            except Exception as e:
                print(f"    ⚠️  Error reading sample data: {e}")
        
    except KeyboardInterrupt:
        print("\n\n⏹️  Scraping interrupted by user.")
        print("💾 Progress has been saved automatically.")
        print("🔄 You can resume by running the script again.")

if __name__ == "__main__":
    main()  