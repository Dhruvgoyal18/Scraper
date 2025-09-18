import requests
from bs4 import BeautifulSoup
import json
import time
import re
from typing import Dict, List, Optional
from urllib.parse import urljoin, urlparse, parse_qs

class RockAutoScraperPartCatalog:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
    
    def brand_names(self) -> Dict[str, Dict[str, str]]:
        """Fetches the list of brand names and their URLs from the Rock Auto catalog."""
        response = self.session.get(f"{self.base_url}/en/catalog")
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        brand_links = soup.find_all('a', class_='navlabellink')
        
        brands = {}
        for link in brand_links:
            brand_name = link.get_text().strip()
            href = link.get('href')
            if brand_name and href: 
                brands[brand_name] = {
                    'name': brand_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return brands

    def get_brand_subcategories(self, brand_url: str, brand_name: str) -> Dict[str, Dict[str, str]]:
        """Fetches subcategories (like years) for a specific brand using the actual URL."""
        full_url = f"{self.base_url}{brand_url}" if brand_url.startswith('/') else brand_url
        response = self.session.get(full_url)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        subcategory_links = soup.find_all('a', class_='navlabellink')
        
        subcategories = {}
        for link in subcategory_links:
            subcategory_name = link.get_text().strip()
            href = link.get('href')
            # Filter out the brand name itself and only include years (numeric values)
            if subcategory_name and subcategory_name != brand_name and subcategory_name.isdigit() and href:
                subcategories[subcategory_name] = {
                    'name': subcategory_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return subcategories

    def get_year_models(self, year_url: str, brand_name: str, year: str) -> Dict[str, Dict[str, str]]:
        """Fetches model IDs for a specific year using the actual URL."""
        full_url = f"{self.base_url}{year_url}" if year_url.startswith('/') else year_url
        response = self.session.get(full_url)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        model_links = soup.find_all('a', class_='navlabellink')
        
        models = {}
        for link in model_links:
            model_name = link.get_text().strip()
            href = link.get('href')
            # Filter out brand name and year, get all model IDs (both numeric and text)
            if (model_name and 
                model_name != brand_name and 
                model_name != year and 
                href):
                models[model_name] = {
                    'name': model_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return models

    def get_model_submodels(self, model_url: str, brand_name: str, year: str, model: str) -> Dict[str, Dict[str, str]]:
        """Fetches sub-models (like engine specifications) for a specific model using the actual URL."""
        full_url = f"{self.base_url}{model_url}" if model_url.startswith('/') else model_url
        response = self.session.get(full_url)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        submodel_links = soup.find_all('a', class_='navlabellink')
        
        submodels = {}
        for link in submodel_links:
            submodel_name = link.get_text().strip()
            href = link.get('href')
            # Filter out brand name, year, and model name, get all sub-models (engine specs, etc.)
            if (submodel_name and 
                submodel_name != brand_name and 
                submodel_name != year and 
                submodel_name != model and 
                href):
                submodels[submodel_name] = {
                    'name': submodel_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return submodels

    def get_submodel_categories(self, submodel_url: str, brand_name: str, year: str, model: str, submodel: str) -> Dict[str, Dict[str, str]]:
        """Fetches categories (like Brake & Wheel Hub, Engine, etc.) for a specific sub-model using the actual URL."""
        full_url = f"{self.base_url}{submodel_url}" if submodel_url.startswith('/') else submodel_url
        response = self.session.get(full_url)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        category_links = soup.find_all('a', class_='navlabellink')
        
        categories = {}
        for link in category_links:
            category_name = link.get_text().strip()
            href = link.get('href')
            # Filter out brand name, year, model, and submodel name, get all categories
            if (category_name and 
                category_name != brand_name and 
                category_name != year and 
                category_name != model and 
                category_name != submodel and 
                href):
                categories[category_name] = {
                    'name': category_name,
                    'url': f'https://www.rockauto.com{href}'
                }
    
        return categories

    def get_category_subcategories(self, category_url: str, brand_name: str, year: str, model: str, submodel: str, category: str) -> Dict[str, Dict[str, any]]:
        """Fetches subcategories (like Brake Pad, Brake Rotor, etc.) for a specific category using the actual URL."""
        full_url = f"{self.base_url}{category_url}" if category_url.startswith('/') else category_url
        response = self.session.get(full_url)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        subcategory_links = soup.find_all('a', class_='navlabellink')
        
        subcategories = {}
        filter_terms = {brand_name, year, model, submodel, category}
        
        for link in subcategory_links:
            subcategory_name = link.get_text().strip()
            href = link.get('href')
            # Filter out previous level names, get all subcategories
            if (subcategory_name and 
                subcategory_name not in filter_terms and 
                href):
                # Check if this subcategory has products or more subcategories
                subcategory_url = f'https://www.rockauto.com{href}'
                products = self.get_subcategory_products(subcategory_url, subcategory_name)
                
                subcategories[subcategory_name] = {
                    'name': subcategory_name,
                    'url': subcategory_url,
                    'products': products
                }
    
        return subcategories

    def get_subcategory_products(self, subcategory_url: str, subcategory_name: str) -> List[Dict[str, str]]:
        """Fetches products for a specific subcategory."""
        full_url = f"{self.base_url}{subcategory_url}" if subcategory_url.startswith('/') else subcategory_url
        
        try:
            response = self.session.get(full_url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            products = []
            
            # Look for product listings in the HTML
            product_containers = soup.find_all('tbody', class_='listing-inner')
            
            for container in product_containers:
                try:
                    # Extract manufacturer and part number
                    manufacturer_elem = container.find('span', class_='listing-final-manufacturer')
                    part_number_elem = container.find('span', class_='listing-final-partnumber')
                    
                    # Extract price
                    price_elem = container.find('span', id=lambda x: x and 'dprice' in x and '[v]' in x)
                    
                    # Extract description
                    description_elem = container.find('span', class_='span-link-underline-remover')
                    
                    # Extract more info link for product URL and detailed information
                    info_link = container.find('a', class_='ra-btn-moreinfo')
                    
                    if manufacturer_elem and part_number_elem:
                        manufacturer = manufacturer_elem.get_text().strip()
                        part_number = part_number_elem.get_text().strip()
                        price = price_elem.get_text().strip() if price_elem else ""
                        description = description_elem.get_text().strip() if description_elem else ""
                        product_url = info_link.get('href') if info_link else ""
                        
                        # Create unique product ID
                        product_id = f"{manufacturer}_{part_number}".replace(' ', '_').replace('/', '_').replace('&', 'and').replace('+', 'plus')
                        
                        product_data = {
                            'product_id': product_id,
                            'product_name': f"{manufacturer} {part_number}",
                            'product_url': f"https://www.rockauto.com{product_url}" if product_url.startswith('/') else product_url,
                            'price': price,
                            'description': description,
                            'availability': "In Stock"
                        }
                        
                        products.append(product_data)
                
                except Exception as e:
                    print(f"Error parsing product in {subcategory_name}: {e}")
                    continue
            
            return products
            
        except Exception as e:
            print(f"Error fetching products for {subcategory_name}: {e}")
            return []

    def get_first_brand_catalog_schema_format(self) -> Dict[str, any]:
        """Fetches catalog structure for the first brand in schema.json format."""
        brands = self.brand_names()
        
        if not brands:
            return {
                "id": "1",
                "brand_name": "",
                "brand_url": "",
                "years": []
            }
        
        # Get the first brand
        first_brand_name, first_brand_info = next(iter(brands.items()))
        
        print(f"Fetching data for {first_brand_name}...")
        
        try:
            years = self.get_brand_subcategories(first_brand_info['url'], first_brand_name)
            brand_years_data = []
            
            for year, year_info in years.items():
                print(f"  Fetching models for {first_brand_name} {year}...")
                try:
                    models = self.get_year_models(year_info['url'], first_brand_name, year)
                    year_models_data = []
                    
                    for model, model_info in models.items():
                        print(f"    Fetching sub-models for {first_brand_name} {year} {model}...")
                        try:
                            submodels = self.get_model_submodels(model_info['url'], first_brand_name, year, model)
                            model_submodels_data = []
                            
                            for submodel, submodel_info in submodels.items():
                                print(f"      Fetching categories for {first_brand_name} {year} {model} {submodel}...")
                                try:
                                    categories = self.get_submodel_categories(submodel_info['url'], first_brand_name, year, model, submodel)
                                    submodel_categories_data = []
                                    
                                    for category, category_info in categories.items():
                                        print(f"        Fetching subcategories for {first_brand_name} {year} {model} {submodel} {category}...")
                                        try:
                                            subcategories = self.get_category_subcategories(category_info['url'], first_brand_name, year, model, submodel, category)
                                            category_subcategories_data = []
                                            
                                            for subcategory, subcategory_info in subcategories.items():
                                                category_subcategories_data.append({
                                                    "subcategory_id": f"{first_brand_name}_{year}_{model}_{submodel}_{category}_{subcategory}".replace(' ', '_').replace('&', 'and').replace('+', 'plus'),
                                                    "subcategory_name": subcategory_info['name'],
                                                    "subcategory_url": subcategory_info['url'],
                                                    "products": subcategory_info['products']
                                                })
                                            
                                            submodel_categories_data.append({
                                                "category_id": f"{first_brand_name}_{year}_{model}_{submodel}_{category}".replace(' ', '_').replace('&', 'and').replace('+', 'plus'),
                                                "category_name": category_info['name'],
                                                "category_url": category_info['url'],
                                                "subcategories": category_subcategories_data
                                            })
                                            
                                            time.sleep(0.1)  # Be respectful to the server
                                        except Exception as e:
                                            print(f"          Error fetching subcategories for {first_brand_name} {year} {model} {submodel} {category}: {e}")
                                            submodel_categories_data.append({
                                                "category_id": f"{first_brand_name}_{year}_{model}_{submodel}_{category}".replace(' ', '_').replace('&', 'and').replace('+', 'plus'),
                                                "category_name": category_info['name'],
                                                "category_url": category_info['url'],
                                                "subcategories": []
                                            })
                                    
                                    model_submodels_data.append({
                                        "submodel_id": f"{first_brand_name}_{year}_{model}_{submodel}".replace(' ', '_').replace('&', 'and').replace('+', 'plus'),
                                        "submodel_name": submodel_info['name'],
                                        "submodel_url": submodel_info['url'],
                                        "categories": submodel_categories_data
                                    })
                                    
                                    time.sleep(0.2)  # Be respectful to the server
                                except Exception as e:
                                    print(f"        Error fetching categories for {first_brand_name} {year} {model} {submodel}: {e}")
                                    model_submodels_data.append({
                                        "submodel_id": f"{first_brand_name}_{year}_{model}_{submodel}".replace(' ', '_').replace('&', 'and').replace('+', 'plus'),
                                        "submodel_name": submodel_info['name'],
                                        "submodel_url": submodel_info['url'],
                                        "categories": []
                                    })
                            

                            year_models_data.append({
                                "model_id": f"{first_brand_name}_{year}_{model}".replace(' ', '_').replace('&', 'and').replace('+', 'plus'),
                                "model_name": model_info['name'],
                                "model_url": model_info['url'],
                                "submodels": model_submodels_data
                            })
                            
                            time.sleep(0.3)  # Be respectful to the server
                        except Exception as e:
                            print(f"      Error fetching sub-models for {first_brand_name} {year} {model}: {e}")
                            year_models_data.append({
                                "model_id": f"{first_brand_name}_{year}_{model}".replace(' ', '_').replace('&', 'and').replace('+', 'plus'),
                                "model_name": model_info['name'],
                                "model_url": model_info['url'],
                                "submodels": []
                            })
                    
                    brand_years_data.append({
                        "year_id": f"{first_brand_name}_{year}",
                        "year": year_info['name'],
                        "year_url": year_info['url'],
                        "models": year_models_data
                    })
                    
                    time.sleep(0.5)  # Be respectful to the server
                except Exception as e:
                    print(f"    Error fetching models for {first_brand_name} {year}: {e}")
                    brand_years_data.append({
                        "year_id": f"{first_brand_name}_{year}",
                        "year": year,
                        "year_url": year_info['url'],
                        "models": []
                    })
            
            catalog_data = {
                "id": "1",
                "brand_name": first_brand_info['name'],
                "brand_url": first_brand_info['url'],
                "years": brand_years_data
            }
            
            time.sleep(1)  # Be respectful to the server
            return catalog_data
            
        except Exception as e:
            print(f"Error fetching data for {first_brand_name}: {e}")
            return {
                "id": "1",
                "brand_name": first_brand_info['name'],
                "brand_url": first_brand_info['url'],
                "years": []
            }

    def save_first_brand_schema_format(self, filename: str = "rockauto_catalog_schema_format.json"):
        """Saves the first brand catalog structure to a JSON file in schema.json format."""
        print("Fetching catalog structure for first brand in schema format...")
        catalog_data = self.get_first_brand_catalog_schema_format()
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(catalog_data, f, indent=2, ensure_ascii=False)
        
        print(f"Catalog data saved to {filename}")
        print(f"Brand processed: {catalog_data['brand_name']}")
        
        # Print summary
        brand = catalog_data
        print(f"Brand: {brand['brand_name']}")
        print(f"  Years: {len(brand['years'])}")
        total_models = sum(len(year['models']) for year in brand['years'])
        print(f"  Total Models: {total_models}")
        total_submodels = sum(len(model['submodels']) for year in brand['years'] for model in year['models'])
        print(f"  Total Submodels: {total_submodels}")
        total_categories = sum(len(submodel['categories']) for year in brand['years'] for model in year['models'] for submodel in model['submodels'])
        print(f"  Total Categories: {total_categories}")
        total_subcategories = sum(len(category['subcategories']) for year in brand['years'] for model in year['models'] for submodel in model['submodels'] for category in submodel['categories'])
        print(f"  Total Subcategories: {total_subcategories}")
        total_products = sum(len(subcategory['products']) for year in brand['years'] for model in year['models'] for submodel in model['submodels'] for category in submodel['categories'] for subcategory in category['subcategories'])
        print(f"  Total Products: {total_products}")
        print("-" * 50)
        
        return catalog_data
    

def main():
    print("Starting Rock Auto Part Catalog Scraper (Schema Format)...")
    url = "https://www.rockauto.com"
    scraper = RockAutoScraperPartCatalog(url)
    
    # Get all brands first to show available brands
    brands = scraper.brand_names()
    print(f"Found {len(brands)} total brands")
    print(f"First 5 brands: {list(brands.keys())[:5]}")
    print(f"Processing first brand: {list(brands.keys())[0]}")
    print("-" * 50)
    
    # Save catalog data for first brand according to schema.json format
    catalog_data = scraper.save_first_brand_schema_format()
    
    print("\nSample data structure (matching schema.json):")
    if catalog_data:
        print(f"ID: {catalog_data['id']}")
        print(f"Brand Name: {catalog_data['brand_name']}")
        print(f"Brand URL: {catalog_data['brand_url']}")
        
        if catalog_data['years']:
            sample_year = catalog_data['years'][0]
            print(f"Sample Year ID: {sample_year['year_id']}")
            print(f"Sample Year: {sample_year['year']}")
            
            if sample_year['models']:
                sample_model = sample_year['models'][0]
                print(f"Sample Model ID: {sample_model['model_id']}")
                print(f"Sample Model Name: {sample_model['model_name']}")
                
                if sample_model['submodels']:
                    sample_submodel = sample_model['submodels'][0]
                    print(f"Sample Submodel ID: {sample_submodel['submodel_id']}")
                    print(f"Sample Submodel Name: {sample_submodel['submodel_name']}")
                    
                    if sample_submodel['categories']:
                        sample_category = sample_submodel['categories'][0]
                        print(f"Sample Category ID: {sample_category['category_id']}")
                        print(f"Sample Category Name: {sample_category['category_name']}")
                        
                        if sample_category['subcategories']:
                            sample_subcategory = sample_category['subcategories'][0]
                            print(f"Sample Subcategory ID: {sample_subcategory['subcategory_id']}")
                            print(f"Sample Subcategory Name: {sample_subcategory['subcategory_name']}")
                            
                            if sample_subcategory['products']:
                                sample_product = sample_subcategory['products'][0]
                                print(f"Sample Product ID: {sample_product['product_id']}")
                                print(f"Sample Product Name: {sample_product['product_name']}")
                                print(f"Sample Product Price: {sample_product['price']}")
                                print(f"Sample Product Description: {sample_product['description']}")
                                print(f"Sample Product Availability: {sample_product['availability']}")
    

if __name__ == "__main__":
    main()




