import csv

# Path to your CSV file
csv_file_path = 'batch_1.csv'

# List to store URLs
product_urls = []

# Read the CSV file and extract product_url
with open(csv_file_path, mode='r', encoding='utf-8') as file:
    reader = csv.DictReader(file)
    for row in reader:
        product_urls.append(row['product_url'])

# Print the list of URLs
print(product_urls)
