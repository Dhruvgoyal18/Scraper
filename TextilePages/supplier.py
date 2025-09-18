import requests
from bs4 import BeautifulSoup
import json
import time
from typing import Dict, List

HEADERS = {"User-Agent": "Mozilla/5.0"}


def get_soup(url: str, retries: int = 3, delay: int = 2) -> BeautifulSoup:
    """Fetch a webpage and return BeautifulSoup object with retries."""
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=10)
            resp.raise_for_status()
            return BeautifulSoup(resp.text, "html.parser")
        except requests.RequestException as e:
            print(f"Error fetching {url} (attempt {attempt + 1}/{retries}): {e}")
            time.sleep(delay)
    raise Exception(f"Failed to fetch {url} after {retries} retries.")


def scrape_suppliers(page_url: str) -> List[Dict[str, object]]:
    """Scrape supplier details from a supplier listing page."""
    soup = get_soup(page_url)
    suppliers = []

    for block in soup.find_all("div", class_="theme-block"):
        supplier_data = {}

        # Supplier name & profile URL
        name_tag = block.find("h4")
        if name_tag and name_tag.find("a"):
            supplier_data["name"] = name_tag.get_text(strip=True)
            supplier_data["url"] = name_tag.find("a")["href"]

        # Country (with flag)
        country = ""
        flag_block = block.find("img", class_="flag")
        if flag_block and flag_block.parent:
            country = flag_block.parent.get_text(strip=True).replace(",", "")
        supplier_data["country"] = country

        # Year Established
        year_established = ""
        year_block = block.find("div", class_="mb-3", string=lambda t: t and "Year Established" in t)
        if not year_block:
            # Try span based
            span = block.find("span", string=lambda t: t and "Year Established" in t)
            if span and span.find_next("span"):
                year_established = span.find_next("span").get_text(strip=True)
        else:
            year_established = year_block.get_text(strip=True).replace("Year Established:", "").strip()
        supplier_data["year_established"] = year_established

        # Business Type
        biz_types = []
        biz_block = block.find("div", class_="text-medium mb-1")
        if biz_block and "Business Type" in biz_block.get_text():
            ul = biz_block.find_next("ul")
            if ul:
                biz_types = [li.get_text(strip=True) for li in ul.find_all("li")]
        supplier_data["business_type"] = biz_types

        # Phone
        phone = ""
        phone_tag = block.find("span", class_="d-flex align-items-center text-medium font-arial")
        if phone_tag:
            phone = phone_tag.get_text(strip=True)
        supplier_data["phone"] = phone

        # Products URL
        products_url = ""
        prod_link = block.find("a", href=True, text=lambda t: t and "View All product" in t)
        if prod_link:
            products_url = prod_link["href"]
        supplier_data["products_url"] = products_url

        # Supplier Details URL
        details_url = ""
        details_link = block.find("a", href=True, text=lambda t: t and "Supplier Details" in t)
        if details_link:
            details_url = details_link["href"]
        supplier_data["details_url"] = details_url

        suppliers.append(supplier_data)

    return suppliers


if __name__ == "__main__":
    url = "https://textilepages.com/apparel-garments/kids-short-sleeve-crew-necks"
    data = scrape_suppliers(url)

    output_file = "suppliers.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    print(f"\n✅ Supplier details scraped and saved to {output_file}")