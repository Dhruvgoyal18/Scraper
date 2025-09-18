import requests
from bs4 import BeautifulSoup
import json
import re
from bs4.element import Tag
from datetime import datetime
import time
from urllib.parse import urlparse
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class RockAutoScraper:
    def __init__(self, base_url="https://www.rockauto.com", delay=1):
        self.base_url = base_url
        self.delay = delay  # Delay between requests to be respectful
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })

    def extract_header(self, soup):
        try:
            header = soup.find('title')
            if header:
                clean_header = header.get_text(strip=True).replace("More Information for ", "")
                parts = clean_header.split()
                if len(parts) >= 2:
                    brand = parts[-2]
                    part_number = parts[-1]
                    return {"brand": brand, "part_number": part_number}
        except Exception as e:
            logger.error(f"Error extracting header: {e}")
        return None

    def extract_header_description(self, soup):
        try:
            header = soup.find('table', class_='bdydesc')
            if header:
                return header.get_text(strip=True)
        except Exception as e:
            logger.error(f"Error extracting header description: {e}")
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
                
                return ' '.join(filter(None, description_parts)).strip()
        except Exception as e:
            logger.error(f"Error extracting product description: {e}")
        return None

    def extract_comparison_chart(self, soup):
        try:
            table = soup.find('table', {'border': '1'})
            if not table:
                return []

            headers = []
            header_row = table.find('tr')
            if not header_row:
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

            return data
        except Exception as e:
            logger.error(f"Error extracting comparison chart: {e}")
            return []

    def extract_part_information_changed(self, soup):
        try:
            comparison_table = soup.find('table', {'border': '1'})
            if not comparison_table:
                return None

            first_spacer = comparison_table.find_next('div', class_='mil-spacer')
            second_spacer = first_spacer.find_next('div', class_='mil-spacer') if first_spacer else None

            if not first_spacer or not second_spacer:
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

            return {
                "title": title,
                "description": description,
                "points": points,
                "note": note
            }
        except Exception as e:
            logger.error(f"Error extracting part information: {e}")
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

            return warnings if warnings else None
        except Exception as e:
            logger.error(f"Error extracting California warnings: {e}")
            return None

    def extract_oem_numbers(self, soup):
        try:
            oem_section = soup.find('section', attrs={'aria-label': 'Alternate/OEM Part Number(s)'})
            if not oem_section:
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
            return oem_numbers if oem_numbers else None
        except Exception as e:
            logger.error(f"Error extracting OEM numbers: {e}")
            return None

    def extract_warranty_info(self, soup):
        try:
            section = soup.find("section", attrs={"aria-label": "Warranty Information"})
            if not section:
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

            return warranty_data if warranty_data else None
        except Exception as e:
            logger.error(f"Error extracting warranty info: {e}")
            return None

    def extract_all_image_links(self, soup):
        try:
            first_img_tag = soup.find("img", class_="listing-inline-image")
            if not first_img_tag:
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
            return all_images
        except Exception as e:
            logger.error(f"Error extracting image links: {e}")
            return []

    def extract_product_specifications(self, soup):
        try:
            specs_table = soup.find("table", class_="moreinfotable")
            if not specs_table:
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
            
            return {
                "product_name": product_name if product_name else "Unknown Product",
                "specifications": specifications
            }
        except Exception as e:
            logger.error(f"Error extracting specifications: {e}")
            return None

    def scrape_product(self, url):
        """
        Scrape a single product URL and return structured data
        """
        try:
            logger.info(f"Scraping URL: {url}")
            response = self.session.get(url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Extract all data
            product_data = {
                "url": url,
                "scraped_at": datetime.now().isoformat(),
                "status": "success",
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
            
            logger.info(f"Successfully scraped: {url}")
            return product_data
            
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            return {
                "url": url,
                "scraped_at": datetime.now().isoformat(),
                "status": "error",
                "error": str(e),
                "data": None
            }

    def scrape_multiple_urls(self, urls, output_file=None):
        """
        Scrape multiple URLs and return/save structured data
        """
        results = {
            "scrape_session": {
                "timestamp": datetime.now().isoformat(),
                "total_urls": len(urls),
                "base_url": self.base_url
            },
            "products": []
        }
        
        successful_scrapes = 0
        failed_scrapes = 0
        
        for i, url in enumerate(urls, 1):
            logger.info(f"Processing {i}/{len(urls)}: {url}")
            
            product_data = self.scrape_product(url)
            results["products"].append(product_data)
            
            if product_data["status"] == "success":
                successful_scrapes += 1
            else:
                failed_scrapes += 1
            
            # Add delay between requests
            if i < len(urls):
                time.sleep(self.delay)
        
        # Update summary
        results["scrape_session"]["successful_scrapes"] = successful_scrapes
        results["scrape_session"]["failed_scrapes"] = failed_scrapes
        
        # Save to file if specified
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            logger.info(f"Results saved to {output_file}")
        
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


def main():
    """
    Example usage of the scraper
    """
    # Initialize scraper
    scraper = RockAutoScraper(delay=1)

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
    # Save URLs to a file for demonstration 

    with open('rockauto_urls.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4)
    # Example URLs
    urls = [item['url'] for item in data]   
    print(f"Total URLs to scrape: {len(urls)}")

    
    # Scrape multiple URLs
    results = scraper.scrape_multiple_urls(urls, output_file="rockauto_products.json")
    
    # Print summary
    print(f"\n=== Scraping Summary ===")
    print(f"Total URLs: {results['scrape_session']['total_urls']}")
    print(f"Successful: {results['scrape_session']['successful_scrapes']}")
    print(f"Failed: {results['scrape_session']['failed_scrapes']}")
    
    print(f"\n=== Product Summaries ===")
    for i, product in enumerate(results['products'], 1):
        print(f"{i}. {scraper.get_product_summary(product)}")
    
    return results


if __name__ == "__main__":
    results = main()


