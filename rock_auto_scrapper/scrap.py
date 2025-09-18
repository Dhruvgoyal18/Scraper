import requests
from bs4 import BeautifulSoup

url = "https://www.rockauto.com/en/catalog/"
response = requests.get(url)

soup = BeautifulSoup(response.text, 'html.parser')

with open('rock_auto.html', 'w', encoding='utf-8') as file:
    file.write(response.text)

print("HTML content saved to rock_auto.html")

# Extract company names
company_names = []
for link in soup.find_all('a', href=True):
    if 'catalog' in link['href']:
        company_names.append(link.text.strip())

# Print extracted company names
# print("Company names extracted:")
# for name in company_names:
#     print(name)

# Extract and construct full catalog links
catalog_links_temp = [link['href'] for link in soup.find_all('a', href=True) if 'catalog' in link['href']]
catalog_links = ['https://www.rockauto.com' + link for link in catalog_links_temp]

# Print catalog links
# print("Catalog links extracted:")
# for link in catalog_links:
#     print(link)



