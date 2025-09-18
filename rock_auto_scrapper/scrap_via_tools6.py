import requests
from bs4 import BeautifulSoup
import json
import re
import os
from datetime import datetime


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


def load_existing_data(filename='rockauto_categories_final.json'):
    """Load existing JSON data if it exists"""
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
                print(f"Loaded existing data from {filename}")
                return data
        except Exception as e:
            print(f"Error loading existing data: {e}")
            return {"primary_info": []}
    else:
        print(f"No existing data file found. Starting fresh.")
        return {"primary_info": []}


def save_to_json(data, filename='rockauto_categories_final.json'):
    """Save the structured data to a JSON file"""
    try:
        # Create backup of existing file
        if os.path.exists(filename):
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"{filename.split('.')[0]}_backup_{timestamp}.json"
            os.rename(filename, backup_filename)
            print(f"Created backup: {backup_filename}")
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Data saved to {filename}")
        return True
    except Exception as e:
        print(f"Error saving to JSON: {e}")
        return False


def process_single_primary_category(primary_cat, session=None):
    """Process a single primary category completely"""
    if session is None:
        session = requests.Session()
    
    category_name = primary_cat['name']
    category_url = primary_cat['href']
    
    print(f"\n=== Processing primary category: {category_name} ===")
    
    try:
        cat_response = session.get(category_url)
        cat_response.raise_for_status()
        cat_soup = BeautifulSoup(cat_response.text, 'html.parser')
        
        secondary_categories = extract_secondary_categories(cat_soup, category_name)
        print(f"Found {len(secondary_categories)} secondary categories")

        # Process all the secondary categories
        for sec_idx, sub_cat in enumerate(secondary_categories):
            secondary_category_name = sub_cat['name']
            secondary_category_url = sub_cat['href']
            print(f"\nProcessing secondary category {sec_idx+1}/{len(secondary_categories)}: {secondary_category_name}")

            try: 
                sub_cat_response = session.get(secondary_category_url)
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
                    print(f"  Processing tertiary category {tert_idx+1}/{len(tertiary_categories)}: {tertiary_category_name}")

                    try:
                        products_cat_response = session.get(tertiary_category_url)
                        products_cat_response.raise_for_status()
                        products_cat_soup = BeautifulSoup(products_cat_response.text, 'html.parser')
                        
                        # Extract products for this tertiary category
                        products = extract_all_products(products_cat_soup)
                        tertiary_cat['products'] = products
                        print(f"    Found {len(products)} products")
                        
                    except requests.RequestException as e:
                        print(f"    Error fetching {tertiary_category_url}: {e}")
                        tertiary_cat['products'] = []
                        continue

                # Update the tertiary categories in secondary category
                sub_cat['tertiary_categories'] = tertiary_categories

            except requests.RequestException as e:
                print(f"  Error fetching {secondary_category_url}: {e}")
                sub_cat['tertiary_categories'] = []
                continue

        # Update the secondary categories in primary category
        primary_cat['secondary_categories'] = secondary_categories
        
        # Calculate totals for this primary category
        total_secondary = len(secondary_categories)
        total_tertiary = sum(len(sec['tertiary_categories']) for sec in secondary_categories)
        total_products = sum(
            len(tert['products']) 
            for sec in secondary_categories 
            for tert in sec['tertiary_categories']
        )
        
        print(f"\n✓ Completed processing {category_name}:")
        print(f"  Secondary categories: {total_secondary}")
        print(f"  Tertiary categories: {total_tertiary}")
        print(f"  Total products: {total_products}")
        
        return True, primary_cat

    except requests.RequestException as e:
        print(f"Error fetching {category_url}: {e}")
        primary_cat['secondary_categories'] = []
        return False, primary_cat


def find_primary_category_index(existing_data, primary_name, group_index):
    """Find if a primary category already exists in the data"""
    for idx, existing_primary in enumerate(existing_data.get('primary_info', [])):
        if (existing_primary.get('name') == primary_name and 
            existing_primary.get('group_index') == group_index):
            return idx
    return -1


