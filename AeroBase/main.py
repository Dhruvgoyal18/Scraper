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

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class AeroBaseGroupScraper:
    """
    A comprehensive web scraper for AeroBase Group aircraft parts data.
    Extracts: brand name, part number, description, Airbus models, applicable aircraft models, and OEM number.
    """
    
    def __init__(self, base_url: str = "https://aerobasegroup.com", delay: float = 1.0):
        """
        Initialize the scraper with configuration.
        
        Args:
            base_url (str): Base URL of the website
            delay (float): Delay between requests in seconds
        """
        self.base_url = base_url
        self.delay = delay
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        self.scraped_data = []
        
    def get_page(self, url: str, max_retries: int = 3) -> Optional[BeautifulSoup]:
        """
        Fetch a webpage with retry logic and return BeautifulSoup object.
        
        Args:
            url (str): URL to fetch
            max_retries (int): Maximum number of retry attempts
            
        Returns:
            Optional[BeautifulSoup]: Parsed HTML content or None if failed
        """
        for attempt in range(max_retries):
            try:
                time.sleep(self.delay)
                response = self.session.get(url, timeout=30)
                response.raise_for_status()
                
                # Check if content is HTML
                content_type = response.headers.get('content-type', '').lower()
                if 'html' not in content_type:
                    logger.warning(f"Non-HTML content type for {url}: {content_type}")
                    return None
                
                soup = BeautifulSoup(response.content, 'html.parser')
                logger.info(f"Successfully fetched: {url}")
                return soup
                
            except requests.exceptions.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed for {url}: {str(e)}")
                if attempt == max_retries - 1:
                    logger.error(f"Failed to fetch {url} after {max_retries} attempts")
                    return None
                time.sleep(self.delay * (attempt + 1))  # Exponential backoff
        
        return None
    
    def extract_part_data(self, soup: BeautifulSoup, url: str) -> Optional[Dict]:
        """
        Extract part data from a single part page.
        
        Args:
            soup (BeautifulSoup): Parsed HTML content
            url (str): URL of the page being scraped
            
        Returns:
            Optional[Dict]: Extracted part data or None if extraction failed
        """
        try:
            part_data = {
                'url': url,
                'scraped_at': datetime.now().isoformat(),
                'brand_name': None,
                'part_number': None,
                'description': None,
                'airbus_models': [],
                'all_applicable_aircraft_models': None,
                'oem_number': None
            }
            
            # Extract brand name from breadcrumbs or page title
            brand_element = soup.find('span', itemprop='name', string='Airbus Parts')
            if brand_element:
                part_data['brand_name'] = 'Airbus'
            else:
                # Try to extract from URL pattern
                url_parts = url.split('/')
                if 'airbus' in url_parts:
                    part_data['brand_name'] = 'Airbus'
                elif len(url_parts) > 5:
                    # Try to extract brand from URL structure
                    potential_brand = url_parts[-2] if url_parts[-1] else url_parts[-3]
                    part_data['brand_name'] = potential_brand.title()
            
            # Extract part number from page title or URL
            title_element = soup.find('h1', class_='nomargin-top')
            if title_element:
                title_text = title_element.get_text(strip=True)
                # Extract part number from title like "Airbus P/N 51061406-0154"
                pn_match = re.search(r'P/N\s+([A-Za-z0-9\-]+)', title_text)
                if pn_match:
                    part_data['part_number'] = pn_match.group(1)
                else:
                    # Try to extract from URL
                    url_part = url.split('/')[-1]
                    if url_part and url_part != '':
                        part_data['part_number'] = url_part
            
            # Extract description
            desc_paragraph = soup.find('p', style=lambda x: x and 'font-size: 24px' in x)
            if desc_paragraph:
                part_data['description'] = desc_paragraph.get_text(strip=True)
            else:
                # Try alternative selectors
                desc_element = soup.find('strong', string='Description')
                if desc_element and desc_element.find_next_sibling():
                    desc_text = desc_element.find_next_sibling().get_text(strip=True)
                    part_data['description'] = desc_text
            
            # Extract Airbus models list
            models_header = soup.find('h4', string=lambda x: x and 'airbus Models' in x)
            if models_header:
                models_list = models_header.find_next_sibling('ul')
                if models_list:
                    models = []
                    for li in models_list.find_all('li'):
                        model = li.get_text(strip=True)
                        if model:
                            models.append(model)
                    part_data['airbus_models'] = models
            
            # Extract all applicable aircraft models
            applicable_text_element = soup.find('p', class_='font-normal line-spacing')
            if applicable_text_element:
                part_data['all_applicable_aircraft_models'] = applicable_text_element.get_text(strip=True)
            else:
                # Try to find it in different locations
                for p in soup.find_all('p', class_='font-normal'):
                    text = p.get_text(strip=True)
                    if 'Airbus' in text and ('A340' in text or 'A320' in text or 'A330' in text):
                        part_data['all_applicable_aircraft_models'] = text
                        break
            
            # ENHANCED OEM NUMBER EXTRACTION - Updated to capture full OEM string including brand
            oem_number = None
            
            # Method 1: Look for panel-body div with border-top class and h4 with OEM
            panel_body_divs = soup.find_all('div', class_='panel-body border-top')
            for div in panel_body_divs:
                h4_tag = div.find('h4')
                if h4_tag:
                    h4_text = h4_tag.get_text(strip=True)
                    # Pattern: "OEM Airbus 51061406-0154" -> capture "Airbus 51061406-0154"
                    oem_match = re.search(r'OEM\s+(.*)', h4_text)
                    if oem_match:
                        oem_number = oem_match.group(1).strip()
                        break
            
            # Method 2: Look for any panel-body div with OEM pattern
            if not oem_number:
                panel_divs = soup.find_all('div', class_='panel-body')
                for div in panel_divs:
                    # Check all h4 tags within this div
                    for h4 in div.find_all('h4'):
                        h4_text = h4.get_text(strip=True)
                        if 'OEM' in h4_text:
                            oem_match = re.search(r'OEM\s+(.*)', h4_text)
                            if oem_match:
                                oem_number = oem_match.group(1).strip()
                                break
                    if oem_number:
                        break
            
            # Method 3: Look for h4 tags with strong > OEM pattern
            if not oem_number:
                h4_tags = soup.find_all('h4')
                for h4 in h4_tags:
                    strong_tag = h4.find('strong')
                    if strong_tag and 'OEM' in strong_tag.get_text(strip=True):
                        h4_text = h4.get_text(strip=True)
                        oem_match = re.search(r'OEM\s+(.*)', h4_text)
                        if oem_match:
                            oem_number = oem_match.group(1).strip()
                            break
            
            # Method 4: General h4 search for OEM pattern
            if not oem_number:
                oem_headers = soup.find_all('h4')
                for header in oem_headers:
                    header_text = header.get_text(strip=True)
                    if 'OEM' in header_text:
                        # Extract everything after "OEM " including brand and part number
                        oem_match = re.search(r'OEM\s+(.*)', header_text)
                        if oem_match:
                            oem_number = oem_match.group(1).strip()
                            break
            
            # Method 5: Look for strong tag with OEM text
            if not oem_number:
                oem_strong = soup.find('strong', string=re.compile(r'.*OEM.*', re.IGNORECASE))
                if oem_strong:
                    # Check parent or next sibling for the OEM number
                    parent_text = oem_strong.parent.get_text(strip=True) if oem_strong.parent else ""
                    oem_match = re.search(r'OEM\s+(.*)', parent_text)
                    if oem_match:
                        oem_number = oem_match.group(1).strip()
            
            # Method 6: General search for OEM pattern in all text (fallback)
            if not oem_number:
                all_text = soup.get_text()
                oem_matches = re.findall(r'OEM\s+(.*?)(?:\n|$)', all_text, re.MULTILINE)
                if oem_matches:
                    oem_number = oem_matches[0].strip()  # Take the first match
            
            part_data['oem_number'] = oem_number
            
            # Validate that we extracted meaningful data
            if not any([part_data['part_number'], part_data['description'], part_data['oem_number']]):
                logger.warning(f"No meaningful data extracted from {url}")
                return None
            
            logger.info(f"Successfully extracted data for part: {part_data['part_number']} (OEM: {oem_number})")
            return part_data
            
        except Exception as e:
            logger.error(f"Error extracting data from {url}: {str(e)}")
            return None
    
    def load_urls_from_json(self, filepath: str) -> List[str]:
        """
        Load URLs from a JSON file.
        
        Args:
            filepath (str): Path to the JSON file containing URLs
            
        Returns:
            List[str]: List of URLs to scrape
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            urls = []
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and 'url' in item:
                        urls.append(item['url'])
                    elif isinstance(item, str):
                        urls.append(item)
            
            logger.info(f"Loaded {len(urls)} URLs from {filepath}")
            return urls
            
        except FileNotFoundError:
            logger.error(f"File not found: {filepath}")
            return []
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing JSON file {filepath}: {str(e)}")
            return []
        except Exception as e:
            logger.error(f"Error loading URLs from {filepath}: {str(e)}")
            return []
    
    def scrape_parts_from_urls(self, urls: List[str]) -> List[Dict]:
        """
        Scrape part data from a list of URLs with improved speed.
        
        Args:
            urls (List[str]): List of part URLs to scrape
            
        Returns:
            List[Dict]: List of scraped part data
        """
        if not urls:
            logger.error("No URLs provided to scrape")
            return []
        
        scraped_parts = []
        total_urls = len(urls)
        
        logger.info(f"Starting to scrape {total_urls} parts...")
        
        # Reduce delay for faster scraping but be respectful
        original_delay = self.delay
        self.delay = max(0.5, original_delay)  # Minimum 0.5s delay
        
        for i, url in enumerate(urls, 1):
            logger.info(f"Scraping part {i}/{total_urls}: {url}")
            
            soup = self.get_page(url)
            if not soup:
                logger.warning(f"Failed to fetch page {i}/{total_urls}: {url}")
                continue
            
            part_data = self.extract_part_data(soup, url)
            if part_data:
                scraped_parts.append(part_data)
                oem_info = f" (OEM: {part_data.get('oem_number', 'Not found')})"
                logger.info(f"✓ Part {i}/{total_urls}: {part_data.get('part_number', 'Unknown')}{oem_info}")
            else:
                logger.warning(f"✗ Failed to extract data from part {i}/{total_urls}")
            
            # Progress logging every 10 parts
            if i % 10 == 0:
                success_rate = len(scraped_parts) / i * 100
                logger.info(f"Progress: {i}/{total_urls} processed, {len(scraped_parts)} successful ({success_rate:.1f}%)")
        
        # Restore original delay
        self.delay = original_delay
        
        self.scraped_data = scraped_parts
        logger.info(f"Scraping completed. Total parts scraped: {len(scraped_parts)}/{total_urls}")
        return scraped_parts
    
    def scrape_from_json_file(self, json_filepath: str, output_filename: str = None) -> str:
        """
        Load URLs from JSON file and scrape all parts into a single output file.
        
        Args:
            json_filepath (str): Path to JSON file containing URLs
            output_filename (str): Output filename for scraped data
            
        Returns:
            str: Path to output file
        """
        logger.info(f"Starting scraping operation from JSON file: {json_filepath}")
        
        # Load URLs from JSON file
        urls = self.load_urls_from_json(json_filepath)
        
        if not urls:
            logger.error("No URLs loaded from JSON file")
            return None
        
        # Scrape all parts
        scraped_data = self.scrape_parts_from_urls(urls)
        
        if not scraped_data:
            logger.error("No data was scraped")
            return None
        
        # Generate output filename if not provided
        if not output_filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"aerobase_scraped_parts_{timestamp}.json"
        
        # Save to JSON
        output_path = self.save_to_json(output_filename, scraped_data)
        
        # Print summary
        total_urls = len(urls)
        successful_scrapes = len(scraped_data)
        success_rate = successful_scrapes / total_urls * 100 if total_urls > 0 else 0
        
        logger.info(f"Scraping operation completed!")
        logger.info(f"Total URLs processed: {total_urls}")
        logger.info(f"Successful scrapes: {successful_scrapes}")
        logger.info(f"Success rate: {success_rate:.1f}%")
        logger.info(f"Output saved to: {output_path}")
        
        return output_path

    def find_part_urls(self, search_url: str = None, max_pages: int = 10) -> List[str]:
        """
        Find all part URLs from search results or catalog pages.
        
        Args:
            search_url (str): Starting URL for finding parts
            max_pages (int): Maximum number of pages to crawl
            
        Returns:
            List[str]: List of part URLs
        """
        part_urls = []
        
        if not search_url:
            search_url = f"{self.base_url}/aircraft-parts-catalog/airbus/"
        
        logger.info(f"Starting URL discovery from: {search_url}")
        
        # Get the main page
        soup = self.get_page(search_url)
        if not soup:
            logger.error(f"Failed to fetch starting page: {search_url}")
            return part_urls
        
        # Find all part links
        part_links = soup.find_all('a', href=True)
        for link in part_links:
            href = link.get('href')
            if href:
                # Check if this looks like a part URL
                if re.search(r'/aircraft-parts-catalog/[^/]+/[A-Za-z0-9\-]+', href):
                    full_url = urljoin(self.base_url, href)
                    if full_url not in part_urls:
                        part_urls.append(full_url)
        
        # Try to find pagination and follow links
        pagination_links = soup.find_all('a', class_=['page-link', 'pagination-link'])
        current_page = 1
        
        while current_page < max_pages and pagination_links:
            # Look for next page link
            next_page_url = None
            for link in pagination_links:
                if 'next' in link.get_text().lower() or '>' in link.get_text():
                    next_page_url = urljoin(self.base_url, link.get('href'))
                    break
            
            if not next_page_url:
                break
            
            logger.info(f"Following pagination to page {current_page + 1}")
            soup = self.get_page(next_page_url)
            if not soup:
                break
            
            # Extract part URLs from this page
            part_links = soup.find_all('a', href=True)
            for link in part_links:
                href = link.get('href')
                if href and re.search(r'/aircraft-parts-catalog/[^/]+/[A-Za-z0-9\-]+', href):
                    full_url = urljoin(self.base_url, href)
                    if full_url not in part_urls:
                        part_urls.append(full_url)
            
            pagination_links = soup.find_all('a', class_=['page-link', 'pagination-link'])
            current_page += 1
        
        logger.info(f"Found {len(part_urls)} part URLs")
        return part_urls
    
    def scrape_parts(self, part_urls: List[str] = None, max_parts: int = 100) -> List[Dict]:
        """
        Scrape part data from a list of URLs.
        
        Args:
            part_urls (List[str]): List of part URLs to scrape
            max_parts (int): Maximum number of parts to scrape
            
        Returns:
            List[Dict]: List of scraped part data
        """
        if not part_urls:
            logger.info("No part URLs provided, discovering URLs...")
            part_urls = self.find_part_urls()
        
        if not part_urls:
            logger.error("No part URLs found to scrape")
            return []
        
        # Limit the number of parts to scrape
        if len(part_urls) > max_parts:
            part_urls = part_urls[:max_parts]
            logger.info(f"Limited scraping to {max_parts} parts")
        
        scraped_parts = []
        
        for i, url in enumerate(part_urls, 1):
            logger.info(f"Scraping part {i}/{len(part_urls)}: {url}")
            
            soup = self.get_page(url)
            if not soup:
                continue
            
            part_data = self.extract_part_data(soup, url)
            if part_data:
                scraped_parts.append(part_data)
                logger.info(f"Successfully scraped part: {part_data['part_number']}")
            
            # Progress logging
            if i % 10 == 0:
                logger.info(f"Progress: {i}/{len(part_urls)} parts scraped")
        
        self.scraped_data = scraped_parts
        logger.info(f"Scraping completed. Total parts scraped: {len(scraped_parts)}")
        return scraped_parts
    
    def save_to_json(self, filename: str = None, data: List[Dict] = None) -> str:
        """
        Save scraped data to a JSON file.
        
        Args:
            filename (str): Output filename
            data (List[Dict]): Data to save (uses self.scraped_data if None)
            
        Returns:
            str: Path to saved file
        """
        if data is None:
            data = self.scraped_data
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"aerobase_parts_data_{timestamp}.json"
        
        # Create output directory if it doesn't exist
        os.makedirs('output', exist_ok=True)
        filepath = os.path.join('output', filename)
        
        # Prepare metadata
        output_data = {
            'metadata': {
                'scrape_date': datetime.now().isoformat(),
                'total_parts': len(data),
                'source_website': self.base_url,
                'scraper_version': '1.1'
            },
            'parts': data
        }
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Data saved to {filepath}")
            logger.info(f"Total parts saved: {len(data)}")
            
            return filepath
            
        except Exception as e:
            logger.error(f"Error saving data to {filepath}: {str(e)}")
            raise
    
    def scrape_single_part(self, part_url: str) -> Optional[Dict]:
        """
        Scrape a single part page.
        
        Args:
            part_url (str): URL of the part page
            
        Returns:
            Optional[Dict]: Extracted part data
        """
        logger.info(f"Scraping single part: {part_url}")
        
        soup = self.get_page(part_url)
        if not soup:
            return None
        
        return self.extract_part_data(soup, part_url)
    
    def run_full_scrape(self, max_parts: int = 50, output_filename: str = None) -> str:
        """
        Run a complete scraping operation.
        
        Args:
            max_parts (int): Maximum number of parts to scrape
            output_filename (str): Output filename for JSON data
            
        Returns:
            str: Path to output file
        """
        logger.info("Starting full scraping operation...")
        
        # Discover part URLs
        part_urls = self.find_part_urls()
        
        if not part_urls:
            logger.error("No part URLs found")
            return None
        
        # Scrape parts
        scraped_data = self.scrape_parts(part_urls, max_parts)
        
        if not scraped_data:
            logger.error("No data was scraped")
            return None
        
        # Save to JSON
        output_path = self.save_to_json(output_filename, scraped_data)
        
        logger.info(f"Full scraping operation completed. Output saved to: {output_path}")
        return output_path


def main():
    """
    Main function to run the scraper with URLs from JSON file.
    """
    # Initialize scraper with faster delay (1 second instead of 2)
    scraper = AeroBaseGroupScraper(delay=1.0)
    
    # Path to the JSON file containing URLs
    json_file_path = "col_links.json-1.json"
    
    # Check if the JSON file exists
    if not os.path.exists(json_file_path):
        logger.error(f"JSON file not found: {json_file_path}")
        print(f"Error: Could not find the file '{json_file_path}'")
        print("Please make sure the file exists in the current directory.")
        return
    
    try:
        # Scrape all URLs from the JSON file
        output_file = scraper.scrape_from_json_file(
            json_filepath=json_file_path,
            output_filename="aerobase_all_parts_scraped.json"
        )
        
        if output_file:
            print(f"\n✅ Scraping completed successfully!")
            print(f"📁 Output file: {output_file}")
            
            # Display summary statistics
            if scraper.scraped_data:
                total_scraped = len(scraper.scraped_data)
                print(f"\n📊 Summary:")
                print(f"   • Total parts scraped: {total_scraped}")
                
                # Show sample part numbers
                sample_parts = [part.get('part_number', 'Unknown') for part in scraper.scraped_data[:5]]
                print(f"   • Sample part numbers: {sample_parts}")
                
                # Show brands found
                brands = set(part.get('brand_name') for part in scraper.scraped_data if part.get('brand_name'))
                print(f"   • Brands found: {list(brands)}")
                
                # Show OEM numbers found
                oem_numbers = [part.get('oem_number') for part in scraper.scraped_data if part.get('oem_number')]
                print(f"   • OEM numbers found: {len(oem_numbers)}/{total_scraped}")
                if oem_numbers[:3]:
                    print(f"   • Sample OEM numbers: {oem_numbers[:3]}")
        else:
            print("❌ Scraping failed. Check the logs for details.")
            
    except Exception as e:
        logger.error(f"Error during scraping operation: {str(e)}")
        print(f"❌ An error occurred: {str(e)}")


if __name__ == "__main__":
    main()