import json
import requests
from bs4 import BeautifulSoup
import time
import logging
from typing import Dict, List, Optional

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class RockAutoIntegrator:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        
    def load_json_file(self, filepath: str) -> Optional[Dict]:
        try:
            with open(filepath, 'r', encoding='utf-8') as file:
                return json.load(file)
        except FileNotFoundError:
            logger.error(f"File not found: {filepath}")
            return None
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON in file: {filepath}")
            return None
    
    def save_json_file(self, data: Dict, filepath: str) -> bool:
        """Save data to JSON file"""
        try:
            with open(filepath, 'w', encoding='utf-8') as file:
                json.dump(data, file, indent=2, ensure_ascii=False)
            logger.info(f"Data saved to: {filepath}")
            return True
        except Exception as e:
            logger.error(f"Error saving file {filepath}: {str(e)}")
            return False
    
    def extract_market_flags_and_buyers_guide(self, info_url: str) -> Dict[str, any]:
        """Extract market_flags and buyers_guide from info_url"""
        try:
            response = self.session.get(info_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract market flags
            market_flags = []
            flag_elements = soup.find_all(['span', 'div'], class_=['flag', 'market-flag', 'product-flag'])
            for flag in flag_elements:
                if flag.text.strip():
                    market_flags.append(flag.text.strip())
            
            # Extract buyers guide information
            buyers_guide = {}
            
            # Look for buyers guide sections
            guide_sections = soup.find_all(['div', 'section'], class_=['buyers-guide', 'guide', 'product-guide'])
            for section in guide_sections:
                title_elem = section.find(['h2', 'h3', 'h4', 'strong'])
                if title_elem:
                    title = title_elem.get_text(strip=True)
                    content = section.get_text(strip=True)
                    buyers_guide[title] = content
            
            # Look for product specifications
            spec_tables = soup.find_all('table', class_=['specs', 'specifications', 'product-specs'])
            for table in spec_tables:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    if len(cells) >= 2:
                        key = cells[0].get_text(strip=True)
                        value = cells[1].get_text(strip=True)
                        if key and value:
                            buyers_guide[key] = value
            
            # Look for product description
            desc_elements = soup.find_all(['div', 'p'], class_=['description', 'product-description'])
            for desc in desc_elements:
                desc_text = desc.get_text(strip=True)
                if desc_text and len(desc_text) > 50:
                    buyers_guide['description'] = desc_text
                    break
            
            return {
                'market_flags': market_flags,
                'buyers_guide': buyers_guide
            }
            
        except requests.RequestException as e:
            logger.error(f"Request error for URL {info_url}: {str(e)}")
            return {'market_flags': [], 'buyers_guide': {}}
        except Exception as e:
            logger.error(f"Error processing URL {info_url}: {str(e)}")
            return {'market_flags': [], 'buyers_guide': {}}
    
    def create_url_to_info_mapping(self, acura_data: Dict) -> Dict[str, str]:
        """Create mapping from product URLs to info URLs"""
        url_mapping = {}
        
        if 'products' in acura_data:
            for product in acura_data['products']:
                if isinstance(product, dict):
                    product_urls = product.get('urls', [])
                    info_url = product.get('info_url', '')
                    
                    if info_url:
                        for url in product_urls:
                            url_mapping[url] = info_url
        
        return url_mapping
    
    def integrate_data(self):
        """Main integration function"""
        logger.info("Starting data integration process...")
        
        # Load the main products data
        products_data = self.load_json_file('rockauto_products_tor_complete.json')
        if not products_data:
            logger.error("Failed to load main products data")
            return False
        
        # Load the ACURA parts data with info URLs
        acura_data = self.load_json_file('rockauto_brands_ACURA_products_part_final.json')
        if not acura_data:
            logger.error("Failed to load ACURA parts data")
            return False
        
        # Create URL to info_url mapping
        url_mapping = self.create_url_to_info_mapping(acura_data)
        logger.info(f"Created mapping for {len(url_mapping)} URLs")
        
        # Process products and add market_flags and buyers_guide
        processed_count = 0
        updated_count = 0
        
        if 'products' in products_data:
            for i, product in enumerate(products_data['products']):
                processed_count += 1
                
                if not isinstance(product, dict) or 'urls' not in product:
                    continue
                
                # Check if any URL from this product has an info_url
                info_url = None
                for url in product['urls']:
                    if url in url_mapping:
                        info_url = url_mapping[url]
                        break
                
                if info_url:
                    logger.info(f"Processing product {i+1}/{len(products_data['products'])}: {info_url}")
                    
                    # Extract market flags and buyers guide
                    extracted_data = self.extract_market_flags_and_buyers_guide(info_url)
                    
                    # Add the extracted data to the product
                    product['market_flags'] = extracted_data['market_flags']
                    product['buyers_guide'] = extracted_data['buyers_guide']
                    product['info_url'] = info_url
                    
                    updated_count += 1
                    
                    # Add delay to avoid overwhelming the server
                    time.sleep(1)
                    
                    # Save progress every 50 products
                    if updated_count % 50 == 0:
                        self.save_json_file(products_data, 'rockauto_products_integrated_temp.json')
                        logger.info(f"Progress saved: {updated_count} products updated")
                
                else:
                    # Initialize empty fields for products without info_url
                    product['market_flags'] = []
                    product['buyers_guide'] = {}
                    product['info_url'] = None
        
        # Save the final integrated data
        output_filename = 'rockauto_products_integrated_complete.json'
        success = self.save_json_file(products_data, output_filename)
        
        if success:
            logger.info(f"Integration completed successfully!")
            logger.info(f"Total products processed: {processed_count}")
            logger.info(f"Products updated with additional data: {updated_count}")
            logger.info(f"Output saved to: {output_filename}")
        
        return success

def main():
    """Main execution function"""
    integrator = RockAutoIntegrator()
    
    try:
        success = integrator.integrate_data()
        if success:
            print("Data integration completed successfully!")
        else:
            print("Data integration failed. Check the logs for details.")
    except KeyboardInterrupt:
        print("\nProcess interrupted by user")
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        print(f"An error occurred: {str(e)}")

if __name__ == "__main__":
    main()