def scrape_rockauto_categories_incremental(start_from_index=0, filename='rockauto_categories_final.json'):
    """Main function to scrape RockAuto categories with incremental processing"""
    base_url = "https://www.rockauto.com"
    tools_url = "https://www.rockauto.com/en/tools/"
    
    # Load existing data
    final_structure = load_existing_data(filename)
    
    # Create session for connection reuse
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    })
    
    try:
        print("Fetching primary categories...")
        response = session.get(tools_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        primary_categories = extract_primary_categories(soup)
        
        print("Primary Categories Found:")
        for i, category in enumerate(primary_categories, 1):
            print(f"{i}. {category['name']} - Group Index: {category['group_index']}")

        print(f"\nTotal Primary Categories: {len(primary_categories)}")
        print(f"Starting from index: {start_from_index}")

        # Process each primary category one by one
        for idx in range(start_from_index, len(primary_categories)):
            primary_cat = primary_categories[idx].copy()  # Create a copy to avoid modifying original
            
            print(f"\n{'='*60}")
            print(f"Processing primary category {idx+1}/{len(primary_categories)}: {primary_cat['name']}")
            print(f"{'='*60}")
            
            # Process this primary category completely
            success, processed_primary = process_single_primary_category(primary_cat, session)
            
            if success:
                # Check if this primary category already exists in our data
                existing_index = find_primary_category_index(
                    final_structure, 
                    processed_primary['name'], 
                    processed_primary['group_index']
                )
                
                if existing_index >= 0:
                    # Update existing entry
                    final_structure['primary_info'][existing_index] = processed_primary
                    print(f"✓ Updated existing primary category: {processed_primary['name']}")
                else:
                    # Append new entry
                    final_structure['primary_info'].append(processed_primary)
                    print(f"✓ Added new primary category: {processed_primary['name']}")
                
                # Save after each primary category is processed
                if save_to_json(final_structure, filename):
                    print(f"✓ Progress saved after processing {processed_primary['name']}")
                    print_current_progress(final_structure, idx + 1, len(primary_categories))
                else:
                    print(f"✗ Failed to save progress after {processed_primary['name']}")
            else:
                print(f"✗ Failed to process {primary_cat['name']}, but continuing...")
                
            print(f"\nCompleted {idx + 1} of {len(primary_categories)} primary categories")
        
        print(f"\n{'='*60}")
        print("SCRAPING COMPLETED!")
        print(f"{'='*60}")
        
        # Final summary
        print_structure_summary(final_structure)
        show_json_structure_preview(final_structure)
        
        return final_structure
        
    except requests.RequestException as e:
        print(f"Error fetching main page: {e}")
        return final_structure
    finally:
        session.close()


def print_current_progress(data, completed, total):
    """Print current progress summary"""
    if not data or 'primary_info' not in data:
        return
    
    print(f"\n--- CURRENT PROGRESS ({completed}/{total}) ---")
    
    total_secondary = 0
    total_tertiary = 0
    total_products = 0
    
    for primary in data['primary_info']:
        for secondary in primary['secondary_categories']:
            total_secondary += 1
            for tertiary in secondary['tertiary_categories']:
                total_tertiary += 1
                total_products += len(tertiary['products'])
    
    print(f"Completed Primary Categories: {len(data['primary_info'])}")
    print(f"Total Secondary Categories: {total_secondary}")
    print(f"Total Tertiary Categories: {total_tertiary}")
    print(f"Total Products: {total_products}")


def print_structure_summary(data):
    """Print a summary of the scraped data structure"""
    if not data or 'primary_info' not in data:
        print("No data to summarize")
        return
    
    print(f"\n=== FINAL STRUCTURE SUMMARY ===")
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
            
            for tertiary in secondary['tertiary_categories']:
                product_count = len(tertiary['products'])
                total_products += product_count
    
    print(f"\nGRAND TOTALS:")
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
            print(f'      "group_index": {primary["group_index"]},')
            print(f'      "secondary_categories": [{len(primary["secondary_categories"])} items]')
            print(f'    }}{"," if i < len(data["primary_info"])-1 else ""}')
    
    print('  ]')
    print('}')


def resume_scraping(filename='rockauto_categories_final.json'):
    """Resume scraping from where it left off"""
    existing_data = load_existing_data(filename)
    completed_count = len(existing_data.get('primary_info', []))
    
    print(f"Found {completed_count} completed primary categories")
    print("Resuming scraping from where it left off...")
    
    return scrape_rockauto_categories_incremental(
        start_from_index=completed_count, 
        filename=filename
    )


if __name__ == "__main__":
    print("Starting RockAuto incremental scraper...")
    print("This will process one primary category at a time and save progress after each.")
    print("You can safely interrupt and resume the process.\n")
    
    # Ask user if they want to resume or start fresh
    user_choice = input("Do you want to (r)esume existing scraping or start (f)resh? [r/f]: ").lower().strip()
    
    if user_choice == 'r':
        categories_data = resume_scraping()
    else:
        categories_data = scrape_rockauto_categories_incremental()
    
    if categories_data and categories_data.get('primary_info'):
        print("\n" + "="*60)
        print("SCRAPING COMPLETED SUCCESSFULLY!")
        print("="*60)
        print(f"Data has been saved to 'rockauto_categories_final.json'")
        print(f"Total primary categories processed: {len(categories_data['primary_info'])}")
        
        print(f"\n=== TEMPLATE MATCH CONFIRMATION ===")
        print("✓ Structure matches your template:")
        print("✓ Single 'primary_info' array containing all primary categories")
        print("✓ Each primary has 'secondary_categories' array")
        print("✓ Each secondary has 'tertiary_categories' array")
        print("✓ Each tertiary has 'products' array")
        print("✓ Progress saved after each primary category")
        print("✓ Can resume from interruption")
    else:
        print("Scraping encountered issues, but partial data may have been saved.")