import requests
from bs4 import BeautifulSoup
import json
import time
from typing import List, Dict

HEADERS = {"User-Agent": "Mozilla/5.0"}


def get_soup(url: str, retries: int = 3, delay: int = 2) -> BeautifulSoup:
    """Fetch and parse HTML with retries."""
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=10)
            resp.raise_for_status()
            return BeautifulSoup(resp.text, "html.parser")
        except requests.RequestException as e:
            print(f"Error fetching {url} (attempt {attempt + 1}/{retries}): {e}")
            time.sleep(delay)
    raise Exception(f"Failed to fetch {url} after {retries} retries.")


def get_total_pages(soup: BeautifulSoup) -> int:
    """Extract total page count from pagination."""
    pagination = soup.find("ul", class_="pagination")
    if not pagination:
        return 1

    page_numbers = []
    for a in pagination.find_all("a", class_="page-link", href=True):
        try:
            num = int(a.get_text(strip=True))
            page_numbers.append(num)
        except ValueError:
            continue
    return max(page_numbers) if page_numbers else 1


def scrape_products_from_page(soup: BeautifulSoup) -> List[Dict[str, str]]:
    """Extract product names and URLs from a page."""
    products = []
    for li in soup.find_all("li", class_=["col-md-6", "col-sm-6", "col-lg-4"]):
        a_tag = li.find("a", href=True, title=True)
        if a_tag:
            name = a_tag.get_text(strip=True)
            link = a_tag["href"]
            products.append({
                "product_name": name,
                "product_url": link
            })
    return products


def scrape_all_products(subcategory_url: str) -> List[Dict[str, str]]:
    """Scrape all products from a given subcategory (across all pages)."""
    print(f"Scraping products from: {subcategory_url}")

    first_soup = get_soup(subcategory_url)
    total_pages = get_total_pages(first_soup)
    print(f"Found {total_pages} pages.")

    all_products = []
    base_url = subcategory_url.split("?")[0]

    for page in range(1, total_pages + 1):
        page_url = f"{base_url}?page={page}"
        print(f" → Scraping page {page}/{total_pages}: {page_url}")
        soup = get_soup(page_url)
        products = scrape_products_from_page(soup)
        all_products.extend(products)

    return all_products


if __name__ == "__main__":
    with open("textilepages_categories.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    categories = data.get("categories", [])
    if not categories:
        print("No categories found in textilepages_categories.json")
        exit(1)

    for i, cat in enumerate(categories, start=1):
        for j, sub_cat in enumerate(cat.get("subcategories", []), start=1):
            subcategory_url = sub_cat["subcategory_url"]  # ✅ no ?page= here
            products = scrape_all_products(subcategory_url)
            sub_cat["products"] = products

    output_file = "textilepages_categories.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump({"categories": categories}, f, indent=4, ensure_ascii=False)

    print(f"Scraping complete. Results saved to {output_file}")
