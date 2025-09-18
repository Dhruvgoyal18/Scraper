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

def extract_all_tertiary_categories(soup):
    tertiary_categories = []
    
    nav_nodes = soup.find_all('div', class_='ranavnode')
    
    for node in nav_nodes:
        hidden_input = node.find('input', {'id': lambda x: x and x.startswith('jsn[')})
        
        if hidden_input:
            try:
                json_value = hidden_input.get('value', '{}')
                json_value = json_value.replace('&quot;', '"').replace('&amp;', '&')
                node_data = json.loads(json_value)
                
                # Extract all tertiary categories (idepth == 2)
                if node_data.get('idepth') == 2:
                    category_link = node.find('a', class_='navlabellink nvoffset nnormal')
                    
                    if category_link:
                        category_info = {
                            'name': category_link.get_text(strip=True),
                            'href': category_link.get('href', ''),
                            'parent_group': node_data.get('groupname', ''),
                            'subgroup_name': node_data.get('subgroupname', ''),
                            'part_type': node_data.get('parttype', ''),
                            'group_index': node_data.get('groupindex', ''),
                            'tab': node_data.get('tab', '')
                        }
                        
                        tertiary_categories.append(category_info)
                        
            except (json.JSONDecodeError, KeyError, AttributeError) as e:
                print(f"Warning: Could not parse node data - {e}")
                continue
    
    return tertiary_categories


def extract_product_from_container(container):
    """Extract product information from a single listing container"""
    product_info_link = []
    
    try:
        # Extract manufacturer
        # manufacturer_elem = container.find('span', class_='listing-final-manufacturer')
        # if manufacturer_elem:
        #     product_info['manufacturer'] = manufacturer_elem.get_text(strip=True)
        #     print(f"Extracted manufacturer: {product_info['manufacturer']}")
        
        # Extract part number
        # part_number_elem = container.find('span', class_='listing-final-partnumber')
        # if part_number_elem:
        #     product_info['part_number'] = part_number_elem.get_text(strip=True)
        #     print(f"Extracted part number: {product_info['part_number']}")
        
        # Extract product description
        # desc_elem = container.find('span', class_='span-link-underline-remover')
        # if desc_elem:
        #     product_info['description'] = desc_elem.get_text(strip=True)
        #     print(f"Extracted description: {product_info['description']}")
        
        # Extract Info link
        info_link = container.find('a', class_='ra-btn ra-btn-moreinfo')
        if info_link:
            product_info_link.append(info_link.get('href', ''))
            print(f"Extracted info link: {info_link.get('href', '')}")

        # Extract price
        # price_elem = container.find('span', {'id': lambda x: x and x.startswith('dprice[') and x.endswith('][v]')})
        # if price_elem:
        #     product_info['price'] = price_elem.get_text(strip=True)
        #     print(f"Extracted price: {product_info['price']}")
        
        # Extract core charge if available
        # core_elem = container.find('span', {'id': lambda x: x and x.startswith('dcore[') and x.endswith('][v]')})
        # if core_elem:
        #     product_info['core_charge'] = core_elem.get_text(strip=True)
        #     print(f"Extracted core charge: {product_info['core_charge']}")
        
        # Extract total price if available
        # total_elem = container.find('span', {'id': lambda x: x and x.startswith('dtotal[') and x.endswith('][v]')})
        # if total_elem:
        #     product_info['total_price'] = total_elem.get_text(strip=True)
        #     print(f"Extracted total price: {product_info['total_price']}")
        
        # Extract pack size information
    #     pack_elem = container.find('span', class_='pack_size_box')
    #     if pack_elem:
    #         pack_title = pack_elem.get('title', '')
    #         if pack_title:
    #             product_info['pack_info'] = pack_title
        
    #     # Extract product images
    #     product_info['images'] = extract_product_images(container)
        
    #     # Extract hidden data for additional information
    #     hidden_data = extract_hidden_product_data(container)
    #     if hidden_data:
    #         product_info.update(hidden_data)
        
    #     # Extract quantity and cart information
    #     quantity_input = container.find('input', {'id': lambda x: x and x.startswith('raquantity[')})
    #     if quantity_input:
    #         product_info['default_quantity'] = quantity_input.get('value', '1')
        
    #     # Check if product has heart icon (popular item)
    #     heart_icon = container.find('img', class_='listing-heart')
    #     if heart_icon:
    #         product_info['is_popular'] = True
    #         product_info['popularity_note'] = heart_icon.get('title', '')
        
    #     return product_info
        
    except Exception as e:
        print(f"Error processing product container: {e}")
        return None
    return product_info_link


def extract_all_products(soup):
    """Extract all products from the tertiary categories"""
    product_categories = []

    listing_containers = soup.find_all('tbody', class_=lambda x: x and 'listing-inner' in x)
    print(f"Found {len(listing_containers)} product listings.")
    
    for container in listing_containers:
        # try:
        product_info = extract_product_from_container(container)
        #     if product_info:
        #         products.append(product_info)
        # except Exception as e:
        #     print(f"Error extracting product: {e}")
        #     continue
    
    return product_info


