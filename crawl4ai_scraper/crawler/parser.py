
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from config import ALLOWED_DOMAINS

def parse_links(base_url, html):
    soup = BeautifulSoup(html, "html.parser")
    links = set()
    for tag in soup.find_all("a", href=True):
        href = urljoin(base_url, tag['href'])
        domain = urlparse(href).netloc
        if any(domain.endswith(allowed) for allowed in ALLOWED_DOMAINS):
            links.add(href)
            print(f"Found link: {href}")  # Debug print
    print(f"Total links found: {len(links)}")  # Debug print
    return links
