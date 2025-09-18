import requests
from bs4 import BeautifulSoup
import json
import re
from bs4.element import Tag
from datetime import datetime
import time
from urllib.parse import urlparse
import logging
import os
from logging.handlers import RotatingFileHandler
from tbselenium.tbdriver import TorBrowserDriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
import tempfile
import shutil
import platform
import glob

class RockAutoTorScraper:
    def __init__(self, base_url="https://www.rockauto.com", delay=2, log_file="rockauto_tor_scraper.log", 
                 tbb_path=None):
        self.base_url = base_url
        self.delay = delay  # Increased delay for Tor
        self.log_file = log_file
        self.tbb_path = tbb_path  # Path to Tor Browser directory
        self.driver = None
        
        # Setup enhanced logging
        self._setup_logging()

    def _setup_logging(self):
        """
        Setup comprehensive logging with both file and console output
        """
        # Create logs directory if it doesn't exist
        log_dir = os.path.dirname(self.log_file) if os.path.dirname(self.log_file) else 'logs'
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        # If no directory specified, put log file in logs folder
        if not os.path.dirname(self.log_file):
            self.log_file = os.path.join('logs', self.log_file)
        
        # Configure root logger
        self.logger = logging.getLogger('RockAutoTorScraper')
        self.logger.setLevel(logging.DEBUG)
        
        # Clear any existing handlers
        self.logger.handlers.clear()
        
        # Create formatters
        detailed_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
        )
        console_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s'
        )
        
        # File handler with rotation (max 10MB, keep 5 files)
        file_handler = RotatingFileHandler(
            self.log_file, 
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(detailed_formatter)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(console_formatter)
        
        # Add handlers to logger
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        # Log initialization
        self.logger.info("="*60)
        self.logger.info("RockAutoTorScraper initialized")
        self.logger.info(f"Log file: {self.log_file}")
        self.logger.info(f"Base URL: {self.base_url}")
        self.logger.info(f"Request delay: {self.delay}s")
        self.logger.info("="*60)

    def setup_tor_driver(self):
        """
        Setup Tor Browser driver with proper configuration
        """
        try:
            self.logger.info("Setting up Tor Browser driver...")
            
            # Create a dictionary for optional parameters
            driver_kwargs = {}
            
            # Add path if provided, otherwise let tbselenium auto-detect
            if self.tbb_path:
                driver_kwargs['tbb_path'] = self.tbb_path
            
            # Configure Tor settings
            driver_kwargs.update({
                'tor_cfg': {
                    'ControlPort': '9051',
                    'SocksPort': '9050',
                },
                'pref_dict': {
                    # Disable images for faster loading
                    'permissions.default.image': 2,
                    # Disable JavaScript if needed (uncomment if required)
                    # 'javascript.enabled': False,
                    # Set user agent
                    'general.useragent.override': 'Mozilla/5.0 (Windows NT 10.0; rv:91.0) Gecko/20100101 Firefox/91.0'
                }
            })
            
            # Try different initialization approaches
            try:
                # First try with all parameters
                if self.tbb_path:
                    self.driver = TorBrowserDriver(self.tbb_path, **driver_kwargs)
                else:
                    # Let tbselenium auto-detect the path
                    self.driver = TorBrowserDriver(**driver_kwargs)
            except Exception as e:
                self.logger.warning(f"Full initialization failed: {e}")
                # Fallback to simpler initialization
                try:
                    if self.tbb_path:
                        self.driver = TorBrowserDriver(self.tbb_path)
                    else:
                        self.driver = TorBrowserDriver()
                    self.logger.info("Using simplified initialization")
                except Exception as e2:
                    raise Exception(f"Both initialization methods failed: {e}, {e2}")
            
            # Set timeouts
            self.driver.implicitly_wait(20)
            self.driver.set_page_load_timeout(60)
            
            self.logger.info("Tor Browser driver setup successful")
            
            # Test connection and get current IP
            try:
                self.driver.get("https://check.torproject.org/")
                time.sleep(3)
                page_source = self.driver.page_source
                if "Congratulations" in page_source and "using Tor" in page_source:
                    self.logger.info("✓ Successfully connected through Tor network")
                else:
                    self.logger.warning("! May not be using Tor network properly")
            except Exception as e:
                self.logger.warning(f"Could not verify Tor connection: {e}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to setup Tor Browser driver: {e}", exc_info=True)
            return False

    def new_tor_identity(self):
        """
        Get a new Tor identity (new IP address)
        """
        try:
            if self.driver:
                self.logger.info("Requesting new Tor identity...")
                self.driver.new_identity()
                time.sleep(5)  # Wait for new identity
                self.logger.info("New Tor identity obtained")
                return True
        except Exception as e:
            self.logger.error(f"Failed to get new Tor identity: {e}")
            return False

    def get_page_with_tor(self, url, max_retries=3):
        """
        Get page content using Tor browser with retry logic
        """
        for attempt in range(max_retries):
            try:
                self.logger.info(f"Fetching URL (attempt {attempt + 1}/{max_retries}): {url}")
                
                self.driver.get(url)
                
                # Wait for page to load
                WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
                
                # Additional wait for dynamic content
                time.sleep(3)
                
                page_source = self.driver.page_source
                
                if len(page_source) < 1000:  # Likely an error page
                    raise Exception("Page content too short, possible error page")
                
                self.logger.info(f"Successfully fetched URL: {url}")
                return BeautifulSoup(page_source, 'html.parser')
                
            except TimeoutException:
                self.logger.warning(f"Timeout on attempt {attempt + 1} for URL: {url}")
                if attempt < max_retries - 1:
                    time.sleep(5)
                    continue
                else:
                    raise Exception("Max retries reached due to timeouts")
                    
            except Exception as e:
                self.logger.warning(f"Error on attempt {attempt + 1} for URL {url}: {e}")
                if attempt < max_retries - 1:
                    # Get new Tor identity before retry
                    self.new_tor_identity()
                    time.sleep(5)
                    continue
                else:
                    raise e

    def extract_header(self, soup):
        try:
            header = soup.find('title')
            if header:
                clean_header = header.get_text(strip=True).replace("More Information for ", "")
                parts = clean_header.split()
                if len(parts) >= 2:
                    brand = parts[-2]
                    part_number = parts[-1]
                    result = {"brand": brand, "part_number": part_number}
                    self.logger.debug(f"Extracted header: {result}")
                    return result
        except Exception as e:
            self.logger.error(f"Error extracting header: {e}", exc_info=True)
        return None

    def extract_header_description(self, soup):
        try:
            header = soup.find('table', class_='bdydesc')
            if header:
                description = header.get_text(strip=True)
                self.logger.debug(f"Extracted header description: {description[:100]}...")
                return description
        except Exception as e:
            self.logger.error(f"Error extracting header description: {e}", exc_info=True)
        return None

    def extract_product_description(self, soup):
        try:
            section = soup.find('section', {'aria-label': lambda x: x and x.startswith('More Information for')})
            if section:
                description_parts = []
                for elem in section.contents:
                    if isinstance(elem, Tag) and elem.get('class') == ['mil-spacer']:
                        break

                    if isinstance(elem, str):
                        description_parts.append(elem.strip())
                    elif hasattr(elem, 'get_text'):
                        description_parts.append(elem.get_text(strip=True))
                
                result = ' '.join(filter(None, description_parts)).strip()
                self.logger.debug(f"Extracted product description: {len(result)} characters")
                return result
        except Exception as e:
            self.logger.error(f"Error extracting product description: {e}", exc_info=True)
        return None

    def extract_comparison_chart(self, soup):
        try:
            table = soup.find('table', {'border': '1'})
            if not table:
                self.logger.debug("No comparison chart table found")
                return []

            headers = []
            header_row = table.find('tr')
            if not header_row:
                self.logger.debug("No header row found in comparison chart")
                return []

            for th in header_row.find_all(['td', 'th']):
                headers.append(th.get_text(strip=True))

            data = []
            for row in table.find_all('tr')[1:]:
                if not row.find_all('td'):
                    continue

                cells = row.find_all('td')
                if len(cells) != len(headers):
                    continue

                row_data = {}
                for header, cell in zip(headers, cells):
                    row_data[header] = cell.get_text(strip=True)
                data.append(row_data)

            self.logger.debug(f"Extracted comparison chart with {len(data)} rows")
            return data
        except Exception as e:
            self.logger.error(f"Error extracting comparison chart: {e}", exc_info=True)
            return []

    def extract_part_information_changed(self, soup):
        try:
            comparison_table = soup.find('table', {'border': '1'})
            if not comparison_table:
                self.logger.debug("No comparison table found for part information")
                return None

            first_spacer = comparison_table.find_next('div', class_='mil-spacer')
            second_spacer = first_spacer.find_next('div', class_='mil-spacer') if first_spacer else None

            if not first_spacer or not second_spacer:
                self.logger.debug("Required spacers not found for part information")
                return None

            current = first_spacer.find_next_sibling()
            title = ""
            description = ""
            points = []
            note = ""

            while current and current != second_spacer:
                if isinstance(current, Tag):
                    if current.name == 'div' and not title:
                        title = current.get_text(separator=' ', strip=True)
                    elif current.name == 'ul':
                        for li in current.find_all('li'):
                            text = li.get_text(separator=' ', strip=True)
                            if text:
                                points.append(text)
                    elif current.name == 'i':
                        note = current.get_text(strip=True)
                    else:
                        text = current.get_text(separator=' ', strip=True)
                        if text and not description and text != title:
                            description = text

                current = current.find_next_sibling()

            result = {
                "title": title,
                "description": description,
                "points": points,
                "note": note
            }
            self.logger.debug(f"Extracted part information: {len(points)} points")
            return result
        except Exception as e:
            self.logger.error(f"Error extracting part information: {e}", exc_info=True)
            return None

    def extract_warning_information(self, soup):
        try:
            all_spacers = soup.find_all('div', class_='mil-spacer')
            warnings = []

            for i in range(len(all_spacers) - 1):
                first = all_spacers[i]
                second = all_spacers[i + 1]

                current = first.find_next_sibling()
                while current and current != second:
                    if isinstance(current, Tag) and current.name == 'i':
                        text = current.get_text(strip=True)
                        if text.startswith("Attention California Customers"):
                            warnings.append(text)
                    current = current.find_next_sibling()

            if warnings:
                self.logger.debug(f"Extracted {len(warnings)} warnings")
            return warnings if warnings else None
        except Exception as e:
            self.logger.error(f"Error extracting California warnings: {e}", exc_info=True)
            return None

    def extract_oem_numbers(self, soup):
        try:
            oem_section = soup.find('section', attrs={'aria-label': 'Alternate/OEM Part Number(s)'})
            if not oem_section:
                self.logger.debug("No OEM numbers section found")
                return None

            visible_text = ''
            hidden_text = ''
            for elem in oem_section.contents:
                if isinstance(elem, str):
                    visible_text += elem
                elif isinstance(elem, Tag) and elem.name == "span" and "altpartsshowhidealternate" in elem.get("class", []):
                    if "ra-hide" in elem.get("class", []):
                        hidden_text += elem.get_text(" ", strip=True)
            
            combined_text = (visible_text + ' ' + hidden_text).strip()

            if "OEM / Interchange Numbers:" in combined_text:
                combined_text = combined_text.replace("OEM / Interchange Numbers:", "").strip()

            oem_numbers = [num.strip() for num in combined_text.split(',') if num.strip()]
            if oem_numbers:
                self.logger.debug(f"Extracted {len(oem_numbers)} OEM numbers")
            return oem_numbers if oem_numbers else None
        except Exception as e:
            self.logger.error(f"Error extracting OEM numbers: {e}", exc_info=True)
            return None

    def extract_warranty_info(self, soup):
        try:
            section = soup.find("section", attrs={"aria-label": "Warranty Information"})
            if not section:
                self.logger.debug("No warranty information section found")
                return None

            for br in section.find_all("br"):
                br.insert_after("\n")

            raw_text = section.get_text(separator="\n")
            lines = [line.strip() for line in raw_text.split("\n") if line.strip()]

            warranty_data = {}

            for line in lines:
                if "warranty information" in line.lower():
                    warranty_data["provider"] = line.split("Warranty")[0].strip()
                    break

            for line in lines:
                if any(x in line.lower() for x in ["month", "months", "year", "years", "lifetime", "limited"]):
                    warranty_data["duration"] = line.strip()
                    break

            if warranty_data:
                self.logger.debug(f"Extracted warranty info: {warranty_data}")
            return warranty_data if warranty_data else None
        except Exception as e:
            self.logger.error(f"Error extracting warranty info: {e}", exc_info=True)
            return None

    def extract_all_image_links(self, soup):
        try:
            first_img_tag = soup.find("img", class_="listing-inline-image")
            if not first_img_tag:
                self.logger.debug("No product images found")
                return []

            first_img_src = first_img_tag.get("src")
            if not first_img_src:
                return []

            counter_tag = soup.find("div", id=re.compile(r"imagecounterdisplay\[\d+\]"))
            if counter_tag:
                counter_text = counter_tag.get_text(strip=True)
                match = re.search(r"\d+\s*/\s*(\d+)", counter_text)
                if match:
                    total_images = int(match.group(1))
                else:
                    total_images = 1
            else:
                total_images = 1

            base_path_match = re.match(r"(/info/[^/]+/[^_]+_)\d+\.(jpg|png)", first_img_src)
            
            if not base_path_match:
                return [self.base_url + first_img_src]

            base_image_path = base_path_match.group(1)
            extension = base_path_match.group(2)

            all_images = [
                f"{self.base_url}{base_image_path}{str(i).zfill(2)}.{extension}"
                for i in range(1, total_images + 1)
            ]
            self.logger.debug(f"Extracted {len(all_images)} image links")
            return all_images
        except Exception as e:
            self.logger.error(f"Error extracting image links: {e}", exc_info=True)
            return []

    def extract_product_specifications(self, soup):
        try:
            specs_table = soup.find("table", class_="moreinfotable")
            if not specs_table:
                self.logger.debug("No specifications table found")
                return None
            
            product_name = None
            first_row = specs_table.find("tr")
            if first_row and first_row.find("th"):
                product_name = first_row.get_text(strip=True).replace("Specifications", "").strip()

            specifications = {}
            rows = specs_table.find_all("tr")

            for row in rows:
                cells = row.find_all("td")
                if len(cells) == 2:
                    key = cells[0].get_text(strip=True)
                    value = cells[1].get_text(strip=True)
                    specifications[key] = value
            
            if not specifications:
                return None
            
            result = {
                "product_name": product_name if product_name else "Unknown Product",
                "specifications": specifications
            }
            self.logger.debug(f"Extracted {len(specifications)} specifications")
            return result
        except Exception as e:
            self.logger.error(f"Error extracting specifications: {e}", exc_info=True)
            return None

    def scrape_product(self, url):
        """
        Scrape a single product URL using Tor browser and return structured data
        """
        start_time = time.time()
        try:
            self.logger.info(f"Starting Tor scrape: {url}")
            
            soup = self.get_page_with_tor(url)
            
            # Extract all data
            product_data = {
                "url": url,
                "scraped_at": datetime.now().isoformat(),
                "status": "success",
                "response_time": round(time.time() - start_time, 2),
                "method": "tor_browser",
                "data": {
                    "header": self.extract_header(soup),
                    "header_description": self.extract_header_description(soup),
                    "product_description": self.extract_product_description(soup),
                    "comparison_chart": self.extract_comparison_chart(soup),
                    "part_information": self.extract_part_information_changed(soup),
                    "warnings": self.extract_warning_information(soup),
                    "oem_numbers": self.extract_oem_numbers(soup),
                    "warranty_info": self.extract_warranty_info(soup),
                    "images": self.extract_all_image_links(soup),
                    "specifications": self.extract_product_specifications(soup)
                }
            }
            
            self.logger.info(f"Successfully scraped via Tor: {url} (took {product_data['response_time']}s)")
            return product_data
            
        except Exception as e:
            error_msg = f"Error scraping {url} via Tor: {e}"
            self.logger.error(error_msg, exc_info=True)
            return {
                "url": url,
                "scraped_at": datetime.now().isoformat(),
                "status": "error",
                "error_type": "scraping_error",
                "error": str(e),
                "response_time": round(time.time() - start_time, 2),
                "method": "tor_browser",
                "data": None
            }

    def save_results_to_file(self, results, output_file):
        """
        Save results to JSON file with error handling
        """
        try:
            # Create backup of existing file if it exists
            if os.path.exists(output_file):
                backup_file = f"{output_file}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                os.rename(output_file, backup_file)
                self.logger.info(f"Created backup: {backup_file}")
            
            # Save new results
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            self.logger.info(f"Results saved to {output_file}")
            
        except Exception as e:
            self.logger.error(f"Error saving results to {output_file}: {e}", exc_info=True)

    def load_existing_results(self, output_file):
        """
        Load existing results from file if it exists
        """
        if os.path.exists(output_file):
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    existing_results = json.load(f)
                self.logger.info(f"Loaded existing results from {output_file}")
                return existing_results
            except Exception as e:
                self.logger.error(f"Error loading existing results from {output_file}: {e}", exc_info=True)
        return None

    def scrape_multiple_urls(self, urls, output_file=None, save_interval=5, resume=True, 
                           new_identity_interval=10):
        """
        Scrape multiple URLs using Tor browser with new identity rotation
        
        Args:
            urls: List of URLs to scrape
            output_file: Output JSON file path
            save_interval: Save results after every N URLs (default: 5)
            resume: Whether to resume from existing file if it exists (default: True)
            new_identity_interval: Get new Tor identity after N URLs (default: 10)
        """
        if not self.driver:
            if not self.setup_tor_driver():
                raise Exception("Failed to setup Tor browser driver")
        
        self.logger.info(f"Starting Tor batch scrape of {len(urls)} URLs")
        
        # Initialize results structure
        results = {
            "scrape_session": {
                "timestamp": datetime.now().isoformat(),
                "total_urls": len(urls),
                "base_url": self.base_url,
                "save_interval": save_interval,
                "new_identity_interval": new_identity_interval,
                "delay": self.delay,
                "log_file": self.log_file,
                "method": "tor_browser"
            },
            "products": []
        }
        
        # Load existing results if resuming
        start_index = 0
        if resume and output_file:
            existing_results = self.load_existing_results(output_file)
            if existing_results:
                results = existing_results
                start_index = len(results["products"])
                self.logger.info(f"Resuming from index {start_index} (already scraped {start_index} URLs)")
                
                # Update session info for resumed session
                results["scrape_session"]["resumed_at"] = datetime.now().isoformat()
                results["scrape_session"]["total_urls"] = len(urls)
        
        successful_scrapes = sum(1 for p in results["products"] if p["status"] == "success")
        failed_scrapes = sum(1 for p in results["products"] if p["status"] == "error")
        
        # Process remaining URLs
        urls_to_process = urls[start_index:]
        self.logger.info(f"Processing {len(urls_to_process)} remaining URLs via Tor")
        
        try:
            for i, url in enumerate(urls_to_process, start=start_index + 1):
                self.logger.info(f"Processing {i}/{len(urls)}: {url}")
                
                # Get new Tor identity periodically
                if i % new_identity_interval == 0 and i > start_index:
                    self.logger.info(f"Getting new Tor identity after {new_identity_interval} URLs...")
                    self.new_tor_identity()
                
                product_data = self.scrape_product(url)
                results["products"].append(product_data)
                
                if product_data["status"] == "success":
                    successful_scrapes += 1
                else:
                    failed_scrapes += 1
                    self.logger.warning(f"Failed to scrape URL {i}: {product_data.get('error', 'Unknown error')}")
                
                # Update session statistics
                results["scrape_session"]["successful_scrapes"] = successful_scrapes
                results["scrape_session"]["failed_scrapes"] = failed_scrapes
                results["scrape_session"]["processed_urls"] = len(results["products"])
                results["scrape_session"]["last_updated"] = datetime.now().isoformat()
                
                # Save results at specified intervals
                if output_file and (i % save_interval == 0 or i == len(urls)):
                    self.logger.info(f"Saving progress after {i} URLs...")
                    self.save_results_to_file(results, output_file)
                    self.logger.info(f"Progress saved! Processed: {i}/{len(urls)} URLs (Success: {successful_scrapes}, Failed: {failed_scrapes})")
                
                # Add delay between requests (except for last URL)
                if i < len(urls):
                    time.sleep(self.delay)
        
        finally:
            # Close Tor browser
            self.close_driver()
        
        # Final save if not already saved
        if output_file and len(urls) % save_interval != 0:
            self.save_results_to_file(results, output_file)
        
        # Final session update
        results["scrape_session"]["completed_at"] = datetime.now().isoformat()
        results["scrape_session"]["final_status"] = "completed"
        
        self.logger.info("="*60)
        self.logger.info("TOR SCRAPING COMPLETED")
        self.logger.info(f"Total URLs processed: {len(urls)}")
        self.logger.info(f"Successful: {successful_scrapes}")
        self.logger.info(f"Failed: {failed_scrapes}")
        self.logger.info(f"Success rate: {(successful_scrapes/len(urls)*100):.1f}%")
        self.logger.info("="*60)
        
        return results

    def close_driver(self):
        """
        Close the Tor browser driver
        """
        try:
            if self.driver:
                self.logger.info("Closing Tor browser driver...")
                self.driver.quit()
                self.driver = None
                self.logger.info("Tor browser driver closed")
        except Exception as e:
            self.logger.error(f"Error closing Tor browser driver: {e}")

    def get_product_summary(self, product_data):
        """
        Get a summary of a single product's data
        """
        if product_data["status"] != "success":
            return f"Failed to scrape: {product_data.get('error', 'Unknown error')}"
        
        data = product_data["data"]
        summary = []
        
        if data["header"]:
            summary.append(f"Brand: {data['header']['brand']}, Part: {data['header']['part_number']}")
        
        if data["header_description"]:
            summary.append(f"Description: {data['header_description'][:100]}...")
        
        if data["specifications"]:
            summary.append(f"Specifications: {len(data['specifications']['specifications'])} items")
        
        if data["images"]:
            summary.append(f"Images: {len(data['images'])} available")
        
        return " | ".join(summary)

    def get_scraping_progress(self, output_file):
        """
        Get current scraping progress from existing results file
        """
        if not os.path.exists(output_file):
            return {"status": "not_started", "processed": 0, "total": 0}
        
        try:
            with open(output_file, 'r', encoding='utf-8') as f:
                results = json.load(f)
            
            processed = len(results.get("products", []))
            total = results.get("scrape_session", {}).get("total_urls", 0)
            successful = results.get("scrape_session", {}).get("successful_scrapes", 0)
            failed = results.get("scrape_session", {}).get("failed_scrapes", 0)
            
            return {
                "status": "in_progress" if processed < total else "completed",
                "processed": processed,
                "total": total,
                "successful": successful,
                "failed": failed,
                "completion_percentage": (processed / total * 100) if total > 0 else 0
            }
        except Exception as e:
            self.logger.error(f"Error reading progress from {output_file}: {e}")
            return {"status": "error", "error": str(e)}


def main():
    """
    Example usage of the Tor scraper with incremental saves and enhanced logging
    """
    # Initialize Tor scraper with custom log file
    log_file = f"logs/rockauto_tor_scraper_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    
    # Try to manually specify Tor Browser path if auto-detection fails
    # Uncomment and modify one of these based on your installation:
    
    # Windows examples:
    # tbb_path = r"C:\Users\YourName\Desktop\Tor Browser\Browser"
    # tbb_path = r"C:\Users\YourName\Downloads\tor-browser_en-US\Browser"
    
    # Linux examples:
    # tbb_path = "/home/username/tor-browser_en-US/Browser/TorBrowser"
    # tbb_path = "/opt/tor-browser_en-US/Browser/TorBrowser"
    
    # macOS examples:
    # tbb_path = "/Applications/Tor Browser.app/Contents/Resources/TorBrowser"
    
    scraper = RockAutoTorScraper(
        delay=5,  # Increased delay for Tor
        log_file=log_file,
        tbb_path=None  # Set to None for auto-detection, or specify path manually
    )

    try:
        with open('rockauto_categories_final.json', 'r', encoding='utf-8') as file:
            final_data = json.load(file)

        final_data = final_data['primary_info']

        data = []
        for manufacturer in final_data:
            for sec_cat in manufacturer['secondary_categories']:
                for ter_cat in sec_cat['tertiary_categories']:
                    for prod in ter_cat['products']:
                        temp = {}
                        temp['url'] = prod
                        data.append(temp)

        # Save URLs to a file for reference
        with open('rockauto_urls_tor.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)

        urls = [item['url'] for item in data]
        scraper.logger.info(f"Loaded {len(urls)} URLs from rockauto_categories_final.json")

        # For testing, use only first 5 URLs to verify Tor is working
        urls = urls[:5]  # Remove this line for full scraping
        scraper.logger.info(f"Testing with first {len(urls)} URLs")

    except FileNotFoundError:
        scraper.logger.warning("rockauto_categories_final.json not found. Using example URLs.")
        urls = [
            "https://www.rockauto.com/en/moreinfo.php?pk=15689097&cc=0&pt=11389&jsn=34",
            "https://www.rockauto.com/en/moreinfo.php?pk=13434544&cc=0&pt=11389&jsn=34",
        ]
    
    output_file = "rockauto_products_tor.json"
    
    # Check current progress
    progress = scraper.get_scraping_progress(output_file)
    scraper.logger.info(f"Current Progress - Status: {progress['status']}, "
                       f"Processed: {progress.get('processed', 0)}/{progress.get('total', 0)} URLs")
    
    try:
        # Test Tor setup first
        scraper.logger.info("Testing Tor Browser setup...")
        if not scraper.setup_tor_driver():
            scraper.logger.error("Failed to setup Tor Browser. Please check your Tor Browser installation.")
            scraper.logger.info("Manual Setup Instructions:")
            scraper.logger.info("1. Download Tor Browser from https://www.torproject.org/download/")
            scraper.logger.info("2. Extract it to a folder (note the full path)")
            scraper.logger.info("3. Install tbselenium: pip install tbselenium")
            scraper.logger.info("4. Make sure Tor Browser is not already running")
            scraper.logger.info("5. Update the tbb_path variable in main() with your Tor Browser path")
            scraper.logger.info("   Examples:")
            scraper.logger.info("   Windows: r'C:\\Users\\YourName\\Desktop\\Tor Browser\\Browser'")
            scraper.logger.info("   Linux: '/home/username/tor-browser_en-US/Browser/TorBrowser'")
            scraper.logger.info("   macOS: '/Applications/Tor Browser.app/Contents/Resources/TorBrowser'")
            return None
        
        # Scrape multiple URLs with incremental saves
        results = scraper.scrape_multiple_urls(
            urls, 
            output_file=output_file, 
            save_interval=2,  # Save after every 2 URLs for testing
            resume=True,
            new_identity_interval=5  # Get new Tor identity every 5 URLs
        )
        
        # Show product summaries
        if results and results.get('products'):
            scraper.logger.info("Product Summaries:")
            for i, product in enumerate(results['products'], 1):
                summary = scraper.get_product_summary(product)
                scraper.logger.info(f"{i}. {summary}")
        
        return results
        
    except KeyboardInterrupt:
        scraper.logger.info("Scraping interrupted by user")
        scraper.close_driver()
    except Exception as e:
        scraper.logger.error(f"Unexpected error in main function: {e}", exc_info=True)
        scraper.close_driver()
        raise


if __name__ == "__main__":
    results = main()    #!/usr/bin/env python3
    
    import os
    import time
    import sys
    import psutil
    from pathlib import Path
    from typing import Optional
    
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, WebDriverException
    from tbselenium.tbdriver import TorBrowserDriver
    
    from config import TOR_BROWSER_PATHS, TARGET_URL, BROWSER_CONFIG
    
    class TorBrowserOpener:
        """Simple Tor Browser opener for navigating to specific URLs"""
        
        def __init__(self, headless=False):
            self.driver = None
            self.tor_browser_path = None
            self.headless = headless
            
            # Find Tor Browser installation
            self.tor_browser_path = self._find_tor_browser()
            
            if not self.tor_browser_path:
                print("❌ Tor Browser not found!")
                print("Please install Tor Browser first.")
                sys.exit(1)
            
            print(f"✅ Found Tor Browser at: {self.tor_browser_path}")
        
        def _find_tor_browser(self) -> Optional[str]:
            """Find Tor Browser installation path"""
            for path in TOR_BROWSER_PATHS:
                if os.path.exists(path):
                    firefox_binary = os.path.join(path, "firefox")
                    if os.path.exists(firefox_binary) and os.access(firefox_binary, os.X_OK):
                        return path
            return None
        
        def _kill_existing_processes(self):
            """Kill existing Tor and Firefox processes"""
            processes_to_kill = ["tor", "firefox", "firefox-esr"]
            
            for proc_name in processes_to_kill:
                for proc in psutil.process_iter(['pid', 'name']):
                    try:
                        if proc_name in proc.info['name'].lower():
                            print(f"🔄 Killing existing {proc_name} process (PID: {proc.info['pid']})")
                            proc.kill()
                            proc.wait(timeout=3)
                    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired):
                        pass
        
        def start_tor_browser(self) -> bool:
            """Start Tor Browser"""
            try:
                print("🚀 Starting Tor Browser...")
                
                # Kill existing processes
                self._kill_existing_processes()
                time.sleep(2)
                
                # Try different initialization methods
                initialization_methods = [
                    # Method 1: With specific path
                    lambda: TorBrowserDriver(tbb_dir=self.tor_browser_path),
                    # Method 2: Auto-detection
                    lambda: TorBrowserDriver(),
                    # Method 3: With additional config
                    lambda: TorBrowserDriver(
                        tbb_dir=self.tor_browser_path,
                        tor_cfg={'SocksPort': '9050', 'ControlPort': '9051'}
                    )
                ]
                
                for i, method in enumerate(initialization_methods, 1):
                    try:
                        print(f"   Trying method {i}...")
                        self.driver = method()
                        
                        # Set timeouts
                        self.driver.implicitly_wait(BROWSER_CONFIG["timeout"])
                        self.driver.set_page_load_timeout(BROWSER_CONFIG["timeout"])
                        
                        print(f"✅ Tor Browser started successfully with method {i}")
                        return True
                        
                    except Exception as e:
                        print(f"   ❌ Method {i} failed: {e}")
                        continue
                
                print("❌ All initialization methods failed")
                return False
                
            except Exception as e:
                print(f"❌ Failed to start Tor Browser: {e}")
                return False
        
        def test_tor_connection(self) -> bool:
            """Test if connected through Tor"""
            try:
                print("🔍 Testing Tor connection...")
                self.driver.get("https://check.torproject.org/")
                
                # Wait for page to load
                WebDriverWait(self.driver, 20).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
                
                time.sleep(3)
                page_source = self.driver.page_source
                
                if "Congratulations" in page_source and "using Tor" in page_source:
                    print("✅ SUCCESS! Connected through Tor network")
                    
                    # Try to get IP info
                    try:
                        ip_elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Your IP address appears to be')]")
                        if ip_elements:
                            print(f"🌐 {ip_elements[0].text}")
                    except:
                        pass
                    
                    return True
                else:
                    print("⚠️ May not be using Tor properly")
                    return False
                    
            except Exception as e:
                print(f"❌ Tor connection test failed: {e}")
                return False
        
        def open_url(self, url: str) -> bool:
            """Open specific URL"""
            try:
                print(f"🌐 Opening URL: {url}")
                self.driver.get(url)
                
                # Wait for page to load
                WebDriverWait(self.driver, BROWSER_CONFIG["timeout"]).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
                
                # Additional wait
                time.sleep(BROWSER_CONFIG["wait_time"])
                
                # Get page title
                try:
                    title = self.driver.title
                    print(f"✅ Page loaded successfully!")
                    print(f"📄 Title: {title}")
                except:
                    print("✅ Page loaded successfully!")
                
                return True
                
            except TimeoutException:
                print(f"❌ Timeout loading URL: {url}")
                return False
            except Exception as e:
                print(f"❌ Error loading URL: {e}")
                return False
        
        def keep_alive(self):
            """Keep browser open and interactive"""
            print("\n" + "="*60)
            print("🎉 SUCCESS! Tor Browser is now open with RockAuto")
            print("="*60)
            print("The browser window should be visible.")
            print("You can now interact with the website manually.")
            print("="*60)
            
            try:
                while True:
                    print("\nOptions:")
                    print("1. Open new URL")
                    print("2. Test Tor connection")
                    print("3. Get current page title")
                    print("4. Exit")
                    
                    choice = input("Choose option (1-4): ").strip()
                    
                    if choice == "1":
                        url = input("Enter URL: ").strip()
                        if url:
                            self.open_url(url)
                    
                    elif choice == "2":
                        self.test_tor_connection()
                    
                    elif choice == "3":
                        try:
                            title = self.driver.title
                            print(f"📄 Current page title: {title}")
                        except:
                            print("❌ Could not get page title")
                    
                    elif choice == "4":
                        break
                    
                    else:
                        print("❌ Invalid choice")
                        
            except KeyboardInterrupt:
                print("\n⏹️ Interrupted by user")
        
        def close(self):
            """Close browser"""
            try:
                if self.driver:
                    print("🔒 Closing Tor Browser...")
                    self.driver.quit()
                    self.driver = None
                    print("✅ Browser closed successfully")
            except Exception as e:
                print(f"❌ Error closing browser: {e}")
    
    def main():
        """Main function"""
        print("🚀 TOR BROWSER OPENER")
        print("="*50)
        print("This script will:")
        print("1. Start Tor Browser")
        print("2. Test Tor connection") 
        print("3. Open https://www.rockauto.com/")
        print("4. Keep browser open for interaction")
        print("="*50)
        
        # Initialize opener
        opener = TorBrowserOpener(headless=False)
        
        try:
            # Start Tor Browser
            if not opener.start_tor_browser():
                print("❌ Failed to start Tor Browser")
                return 1
            
            # Test Tor connection
            if not opener.test_tor_connection():
                print("⚠️ Tor connection test failed, but continuing...")
            
            # Open RockAuto
            if opener.open_url(TARGET_URL):
                # Keep browser alive
                opener.keep_alive()
            else:
                print("❌ Failed to open RockAuto")
                return 1
            
        except KeyboardInterrupt:
            print("\n⏹️ Interrupted by user")
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return 1
        finally:
            opener.close()
        
        print("✅ Program completed successfully!")
        return 0
    
    if __name__ == "__main__":
        sys.exit(main())