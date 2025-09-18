import requests
from bs4 import BeautifulSoup

# Target page
url = "https://www.homedepot.com/b/Lighting/N-5yc1vZbvn5?catStyle=ShowProducts"

# Pretend to be a browser (HD blocks bots without headers)
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0 Safari/537.36"
}

# Fetch page
response = requests.get(url, headers=headers)
response.raise_for_status()  # throw error if request fails

# Parse HTML
soup = BeautifulSoup(response.text, "html.parser")

# Extract all hrefs from anchor tags
links = []
for a in soup.find_all("a", href=True):
    href = a["href"]
    if href.startswith("/p/"):  # filter product links only
        full_link = "https://www.homedepot.com" + href
        links.append(full_link)

# Show results
print("Found", len(links), "product links:")
for link in links[:20]:  # show first 20 for preview
    print(link)
