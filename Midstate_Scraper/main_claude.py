import requests
from bs4 import BeautifulSoup
import json
import time
from typing import Dict, List, Optional
import logging
from urllib.parse import urljoin, urlparse
import os
import re

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MidstateProductScraper:
    def __init__(self, delay: float = 1.0, timeout: int = 30):
        """
        Initialize the Midstate product scraper.
        
        Args:
            delay: Delay between requests in seconds
            timeout: Request timeout in seconds
        """
        self.delay = delay
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def load_product_data(self, file_path: str) -> List[Dict]:
        """Load product data from JSON file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
            logger.info(f"Loaded product data from {file_path}")
            return data
        except FileNotFoundError:
            logger.error(f"Product data file {file_path} not found")
            return []
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing JSON from {file_path}: {e}")
            return []
    
    def extract_urls(self, data: List[Dict]) -> List[str]:
        """Extract all product URLs from the loaded data."""
        urls = []
        for brand in data:
            for product in brand.get('products', []):
                url = product.get('url')
                if url and self.is_valid_url(url):
                    urls.append(url)
        
        logger.info(f"Extracted {len(urls)} valid URLs")
        return urls
    
    def is_valid_url(self, url: str) -> bool:
        """Check if URL is valid."""
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except Exception:
            return False
    
    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """
        Fetch and parse a web page.
        
        Args:
            url: URL to fetch
            
        Returns:
            BeautifulSoup object or None if failed
        """
        try:
            logger.info(f"Fetching: {url}")
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            return soup
            
        except requests.RequestException as e:
            logger.error(f"Error fetching {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error processing {url}: {e}")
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
        # Remove extra whitespace and normalize
        cleaned = re.sub(r'\s+', ' ', price_text.strip())
        return cleaned
    
    def extract_product_details(self, soup: BeautifulSoup, url: str) -> Dict:
        """
        Extract comprehensive product details from Midstate Tool page.
        
        Args:
            soup: BeautifulSoup object of the page
            url: Original URL for reference
            
        Returns:
            Dictionary containing extracted product details
        """
        result = {
            "url": url,
            "product_name": None,
            "description_short": None,
            "description_list": [],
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
            
            # Extract UPC, Part Number, and UNSPSC from the product description area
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
            if avail_elem:
                # Get the text after the "Availability:" label
                avail_text = avail_elem.parent.get_text(strip=True) if avail_elem.parent else avail_elem.get_text(strip=True)
                result["availability"] = re.sub(r'^Availability:\s*', '', avail_text).strip()
            
            # Extract manufacturer logo
            logo_elem = soup.find('span', class_='manufacturer-logo')
            if logo_elem:
                img_elem = logo_elem.find('img')
                if img_elem and img_elem.get('src'):
                    result["manufacturer_logo"] = img_elem['src']
                    # Extract manufacturer name from alt text
                    alt_text = img_elem.get('alt', '')
                    if alt_text:
                        result["manufacturer"] = alt_text.split()[-1] if alt_text.split() else None
            
            # Extract images
            result["images"] = self.extract_images(soup, base_url)
            
            # Extract specifications table
            result["specifications"] = self.extract_specifications_table(soup)
            
            # Get manufacturer part number from specifications if not found earlier
            if not result["manufacturer_part_number"] and result["specifications"]:
                result["manufacturer_part_number"] = result["specifications"].get("MANUFACTURER PART NUMBER")
            
            # Extract resources/documents
            result["resources"] = self.extract_resources(soup)
            
            # Extract package information
            result["package_info"] = self.extract_package_info(soup)
            
        except Exception as e:
            logger.error(f"Error extracting details from {url}: {e}")
        
        return result
    
    def scrape_single_product(self, url: str) -> Optional[Dict]:
        """
        Scrape a single product URL.
        
        Args:
            url: Product URL to scrape
            
        Returns:
            Product details dictionary or None if failed
        """
        soup = self.fetch_page(url)
        if soup:
            return self.extract_product_details(soup, url)
        return None
    
    def scrape_all_products(self, urls: List[str], output_file: str = 'all_product_details.json') -> List[Dict]:
        """
        Scrape all product URLs and save results.
        
        Args:
            urls: List of URLs to scrape
            output_file: Output file path
            
        Returns:
            List of product details dictionaries
        """
        all_results = []
        failed_urls = []
        
        logger.info(f"Starting to scrape {len(urls)} URLs")
        
        for i, url in enumerate(urls, 1):
            logger.info(f"Processing {i}/{len(urls)}: {url}")
            
            result = self.scrape_single_product(url)
            if result:
                all_results.append(result)
                logger.info(f"Successfully scraped product: {result.get('product_name', 'Unknown')}")
            else:
                failed_urls.append(url)
                logger.warning(f"Failed to scrape: {url}")
            
            # Add delay between requests
            if i < len(urls):
                time.sleep(self.delay)
        
        # Save results
        self.save_results(all_results, output_file)
        
        # Save failed URLs for debugging
        if failed_urls:
            failed_file = output_file.replace('.json', '_failed_urls.json')
            with open(failed_file, 'w', encoding='utf-8') as f:
                json.dump(failed_urls, f, indent=4)
            logger.info(f"Failed URLs saved to {failed_file}")
        
        # Log summary
        logger.info(f"Scraping complete. Success: {len(all_results)}, Failed: {len(failed_urls)}")
        
        return all_results
    
    def save_results(self, results: List[Dict], file_path: str):
        """Save results to JSON file."""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=4, ensure_ascii=False)
            logger.info(f"Results saved to {file_path}")
        except Exception as e:
            logger.error(f"Error saving results to {file_path}: {e}")
    
    def generate_summary_report(self, results: List[Dict], output_file: str = 'scraping_summary.txt'):
        """Generate a summary report of scraped data."""
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write("MIDSTATE TOOL PRODUCT SCRAPING SUMMARY\n")
                f.write("=" * 50 + "\n\n")
                
                f.write(f"Total products scraped: {len(results)}\n")
                f.write(f"Scraping date: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                
                # Count by manufacturer
                manufacturers = {}
                for product in results:
                    mfr = product.get('manufacturer', 'Unknown')
                    manufacturers[mfr] = manufacturers.get(mfr, 0) + 1
                
                f.write("PRODUCTS BY MANUFACTURER:\n")
                f.write("-" * 25 + "\n")
                for mfr, count in sorted(manufacturers.items()):
                    f.write(f"{mfr}: {count}\n")
                
                f.write(f"\nProducts with prices: {sum(1 for p in results if p.get('price'))}\n")
                f.write(f"Products with UPC: {sum(1 for p in results if p.get('upc'))}\n")
                f.write(f"Products with specifications: {sum(1 for p in results if p.get('specifications'))}\n")
                f.write(f"Products with resources: {sum(1 for p in results if p.get('resources'))}\n")
                
            logger.info(f"Summary report saved to {output_file}")
        except Exception as e:
            logger.error(f"Error generating summary report: {e}")


def main():
    """Main function to run the scraper."""
    
    # Initialize scraper with appropriate delay for respectful scraping
    scraper = MidstateProductScraper(delay=1.5, timeout=30)
    
    # Load product data
    product_data = scraper.load_product_data('product_data.json')
    if not product_data:
        logger.error("No product data loaded. Exiting.")
        return
    
    # Extract URLs
    urls = scraper.extract_urls(product_data)
    if not urls:
        logger.error("No valid URLs found. Exiting.")
        return
    
    # Test with a single URL first
    test_url = 'https://www.midstatetool.com/buy/product/3m8693-auto-glass-urethane-windshield-adhesive-3m-company/CLENC0bd07bc5f919ca40?ID=/3M-3M/mfr-76M'
    
    logger.info("Testing with single product...")
    single_result = scraper.scrape_single_product(test_url)
    if single_result:
        scraper.save_results([single_result], 'product_details.json')
        print("\nSingle product result:")
        print(json.dumps(single_result, indent=2))
        
        # Show key extracted data
        print(f"\n--- KEY EXTRACTED DATA ---")
        print(f"Product Name: {single_result.get('product_name')}")
        print(f"Price: {single_result.get('price')}")
        print(f"UPC: {single_result.get('upc')}")
        print(f"Part Number: {single_result.get('part_number')}")
        print(f"Manufacturer: {single_result.get('manufacturer')}")
        print(f"Availability: {single_result.get('availability')}")
        print(f"Description Items: {len(single_result.get('description_list', []))}")
        print(f"Specifications: {len(single_result.get('specifications', {}))}")
        print(f"Resources: {len(single_result.get('resources', []))}")
    else:
        logger.error("Failed to scrape test URL")
        return
    
    # Uncomment below to scrape all products from your JSON file
    # WARNING: This will make many requests. Use responsibly!
    """
    print(f"\nFound {len(urls)} total URLs to scrape.")
    proceed = input("Do you want to scrape all products? This may take a while. (y/N): ")
    
    if proceed.lower() == 'y':
        logger.info("Starting full scraping process...")
        all_results = scraper.scrape_all_products(urls)
        
        if all_results:
            scraper.generate_summary_report(all_results)
            print(f"\nScraping completed! {len(all_results)} products scraped successfully.")
            print("Files created:")
            print("- all_product_details.json (full data)")
            print("- scraping_summary.txt (summary report)")
        else:
            logger.error("No products were successfully scraped")
    else:
        print("Skipping full scrape. Only test result saved.")
    """


if __name__ == "__main__":
    main()