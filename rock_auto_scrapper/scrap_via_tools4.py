import requests
from bs4 import BeautifulSoup
import json
import re


def extract_primary_categories(soup):
    """Extract primary categories (top-level categories)"""
    primary_categories = []
    nav_nodes = soup.find_all('div', class_='ranavnode')
    
    for node in nav_nodes:
        hidden_input = node.find('input', {'id': lambda x: x and x.startswith('jsn[')})
        if hidden_input:
            try:
                node_data = json.loads(hidden_input.get('value', '{}'))
                if node_data.get('idepth') == 0:
                    category_link = node.find('a', class_='navlabellink nvoffset nnormal')
                    if category_link:
                        primary_categories.append({
                            'name': category_link.get_text(strip=True),
                            'href': 'https://www.rockauto.com' + category_link.get('href', ''),
                            'group_index': node_data.get('groupindex')
                        })
            except json.JSONDecodeError:
                continue
    
    return primary_categories


def extract_secondary_categories(soup, parent_category_name):
    """Extract secondary categories (subcategories) for a given parent"""
    secondary_categories = []
    nav_nodes = soup.find_all('div', class_='ranavnode')
    secondary_id = 1
    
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
                            'id': str(secondary_id),
                            'name': category_link.get_text(strip=True),
                            'href': 'https://www.rockauto.com' + category_link.get('href', ''),
                            'parent_group': node_data.get('groupname'),
                            'subgroup_name': node_data.get('subgroupname'),
                            'tertiary_categories': []
                        })
                        secondary_id += 1
            except json.JSONDecodeError:
                continue
    
    return secondary_categories


def extract_tertiary_categories_for_secondary(soup, secondary_category_name):
    """Extract tertiary categories for a specific secondary category"""
    tertiary_categories = []
    nav_nodes = soup.find_all('div', class_='ranavnode')
    tertiary_id = 1
    
    for node in nav_nodes:
        hidden_input = node.find('input', {'id': lambda x: x and x.startswith('jsn[')})
        
        if hidden_input:
            try:
                json_value = hidden_input.get('value', '{}')
                json_value = json_value.replace('&quot;', '"').replace('&amp;', '&')
                node_data = json.loads(json_value)
                
                # Extract tertiary categories that belong to this secondary category
                if (node_data.get('idepth') == 2 and 
                    node_data.get('subgroupname', '').lower() == secondary_category_name.lower()):
                    
                    category_link = node.find('a', class_='navlabellink nvoffset nnormal')
                    
                    if category_link:
                        category_info = {
                            'id': str(tertiary_id),
                            'name': category_link.get_text(strip=True),
                            'href': 'https://www.rockauto.com' + category_link.get('href', ''),
                            'parent_group': node_data.get('groupname', ''),
                            'subgroup_name': node_data.get('subgroupname', ''),
                            'part_type': node_data.get('parttype', ''),
                            'group_index': node_data.get('groupindex', ''),
                            'products': []
                        }
                        
                        tertiary_categories.append(category_info)
                        tertiary_id += 1
                        
            except (json.JSONDecodeError, KeyError, AttributeError) as e:
                print(f"Warning: Could not parse node data - {e}")
                continue
    
    return tertiary_categories


def extract_product_from_container(container):
    """Extract product information from a single listing container"""
    products = []
    
    try:
        # Extract product info link
        info_link = container.find('a', class_='ra-btn ra-btn-moreinfo')
        if info_link:
            product_url = info_link.get('href', '')
            
            # Try to extract additional product details
            product_info = {
                'id': len(products) + 1,
                'info_url': product_url,
            }
            
            # Try to extract product name/description if available
            try:
                # Look for product name in various possible locations
                name_element = container.find('td', class_='ra-desc-cell')
                if name_element:
                    product_info['name'] = name_element.get_text(strip=True)
                
                # Look for price information
                price_element = container.find('span', class_='ra-price')
                if price_element:
                    product_info['price'] = price_element.get_text(strip=True)
                    
            except Exception:
                pass  # If we can't extract additional details, just keep the URL
            
            products.append(product_info)
        
    except Exception as e:
        print(f"Error processing product container: {e}")
        return []
    
    return products


