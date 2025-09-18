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
import random
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import socket

class RockAutoScraper:
    def __init__(self, base_url="https://www.rockauto.com", delay_range=(2, 8), log_file="rockauto_scraper.log", max_retries=3):
        self.base_url = base_url
        self.delay_range = delay_range  # Random delay range
        self.max_retries = max_retries
        self.log_file = log_file
        self.session = self._create_session()
        
        # Setup enhanced logging
        self._setup_logging()

    def _create_session(self):
        """
        Create a robust session with retry strategy and rotating user agents
        """
        session = requests.Session()
        
        # User agent rotation pool
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1.2 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0 Safari/537.36'
        ]
        
        # Retry strategy
        retry_strategy = Retry(
            total=self.max_retries,
            status_forcelist=[429, 500, 502, 503, 504],
            backoff_factor=2,
            allowed_methods=["HEAD", "GET", "OPTIONS"]
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Set initial headers
        session.headers.update({
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'max-age=0'
        })
        
        return session

    def _get_random_user_agent(self):
        """Get a random user agent from the pool"""
        return random.choice(self.user_agents)

    def _get_random_delay(self):
        """Get a random delay within the specified range"""
        return random.uniform(self.delay_range[0], self.delay_range[1])

    def _check_internet_connection(self):
        """Check if internet connection is available"""
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=3)
            return True
        except OSError:
            return False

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
        self.logger = logging.getLogger('RockAutoScraper')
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
        self.logger.info("Enhanced RockAutoScraper initialized")
        self.logger.info(f"Log file: {self.log_file}")
        self.logger.info(f"Base URL: {self.base_url}")
        self.logger.info(f"Delay range: {self.delay_range[0]}-{self.delay_range[1]}s")
        self.logger.info(f"Max retries: {self.max_retries}")
        self.logger.info("="*60)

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
        Scrape a single product URL with enhanced error handling and retry logic
        """
        start_time = time.time()
        attempt = 1
        
        while attempt <= self.max_retries:
            try:
                self.logger.info(f"Starting scrape (attempt {attempt}/{self.max_retries}): {url}")
                
                # Check internet connection first
                if not self._check_internet_connection():
                    raise ConnectionError("No internet connection available")
                
                # Rotate user agent for each attempt
                self.session.headers.update({
                    'User-Agent': self._get_random_user_agent()
                })
                
                # Add random headers occasionally
                if random.random() < 0.3:  # 30% chance
                    self.session.headers.update({
                        'Referer': 'https://www.google.com/',
                        'X-Forwarded-For': f"{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}"
                    })
                
                response = self.session.get(url, timeout=30)
                response.raise_for_status()
                
                # Check if we got blocked (common patterns)
                if any(pattern in response.text.lower() for pattern in ['blocked', 'captcha', 'access denied', 'bot detection']):
                    raise requests.RequestException("Potential blocking detected")
                
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Extract all data
                product_data = {
                    "url": url,
                    "scraped_at": datetime.now().isoformat(),
                    "status": "success",
                    "attempts": attempt,
                    "response_time": round(time.time() - start_time, 2),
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
                
                self.logger.info(f"Successfully scraped: {url} (attempt {attempt}, took {product_data['response_time']}s)")
                return product_data
                
            except (requests.ConnectionError, requests.Timeout, ConnectionError) as e:
                self.logger.warning(f"Network error on attempt {attempt}/{self.max_retries} for {url}: {e}")
                
                if attempt < self.max_retries:
                    # Exponential backoff with jitter
                    wait_time = (2 ** attempt) + random.uniform(1, 5)
                    self.logger.info(f"Retrying in {wait_time:.1f} seconds...")
                    time.sleep(wait_time)
                    attempt += 1
                else:
                    error_msg = f"Max retries exceeded for {url}: {e}"
                    self.logger.error(error_msg)
                    return {
                        "url": url,
                        "scraped_at": datetime.now().isoformat(),
                        "status": "error",
                        "error_type": "network_error",
                        "error": str(e),
                        "attempts": attempt,
                        "response_time": round(time.time() - start_time, 2),
                        "data": None
                    }
                    
            except requests.RequestException as e:
                error_msg = f"HTTP error scraping {url}: {e}"
                self.logger.error(error_msg)
                
                if attempt < self.max_retries and "blocked" not in str(e).lower():
                    wait_time = random.uniform(10, 20)  # Longer wait for HTTP errors
                    self.logger.info(f"Retrying in {wait_time:.1f} seconds...")
                    time.sleep(wait_time)
                    attempt += 1
                else:
                    return {
                        "url": url,
                        "scraped_at": datetime.now().isoformat(),
                        "status": "error",
                        "error_type": "http_error",
                        "error": str(e),
                        "attempts": attempt,
                        "response_time": round(time.time() - start_time, 2),
                        "data": None
                    }
                    
            except Exception as e:
                error_msg = f"Unexpected error scraping {url}: {e}"
                self.logger.error(error_msg, exc_info=True)
                return {
                    "url": url,
                    "scraped_at": datetime.now().isoformat(),
                    "status": "error",
                    "error_type": "parsing_error",
                    "error": str(e),
                    "attempts": attempt,
                    "response_time": round(time.time() - start_time, 2),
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

    def scrape_multiple_urls(self, urls, output_file=None, save_interval=10, resume=True):
        """
        Scrape multiple URLs with enhanced resilience and random delays
        """
        self.logger.info(f"Starting batch scrape of {len(urls)} URLs")
        
        # Initialize results structure
        results = {
            "scrape_session": {
                "timestamp": datetime.now().isoformat(),
                "total_urls": len(urls),
                "base_url": self.base_url,
                "delay_range": self.delay_range,
                "save_interval": save_interval,
                "max_retries": self.max_retries,
                "log_file": self.log_file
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
        self.logger.info(f"Processing {len(urls_to_process)} remaining URLs")
        
        for i, url in enumerate(urls_to_process, start=start_index + 1):
            self.logger.info(f"Processing {i}/{len(urls)}: {url}")
            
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
            
            # Add random delay between requests (except for last URL)
            if i < len(urls):
                delay = self._get_random_delay()
                self.logger.debug(f"Waiting {delay:.1f} seconds before next request...")
                time.sleep(delay)
        
        # Final save if not already saved
        if output_file and len(urls) % save_interval != 0:
            self.save_results_to_file(results, output_file)
        
        # Final session update
        results["scrape_session"]["completed_at"] = datetime.now().isoformat()
        results["scrape_session"]["final_status"] = "completed"
        
        self.logger.info("="*60)
        self.logger.info("SCRAPING COMPLETED")
        self.logger.info(f"Total URLs processed: {len(urls)}")
        self.logger.info(f"Successful: {successful_scrapes}")
        self.logger.info(f"Failed: {failed_scrapes}")
        self.logger.info(f"Success rate: {(successful_scrapes/len(urls)*100):.1f}%")
        self.logger.info("="*60)
        
        return results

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
    Example usage of the enhanced scraper with network resilience
    """
    # Initialize scraper with enhanced settings
    log_file = f"logs/rockauto_scraper_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    scraper = RockAutoScraper(
        delay_range=(3, 10),  # Random delay between 3-10 seconds
        max_retries=3,
        log_file=log_file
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
        with open('rockauto_urls.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)

        urls = [item['url'] for item in data]
        scraper.logger.info(f"Loaded {len(urls)} URLs from rockauto_categories_final.json")

    except FileNotFoundError:
        scraper.logger.warning("rockauto_categories_final.json not found. Using example URLs.")
        urls = [
            "https://www.rockauto.com/en/moreinfo.php?pk=123456",
            "https://www.rockauto.com/en/moreinfo.php?pk=789012",
            # Add more example URLs as needed
        ]
    
    output_file = "rockauto_products.json"
    
    # Check current progress
    progress = scraper.get_scraping_progress(output_file)
    scraper.logger.info(f"Current Progress - Status: {progress['status']}, "
                       f"Processed: {progress.get('processed', 0)}/{progress.get('total', 0)} URLs")
    if 'completion_percentage' in progress:
        scraper.logger.info(f"Completion: {progress['completion_percentage']:.1f}%")
    
    # Scrape multiple URLs with enhanced resilience
    results = scraper.scrape_multiple_urls(
        urls, 
        output_file=output_file, 
        save_interval=5,  # Save more frequently for resilience
        resume=True
    )
    
    # Show last few product summaries
    scraper.logger.info("Last 5 Product Summaries:")
    for i, product in enumerate(results['products'][-5:], 1):
        summary = scraper.get_product_summary(product)
        scraper.logger.info(f"{len(results['products']) - 5 + i}. {summary}")
    
    return results


if __name__ == "__main__":
    results = main()