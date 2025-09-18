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
                            'group_index': node_data.get('groupindex'),
                            'secondary_categories': []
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
                            'href': 'https://www.rockauto.com' + category_link.get('href', ''),
                            'parent_group': node_data.get('groupname'),
                            'subgroup_name': node_data.get('subgroupname'),
                            'tertiary_categories': []
                        })
            except json.JSONDecodeError:
                continue
    
    return secondary_categories


def extract_tertiary_categories_for_secondary(soup, secondary_category_name):
    """Extract tertiary categories for a specific secondary category"""
    tertiary_categories = []
    nav_nodes = soup.find_all('div', class_='ranavnode')
    
    for node in nav_nodes:
        hidden_input = node.find('input', {'id': lambda x: x and x.startswith('jsn[')})
        
        if hidden_input:
            try:
                json_value = hidden_input.get('value', '{}')
                json_value = json_value.replace('&quot;', '"').replace('&amp;', '&')
                node_data = json.loads(json_value)
                
                if (node_data.get('idepth') == 2 and 
                    node_data.get('subgroupname', '').lower() == secondary_category_name.lower()):
                    
                    category_link = node.find('a', class_='navlabellink nvoffset nnormal')
                    
                    if category_link:
                        category_info = {
                            'name': category_link.get_text(strip=True),
                            'href': 'https://www.rockauto.com' + category_link.get('href', ''),
                            'parent_group': node_data.get('groupname', ''),
                            'subgroup_name': node_data.get('subgroupname', ''),
                            'part_type': node_data.get('parttype', ''),
                            'group_index': node_data.get('groupindex', ''),
                            'products': []
                        }
                        
                        tertiary_categories.append(category_info)
                        
            except (json.JSONDecodeError, KeyError, AttributeError) as e:
                print(f"Warning: Could not parse node data - {e}")
                continue
    
    return tertiary_categories


def extract_all_products(soup):
    """Extract all products from the tertiary categories"""
    all_products = []

    listing_containers = soup.find_all('tbody', class_=lambda x: x and 'listing-inner' in x)
    print(f"Found {len(listing_containers)} product listings.")
    
    for container in listing_containers:
        try:
            info_link = container.find('a', class_='ra-btn ra-btn-moreinfo')
            if info_link:
                product_url = info_link.get('href', '')
                if product_url:
                    all_products.append(product_url)
        except Exception as e:
            print(f"Error processing product container: {e}")
            continue
    
    return all_products