def extract_all_products(soup):
    """Extract all products from the tertiary categories"""
    all_products = []
    product_id = 1

    listing_containers = soup.find_all('tbody', class_=lambda x: x and 'listing-inner' in x)
    print(f"Found {len(listing_containers)} product listings.")
    
    for container in listing_containers:
        products = extract_product_from_container(container)
        for product in products:
            product['id'] = str(product_id)
            all_products.append(product)
            product_id += 1
    
    return all_products


def save_to_json(data, filename='rockauto_categories_structured.json'):
    """Save the structured data to a JSON file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Data saved to {filename}")
    except Exception as e:
        print(f"Error saving to JSON: {e}")


def create_category_structure(primary_info, secondary_categories):
    """Create the desired category structure format"""
    return {
        "primary_info": primary_info,
        "secondary_categories": secondary_categories
    }


def scrape_rockauto_categories():
    """Main function to scrape RockAuto categories with proper hierarchical structure"""
    base_url = "https://www.rockauto.com"
    tools_url = "https://www.rockauto.com/en/tools/"
    
    try:
        response = requests.get(tools_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        # Extract primary categories
        primary_categories = extract_primary_categories(soup)
        
        print("Primary Categories Found:")
        for i, category in enumerate(primary_categories, 1):
            print(f"{i}. {category['name']} - {category['href']}")

        # Structure to hold all organized data
        all_categories_data = []

        # Process each primary category (limiting to first 3 for demo)
        for primary_cat in primary_categories[:3]:
            category_name = primary_cat['name']
            category_url = primary_cat['href']
            
            print(f"\n=== Processing primary category: {category_name} ===")
            
            try:
                cat_response = requests.get(category_url)
                cat_response.raise_for_status()
                cat_soup = BeautifulSoup(cat_response.text, 'html.parser')
                
                # Get secondary categories for this primary category
                secondary_categories = extract_secondary_categories(cat_soup, category_name)
                print(f"Found {len(secondary_categories)} secondary categories")
                
                # Process each secondary category (limiting to first 2 for demo)
                for sub_cat in secondary_categories[:2]:
                    secondary_category_name = sub_cat['name']
                    secondary_category_url = sub_cat['href']
                    print(f"\n--- Processing secondary category: {secondary_category_name} ---")

                    try: 
                        sub_cat_response = requests.get(secondary_category_url)
                        sub_cat_response.raise_for_status()
                        sub_cat_soup = BeautifulSoup(sub_cat_response.text, 'html.parser')
                        
                        # Get tertiary categories for this secondary category
                        tertiary_categories = extract_tertiary_categories_for_secondary(
                            sub_cat_soup, secondary_category_name
                        )
                        print(f"Found {len(tertiary_categories)} tertiary categories")

                        # Process each tertiary category to get products
                        for tertiary_cat in tertiary_categories:
                            tertiary_category_name = tertiary_cat['name']
                            tertiary_category_url = tertiary_cat['href']
                            print(f"Processing tertiary category: {tertiary_category_name}")

                            try:
                                products_cat_response = requests.get(tertiary_category_url)
                                products_cat_response.raise_for_status()
                                products_cat_soup = BeautifulSoup(products_cat_response.text, 'html.parser')
                                
                                # Extract products for this tertiary category
                                products = extract_all_products(products_cat_soup)
                                tertiary_cat['products'] = products
                                print(f"Found {len(products)} products")
                                
                            except requests.RequestException as e:
                                print(f"Error fetching {tertiary_category_url}: {e}")
                                continue

                        # Add tertiary categories to the secondary category
                        sub_cat['tertiary_categories'] = tertiary_categories

                    except requests.RequestException as e:
                        print(f"Error fetching {secondary_category_url}: {e}")
                        continue

                # Create the structured format for this primary category
                category_structure = create_category_structure(primary_cat, secondary_categories)
                all_categories_data.append(category_structure)

            except requests.RequestException as e:
                print(f"Error fetching {category_url}: {e}")
                continue
        
        # Save to JSON file
        save_to_json(all_categories_data)
        
        # Print a sample of the structure
        print("\n=== Sample of organized structure ===")
        if all_categories_data:
            sample_category = all_categories_data[0]
            print(f"Primary: {sample_category['primary_info']['name']}")
            
            if sample_category['secondary_categories']:
                sample_secondary = sample_category['secondary_categories'][0]
                print(f"  Secondary (ID: {sample_secondary['id']}): {sample_secondary['name']}")
                
                if sample_secondary['tertiary_categories']:
                    sample_tertiary = sample_secondary['tertiary_categories'][0]
                    print(f"    Tertiary (ID: {sample_tertiary['id']}): {sample_tertiary['name']}")
                    print(f"      Products: {len(sample_tertiary['products'])}")
                    
                    if sample_tertiary['products']:
                        sample_product = sample_tertiary['products'][0]
                        print(f"        Product (ID: {sample_product['id']}): {sample_product.get('name', 'N/A')}")
        
        return all_categories_data
        
    except requests.RequestException as e:
        print(f"Error fetching main page: {e}")
        return None


def print_structure_summary(data):
    """Print a summary of the scraped data structure"""
    if not data:
        print("No data to summarize")
        return
    
    print(f"\n=== STRUCTURE SUMMARY ===")
    print(f"Total Primary Categories Processed: {len(data)}")
    
    total_secondary = 0
    total_tertiary = 0
    total_products = 0
    
    for category_data in data:
        secondary_count = len(category_data['secondary_categories'])
        total_secondary += secondary_count
        
        for secondary in category_data['secondary_categories']:
            tertiary_count = len(secondary['tertiary_categories'])
            total_tertiary += tertiary_count
            
            for tertiary in secondary['tertiary_categories']:
                product_count = len(tertiary['products'])
                total_products += product_count
    
    print(f"Total Secondary Categories: {total_secondary}")
    print(f"Total Tertiary Categories: {total_tertiary}")
    print(f"Total Products: {total_products}")


def traverse_example(data):
    """Example function showing how to traverse the data structure"""
    print(f"\n=== TRAVERSAL EXAMPLE ===")
    
    if not data:
        return
    
    # Example: Find all products in "Hat" category
    for category_data in data:
        primary_name = category_data['primary_info']['name']
        
        for secondary in category_data['secondary_categories']:
            secondary_name = secondary['name']
            secondary_id = secondary['id']
            
            for tertiary in secondary['tertiary_categories']:
                tertiary_name = tertiary['name']
                tertiary_id = tertiary['id']
                
                if tertiary_name.lower() == 'hat':
                    print(f"Found Hat category:")
                    print(f"  Primary: {primary_name}")
                    print(f"  Secondary: {secondary_name} (ID: {secondary_id})")
                    print(f"  Tertiary: {tertiary_name} (ID: {tertiary_id})")
                    print(f"  Products count: {len(tertiary['products'])}")
                    
                    # Show first product as example
                    if tertiary['products']:
                        first_product = tertiary['products'][0]
                        print(f"  First product (ID: {first_product['id']}): {first_product.get('name', 'N/A')}")
                        print(f"  Product URL: {first_product['info_url']}")


if __name__ == "__main__":
    print("Starting RockAuto scraper...")
    categories_data = scrape_rockauto_categories()
    
    if categories_data:
        print_structure_summary(categories_data)
        traverse_example(categories_data)
        print("\nScraping completed successfully!")
        print("Data has been saved to 'rockauto_categories_structured.json'")
        print("\nEach category now has proper IDs for easy traversal!")
    else:
        print("Scraping failed!")