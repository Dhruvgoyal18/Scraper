import requests
from bs4 import BeautifulSoup
import json
import time
from typing import Dict, List, Optional

class RockAutoScraper:
    def __init__(self, base_url: str = "https://www.rockauto.com"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })

    def get_page_soup(self, url: str) -> Optional[BeautifulSoup]:
        """Fetch and parse a web page"""
        try:
            print(f"Fetching: {url}")
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            return BeautifulSoup(response.text, 'html.parser')
        except requests.RequestException as e:
            print(f"Error fetching {url}: {e}")
            return None

    def extract_nav_node_data(self, soup: BeautifulSoup) -> List[Dict]:
        """Extract all navigation node data from hidden inputs"""
        nav_data = []
        nav_nodes = soup.find_all('div', class_='ranavnode')
        
        for node in nav_nodes:
            hidden_input = node.find('input', {'id': lambda x: x and x.startswith('jsn[')})
            if hidden_input:
                try:
                    node_data = json.loads(hidden_input.get('value', '{}'))
                    
                    # Find the corresponding link
                    category_link = node.find('a', class_='navlabellink nvoffset nnormal')
                    if category_link:
                        nav_data.append({
                            'name': category_link.get_text(strip=True),
                            'href': category_link.get('href', ''),
                            'depth': node_data.get('idepth', 0),
                            'group_index': node_data.get('groupindex'),
                            'group_name': node_data.get('groupname', ''),
                            'subgroup_name': node_data.get('subgroupname', ''),
                            'raw_data': node_data
                        })
                except json.JSONDecodeError as e:
                    print(f"JSON decode error: {e}")
                    continue
        
        return nav_data

    def extract_primary_categories(self, nav_data: List[Dict]) -> List[Dict]:
        """Extract primary categories (depth 0)"""
        primary_categories = []
        for item in nav_data:
            if item['depth'] == 0:
                primary_categories.append({
                    'name': item['name'],
                    'href': item['href'],
                    'group_index': item['group_index']
                })
        return primary_categories

    def extract_secondary_categories(self, nav_data: List[Dict], parent_name: str) -> List[Dict]:
        """Extract secondary categories (depth 1) for a given parent"""
        secondary_categories = []
        for item in nav_data:
            if (item['depth'] == 1 and 
                item['group_name'].lower() == parent_name.lower()):
                secondary_categories.append({
                    'name': item['name'],
                    'href': item['href'],
                    'parent_group': item['group_name'],
                    'subgroup_name': item['subgroup_name']
                })
        return secondary_categories

    def extract_tertiary_categories(self, nav_data: List[Dict], parent_name: str, subgroup_name: str = None) -> List[Dict]:
        """Extract tertiary categories (depth 2) for a given parent and subgroup"""
        tertiary_categories = []
        for item in nav_data:
            if item['depth'] == 2:
                # Match by parent group name
                if item['group_name'].lower() == parent_name.lower():
                    # If subgroup_name is specified, match it too
                    if subgroup_name is None or item['subgroup_name'].lower() == subgroup_name.lower():
                        tertiary_categories.append({
                            'name': item['name'],
                            'href': item['href'],
                            'parent_group': item['group_name'],
                            'subgroup_name': item['subgroup_name']
                        })
        return tertiary_categories

    def get_full_url(self, href: str) -> str:
        """Convert relative URL to full URL"""
        if href.startswith('http'):
            return href
        return self.base_url + href

    def scrape_category_hierarchy(self, start_url: str) -> Dict:
        """Scrape the complete category hierarchy"""
        soup = self.get_page_soup(start_url)
        if not soup:
            return {}

        print("Extracting navigation data...")
        nav_data = self.extract_nav_node_data(soup)
        
        print(f"Found {len(nav_data)} navigation items")
        
        # Extract primary categories
        primary_categories = self.extract_primary_categories(nav_data)
        print(f"Found {len(primary_categories)} primary categories")
        
        all_categories = {}
        
        for primary_cat in primary_categories:
            category_name = primary_cat['name']
            print(f"\n=== Processing Primary Category: {category_name} ===")
            
            # Get the category page
            category_url = self.get_full_url(primary_cat['href'])
            category_soup = self.get_page_soup(category_url)
            
            if not category_soup:
                print(f"Failed to fetch category page for {category_name}")
                continue
            
            # Extract navigation data from this category page
            category_nav_data = self.extract_nav_node_data(category_soup)
            
            # Extract secondary categories
            secondary_categories = self.extract_secondary_categories(category_nav_data, category_name)
            print(f"  Found {len(secondary_categories)} secondary categories")
            
            # Process each secondary category for tertiary categories
            secondary_with_tertiary = []
            for secondary_cat in secondary_categories:
                print(f"    Secondary: {secondary_cat['name']}")
                
                # Extract tertiary categories for this secondary category
                tertiary_categories = self.extract_tertiary_categories(
                    category_nav_data, 
                    category_name, 
                    secondary_cat['subgroup_name']
                )
                
                secondary_cat_with_tertiary = secondary_cat.copy()
                secondary_cat_with_tertiary['tertiary_categories'] = tertiary_categories
                
                if tertiary_categories:
                    print(f"      Found {len(tertiary_categories)} tertiary categories:")
                    for tertiary_cat in tertiary_categories:
                        print(f"        - {tertiary_cat['name']}")
                
                secondary_with_tertiary.append(secondary_cat_with_tertiary)
            
            # Also get any direct tertiary categories under the primary category
            direct_tertiary = self.extract_tertiary_categories(category_nav_data, category_name)
            
            all_categories[category_name] = {
                'primary_info': primary_cat,
                'secondary_categories': secondary_with_tertiary,
                'direct_tertiary_categories': direct_tertiary
            }
            
            # Add a small delay to be respectful to the server
            time.sleep(1)
        
        return all_categories

    def save_categories_to_file(self, categories: Dict, filename: str = 'rockauto_categories.json'):
        """Save extracted categories to a JSON file"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(categories, f, indent=2, ensure_ascii=False)
            print(f"\nCategories saved to {filename}")
        except Exception as e:
            print(f"Error saving to file: {e}")

    def print_category_summary(self, categories: Dict):
        """Print a summary of extracted categories"""
        print(f"\n{'='*50}")
        print("CATEGORY EXTRACTION SUMMARY")
        print(f"{'='*50}")
        
        total_primary = len(categories)
        total_secondary = 0
        total_tertiary = 0
        
        for primary_name, primary_data in categories.items():
            secondary_count = len(primary_data['secondary_categories'])
            direct_tertiary_count = len(primary_data.get('direct_tertiary_categories', []))
            
            tertiary_in_secondary = sum(
                len(sec_cat.get('tertiary_categories', [])) 
                for sec_cat in primary_data['secondary_categories']
            )
            
            total_secondary += secondary_count
            total_tertiary += direct_tertiary_count + tertiary_in_secondary
            
            print(f"\n{primary_name}:")
            print(f"  Secondary categories: {secondary_count}")
            print(f"  Direct tertiary categories: {direct_tertiary_count}")
            print(f"  Tertiary in secondary: {tertiary_in_secondary}")
        
        print(f"\nTOTALS:")
        print(f"Primary categories: {total_primary}")
        print(f"Secondary categories: {total_secondary}")
        print(f"Tertiary categories: {total_tertiary}")

def main():
    """Main function to run the scraper"""
    print("Starting Enhanced RockAuto Categories Scraper...")
    
    scraper = RockAutoScraper()
    tools_url = "https://www.rockauto.com/en/tools/"
    
    # Scrape all categories
    categories = scraper.scrape_category_hierarchy(tools_url)
    
    if categories:
        # Print summary
        scraper.print_category_summary(categories)
        
        # Save to file
        scraper.save_categories_to_file(categories)
        
        print("\nScraping completed successfully!")
    else:
        print("Failed to extract categories.")

if __name__ == "__main__":
    main()