def scrape_rockauto_categories():
    """Main function to scrape RockAuto categories"""
    base_url = "https://www.rockauto.com"
    tools_url = "https://www.rockauto.com/en/tools/"
    
    try:
        response = requests.get(tools_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        print("\nExtracting primary categories...")
        primary_categories = extract_primary_categories(soup)
        
        print("Primary Categories Found:")
        for i, category in enumerate(primary_categories, 1):
            print(f"{i}. {category['name']} - {category['href']}")
            break

        all_categories = {}

        for primary_cat in primary_categories[:1]:
            category_name = primary_cat['name']
            category_url = base_url + primary_cat['href'] if not primary_cat['href'].startswith('http') else primary_cat['href']
            
            print(f"\nProcessing primary category: {category_name}")
            print(f"URL: {category_url}")
            
            try:
                cat_response = requests.get(category_url)
                cat_response.raise_for_status()
                cat_soup = BeautifulSoup(cat_response.text, 'html.parser')
                
                secondary_categories = extract_secondary_categories(cat_soup, category_name)
                
                for sub_cat in secondary_categories[:1]:
                    secondary_category_name = sub_cat['name']
                    secondary_category_url = base_url + sub_cat['href'] if not sub_cat['href'].startswith('http') else sub_cat['href']
                    print(f"  Secondary Category: {secondary_category_name} - {secondary_category_url}")

                    try: 
                        sub_cat_response = requests.get(secondary_category_url)
                        sub_cat_response.raise_for_status()
                        sub_cat_soup = BeautifulSoup(sub_cat_response.text, 'html.parser')
                        
                        tertiary_categories = extract_all_tertiary_categories(sub_cat_soup)
                        
                        print(len(tertiary_categories))

                        for tertiary_cat in tertiary_categories:
                            tertiary_category_name = tertiary_cat['name']
                            tertiary_category_url = base_url + tertiary_cat['href'] if not tertiary_cat['href'].startswith('http') else tertiary_cat['href']
                            print(f"Tertiary Category: {tertiary_category_name} - {tertiary_category_url}")

                            products_cat_response = requests.get(tertiary_category_url)
                            products_cat_response.raise_for_status()
                            products_cat_soup = BeautifulSoup(products_cat_response.text, 'html.parser')
                            demo = extract_all_products(products_cat_soup)
                            print(demo)
                            break

                        all_categories[category_name] = {
                            'primary_info': primary_cat,
                            'secondary_categories': secondary_categories,
                            'tertiary_categories': tertiary_categories
                        }

                        print(f"Tertiary Categories found for '{category_name}':")
                        print(all_categories[category_name]) 


                        # if tertiary_categories:
                        #     for k, tertiary_cat in enumerate(tertiary_categories, 1):
                        #         print(f"{k}. {tertiary_cat['name']} - {tertiary_cat['href']}")
                        # else:
                        #     print(f"No tertiary categories found for '{category_name}'.")

                    except requests.RequestException as e:
                        print(f"Error fetching {secondary_category_url}: {e}")
                        continue

            except requests.RequestException as e:
                print(f"Error fetching {category_url}: {e}")
                continue
        
        return all_categories
        
    except requests.RequestException as e:
        print(f"Error fetching main page: {e}")
        return None


# def extract_basic_info(soup):
#     """Extract basic product information like manufacturer, part number, title"""
    
#     header_div = soup.find('div', class_='bdytext hide-for-inline-mobile')
#     if header_div:
#         title_text = header_div.get_text(strip=True)
#         if 'More Information for' in title_text:
#             match = re.search(r'More Information for (.+)', title_text)
#             if match:
#                 full_part = match.group(1).strip()
#                 print(f"Extracted full part: {full_part}")
                
#                 # Try to split manufacturer and part number
#                 parts = full_part.split(' ', 1)
#                 if len(parts) >= 2:
#                     print(f"Extracted manufacturer: {parts[0]}")
#                     print(f"Extracted part number: {parts[1]}")
#                 else:
#                     print("Could not split manufacturer and part number.")
#     return {
#         'manufacturer': parts[0] if len(parts) > 0 else '',
#         'part_number': parts[1] if len(parts) > 1 else ''
#     }


# def scrap_product_website(url):
#     """Scrape product details from a given RockAuto product URL"""
#     try:
#         response = requests.get(url)
#         response.raise_for_status()
#         soup = BeautifulSoup(response.text, 'html.parser')
        
#         # Extract basic info
#         basic_info = extract_basic_info(soup)
#         print(f"Basic Info: {basic_info}")
        
#         # Extract all products
#         products = extract_all_products(soup)
#         print(f"Extracted {len(products)} products.")
        
#     except requests.RequestException as e:
#         print(f"Error fetching product page: {e}")
   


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
    # scrap_product_website("https://www.rockauto.com/en/moreinfo.php?pk=143726&cc=0&pt=11389&jsn=104&optionchoice=0-0-0-1")
    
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