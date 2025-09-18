import requests
from bs4 import BeautifulSoup
import json
import time
from typing import List, Dict
from subcategory_products import scrape_all_products, get_soup, get_total_pages, scrape_products_from_page, scrape_all_products

BASE_URL = "https://textilepages.com/textile-products"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def get_soup(url: str, retries: int = 3, delay: int = 2) -> BeautifulSoup:
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=10)
            resp.raise_for_status()
            return BeautifulSoup(resp.text, "html.parser")
        except requests.RequestException as e:
            print(f"Error fetching {url} (attempt {attempt + 1}/{retries}): {e}")
            time.sleep(delay)
    raise Exception(f"Failed to fetch {url} after {retries} retries.")

def scrape_subcategories(category_url: str) -> List[Dict[str, str]]:
    sub_soup = get_soup(category_url)
    subcategories = []

    ul = sub_soup.find("ul", class_="navbar-nav aside-subcategory")
    if ul:
        for li in ul.find_all("li", class_="aside-subcategory-item"):
            a_tag = li.find("a", href=True)
            if a_tag:
                name = a_tag.get_text(strip=True)
                link = a_tag["href"]
                if name and link.startswith("https://textilepages.com/"):
                    subcategories.append({
                        "subcategory_name": name,
                        "subcategory_url": link
                    })
    return subcategories


def scrape_categories() -> List[Dict[str, object]]:
    soup = get_soup(BASE_URL)
    categories = []

    for div in soup.find_all("div", class_="category-group-item-title"):
        a_tag = div.find("a", href=True)
        if not a_tag:
            continue

        category_name = a_tag.get_text(strip=True)
        category_url = a_tag["href"]

        print(f"Scraping category: {category_name} -> {category_url}")
        subcategories = scrape_subcategories(category_url)

        categories.append({
            "category": category_name,
            "url": category_url,
            "subcategories": subcategories
        })

    return categories


if __name__ == "__main__":
    data = {"categories": scrape_categories()}

    output_file = "textilepages_categories.json"

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    print(f"\n✅ Scraping complete! Results saved to {output_file}")
