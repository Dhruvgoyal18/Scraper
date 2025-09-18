import json 

with open('rockauto_products_tor_complete_updated.json', 'r', encoding='utf-8') as file:
    product_data = json.load(file)

with open('rockauto_brands_ACURA.json', 'r', encoding='utf-8') as file:
    