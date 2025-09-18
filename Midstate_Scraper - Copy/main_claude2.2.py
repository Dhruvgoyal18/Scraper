import requests
from bs4 import BeautifulSoup
import json
import time
from typing import Dict, List, Optional
import logging
from urllib.parse import urljoin, urlparse
import os
import re
from datetime import datetime
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

class MidstateProductScraper:
    def __init__(self, delay: float = 1.5, timeout: int = 30, max_workers: int = 3):
        """
        Initialize the Midstate product scraper.
        
        Args:
            delay: Delay between requests in seconds
            timeout: Request timeout in seconds
            max_workers: Maximum concurrent threads for scraping
        """
        self.delay = delay
        self.timeout = timeout
        self.max_workers = max_workers
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        
        # Setup logging
        self.setup_logging()
        
        # Create output directories
        self.create_output_directories()
    
    def setup_logging(self):
        """Setup comprehensive logging."""
        # Create logs directory
        os.makedirs('logs', exist_ok=True)
        
        # Main logger
        self.logger = logging.getLogger('MidstateProductScraper')
        self.logger.setLevel(logging.INFO)
        
        # Clear existing handlers
        self.logger.handlers.clear()
        
        # File handler for general logs
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_filename = f"logs/scraping_log_{timestamp}.log"
        file_handler = logging.FileHandler(log_filename, encoding='utf-8')
        file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(file_formatter)
        self.logger.addHandler(file_handler)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
        
        # Error log file
        error_log_filename = f"logs/errors_{timestamp}.log"
        error_handler = logging.FileHandler(error_log_filename, encoding='utf-8')
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(file_formatter)
        self.logger.addHandler(error_handler)
        
        self.logger.info(f"Logging setup complete. Main log: {log_filename}")
        self.logger.info(f"Error log: {error_log_filename}")
    
    def create_output_directories(self):
        """Create necessary output directories."""
        directories = [
            'scraped_data',
            'scraped_data/by_brand',
            'scraped_data/failed_urls',
            'logs'
        ]
        
        for directory in directories:
            os.makedirs(directory, exist_ok=True)
    
    def load_product_data(self, file_path: str) -> List[Dict]:
        """Load product data from JSON file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
            self.logger.info(f"Loaded product data from {file_path}")
            return data
        except FileNotFoundError:
            self.logger.error(f"Product data file {file_path} not found")
            return []
        except json.JSONDecodeError as e:
            self.logger.error(f"Error parsing JSON from {file_path}: {e}")
            return []
    
    def extract_urls_by_brand(self, data: List[Dict]) -> Dict[str, List[Dict]]:
        """Extract URLs organized by brand name."""
        brands_data = {}
        
        for brand in data:
            brand_name = brand.get('name', 'Unknown_Brand')
            # Clean brand name for filename use
            clean_brand_name = re.sub(r'[<>:"/\\|?*]', '_', brand_name)
            
            brand_urls = []
            for product in brand.get('products', []):
                url = product.get('url')
                if url and self.is_valid_url(url):
                    brand_urls.append({
                        'url': url,
                        'product_name': product.get('name', 'Unknown_Product'),
                        'original_data': product
                    })
            
            if brand_urls:
                brands_data[clean_brand_name] = {
                    'brand_info': brand,
                    'products': brand_urls
                }
        
        total_urls = sum(len(brand_data['products']) for brand_data in brands_data.values())
        self.logger.info(f"Extracted {total_urls} URLs across {len(brands_data)} brands")
        
        return brands_data
    
    def is_valid_url(self, url: str) -> bool:
        """Check if URL is valid."""
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except Exception:
            return False
    
    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """Fetch and parse a web page with enhanced error handling."""
        try:
            self.logger.info(f"Fetching: {url}")
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            return soup
            
        except requests.RequestException as e:
            self.logger.error(f"Request error for {url}: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Unexpected error processing {url}: {e}")
            return None
    
    def extract_specifications_table(self, soup: BeautifulSoup) -> Dict[str, str]:
        """Extract specifications from the specifications table."""
        specs = {}
        spec_table = soup.find('div', id='spectable')
        if spec_table:
            table = spec_table.find('table')
            if table:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 2:
                        key = cells[0].get_text(strip=True).replace('\u00a0', ' ')
                        value = cells[1].get_text(strip=True)
                        if key and value:
                            specs[key] = value
        return specs
    
    def extract_resources(self, soup: BeautifulSoup) -> List[Dict[str, str]]:
        """Extract resources/documents from the resources table."""
        resources = []
        resource_table = soup.find('div', id='resourcetable')
        if resource_table:
            table = resource_table.find('table')
            if table:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 1:
                        link = cells[0].find('a')
                        if link:
                            resources.append({
                                'title': link.get_text(strip=True),
                                'url': link.get('href', '')
                            })
        return resources
    
    def extract_package_info(self, soup: BeautifulSoup) -> Dict[str, str]:
        """Extract package information from the package table."""
        package_info = {}
        package_table = soup.find('div', id='packagetable')
        if package_table:
            table = package_table.find('table')
            if table:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 2:
                        key = cells[0].get_text(strip=True).replace('\u00a0', ' ')
                        value = cells[1].get_text(strip=True)
                        if key and value:
                            package_info[key] = value
        return package_info
    
    def extract_features_benefits(self, soup: BeautifulSoup) -> List[str]:
        """Extract features/benefits from the features section."""
        features_benefits = []
        
        # Look for the features div with id="features"
        features_div = soup.find('div', id='features')
        if features_div:
            # Find the ul element within the features div
            ul_element = features_div.find('ul')
            if ul_element:
                # Extract text from each li element
                for li in ul_element.find_all('li'):
                    text = li.get_text(strip=True)
                    if text:
                        features_benefits.append(text)
        
        return features_benefits
    
    def extract_images(self, soup: BeautifulSoup, base_url: str) -> Dict[str, List[str]]:
        """Extract product images."""
        images = {
            'main_image': None,
            'additional_images': []
        }
        
        # Main image
        main_img = soup.find('a', id='big-image')
        if main_img:
            img_elem = main_img.find('img')
            if img_elem and img_elem.get('src'):
                images['main_image'] = urljoin(base_url, img_elem['src'])
        
        # Additional images
        small_images = soup.find('div', id='small-images')
        if small_images:
            for img_link in small_images.find_all('a'):
                img_elem = img_link.find('img')
                if img_elem:
                    data_rel = img_elem.get('data-rel')
                    if data_rel:
                        full_url = urljoin(base_url, data_rel) if not data_rel.startswith('http') else data_rel
                        if full_url not in images['additional_images'] and full_url != images['main_image']:
                            images['additional_images'].append(full_url)
        
        return images
    
    def clean_price_text(self, price_text: str) -> str:
        """Clean and normalize price text."""
        if not price_text:
            return None
        cleaned = re.sub(r'\s+', ' ', price_text.strip())
        return cleaned
    
    def extract_product_details(self, soup: BeautifulSoup, url: str, original_product_data: Dict = None) -> Dict:
        """Extract comprehensive product details from Midstate Tool page."""
        result = {
            "url": url,
            "scraped_timestamp": datetime.now().isoformat(),
            "original_product_data": original_product_data,
            "product_name": None,
            "description_short": None,
            "description_list": [],
            "features_benefits": [],  # NEW: Added features/benefits field
            "upc": None,
            "part_number": None,
            "manufacturer_part_number": None,
            "unspsc": None,
            "price": None,
            "availability": None,
            "manufacturer": None,
            "manufacturer_logo": None,
            "images": {},
            "specifications": {},
            "resources": [],
            "package_info": {},
            "breadcrumb": None
        }
        
        try:
            base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
            
            # Extract product name (from h1)
            h1_elem = soup.find('h1', class_='pageName')
            if h1_elem:
                result["product_name"] = h1_elem.get_text(strip=True)
            
            # Extract short description (from pageDescription)
            desc_elem = soup.find('div', id='pageDescription')
            if desc_elem:
                h3_elem = desc_elem.find('h3')
                if h3_elem:
                    result["description_short"] = h3_elem.get_text(strip=True)
            
            # Extract breadcrumb
            breadcrumb_elem = soup.find('div', id='breadcrumb')
            if breadcrumb_elem:
                result["breadcrumb"] = breadcrumb_elem.get_text(strip=True)
            
            # Extract description list
            desc_box = soup.find('div', class_='description')
            if desc_box:
                for li in desc_box.find_all('li'):
                    text = li.get_text(strip=True)
                    if text:
                        result["description_list"].append(text)
            
            # NEW: Extract features/benefits
            result["features_benefits"] = self.extract_features_benefits(soup)
            
            # Extract UPC, Part Number, and UNSPSC
            desc_section = soup.find('div', class_='description-box')
            if desc_section:
                upc_elem = desc_section.find('p', class_='upc')
                if upc_elem:
                    upc_text = upc_elem.get_text(strip=True)
                    result["upc"] = re.sub(r'^UPC:\s*', '', upc_text).strip()
                
                part_num_elem = desc_section.find('p', class_='partNum')
                if part_num_elem:
                    part_text = part_num_elem.get_text(strip=True)
                    result["part_number"] = re.sub(r'^Part Number:\s*', '', part_text).strip()
                
                unspsc_elem = desc_section.find('p', class_='unspsc')
                if unspsc_elem:
                    unspsc_text = unspsc_elem.get_text(strip=True)
                    result["unspsc"] = re.sub(r'^UNSPSC:\s*', '', unspsc_text).strip()
            
            # Extract price
            price_elem = soup.find('span', class_='your-price')
            if price_elem:
                result["price"] = self.clean_price_text(price_elem.get_text(strip=True))
            
            # Extract availability
            avail_elem = soup.find('span', class_='availability')
            if avail_elem and avail_elem.parent:
                avail_text = avail_elem.parent.get_text(strip=True)
                result["availability"] = re.sub(r'^Availability:\s*', '', avail_text).strip()
            
            # Extract manufacturer info
            logo_elem = soup.find('span', class_='manufacturer-logo')
            if logo_elem:
                img_elem = logo_elem.find('img')
                if img_elem and img_elem.get('src'):
                    result["manufacturer_logo"] = img_elem['src']
                    alt_text = img_elem.get('alt', '')
                    if alt_text:
                        result["manufacturer"] = alt_text.split()[-1] if alt_text.split() else None
            
            # Extract images
            result["images"] = self.extract_images(soup, base_url)
            
            # Extract specifications table
            result["specifications"] = self.extract_specifications_table(soup)
            
            # Get manufacturer part number from specifications if not found
            if not result["manufacturer_part_number"] and result["specifications"]:
                result["manufacturer_part_number"] = result["specifications"].get("MANUFACTURER PART NUMBER")
            
            # Extract resources/documents
            result["resources"] = self.extract_resources(soup)
            
            # Extract package information
            result["package_info"] = self.extract_package_info(soup)
            
        except Exception as e:
            self.logger.error(f"Error extracting details from {url}: {e}")
        
        return result
    
    def scrape_single_product(self, product_info: Dict, brand_name: str) -> Optional[Dict]:
        """Scrape a single product URL with enhanced logging."""
        url = product_info['url']
        
        try:
            soup = self.fetch_page(url)
            if soup:
                result = self.extract_product_details(soup, url, product_info.get('original_data'))
                self.logger.info(f"✓ Successfully scraped: {result.get('product_name', 'Unknown')} from {brand_name}")
                
                # Log features/benefits extraction
                if result.get('features_benefits'):
                    self.logger.info(f"  → Extracted {len(result['features_benefits'])} features/benefits")
                
                return result
            else:
                self.logger.warning(f"✗ Failed to fetch page: {url}")
                return None
        except Exception as e:
            self.logger.error(f"✗ Error scraping {url}: {e}")
            return None
    
    def scrape_brand_products(self, brand_name: str, brand_data: Dict) -> Dict:
        """Scrape all products for a specific brand."""
        brand_results = {
            'brand_name': brand_name,
            'brand_info': brand_data['brand_info'],
            'scraping_timestamp': datetime.now().isoformat(),
            'total_products': len(brand_data['products']),
            'successful_scrapes': 0,
            'failed_scrapes': 0,
            'products': [],
            'failed_urls': []
        }
        
        self.logger.info(f"Starting to scrape {len(brand_data['products'])} products for brand: {brand_name}")
        
        for i, product_info in enumerate(brand_data['products'], 1):
            self.logger.info(f"[{brand_name}] Processing {i}/{len(brand_data['products'])}")
            
            result = self.scrape_single_product(product_info, brand_name)
            
            if result:
                brand_results['products'].append(result)
                brand_results['successful_scrapes'] += 1
            else:
                brand_results['failed_urls'].append(product_info['url'])
                brand_results['failed_scrapes'] += 1
            
            # Add delay between requests
            if i < len(brand_data['products']):
                time.sleep(self.delay)
        
        # Save brand results to separate file
        self.save_brand_results(brand_name, brand_results)
        
        success_rate = (brand_results['successful_scrapes'] / brand_results['total_products']) * 100
        self.logger.info(f"[{brand_name}] Complete - Success: {brand_results['successful_scrapes']}, "
                        f"Failed: {brand_results['failed_scrapes']}, "
                        f"Success Rate: {success_rate:.1f}%")
        
        return brand_results
    
    def save_brand_results(self, brand_name: str, brand_results: Dict):
        """Save results for a specific brand to its own file."""
        try:
            # Clean filename
            clean_name = re.sub(r'[<>:"/\\|?*]', '_', brand_name)
            filename = f"scraped_data/by_brand/{clean_name}.json"
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(brand_results, f, indent=4, ensure_ascii=False)
            
            self.logger.info(f"Brand results saved: {filename}")
            
        except Exception as e:
            self.logger.error(f"Error saving brand results for {brand_name}: {e}")
    
    def scrape_all_brands(self, brands_data: Dict[str, Dict]) -> Dict:
        """Scrape all brands and their products."""
        
        overall_results = {
            'scraping_session': {
                'start_time': datetime.now().isoformat(),
                'end_time': None,
                'total_brands': len(brands_data),
                'total_products': sum(len(brand_data['products']) for brand_data in brands_data.values()),
                'successful_brands': 0,
                'total_successful_products': 0,
                'total_failed_products': 0
            },
            'brand_summaries': []
        }
        
        self.logger.info(f"Starting scraping session: {overall_results['scraping_session']['total_brands']} brands, "
                        f"{overall_results['scraping_session']['total_products']} total products")
        
        # Process each brand sequentially to be respectful to the server
        for brand_name, brand_data in brands_data.items():
            self.logger.info(f"\n{'='*50}")
            self.logger.info(f"Starting brand: {brand_name}")
            self.logger.info(f"{'='*50}")
            
            try:
                brand_results = self.scrape_brand_products(brand_name, brand_data)
                
                # Update overall statistics
                overall_results['scraping_session']['total_successful_products'] += brand_results['successful_scrapes']
                overall_results['scraping_session']['total_failed_products'] += brand_results['failed_scrapes']
                
                if brand_results['successful_scrapes'] > 0:
                    overall_results['scraping_session']['successful_brands'] += 1
                
                # Add brand summary
                overall_results['brand_summaries'].append({
                    'brand_name': brand_name,
                    'total_products': brand_results['total_products'],
                    'successful_scrapes': brand_results['successful_scrapes'],
                    'failed_scrapes': brand_results['failed_scrapes'],
                    'success_rate': (brand_results['successful_scrapes'] / brand_results['total_products']) * 100
                })
                
            except Exception as e:
                self.logger.error(f"Error processing brand {brand_name}: {e}")
                overall_results['brand_summaries'].append({
                    'brand_name': brand_name,
                    'error': str(e),
                    'total_products': len(brand_data['products']),
                    'successful_scrapes': 0,
                    'failed_scrapes': len(brand_data['products']),
                    'success_rate': 0
                })
        
        # Finalize session data
        overall_results['scraping_session']['end_time'] = datetime.now().isoformat()
        
        # Save overall results
        self.save_overall_results(overall_results)
        
        return overall_results
    
    def save_overall_results(self, overall_results: Dict):
        """Save overall scraping session results."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"scraped_data/scraping_session_{timestamp}.json"
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(overall_results, f, indent=4, ensure_ascii=False)
            
            self.logger.info(f"Overall session results saved: {filename}")
            
        except Exception as e:
            self.logger.error(f"Error saving overall results: {e}")
    
    def generate_comprehensive_report(self, overall_results: Dict):
        """Generate a comprehensive text report of the scraping session."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            report_file = f"scraped_data/scraping_report_{timestamp}.txt"
            
            session = overall_results['scraping_session']
            brand_summaries = overall_results['brand_summaries']
            
            with open(report_file, 'w', encoding='utf-8') as f:
                f.write("MIDSTATE TOOL PRODUCT SCRAPING SESSION REPORT\n")
                f.write("=" * 60 + "\n\n")
                
                # Session summary
                f.write("SESSION SUMMARY:\n")
                f.write("-" * 20 + "\n")
                f.write(f"Start Time: {session['start_time']}\n")
                f.write(f"End Time: {session['end_time']}\n")
                f.write(f"Total Brands: {session['total_brands']}\n")
                f.write(f"Successful Brands: {session['successful_brands']}\n")
                f.write(f"Total Products: {session['total_products']}\n")
                f.write(f"Successful Products: {session['total_successful_products']}\n")
                f.write(f"Failed Products: {session['total_failed_products']}\n")
                
                if session['total_products'] > 0:
                    success_rate = (session['total_successful_products'] / session['total_products']) * 100
                    f.write(f"Overall Success Rate: {success_rate:.1f}%\n")
                
                f.write("\n" + "=" * 60 + "\n\n")
                
                # Brand-by-brand breakdown
                f.write("BRAND BREAKDOWN:\n")
                f.write("-" * 20 + "\n")
                
                for brand in brand_summaries:
                    f.write(f"\nBrand: {brand['brand_name']}\n")
                    f.write(f"  Total Products: {brand['total_products']}\n")
                    f.write(f"  Successful: {brand['successful_scrapes']}\n")
                    f.write(f"  Failed: {brand['failed_scrapes']}\n")
                    f.write(f"  Success Rate: {brand['success_rate']:.1f}%\n")
                    
                    if 'error' in brand:
                        f.write(f"  ERROR: {brand['error']}\n")
                
                f.write("\n" + "=" * 60 + "\n")
                f.write("FILES CREATED:\n")
                f.write("-" * 15 + "\n")
                f.write("• Individual brand files: scraped_data/by_brand/[brand_name].json\n")
                f.write("• Session summary: scraped_data/scraping_session_[timestamp].json\n")
                f.write("• This report: scraped_data/scraping_report_[timestamp].txt\n")
                f.write("• Logs: logs/scraping_log_[timestamp].log\n")
                f.write("• Error logs: logs/errors_[timestamp].log\n")
                f.write("\nNEW FEATURE: Features/Benefits data now extracted from product pages\n")
            
            self.logger.info(f"Comprehensive report saved: {report_file}")
            
        except Exception as e:
            self.logger.error(f"Error generating report: {e}")
    
    def scrape_specific_brands(self, brands_data: Dict[str, Dict], target_brands: List[str] = None) -> Dict:
        """Scrape specific brands only."""
        if target_brands:
            # Filter brands_data to only include target brands
            filtered_brands = {k: v for k, v in brands_data.items() if k in target_brands}
            return self.scrape_all_brands(filtered_brands)
        else:
            return self.scrape_all_brands(brands_data)
    
    def resume_scraping(self, brands_data: Dict[str, Dict], completed_brands: List[str] = None) -> Dict:
        """Resume scraping by skipping already completed brands."""
        if completed_brands:
            remaining_brands = {k: v for k, v in brands_data.items() if k not in completed_brands}
            self.logger.info(f"Resuming scraping. Skipping {len(completed_brands)} completed brands.")
            self.logger.info(f"Remaining brands: {list(remaining_brands.keys())}")
            return self.scrape_all_brands(remaining_brands)
        else:
            return self.scrape_all_brands(brands_data)
    
    def test_scrape(self, brands_data: Dict[str, Dict], num_products_per_brand: int = 2) -> Dict:
        """Test scraping with limited number of products per brand."""
        self.logger.info(f"Starting test scrape with {num_products_per_brand} products per brand")
        
        test_brands_data = {}
        for brand_name, brand_data in brands_data.items():
            test_products = brand_data['products'][:num_products_per_brand]
            test_brands_data[brand_name] = {
                'brand_info': brand_data['brand_info'],
                'products': test_products
            }
        
        return self.scrape_all_brands(test_brands_data)
    
    def get_scraping_statistics(self, brands_data: Dict[str, Dict]):
        """Display scraping statistics before starting."""
        total_products = sum(len(brand_data['products']) for brand_data in brands_data.values())
        estimated_time = (total_products * self.delay) / 60  # rough estimate in minutes
        
        print(f"\nSCRAPING STATISTICS:")
        print(f"{'='*30}")
        print(f"Total Brands: {len(brands_data)}")
        print(f"Total Products: {total_products}")
        print(f"Estimated Time: {estimated_time:.1f} minutes")
        print(f"Request Delay: {self.delay} seconds")
        print(f"Request Timeout: {self.timeout} seconds")
        print(f"\nBrand Breakdown:")
        
        for brand_name, brand_data in brands_data.items():
            print(f"  • {brand_name}: {len(brand_data['products'])} products")


def main():
    """Main function to run the comprehensive scraper."""
    
    print("MIDSTATE TOOL PRODUCT SCRAPER")
    print("=" * 40)
    print("This scraper will:")
    print("• Create separate files for each brand")
    print("• Maintain detailed logs")
    print("• Generate comprehensive reports")
    print("• Extract Features/Benefits from products")
    print("• Respect server limits with delays\n")
    
    # Initialize scraper
    scraper = MidstateProductScraper(delay=1.5, timeout=30, max_workers=3)
    
    # Load product data
    scraper.logger.info("Loading product data...")
    product_data = scraper.load_product_data('product_data_part2.json')
    if not product_data:
        scraper.logger.error("No product data loaded. Exiting.")
        return
    
    # Extract URLs organized by brand
    brands_data = scraper.extract_urls_by_brand(product_data)
    if not brands_data:
        scraper.logger.error("No valid URLs found. Exiting.")
        return
    
    # Display scraping statistics
    scraper.get_scraping_statistics(brands_data)
    
    # Interactive menu
    while True:
        print(f"\nSCRAPING OPTIONS:")
        print("1. Full scraping (all brands)")
        print("2. Test scraping (2 products per brand)")
        print("3. Scrape specific brands")
        print("4. Resume scraping (skip completed brands)")
        print("5. Exit")
        
        choice = input("\nEnter your choice (1-5): ").strip()
        
        if choice == '1':
            # Full scraping
            response = input(f"\nProceed with full scraping of {sum(len(bd['products']) for bd in brands_data.values())} products? (y/N): ").strip().lower()
            if response == 'y':
                scraper.logger.info("Starting comprehensive scraping process...")
                overall_results = scraper.scrape_all_brands(brands_data)
                scraper.generate_comprehensive_report(overall_results)
                print_final_summary(overall_results)
                break
        
        elif choice == '2':
            # Test scraping
            response = input("\nProceed with test scraping (2 products per brand)? (y/N): ").strip().lower()
            if response == 'y':
                scraper.logger.info("Starting test scraping process...")
                overall_results = scraper.test_scrape(brands_data, 2)
                scraper.generate_comprehensive_report(overall_results)
                print_final_summary(overall_results)
                break
        
        elif choice == '3':
            # Scrape specific brands
            print(f"\nAvailable brands:")
            for i, brand_name in enumerate(brands_data.keys(), 1):
                print(f"  {i}. {brand_name}")
            
            brand_input = input("\nEnter brand numbers (comma-separated) or brand names: ").strip()
            target_brands = []
            
            # Parse input - could be numbers or names
            for item in brand_input.split(','):
                item = item.strip()
                if item.isdigit():
                    # It's a number
                    brand_index = int(item) - 1
                    brand_list = list(brands_data.keys())
                    if 0 <= brand_index < len(brand_list):
                        target_brands.append(brand_list[brand_index])
                else:
                    # It's a name
                    if item in brands_data:
                        target_brands.append(item)
            
            if target_brands:
                print(f"Selected brands: {', '.join(target_brands)}")
                response = input(f"\nProceed with scraping {len(target_brands)} selected brands? (y/N): ").strip().lower()
                if response == 'y':
                    overall_results = scraper.scrape_specific_brands(brands_data, target_brands)
                    scraper.generate_comprehensive_report(overall_results)
                    print_final_summary(overall_results)
                    break
            else:
                print("No valid brands selected.")
        
        elif choice == '4':
            # Resume scraping
            print("\nTo resume scraping, you need to specify which brands to skip.")
            print("Check the 'scraped_data/by_brand/' directory for completed brands.")
            
            completed_input = input("Enter completed brand names (comma-separated): ").strip()
            if completed_input:
                completed_brands = [brand.strip() for brand in completed_input.split(',')]
                remaining_count = len(brands_data) - len(completed_brands)
                print(f"Will skip {len(completed_brands)} completed brands and scrape {remaining_count} remaining brands.")
                
                response = input(f"\nProceed with resume scraping? (y/N): ").strip().lower()
                if response == 'y':
                    overall_results = scraper.resume_scraping(brands_data, completed_brands)
                    scraper.generate_comprehensive_report(overall_results)
                    print_final_summary(overall_results)
                    break
            else:
                print("No completed brands specified.")
        
        elif choice == '5':
            print("Exiting...")
            break
        
        else:
            print("Invalid choice. Please enter 1-5.")


def print_final_summary(overall_results: Dict):
    """Print final summary of scraping session."""
    session = overall_results['scraping_session']
    print(f"\n{'='*50}")
    print("SCRAPING SESSION COMPLETE")
    print(f"{'='*50}")
    print(f"Total Products: {session['total_products']}")
    print(f"Successful: {session['total_successful_products']}")
    print(f"Failed: {session['total_failed_products']}")
    
    if session['total_products'] > 0:
        success_rate = (session['total_successful_products'] / session['total_products']) * 100
        print(f"Success Rate: {success_rate:.1f}%")
    
    print(f"\nBrands Processed: {session['successful_brands']}/{session['total_brands']}")
    
    print(f"\nOutput files created in:")
    print(f"• scraped_data/by_brand/ - Individual brand files")
    print(f"• scraped_data/ - Session summary and report")
    print(f"• logs/ - Detailed logs and error logs")
    print(f"\nNEW: Features/Benefits data included in all product records")


def create_sample_product_data():
    """Create a sample product_data_part2.json file for testing."""
    sample_data = [
        {
            "name": "Sample Brand 1",
            "logo": "https://example.com/logo1.png",
            "products": [
                {
                    "name": "Sample Product 1",
                    "url": "https://midstatetool.com/product/sample1",
                    "price": "$99.99"
                },
                {
                    "name": "Sample Product 2", 
                    "url": "https://midstatetool.com/product/sample2",
                    "price": "$149.99"
                }
            ]
        },
        {
            "name": "Sample Brand 2",
            "logo": "https://example.com/logo2.png",
            "products": [
                {
                    "name": "Sample Product 3",
                    "url": "https://midstatetool.com/product/sample3",
                    "price": "$79.99"
                }
            ]
        }
    ]
    
    with open('product_data_part2.json', 'w', encoding='utf-8') as f:
        json.dump(sample_data, f, indent=4, ensure_ascii=False)
    
    print("Sample product_data_part2.json created!")
    print("Replace this with your actual product data before running the scraper.")


class DataAnalyzer:
    """Helper class to analyze scraped data."""
    
    def __init__(self, scraped_data_dir: str = 'scraped_data'):
        self.scraped_data_dir = scraped_data_dir
    
    def load_brand_data(self, brand_filename: str) -> Optional[Dict]:
        """Load data for a specific brand."""
        filepath = os.path.join(self.scraped_data_dir, 'by_brand', brand_filename)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading {filepath}: {e}")
            return None
    
    def get_all_brand_files(self) -> List[str]:
        """Get list of all brand files."""
        brand_dir = os.path.join(self.scraped_data_dir, 'by_brand')
        if os.path.exists(brand_dir):
            return [f for f in os.listdir(brand_dir) if f.endswith('.json')]
        return []
    
    def analyze_scraped_data(self):
        """Perform comprehensive analysis of scraped data."""
        brand_files = self.get_all_brand_files()
        
        if not brand_files:
            print("No scraped data found. Run the scraper first.")
            return
        
        total_products = 0
        total_with_specs = 0
        total_with_images = 0
        total_with_resources = 0
        total_with_features = 0  # NEW: Track features/benefits
        price_data = []
        manufacturers = set()
        
        print(f"\nANALYZING SCRAPED DATA")
        print(f"{'='*30}")
        
        for brand_file in brand_files:
            brand_data = self.load_brand_data(brand_file)
            if brand_data:
                brand_name = brand_data.get('brand_name', 'Unknown')
                products = brand_data.get('products', [])
                
                print(f"\nBrand: {brand_name}")
                print(f"  Products: {len(products)}")
                
                total_products += len(products)
                
                for product in products:
                    # Count products with specifications
                    if product.get('specifications'):
                        total_with_specs += 1
                    
                    # Count products with images
                    if product.get('images', {}).get('main_image'):
                        total_with_images += 1
                    
                    # Count products with resources
                    if product.get('resources'):
                        total_with_resources += 1
                    
                    # NEW: Count products with features/benefits
                    if product.get('features_benefits'):
                        total_with_features += 1
                    
                    # Collect price data
                    if product.get('price'):
                        price_data.append(product['price'])
                    
                    # Collect manufacturers
                    if product.get('manufacturer'):
                        manufacturers.add(product['manufacturer'])
        
        # Print overall statistics
        print(f"\n{'='*40}")
        print(f"OVERALL STATISTICS:")
        print(f"{'='*40}")
        print(f"Total Products Analyzed: {total_products}")
        print(f"Products with Specifications: {total_with_specs} ({(total_with_specs/total_products*100):.1f}%)")
        print(f"Products with Images: {total_with_images} ({(total_with_images/total_products*100):.1f}%)")
        print(f"Products with Resources: {total_with_resources} ({(total_with_resources/total_products*100):.1f}%)")
        print(f"Products with Features/Benefits: {total_with_features} ({(total_with_features/total_products*100):.1f}%)")  # NEW
        print(f"Unique Manufacturers: {len(manufacturers)}")
        print(f"Products with Price Data: {len(price_data)}")
        
        if manufacturers:
            print(f"\nManufacturers found: {', '.join(sorted(manufacturers))}")
    
    def analyze_features_benefits(self):
        """Analyze features/benefits data specifically."""
        brand_files = self.get_all_brand_files()
        
        if not brand_files:
            print("No scraped data found. Run the scraper first.")
            return
        
        features_stats = {
            'total_products': 0,
            'products_with_features': 0,
            'total_features': 0,
            'average_features_per_product': 0,
            'most_common_features': {}
        }
        
        all_features = []
        
        print(f"\nANALYZING FEATURES/BENEFITS DATA")
        print(f"{'='*35}")
        
        for brand_file in brand_files:
            brand_data = self.load_brand_data(brand_file)
            if brand_data:
                products = brand_data.get('products', [])
                features_stats['total_products'] += len(products)
                
                for product in products:
                    features = product.get('features_benefits', [])
                    if features:
                        features_stats['products_with_features'] += 1
                        features_stats['total_features'] += len(features)
                        all_features.extend(features)
        
        # Calculate average
        if features_stats['products_with_features'] > 0:
            features_stats['average_features_per_product'] = features_stats['total_features'] / features_stats['products_with_features']
        
        # Find common feature keywords
        feature_keywords = {}
        for feature in all_features:
            words = feature.lower().split()
            for word in words:
                if len(word) > 3:  # Only count words longer than 3 characters
                    feature_keywords[word] = feature_keywords.get(word, 0) + 1
        
        # Get top 10 most common keywords
        sorted_keywords = sorted(feature_keywords.items(), key=lambda x: x[1], reverse=True)[:10]
        
        print(f"Total Products: {features_stats['total_products']}")
        print(f"Products with Features/Benefits: {features_stats['products_with_features']} ({(features_stats['products_with_features']/features_stats['total_products']*100):.1f}%)")
        print(f"Total Features/Benefits: {features_stats['total_features']}")
        print(f"Average Features per Product: {features_stats['average_features_per_product']:.1f}")
        
        if sorted_keywords:
            print(f"\nMost Common Feature Keywords:")
            for keyword, count in sorted_keywords:
                print(f"  • {keyword}: {count} occurrences")


def run_analyzer():
    """Run the data analyzer."""
    analyzer = DataAnalyzer()
    
    print("\nDATA ANALYSIS OPTIONS:")
    print("1. General analysis")
    print("2. Features/Benefits analysis")
    print("3. Both analyses")
    
    choice = input("\nEnter your choice (1-3): ").strip()
    
    if choice == '1':
        analyzer.analyze_scraped_data()
    elif choice == '2':
        analyzer.analyze_features_benefits()
    elif choice == '3':
        analyzer.analyze_scraped_data()
        analyzer.analyze_features_benefits()
    else:
        print("Invalid choice. Running general analysis...")
        analyzer.analyze_scraped_data()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == 'analyze':
            run_analyzer()
        elif sys.argv[1] == 'sample':
            create_sample_product_data()
        else:
            print("Usage:")
            print("  python scraper.py          - Run the scraper")
            print("  python scraper.py analyze  - Analyze scraped data")
            print("  python scraper.py sample   - Create sample product_data_part2.json")
    else:
        # Check if product_data_part2.json exists
        if not os.path.exists('product_data_part2.json'):
            print("product_data_part2.json not found!")
            print("Run 'python scraper.py sample' to create a sample file, or")
            print("provide your own product_data_part2.json file.")
        else:
            main()