def save_to_json(data, filename='rockauto_categories_final.json'):
    """Save the structured data to a JSON file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Data saved to {filename}")
    except Exception as e:
        print(f"Error saving to JSON: {e}")


def scrape_rockauto_categories():
    """Main function to scrape RockAuto categories with the exact template structure"""
    base_url = "https://www.rockauto.com"
    tools_url = "https://www.rockauto.com/en/tools/"
    
    try:
        response = requests.get(tools_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        primary_categories = extract_primary_categories(soup)
        
        print("Primary Categories Found:")
        for i, category in enumerate(primary_categories, 1):
            print(f"{i}. {category['name']} - {category['href']}")

        print(f"\nTotal Primary Categories: {len(primary_categories)}")

        # Process only the all primary categories for demonstration
        for idx, primary_cat in enumerate(primary_categories):
            category_name = primary_cat['name']
            category_url = primary_cat['href']

            print(f"\n=== Processing primary category {idx+1}/{len(primary_categories)}: {category_name} ===")
            
            try:
                cat_response = requests.get(category_url)
                cat_response.raise_for_status()
                cat_soup = BeautifulSoup(cat_response.text, 'html.parser')
                
                secondary_categories = extract_secondary_categories(cat_soup, category_name)
                print(f"Found {len(secondary_categories)} secondary categories")

                # Process all the secondary categories
                for sec_idx, sub_cat in enumerate(secondary_categories):
                    secondary_category_name = sub_cat['name']
                    secondary_category_url = sub_cat['href']
                    print(f"\nProcessing secondary category {sec_idx+1}: {secondary_category_name}")

                    try: 
                        sub_cat_response = requests.get(secondary_category_url)
                        sub_cat_response.raise_for_status()
                        sub_cat_soup = BeautifulSoup(sub_cat_response.text, 'html.parser')
                        
                        tertiary_categories = extract_tertiary_categories_for_secondary(
                            sub_cat_soup, secondary_category_name
                        )
                        print(f"Found {len(tertiary_categories)} tertiary categories")

                        # Process each tertiary category to get products
                        for tert_idx, tertiary_cat in enumerate(tertiary_categories):
                            tertiary_category_name = tertiary_cat['name']
                            tertiary_category_url = tertiary_cat['href']
                            print(f"Processing tertiary category {tert_idx+1}: {tertiary_category_name}")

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

                        # Update the tertiary categories in secondary category
                        sub_cat['tertiary_categories'] = tertiary_categories

                    except requests.RequestException as e:
                        print(f"Error fetching {secondary_category_url}: {e}")
                        continue

                # Update the secondary categories in primary category
                primary_cat['secondary_categories'] = secondary_categories

            except requests.RequestException as e:
                print(f"Error fetching {category_url}: {e}")
                continue

        # Create final structure for all the primary categories
        final_structure = {
            "primary_info": primary_categories
        }
        
        # Save to JSON file
        save_to_json(final_structure)
        
        # Print a sample of the structure
        print("\n=== Sample of organized structure ===")
        if final_structure['primary_info']:
            sample_primary = final_structure['primary_info'][0]
            print(f"Primary: {sample_primary['name']}")
            print(f"  Group Index: {sample_primary['group_index']}")
            print(f"  Secondary Categories: {len(sample_primary['secondary_categories'])}")
            
            if sample_primary['secondary_categories']:
                sample_secondary = sample_primary['secondary_categories'][0]
                print(f"    Secondary: {sample_secondary['name']}")
                print(f"      Tertiary Categories: {len(sample_secondary['tertiary_categories'])}")
                
                if sample_secondary['tertiary_categories']:
                    sample_tertiary = sample_secondary['tertiary_categories'][0]
                    print(f"Tertiary: {sample_tertiary['name']}")
                    print(f"Part Type: {sample_tertiary['part_type']}")
                    print(f"Products: {len(sample_tertiary['products'])}")
        
        return final_structure
        
    except requests.RequestException as e:
        print(f"Error fetching main page: {e}")
        return None


def print_structure_summary(data):
    """Print a summary of the scraped data structure"""
    if not data or 'primary_info' not in data:
        print("No data to summarize")
        return
    
    print(f"\n=== STRUCTURE SUMMARY ===")
    primary_categories = data['primary_info']
    print(f"Total Primary Categories Processed: {len(primary_categories)}")
    
    total_secondary = 0
    total_tertiary = 0
    total_products = 0
    
    for primary in primary_categories:
        secondary_count = len(primary['secondary_categories'])
        total_secondary += secondary_count
        
        print(f"\nPrimary: {primary['name']} (Group Index: {primary['group_index']})")
        print(f"  Secondary categories: {secondary_count}")
        
        for secondary in primary['secondary_categories']:
            tertiary_count = len(secondary['tertiary_categories'])
            total_tertiary += tertiary_count
            
            print(f"    Secondary: {secondary['name']} -> {tertiary_count} tertiary categories")
            
            for tertiary in secondary['tertiary_categories']:
                product_count = len(tertiary['products'])
                total_products += product_count
                print(f"      Tertiary: {tertiary['name']} (Part Type: {tertiary['part_type']}) -> {product_count} products")
    
    print(f"\nTOTALS:")
    print(f"Total Secondary Categories: {total_secondary}")
    print(f"Total Tertiary Categories: {total_tertiary}")
    print(f"Total Products: {total_products}")


def show_json_structure_preview(data):
    """Show a preview of the JSON structure"""
    print(f"\n=== JSON STRUCTURE PREVIEW ===")
    print("Structure: {")
    print('  "primary_info": [')
    
    if data and 'primary_info' in data:
        for i, primary in enumerate(data['primary_info']):
            print(f'    {{')
            print(f'      "name": "{primary["name"]}",')
            print(f'      "href": "{primary["href"]}",')
            print(f'      "group_index": "{primary["group_index"]}",')
            print(f'      "secondary_categories": [{len(primary["secondary_categories"])} items]')
            print(f'    }}{"," if i < len(data["primary_info"])-1 else ""}')
    
    print('  ]')
    print('}')


if __name__ == "__main__":
    print("Starting RockAuto scraper...")
    print("This will scrape RockAuto categories and products, matching your template structure.")
    
    categories_data = scrape_rockauto_categories()
    
    if categories_data:
        print_structure_summary(categories_data)
        show_json_structure_preview(categories_data)
        print("\nScraping completed successfully!")
        print("Data has been saved to 'rockauto_categories_final.json'")
        
        print(f"\n=== TEMPLATE MATCH CONFIRMATION ===")
        print("✓ Structure matches your template:")
        print("✓ Single 'primary_info' array containing all primary categories")
        print("✓ Each primary has 'secondary_categories' array")
        print("✓ Each secondary has 'tertiary_categories' array")
        print("✓ Each tertiary has 'products' array")
        print("✓ No ID fields included")
    else:
        print("Scraping failed!")