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
                            'href': 'https://www.rockauto.com' + category_link.get('href', ''),
                            'parent_group': node_data.get('groupname', ''),
                            'subgroup_name': node_data.get('subgroupname', ''),
                            'part_type': node_data.get('parttype', ''),
                            'group_index': node_data.get('groupindex', ''),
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
        info_link = container.find('a', class_='ra-btn ra-btn-moreinfo')
        if info_link:
            product_info_link.append(info_link.get('href', ''))
            # print(f"Extracted info link: {info_link.get('href', '')}")
        
    except Exception as e:
        print(f"Error processing product container: {e}")
        return None
    return product_info_link


def extract_all_products(soup):
    """Extract all products from the tertiary categories"""
    product_info = []

    listing_containers = soup.find_all('tbody', class_=lambda x: x and 'listing-inner' in x)
    print(f"Found {len(listing_containers)} product listings.")
    
    for container in listing_containers:
        temp = extract_product_from_container(container)
        if temp:
            product_info.extend(temp)
            # print(f"Product info extracted: {product_info}")
            #     if product_info:
            #         products.append(product_info)
            # except Exception as e:
            #     print(f"Error extracting product: {e}")
        #     continue
    # print(f"Product info: {product_info}")
    return product_info


def scrape_rockauto_categories():
    """Main function to scrape RockAuto categories"""
    base_url = "https://www.rockauto.com"
    tools_url = "https://www.rockauto.com/en/tools/"
    
    try:
        response = requests.get(tools_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        # print("\nExtracting primary categories...")
        primary_categories = extract_primary_categories(soup)
        
        print("Primary Categories Found:")
        for i, category in enumerate(primary_categories, 1):
            print(f"{i}. {category['name']} - {category['href']}")
            # break

        all_categories = {}

        for primary_cat in primary_categories[:5]:
            category_name = primary_cat['name']
            category_url = base_url + primary_cat['href'] if not primary_cat['href'].startswith('http') else primary_cat['href']
            
            # print(f"\nProcessing primary category: {category_name}")
            # print(f"URL: {category_url}")
            
            try:
                cat_response = requests.get(category_url)
                cat_response.raise_for_status()
                cat_soup = BeautifulSoup(cat_response.text, 'html.parser')
                
                secondary_categories = extract_secondary_categories(cat_soup, category_name)
                
                for sub_cat in secondary_categories[:1]:
                    secondary_category_name = sub_cat['name']
                    secondary_category_url = base_url + sub_cat['href'] if not sub_cat['href'].startswith('http') else sub_cat['href']
                    print(f"Secondary Category: {secondary_category_name} - {secondary_category_url}")

                    try: 
                        sub_cat_response = requests.get(secondary_category_url)
                        sub_cat_response.raise_for_status()
                        sub_cat_soup = BeautifulSoup(sub_cat_response.text, 'html.parser')
                        
                        tertiary_categories = extract_all_tertiary_categories(sub_cat_soup)

                        for tertiary_cat in tertiary_categories:
                            tertiary_category_name = tertiary_cat['name']
                            tertiary_category_url = base_url + tertiary_cat['href'] if not tertiary_cat['href'].startswith('http') else tertiary_cat['href']
                            # print(f"Tertiary Category: {tertiary_category_name} - {tertiary_category_url}")

                            products_cat_response = requests.get(tertiary_category_url)
                            products_cat_response.raise_for_status()
                            products_cat_soup = BeautifulSoup(products_cat_response.text, 'html.parser')
                            demo = extract_all_products(products_cat_soup)
                            print(demo)
                            # break

                        all_categories[category_name] = {
                            'primary_info': primary_cat,
                            'secondary_categories': secondary_categories,
                            'tertiary_categories': tertiary_categories
                        }

                        print(all_categories[category_name]) 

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

if __name__ == "__main__":
    categories = scrape_rockauto_categories()