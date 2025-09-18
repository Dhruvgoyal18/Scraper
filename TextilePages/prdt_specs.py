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


def scrape_product_specifications(product_url: str) -> Dict[str, object]:
    """Scrape product specifications, description, usages, keywords, packaging, payment, and delivery."""
    soup = get_soup(product_url)

    product_data = {"product_url": product_url}

    # Product Specifications Table
    specifications = {}
    spec_card = soup.find("div", class_="specification")
    if spec_card:
        table = spec_card.find("table")
        if table:
            for row in table.find_all("tr"):
                cols = row.find_all("td")
                if len(cols) == 2:
                    key = cols[0].get_text(strip=True)
                    val = cols[1].get_text(" ", strip=True)
                    specifications[key] = val
    product_data["specifications"] = specifications

    # Product Description Section
    description = ""
    usages = ""
    keywords = []
    packaging_info = ""
    payment_terms = ""
    delivery_info = ""

    desc_card = soup.find("div", id="productDescription")
    if desc_card:
        # Description text
        desc_block = desc_card.find("div", class_="product-details")
        if desc_block:
            description = desc_block.get_text(" ", strip=True)

        # Usages
        usages_block = desc_card.find("div", string=lambda t: t and "Product Usages" in t)
        if usages_block:
            p = usages_block.find_next("p")
            if p:
                usages = p.get_text(" ", strip=True)

        # Keywords
        keywords_block = desc_card.find("div", string=lambda t: t and "Product Keywords" in t)
        if keywords_block:
            p = keywords_block.find_next("p")
            if p:
                keywords = [kw.strip() for kw in p.get_text(strip=True).split(",")]

        # Extra info table (Packaging, Payment, Delivery)
        extra_table = desc_card.find("table")
        if extra_table:
            for row in extra_table.find_all("tr"):
                cols = row.find_all("td")
                if len(cols) == 2:
                    key = cols[0].get_text(strip=True)
                    val = cols[1].get_text(" ", strip=True)
                    if "Packaging" in key:
                        packaging_info = val
                    elif "Payment" in key:
                        payment_terms = val
                    elif "Delivery" in key:
                        delivery_info = val

    product_data["description"] = description
    product_data["usages"] = usages
    product_data["keywords"] = keywords
    product_data["packaging_info"] = packaging_info
    product_data["payment_terms"] = payment_terms
    product_data["delivery_info"] = delivery_info

    return product_data


if __name__ == "__main__":
    url = "https://textilepages.com/apparel-garments/kids-cotton-tank-top-school-sports-wear"
    data = scrape_product_specifications(url)

    output_file = "product_specifications.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    print(f"\n✅ Product specifications scraped and saved to {output_file}")
