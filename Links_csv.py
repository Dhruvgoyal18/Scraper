# import json
# import pandas as pd

# # Load the JSON data
# with open('final_product_data_1.json', 'r') as file:
#     data = json.load(file)

# # Extract all product URLs into a list
# product_urls = [item['product_link'] for item in data[0]['all_products_link']]

# # If you want to **add** to an existing CSV:
# data_excel = pd.read_csv('Arrow_data_extract.csv')

# # Assuming you want to add the product URLs as a new column
# # Truncate or pad the list to match the length of the CSV if needed
# # If your CSV has fewer rows than product URLs:
# max_len = max(len(data_excel), len(product_urls))
# data_excel = data_excel.reindex(range(max_len))
# data_excel['Product_URLs'] = pd.Series(product_urls)

# # Save to a new CSV (or overwrite)
# data_excel.to_csv('Arrow_data_updated.csv', index=False)

# print("✅ Product URLs extracted and saved to 'Arrow_data_updated.csv'")


import pandas as pd

data = pd.read_csv('Arrow_data_updated.csv')

print(data.head())