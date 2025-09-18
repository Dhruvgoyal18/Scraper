import json 

with open('rockauto_brands_ACURA_products_part_final.json', 'r', encoding='utf-8') as file:
    product_data = json.load(file)


with open('rockauto_products_tor_complete.json', 'r', encoding='utf-8') as file:
    tor_data = json.load(file)


# url = product_data['subcategories'][0]['products'][0]['info_url']
url = tor_data['products'][0]['url'][0]

# Create a dictionary mapping URLs to tor_data products for faster lookup and updating
tor_url_to_product = {}
for product in tor_data['products']:
    tor_url_to_product[product['url']] = product

# Counter for matches
matching_urls_count = 0
total_urls_checked = 0

for subcategory in product_data['subcategories']:
    for product in subcategory['products']:
        check_url = product['info_url']
        total_urls_checked += 1
        
        if check_url in tor_url_to_product:
            matching_urls_count += 1
            print(f"Match found: {check_url}")
            
            # Add market_flags and buyers_guide to the matching tor_data product
            tor_product = tor_url_to_product[check_url]
            # Ensure 'data' key exists and is a dictionary
            if 'data' not in tor_product or tor_product['data'] is None:
                tor_product['data'] = {}
            
            tor_product['data']['market_flags'] = product.get('market_flags', None)
            tor_product['data']['buyers_guide'] = product.get('buyers_guide', None)

print(f"\nTotal URLs checked: {total_urls_checked}")
print(f"Matching URLs found: {matching_urls_count}")
print(f"Match percentage: {(matching_urls_count / total_urls_checked) * 100:.2f}%")

# Save the updated tor_data back to file
with open('rockauto_products_tor_complete_updated.json', 'w', encoding='utf-8') as file:
    json.dump(tor_data, file, indent=2, ensure_ascii=False)

print("Updated data saved to 'rockauto_products_tor_complete_updated.json'")

