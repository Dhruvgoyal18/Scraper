import getpass
import os
import time
import json
import logging
from urllib.parse import urljoin, urlparse, parse_qs
from typing import List, Dict, Set, Optional, Union
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from bs4 import BeautifulSoup
import sqlite3
from datetime import datetime

from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from langchain.output_parsers import StructuredOutputParser, ResponseSchema
from langchain.prompts import ChatPromptTemplate

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ScrapingConfig:
    """Configuration for the web scraper"""
    max_depth: int = 3
    delay_between_requests: float = 1.0
    max_workers: int = 5
    timeout: int = 30
    max_pages_per_level: int = 50
    respect_robots_txt: bool = True
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

@dataclass
class ProductData:
    """Structure for storing extracted product data"""
    url: str
    product_name: str
    product_price: str
    product_description: str
    brand: str
    part_number: str
    availability: str
    images: List[str]
    specifications: Dict
    scraped_at: str

class DatabaseManager:
    """Manages SQLite database for storing scraped data"""
    
    def __init__(self, db_path: str = "auto_parts_data.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT UNIQUE,
                product_name TEXT,
                product_price TEXT,
                product_description TEXT,
                brand TEXT,
                part_number TEXT,
                availability TEXT,
                images TEXT,
                specifications TEXT,
                scraped_at TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS crawl_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT,
                depth INTEGER,
                status TEXT,
                error_message TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def save_product(self, product: ProductData):
        """Save product data to database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT OR REPLACE INTO products 
                (url, product_name, product_price, product_description, brand, 
                 part_number, availability, images, specifications, scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                product.url,
                product.product_name,
                product.product_price,
                product.product_description,
                product.brand,
                product.part_number,
                product.availability,
                json.dumps(product.images),
                json.dumps(product.specifications),
                product.scraped_at
            ))
            conn.commit()
            logger.info(f"Saved product: {product.product_name}")
        except Exception as e:
            logger.error(f"Error saving product to database: {e}")
        finally:
            conn.close()
    
    def log_crawl_attempt(self, url: str, depth: int, status: str, error_message: str = None):
        """Log crawling attempts"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO crawl_log (url, depth, status, error_message)
            VALUES (?, ?, ?, ?)
        ''', (url, depth, status, error_message))
        
        conn.commit()
        conn.close()

class LLMDataExtractor:
    """Handles data extraction using LangChain and HuggingFace models"""
    
    def __init__(self, huggingface_token: str = None):
        self.huggingface_token = huggingface_token or os.getenv('HUGGINGFACE_TOKEN')
        self.setup_llm()
    
    def setup_llm(self):
        """Initialize the LLM and output parser"""
        self.llm = HuggingFaceEndpoint(
            repo_id="deepseek-ai/DeepSeek-R1-0528",
            task="text-generation",
            max_new_tokens=512,
            do_sample=False,
            repetition_penalty=1.03,
            provider="auto",
            huggingfacehub_api_token=self.huggingface_token
        )
        
        self.chat_model = ChatHuggingFace(llm=self.llm)
        
        # Define response schema for auto parts data
        self.response_schemas = [
            ResponseSchema(name="product_name", description="Name of the auto part or product"),
            ResponseSchema(name="product_price", description="Price of the product"),
            ResponseSchema(name="product_description", description="Detailed description of the product"),
            ResponseSchema(name="brand", description="Brand or manufacturer of the product"),
            ResponseSchema(name="part_number", description="Part number or SKU of the product"),
            ResponseSchema(name="availability", description="Stock availability status"),
            ResponseSchema(name="images", description="List of product image URLs"),
            ResponseSchema(name="specifications", description="Technical specifications and details as a JSON object")
        ]
        
        self.output_parser = StructuredOutputParser.from_response_schemas(self.response_schemas)
        self.format_instructions = self.output_parser.get_format_instructions()
        
        # Create prompt template
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful assistant that extracts auto parts data from HTML content. "
                      "Extract all available product information and format it according to the schema. "
                      "If a field is not available, use 'N/A' or empty list/dict as appropriate."),
            ("human", "Extract auto parts data from this HTML content:\n\n{html_content}\n\n{format_instructions}")
        ])
    
    def extract_product_data(self, html_content: str, url: str) -> Optional[ProductData]:
        """Extract product data from HTML content using LLM"""
        try:
            # Format the prompt
            prompt_text = self.prompt.format_messages(
                html_content=html_content[:4000],  # Truncate to avoid token limits
                format_instructions=self.format_instructions
            )
            
            # Get LLM response
            ai_msg = self.chat_model.invoke(prompt_text)
            
            # Parse the response
            parsed_data = self.output_parser.parse(ai_msg.content)
            
            # Create ProductData object
            product = ProductData(
                url=url,
                product_name=parsed_data.get("product_name", "N/A"),
                product_price=parsed_data.get("product_price", "N/A"),
                product_description=parsed_data.get("product_description", "N/A"),
                brand=parsed_data.get("brand", "N/A"),
                part_number=parsed_data.get("part_number", "N/A"),
                availability=parsed_data.get("availability", "N/A"),
                images=parsed_data.get("images", []),
                specifications=parsed_data.get("specifications", {}),
                scraped_at=datetime.now().isoformat()
            )
            
            return product
            
        except Exception as e:
            logger.error(f"Error extracting data from {url}: {e}")
            return None

class WebCrawler:
    """Handles website crawling and navigation"""
    
    def __init__(self, config: ScrapingConfig):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': config.user_agent})
        self.visited_urls: Set[str] = set()
        self.failed_urls: Set[str] = set()
    
    def is_valid_url(self, url: str, base_domain: str) -> bool:
        """Check if URL is valid and within the target domain"""
        try:
            parsed = urlparse(url)
            base_parsed = urlparse(base_domain)
            
            # Check if it's the same domain
            if parsed.netloc != base_parsed.netloc:
                return False
            
            # Skip non-HTML resources
            if any(ext in url.lower() for ext in ['.pdf', '.jpg', '.png', '.gif', '.css', '.js', '.zip']):
                return False
            
            return True
        except:
            return False
    
    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """Fetch and parse a single page"""
        try:
            if url in self.visited_urls or url in self.failed_urls:
                return None
            
            logger.info(f"Fetching: {url}")
            response = self.session.get(url, timeout=self.config.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            self.visited_urls.add(url)
            
            time.sleep(self.config.delay_between_requests)
            return soup
            
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            self.failed_urls.add(url)
            return None
    
    def extract_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract all valid links from a page"""
        links = []
        base_domain = f"{urlparse(base_url).scheme}://{urlparse(base_url).netloc}"
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = urljoin(base_url, href)
            
            if self.is_valid_url(full_url, base_domain):
                links.append(full_url)
        
        return list(set(links))  # Remove duplicates
    
    def is_product_page(self, soup: BeautifulSoup, url: str) -> bool:
        """Determine if a page contains product information"""
        # Look for common product page indicators
        product_indicators = [
            'product', 'part', 'item', 'sku', 'price', 'add to cart',
            'part number', 'brand', 'manufacturer', 'specifications'
        ]
        
        page_text = soup.get_text().lower()
        
        # Check if page contains multiple product indicators
        indicator_count = sum(1 for indicator in product_indicators if indicator in page_text)
        
        # Also check for specific elements that suggest product pages
        has_price = soup.find(attrs={'class': lambda x: x and 'price' in x.lower()}) is not None
        has_part_number = soup.find(text=lambda x: x and 'part' in x.lower() and 'number' in x.lower())
        has_product_images = len(soup.find_all('img', attrs={'src': lambda x: x and any(term in x.lower() for term in ['product', 'part', 'item'])})) > 0
        
        return indicator_count >= 3 or has_price or has_part_number or has_product_images

class AutoPartsScraper:
    """Main scraper class that orchestrates crawling and data extraction"""
    
    def __init__(self, config: ScrapingConfig, huggingface_token: str = None):
        self.config = config
        self.crawler = WebCrawler(config)
        self.extractor = LLMDataExtractor(huggingface_token)
        self.db = DatabaseManager()
        self.scraped_products: List[ProductData] = []
    
    def crawl_website(self, start_url: str, max_depth: Optional[int] = None) -> List[ProductData]:
        """Main method to crawl website and extract product data"""
        max_depth = max_depth or self.config.max_depth
        
        logger.info(f"Starting crawl of {start_url} with max depth {max_depth}")
        
        # Initialize with start URL
        current_level = [start_url]
        
        for depth in range(max_depth + 1):
            logger.info(f"Crawling depth {depth}, {len(current_level)} URLs")
            
            if not current_level:
                break
            
            # Limit pages per level
            current_level = current_level[:self.config.max_pages_per_level]
            
            next_level = []
            
            # Process current level URLs
            with ThreadPoolExecutor(max_workers=self.config.max_workers) as executor:
                future_to_url = {
                    executor.submit(self.process_url, url, depth): url 
                    for url in current_level
                }
                
                for future in as_completed(future_to_url):
                    url = future_to_url[future]
                    try:
                        result = future.result()
                        if result:
                            links, product_data = result
                            
                            # Add product data if found
                            if product_data:
                                self.scraped_products.append(product_data)
                                self.db.save_product(product_data)
                            
                            # Add links for next level (if not at max depth)
                            if depth < max_depth:
                                next_level.extend(links)
                    
                    except Exception as e:
                        logger.error(f"Error processing {url}: {e}")
                        self.db.log_crawl_attempt(url, depth, "error", str(e))
            
            # Remove duplicates and already visited URLs
            current_level = list(set(next_level) - self.crawler.visited_urls - self.crawler.failed_urls)
        
        logger.info(f"Crawling completed. Found {len(self.scraped_products)} products")
        return self.scraped_products
    
    def process_url(self, url: str, depth: int) -> Optional[tuple]:
        """Process a single URL and extract data"""
        try:
            # Fetch the page
            soup = self.crawler.fetch_page(url)
            if not soup:
                self.db.log_crawl_attempt(url, depth, "failed_fetch")
                return None
            
            self.db.log_crawl_attempt(url, depth, "success")
            
            # Extract links for further crawling
            links = self.crawler.extract_links(soup, url)
            
            # Check if this is a product page and extract data
            product_data = None
            if self.crawler.is_product_page(soup, url):
                logger.info(f"Processing product page: {url}")
                
                # Get HTML content for LLM processing
                html_content = str(soup)
                
                # Extract product data using LLM
                product_data = self.extractor.extract_product_data(html_content, url)
                
                if product_data:
                    logger.info(f"Extracted product: {product_data.product_name}")
            
            return links, product_data
            
        except Exception as e:
            logger.error(f"Error processing {url}: {e}")
            self.db.log_crawl_attempt(url, depth, "error", str(e))
            return None
    
    def crawl_with_custom_depth(self, start_url: str, depth_input: Union[int, str]) -> List[ProductData]:
        """Crawl with depth provided via prompt or parameter"""
        try:
            if isinstance(depth_input, str):
                # Try to extract depth from string prompt
                import re
                depth_match = re.search(r'\b(\d+)\b', depth_input)
                if depth_match:
                    max_depth = int(depth_match.group(1))
                else:
                    max_depth = self.config.max_depth
                    logger.warning(f"Could not parse depth from '{depth_input}', using default: {max_depth}")
            else:
                max_depth = int(depth_input)
            
            return self.crawl_website(start_url, max_depth)
            
        except ValueError:
            logger.error(f"Invalid depth value: {depth_input}")
            return []
    
    def get_scraped_data_summary(self) -> Dict:
        """Get summary of scraped data"""
        return {
            "total_products": len(self.scraped_products),
            "unique_brands": len(set(p.brand for p in self.scraped_products if p.brand != "N/A")),
            "urls_visited": len(self.crawler.visited_urls),
            "urls_failed": len(self.crawler.failed_urls),
            "products_with_prices": len([p for p in self.scraped_products if p.product_price != "N/A"]),
        }
    
    def export_to_json(self, filename: str = "scraped_products.json"):
        """Export scraped data to JSON file"""
        data = [asdict(product) for product in self.scraped_products]
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info(f"Exported {len(data)} products to {filename}")

class InteractiveScraper:
    """Interactive interface for the scraper"""
    
    def __init__(self, huggingface_token: str = None):
        self.huggingface_token = huggingface_token
    
    def run_interactive_session(self):
        """Run an interactive scraping session"""
        print("=== Auto Parts Website Scraper ===")
        print()
        
        # Get user inputs
        start_url = input("Enter the website URL to scrape: ").strip()
        if not start_url.startswith(('http://', 'https://')):
            start_url = 'https://' + start_url
        
        # Get depth
        depth_input = input("Enter maximum crawl depth (default: 3): ").strip()
        try:
            max_depth = int(depth_input) if depth_input else 3
        except ValueError:
            max_depth = 3
            print(f"Invalid depth, using default: {max_depth}")
        
        # Get other configs
        max_workers = input("Enter number of concurrent workers (default: 5): ").strip()
        try:
            max_workers = int(max_workers) if max_workers else 5
        except ValueError:
            max_workers = 5
        
        delay = input("Enter delay between requests in seconds (default: 1.0): ").strip()
        try:
            delay = float(delay) if delay else 1.0
        except ValueError:
            delay = 1.0
        
        # Create configuration
        config = ScrapingConfig(
            max_depth=max_depth,
            max_workers=max_workers,
            delay_between_requests=delay
        )
        
        # Initialize scraper
        scraper = AutoPartsScraper(config, self.huggingface_token)
        
        # Start scraping
        print(f"\nStarting scrape of {start_url}...")
        print(f"Configuration: depth={max_depth}, workers={max_workers}, delay={delay}s")
        
        try:
            products = scraper.crawl_website(start_url)
            
            # Show results
            summary = scraper.get_scraped_data_summary()
            print(f"\n=== Scraping Results ===")
            print(f"Total products found: {summary['total_products']}")
            print(f"Unique brands: {summary['unique_brands']}")
            print(f"URLs visited: {summary['urls_visited']}")
            print(f"URLs failed: {summary['urls_failed']}")
            print(f"Products with prices: {summary['products_with_prices']}")
            
            # Export option
            export = input("\nExport results to JSON? (y/n): ").strip().lower()
            if export == 'y':
                filename = input("Enter filename (default: scraped_products.json): ").strip()
                filename = filename if filename else "scraped_products.json"
                scraper.export_to_json(filename)
            
            return products
            
        except KeyboardInterrupt:
            print("\nScraping interrupted by user")
            return scraper.scraped_products
        except Exception as e:
            print(f"Error during scraping: {e}")
            return []

def main():
    """Main function to run the scraper"""
    
    # Option 1: Interactive mode
    interactive = input("Run in interactive mode? (y/n): ").strip().lower() == 'y'
    
    if interactive:
        scraper_interface = InteractiveScraper()
        products = scraper_interface.run_interactive_session()
        return products
    
    # Option 2: Programmatic mode
    else:
        # Example usage
        config = ScrapingConfig(
            max_depth=2,
            delay_between_requests=1.0,
            max_workers=3,
            max_pages_per_level=20
        )
        
        scraper = AutoPartsScraper(config)
        
        # Example URLs
        start_url = "https://web2.carparts-cat.com/default.aspx?30=5&32=0&330=25&31=4731&10=D0CEEB875ACD41A8A1BBE31D2A42F461348004&14=4&1271=0&1272=c8c4c746-fa97-4f03-a14d-fa1dc88a1992&12=102"
        
        products = scraper.crawl_website(start_url)
        
        # Print summary
        summary = scraper.get_scraped_data_summary()
        print(json.dumps(summary, indent=2))
        
        # Export results
        scraper.export_to_json("auto_parts_data.json")
        
        return products

# Example usage functions
def scrape_with_prompt_depth(start_url: str, depth_prompt: str, huggingface_token: str = None):
    """
    Scrape website with depth specified in a prompt string
    
    Args:
        start_url: Website URL to start scraping
        depth_prompt: String containing depth info (e.g., "scrape to depth 5")
        huggingface_token: HuggingFace API token
    """
    config = ScrapingConfig()
    scraper = AutoPartsScraper(config, huggingface_token)
    return scraper.crawl_with_custom_depth(start_url, depth_prompt)

def quick_scrape(start_url: str, max_depth: int = 2, huggingface_token: str = None):
    """
    Quick scraping function with minimal configuration
    
    Args:
        start_url: Website URL to scrape
        max_depth: Maximum depth to crawl
        huggingface_token: HuggingFace API token
    """
    config = ScrapingConfig(max_depth=max_depth, max_workers=3, delay_between_requests=0.5)
    scraper = AutoPartsScraper(config, huggingface_token)
    return scraper.crawl_website(start_url)

if __name__ == "__main__":
    # Set your HuggingFace token
    huggingface_token = getpass.getpass("Enter your HuggingFace token: ")
    os.environ['HUGGINGFACE_TOKEN'] = huggingface_token
    
    products = main()
    
    # Display sample results
    if products:
        print("\n=== Sample Product Data ===")
        for i, product in enumerate(products[:3]):  # Show first 3 products
            print(f"\nProduct {i+1}:")
            print(f"Name: {product.product_name}")
            print(f"Price: {product.product_price}")
            print(f"Brand: {product.brand}")
            print(f"Part Number: {product.part_number}")
            print(f"URL: {product.url}")