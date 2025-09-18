import requests
from bs4 import BeautifulSoup
import json
import time
import re
import os
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse, parse_qs

class RockAutoScraperPartCatalog:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        self.max_file_size_mb = 5
        self.max_file_size_bytes = self.max_file_size_mb * 1024 * 1024
        self.current_file_counter = 1
        self.current_file_name = None
        self.all_created_files = []
        self.current_file_data = []
        
        # Progress tracking
        self.progress_file = "scraping_progress.json"
        self.progress_data = self.load_progress()
        
        # Current processing state
        self.current_brand_data = None
        self.current_brand_index = 0
        self.current_year_index = 0
        
    def load_progress(self) -> Dict:
        """Load progress from the progress file."""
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
            "last_brand": None,
            "last_year": None,
            "last_model": None,
            "last_submodel": None,
            "last_category": None,
            "last_subcategory": None,
            "brand_index": 0,
            "year_index": 0,
            "total_brands": 0,
            "completed_brands": [],
            "created_files": [],
            "current_file_counter": 1,
            "timestamp": None
        }
    
    def save_progress(self, status: str, brand_name: str = None, year: str = None, 
                     model: str = None, submodel: str = None, category: str = None, 
                     subcategory: str = None):
        """Save current progress to file."""
        self.progress_data.update({
            "status": status,
            "last_brand": brand_name,
            "last_year": year,
            "last_model": model,
            "last_submodel": submodel,
            "last_category": category,
            "last_subcategory": subcategory,
            "brand_index": self.current_brand_index,
            "year_index": self.current_year_index,
            "created_files": self.all_created_files,
            "current_file_counter": self.current_file_counter,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        })
        
        try:
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(self.progress_data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"⚠️  Error saving progress: {e}")

    def can_add_data_to_current_file(self, new_data: Dict) -> bool:
        """Check if new data can be added to current file without exceeding size limit."""
        if not self.current_file_data:
            return True
        
        # Create a temporary copy with the new data
        temp_data = self.current_file_data.copy()
        temp_data.append(new_data)
        
        # Check size
        temp_size = self.calculate_json_size(temp_data)
        return temp_size <= self.max_file_size_bytes

    def add_data_to_batch(self, data_item: Dict, base_filename: str):
        """Add data item to current batch, creating new file if needed."""
        # If no current file, initialize one
        if not self.current_file_name:
            self.initialize_new_file(base_filename)
        
        # Check if we can add this data to current file
        if self.can_add_data_to_current_file(data_item):
            self.current_file_data.append(data_item)
        else:
            # Save current file and start new one
            self.save_current_file()
            self.current_file_counter += 1
            self.initialize_new_file(base_filename)
            self.current_file_data.append(data_item)
        
        # Save after each addition to ensure no data loss
        self.save_current_file()

    def brand_names(self) -> Dict[str, Dict[str, str]]:
        """Fetches the list of brand names and their URLs from the Rock Auto catalog."""
        response = self.session.get(f"{self.base_url}/en/catalog")
        response.raise_for_status()
        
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
        response = self.session.get(full_url)
        response.raise_for_status()
        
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
        response = self.session.get(full_url)
        response.raise_for_status()
        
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
        response = self.session.get(full_url)
        response.raise_for_status()
        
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
        response = self.session.get(full_url)
        response.raise_for_status()
        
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
        response = self.session.get(full_url)
        response.raise_for_status()
        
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
            response = self.session.get(full_url)
            response.raise_for_status()
            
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

    def calculate_json_size(self, data) -> int:
        """Calculate the size of JSON data in bytes."""
        json_string = json.dumps(data, ensure_ascii=False)
        return len(json_string.encode('utf-8'))

    def initialize_new_file(self, base_filename: str):
        """Initialize a new JSON file for saving data."""
        self.current_file_name = f"{base_filename}_part_{self.current_file_counter}.json"
        self.current_file_data = []
        print(f"    📁 Starting new file: {self.current_file_name}")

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

    def finalize_all_files(self):
        """Ensure all files are properly saved."""
        if self.current_file_name and self.current_file_data:
            self.save_current_file()

    def should_skip_to_resume_point(self, brand_name: str, year: str = None, 
                                   model: str = None, submodel: str = None, 
                                   category: str = None, subcategory: str = None) -> bool:
        """Check if we should skip this item to reach the resume point."""
        if self.progress_data.get("status") != "interrupted":
            return False
        
        last_brand = self.progress_data.get("last_brand")
        last_year = self.progress_data.get("last_year")
        last_model = self.progress_data.get("last_model")
        last_submodel = self.progress_data.get("last_submodel")
        last_category = self.progress_data.get("last_category")
        last_subcategory = self.progress_data.get("last_subcategory")
        
        # If we haven't reached the last brand yet, skip
        if brand_name != last_brand:
            return brand_name in self.progress_data.get("completed_brands", [])
        
        # We're at the right brand, now check other levels
        if year and last_year and year != last_year:
            return True  # Skip if not the right year
        if model and last_model and model != last_model:
            return True  # Skip if not the right model
        if submodel and last_submodel and submodel != last_submodel:
            return True  # Skip if not the right submodel
        if category and last_category and category != last_category:
            return True  # Skip if not the right category
        if subcategory and last_subcategory and subcategory != last_subcategory:
            return True  # Skip if not the right subcategory
        
        return False

    def get_complete_catalog_for_all_brands_incremental(self, base_filename: str = "rockauto_complete_catalog") -> List[str]:
        """Fetches catalog structure for ALL brands with fine-grained incremental saving."""
        brands = self.brand_names()
        
        # Update progress with total brands
        self.progress_data["total_brands"] = len(brands)
        
        print(f"Found {len(brands)} total brands. Processing all brands with incremental saving...")
        print(f"Data will be saved after every subcategory to prevent data loss.")
        print(f"Maximum file size: {self.max_file_size_mb} MB")
        
        # Resume from last position if interrupted
        if self.progress_data.get("status") == "interrupted":
            print(f"🔄 Resuming from: Brand={self.progress_data.get('last_brand')}, Year={self.progress_data.get('last_year')}")
            self.current_file_counter = self.progress_data.get("current_file_counter", 1)
            self.all_created_files = self.progress_data.get("created_files", [])
        
        brands_list = list(brands.items())
        
        for brand_index, (brand_name, brand_info) in enumerate(brands_list, 1):
            self.current_brand_index = brand_index
            
            # Skip completed brands when resuming
            if brand_name in self.progress_data.get("completed_brands", []):
                print(f"⏭️  Skipping completed brand: {brand_name}")
                continue
            
            print(f"\n{'='*60}")
            print(f"Processing Brand {brand_index}/{len(brands)}: {brand_name}")
            print(f"{'='*60}")
            
            try:
                self.save_progress("processing_brand", brand_name)
                years = self.get_brand_subcategories(brand_info['url'], brand_name)
                
                years_list = list(years.items())
                
                for year_index, (year, year_info) in enumerate(years_list, 1):
                    self.current_year_index = year_index
                    
                    # Skip if resuming and haven't reached the right year yet
                    if self.should_skip_to_resume_point(brand_name, year):
                        print(f"  ⏭️  Skipping year {year} (resuming)")
                        continue
                    
                    print(f"  📅 Processing year {year_index}/{len(years)}: {brand_name} {year}...")
                    
                    try:
                        self.save_progress("processing_year", brand_name, year)
                        models = self.get_year_models(year_info['url'], brand_name, year)
                        
                        for model, model_info in models.items():
                            # Skip if resuming and haven't reached the right model yet
                            if self.should_skip_to_resume_point(brand_name, year, model):
                                print(f"    ⏭️  Skipping model {model} (resuming)")
                                continue
                            
                            print(f"    🚗 Fetching sub-models for {brand_name} {year} {model}...")
                            
                            try:
                                self.save_progress("processing_model", brand_name, year, model)
                                submodels = self.get_model_submodels(model_info['url'], brand_name, year, model)
                                
                                for submodel, submodel_info in submodels.items():
                                    # Skip if resuming and haven't reached the right submodel yet
                                    if self.should_skip_to_resume_point(brand_name, year, model, submodel):
                                        print(f"      ⏭️  Skipping submodel {submodel} (resuming)")
                                        continue
                                    
                                    print(f"      🔧 Fetching categories for {brand_name} {year} {model} {submodel}...")
                                    
                                    try:
                                        self.save_progress("processing_submodel", brand_name, year, model, submodel)
                                        categories = self.get_submodel_categories(submodel_info['url'], brand_name, year, model, submodel)
                                        
                                        for category, category_info in categories.items():
                                            # Skip if resuming and haven't reached the right category yet
                                            if self.should_skip_to_resume_point(brand_name, year, model, submodel, category):
                                                print(f"        ⏭️  Skipping category {category} (resuming)")
                                                continue
                                            
                                            print(f"        📂 Fetching subcategories for {category}...")
                                            
                                            try:
                                                self.save_progress("processing_category", brand_name, year, model, submodel, category)
                                                subcategories = self.get_category_subcategories(category_info['url'], brand_name, year, model, submodel, category)
                                                
                                                for subcategory, subcategory_info in subcategories.items():
                                                    # Skip if resuming and haven't reached the right subcategory yet
                                                    if self.should_skip_to_resume_point(brand_name, year, model, submodel, category, subcategory):
                                                        print(f"          ⏭️  Skipping subcategory {subcategory} (resuming)")
                                                        continue
                                                    
                                                    print(f"          🛒 Processing products for {subcategory}...")
                                                    self.save_progress("processing_subcategory", brand_name, year, model, submodel, category, subcategory)
                                                    
                                                    # Create individual record for this subcategory
                                                    subcategory_record = {
                                                        "record_id": f"{brand_name}_{year}_{model}_{submodel}_{category}_{subcategory}".replace(' ', '_').replace('&', 'and').replace('+', 'plus'),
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
                                                        "subcategory": subcategory,
                                                        "subcategory_url": subcategory_info['url'],
                                                        "products": subcategory_info['products'],
                                                        "product_count": len(subcategory_info['products'])
                                                    }
                                                    
                                                    # Add to batch (this handles file size limits automatically)
                                                    self.add_data_to_batch(subcategory_record, base_filename)
                                                    
                                                    products_count = len(subcategory_info['products'])
                                                    print(f"          ✅ Saved {subcategory} with {products_count} products")
                                                    
                                                    time.sleep(0.1)  # Be respectful to the server
                                                
                                                time.sleep(0.2)
                                            except Exception as e:
                                                print(f"        ❌ Error fetching subcategories for {category}: {e}")
                                                continue
                                        
                                        time.sleep(0.3)
                                    except Exception as e:
                                        print(f"      ❌ Error fetching categories for {submodel}: {e}")
                                        continue
                                
                                time.sleep(0.4)
                            except Exception as e:
                                print(f"    ❌ Error fetching sub-models for {model}: {e}")
                                continue
                        
                        print(f"    ✅ Completed year {year}")
                        time.sleep(0.5)
                        
                    except Exception as e:
                        print(f"  ❌ Error fetching models for {year}: {e}")
                        continue
                
                # Mark brand as completed
                if "completed_brands" not in self.progress_data:
                    self.progress_data["completed_brands"] = []
                self.progress_data["completed_brands"].append(brand_name)
                
                print(f"  🎉 Completed brand: {brand_name}")
                time.sleep(1)
                
            except Exception as e:
                print(f"❌ Error fetching data for {brand_name}: {e}")
                continue
        
        # Mark as completed
        self.save_progress("completed")
        self.finalize_all_files()
        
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
                
                file_records = len(file_data)
                file_products = sum(record.get("product_count", 0) for record in file_data)
                file_brands = list(set(record["brand_name"] for record in file_data))
                file_years = list(set(record["year"] for record in file_data))
                file_models = list(set(record["model"] for record in file_data))
                
                total_records += file_records
                total_products += file_products
                all_brands.update(file_brands)
                all_years.update(file_years)
                all_models.update(file_models)
                
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "record_count": file_records,
                    "product_count": file_products,
                    "brands_sample": file_brands[:5] + (['...'] if len(file_brands) > 5 else []),
                    "years_sample": sorted(file_years)[:5] + (['...'] if len(file_years) > 5 else []),
                    "models_sample": file_models[:5] + (['...'] if len(file_models) > 5 else [])
                })
                
            except Exception as e:
                print(f"    ⚠️  Error reading file {filename} for index: {e}")
                index_data["files"].append({
                    "file_number": i,
                    "filename": filename,
                    "file_size_mb": round(file_size, 2),
                    "record_count": 0,
                    "product_count": 0,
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
            json.dump(index_data, f, indent=2, ensure_ascii=False)
        
        print(f"    📋 Master index file created: {index_filename}")
        return index_filename

    def save_complete_catalog_all_brands_incremental(self, base_filename: str = "rockauto_complete_catalog"):
        """Main method to save complete catalog for all brands with incremental saving."""
        print("🚀 Starting Complete Rock Auto Catalog Scraping for ALL BRANDS...")
        print("🔄 Data will be saved after EVERY SUBCATEGORY to prevent data loss")
        print("📝 Progress tracking enabled - can resume if interrupted")
        print("⏱️  This will take a considerable amount of time...")
        
        # Check if resuming
        if self.progress_data.get("status") == "interrupted":
            print(f"🔄 RESUMING from previous session...")
            print(f"   Last processed: {self.progress_data.get('last_brand')} -> {self.progress_data.get('last_subcategory')}")
        
        # Start the incremental scraping
        start_time = time.time()
        
        try:
            created_files = self.get_complete_catalog_for_all_brands_incremental(base_filename)
            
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
            
            # Load and display summary from index
            try:
                with open(index_file, 'r', encoding='utf-8') as f:
                    index_data = json.load(f)
                
                totals = index_data.get("totals", {})
                print(f"\n📈 FINAL STATISTICS:")
                print(f"    📄 Total Records: {totals.get('records', 0)}")
                print(f"    🏢 Total Brands: {totals.get('brands', 0)}")
                print(f"    📅 Total Years: {totals.get('years', 0)}")
                print(f"    🚗 Total Models: {totals.get('models', 0)}")
                print(f"    🛒 Total Products: {totals.get('products', 0)}")
                
            except Exception as e:
                print(f"    ⚠️  Error reading index for summary: {e}")
            
            # Clean up progress file on successful completion
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                print(f"🗑️  Cleaned up progress file")
            
            print(f"{'='*80}")
            
            return created_files
            
        except KeyboardInterrupt:
            print(f"\n\n⏹️  Scraping interrupted by user.")
            self.save_progress("interrupted")
            print("💾 Progress saved. You can resume by running the script again.")
            return self.all_created_files
        except Exception as e:
            print(f"\n❌ Error during scraping: {e}")
            self.save_progress("error")
            print("🔄 Progress saved. You can try to resume by running the script again.")
            return self.all_created_files


def main():
    print("🚀 Starting Rock Auto Complete Catalog Scraper for ALL BRANDS...")
    print("⚠️  WARNING: This will scrape the ENTIRE Rock Auto catalog!")
    print("📁 Data will be saved after EVERY SUBCATEGORY to prevent data loss")
    print("📝 Progress tracking enabled - can resume if interrupted")
    print("⏱️  This process may take several hours to complete.")
    
    # Check if there's a previous session to resume
    progress_file = "scraping_progress.json"
    if os.path.exists(progress_file):
        try:
            with open(progress_file, 'r') as f:
                progress = json.load(f)
            if progress.get("status") == "interrupted":
                print(f"\n🔄 Previous session found!")
                print(f"   Last processed: {progress.get('last_brand')} -> {progress.get('last_subcategory')}")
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
    
    url = "https://www.rockauto.com"
    scraper = RockAutoScraperPartCatalog(url)
    
    print(f"\n📏 Maximum file size per JSON: {scraper.max_file_size_mb} MB")
    print("🔄 Files will be created and updated automatically as data is collected")
    print("💾 Each subcategory's data will be saved immediately to prevent data loss")
    print("📝 Progress will be tracked for resumption capability")
    print("-" * 80)
    
    try:
        created_files = scraper.save_complete_catalog_all_brands_incremental()
        
        print(f"\n🎉 Scraping completed successfully!")
        print(f"📁 {len(created_files)} files were created")
        
        # Show sample data if files exist
        if created_files:
            try:
                with open(created_files[0], 'r', encoding='utf-8') as f:
                    sample_data = json.load(f)
                
                if sample_data and len(sample_data) > 0:
                    sample_record = sample_data[0]
                    print(f"\n📋 Sample data structure:")
                    print(f"    🏢 Brand: {sample_record['brand_name']}")
                    print(f"    📅 Year: {sample_record['year']}")
                    print(f"    🚗 Model: {sample_record['model']}")
                    print(f"    🔧 Submodel: {sample_record['submodel']}")
                    print(f"    📂 Category: {sample_record['category']}")
                    print(f"    📦 Subcategory: {sample_record['subcategory']}")
                    print(f"    🛒 Products: {sample_record['product_count']}")
                    
                    if sample_record['products']:
                        sample_product = sample_record['products'][0]
                        print(f"    🛒 Sample Product: {sample_product['product_name']} - {sample_product['price']}")
                            
            except Exception as e:
                print(f"    ⚠️  Error reading sample data: {e}")
        
    except KeyboardInterrupt:
        print("\n\n⏹️  Scraping interrupted by user.")
        print("💾 Progress has been saved automatically.")
        print("🔄 You can resume by running the script again.")
        if scraper.all_created_files:
            print(f"📁 Files created so far: {len(scraper.all_created_files)}")
            for f in scraper.all_created_files:
                print(f"    - {f}")
    except Exception as e:
        print(f"\n❌ Error during scraping: {e}")
        print("💾 Check for progress file and partial data.")
        if scraper.all_created_files:
            print(f"📁 Files created so far: {len(scraper.all_created_files)}")


if __name__ == "__main__":
    main()