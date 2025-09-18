import requests 
from bs4 import BeautifulSoup
import json


with open('product_data.json', 'r', encoding='utf-8') as file:
    data = file.read()
    data = json.loads(data)

urls = []
for brand in data:
    for product in brand['products']:
        url = product.get('url')
        if url:
            urls.append(url)


url = 'https://www.midstatetool.com/buy/product/3m8693-auto-glass-urethane-windshield-adhesive-3m-company/CLENC0bd07bc5f919ca40?ID=/3M-3M/mfr-76M'


response = requests.get(url)
soup = BeautifulSoup(response.text, 'html.parser')

# Extract description list
desc_list = []
desc_box = soup.find('div', class_='description-box')
if desc_box:
    for li in desc_box.find_all('li'):
        desc_list.append(li.get_text(strip=True))

# Extract codes
upc = soup.find('p', class_='upc')
part_num = soup.find('p', class_='partNum')
unspsc = soup.find('p', class_='unspsc')

result = {
    "description": desc_list,
    "upc": upc.get_text(strip=True).replace('UPC:', '').strip() if upc else None,
    "part_number": part_num.get_text(strip=True).replace('Part Number:', '').strip() if part_num else None,
    "unspsc": unspsc.get_text(strip=True).replace('UNSPSC:', '').strip() if unspsc else None
}


with open('product_details.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, indent=4)

print(result)