import requests
from bs4 import BeautifulSoup
import json

def extract_primary_categories(soup):
    """Extract primary categories (top-level categories)"""
    primary_categories = []
    nav_nodes = soup.find_all('div', class_='ranavnode')
    
    for node in nav_nodes:
        hidden_input = node.find('input', {'id': lambda x: x and x.startswith('jsn[')})
        if hidden_input:
            try:
                node_data = json.loads(hidden_input.get('value', '{}'))
                # print(f"Processing node data: {node_data}")
                if node_data.get('idepth') == 0:
                    category_link = node.find('a', class_='navlabellink nvoffset nnormal')
                    if category_link:
                        primary_categories.append({
                            'name': category_link.get_text(strip=True),
                            'href': category_link.get('href', ''),
                            'group_index': node_data.get('groupindex')
                        })
            except json.JSONDecodeError:
                continue
    
    return primary_categories

def extract_secondary_categories(soup, parent_category_name):
    """Extract secondary categories (subcategories) for a given parent"""
    secondary_categories = []
    nav_nodes = soup.find_all('div', class_='ranavnode')
    
    for node in nav_nodes:
        hidden_input = node.find('input', {'id': lambda x: x and x.startswith('jsn[')})
        if hidden_input:
            try:
                node_data = json.loads(hidden_input.get('value', '{}'))
                if (node_data.get('idepth') == 1 and 
                    node_data.get('groupname', '').lower() == parent_category_name.lower()):
                    
                    category_link = node.find('a', class_='navlabellink nvoffset nnormal')
                    if category_link:
                        secondary_categories.append({
                            'name': category_link.get_text(strip=True),
                            'href': category_link.get('href', ''),
                            'parent_group': node_data.get('groupname'),
                            'subgroup_name': node_data.get('subgroupname')
                        })
            except json.JSONDecodeError:
                continue
    
    return secondary_categories

def extract_tertiary_categories(soup, parent_category_name):
    """Extract tertiary categories (sub-subcategories) for a given parent"""
    tertiary_categories = []
    nav_nodes = soup.find_all('div', class_='ranavnode')
    for node in nav_nodes:
        hidden_input = node.find('input', {'id': lambda x: x and x.startswith('jsn[')})
        if hidden_input:
            try:
                node_data = json.loads(hidden_input.get('value', '{}'))
                print(f"Processing node data for tertiary categories: {node_data}")
                if (node_data.get('idepth') == 2 and 
                    node_data.get('groupname', '').lower() == parent_category_name.lower()):
                    
                    category_link = node.find('a', class_='navlabellink nvoffset nnormal')
                    if category_link:
                        tertiary_categories.append({
                            'name': category_link.get_text(strip=True),
                            'href': category_link.get('href', ''),
                            'parent_group': node_data.get('groupname'),
                            'subgroup_name': node_data.get('subgroupname')
                        })
            except json.JSONDecodeError:
                continue
    return tertiary_categories


def scrape_rockauto_categories():
    """Main function to scrape RockAuto categories"""
    base_url = "https://www.rockauto.com"
    tools_url = "https://www.rockauto.com/en/tools/"
    
    try:
        print("Fetching main tools page...")
        response = requests.get(tools_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        print("\nExtracting primary categories...")
        primary_categories = extract_primary_categories(soup)
        
        print("Primary Categories Found:")
        for i, category in enumerate(primary_categories, 1):
            print(f"{i}. {category['name']} - {category['href']}")
        
        all_categories = {}
        
        for primary_cat in primary_categories:
            category_name = primary_cat['name']
            category_url = base_url + primary_cat['href'] if not primary_cat['href'].startswith('http') else primary_cat['href']
            
            print(f"\nProcessing primary category: {category_name}")
            print(f"URL: {category_url}")
            
            try:
                cat_response = requests.get(category_url)
                cat_response.raise_for_status()
                cat_soup = BeautifulSoup(cat_response.text, 'html.parser')
                
                # Extract secondary categories for this primary category
                secondary_categories = extract_secondary_categories(cat_soup, category_name)
                
                all_categories[category_name] = {
                    'primary_info': primary_cat,
                    'secondary_categories': secondary_categories
                }
                
                print(f"Secondary categories found for '{category_name}':")
                if secondary_categories:
                    for j, sub_cat in enumerate(secondary_categories, 1):
                        print(f"  {j}. {sub_cat['name']} - {sub_cat['href']}")
                else:
                    print("  No secondary categories found.")
                
            except requests.RequestException as e:
                print(f"Error fetching {category_url}: {e}")
                continue
        
        return all_categories
        
    except requests.RequestException as e:
        print(f"Error fetching main page: {e}")
        return None

# def save_categories_to_file(categories, filename='rockauto_categories.json'):
#     """Save extracted categories to a JSON file"""
#     try:
#         with open(filename, 'w', encoding='utf-8') as f:
#             json.dump(categories, f, indent=2, ensure_ascii=False)
#         print(f"\nCategories saved to {filename}")
#     except Exception as e:
#         print(f"Error saving to file: {e}")

# Alternative approach using CSS selectors and DOM structure
# def extract_categories_alternative(soup):
#     """Alternative method using DOM structure analysis"""
#     categories = {}
    
#     # Find all navigation outer containers
#     nav_containers = soup.find_all('div', class_='ranavouter')
    
#     for container in nav_containers:
#         # Get the parent nav node
#         parent_nav = container.find_parent('div', id=lambda x: x and x.startswith('nav['))
#         if not parent_nav:
#             continue
            
#         # Check if this is a primary category (no parent nav with higher level)
#         grandparent_nav = parent_nav.find_parent('div', class_='nchildren')
#         is_primary = grandparent_nav is None or 'ra-hide' not in grandparent_nav.get('class', [])
        
#         # Extract category info
#         link = container.find('a', class_='navlabellink nvoffset nnormal')
#         if link:
#             category_name = link.get_text(strip=True)
#             category_href = link.get('href', '')
            
#             if is_primary:
#                 categories[category_name] = {
#                     'type': 'primary',
#                     'href': category_href,
#                     'subcategories': []
#                 }
#             else:
#                 # This is a secondary category, find its parent
#                 parent_container = grandparent_nav.find_parent('div', class_='ranavouter')
#                 if parent_container:
#                     parent_link = parent_container.find('a', class_='navlabellink nvoffset nnormal')
#                     if parent_link:
#                         parent_name = parent_link.get_text(strip=True)
#                         if parent_name in categories:
#                             categories[parent_name]['subcategories'].append({
#                                 'name': category_name,
#                                 'href': category_href
#                             })
    
#     return categories

if __name__ == "__main__":
    # Run the scraper
    print("Starting RockAuto Categories Scraper...")
    categories = scrape_rockauto_categories()
    
    # if categories:
    #     # Save to file
    #     save_categories_to_file(categories)
        
    #     # Print summary
    #     print(f"\nSummary:")
    #     print(f"Total primary categories: {len(categories)}")
    #     total_secondary = sum(len(cat['secondary_categories']) for cat in categories.values())
    #     # print(f"Total secondary categories: {total_secondary}")
    # else:
    #     print("Failed to extract categories.")