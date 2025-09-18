import requests
from bs4 import BeautifulSoup
import json
import time
from typing import Dict, List

try:
    from supplier import scrape_suppliers
except ImportError:
    def scrape_suppliers(url): return []
try:
    from prdt_specs import scrape_product_specifications
except ImportError:
    def scrape_product_specifications(url): return {}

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


def scrape_product_details(product_url: str) -> Dict[str, object]:
    """Scrape all details of a single product."""
    soup = get_soup(product_url)
    suppliers = scrape_suppliers(product_url)
    detail_descriptions = scrape_product_specifications(product_url)

    # Product name
    name = soup.find("h1")
    product_name = name.get_text(strip=True) if name else ""

    # Short description
    desc_tag = soup.find("p")
    description = desc_tag.get_text(" ", strip=True) if desc_tag else ""

    # Primary image
    main_image = ""
    primary_img = soup.find("div", id="primaryImg")
    if primary_img and primary_img.find("img"):
        main_image = primary_img.find("img").get("src", "")

    # Secondary images
    secondary_imgs = []
    for div in soup.find_all("div", class_="secondary-img"):
        img_tag = div.find("img")
        if img_tag and img_tag.get("src"):
            secondary_imgs.append(img_tag["src"])
        elif "data-root-src" in div.attrs:
            secondary_imgs.append(div["data-root-src"])

    # Product info table
    product_info = {}
    table = soup.find("table", class_="specific-table")
    if table:
        for row in table.find_all("tr"):
            cols = row.find_all("td")
            if len(cols) == 2:
                key = cols[0].get_text(strip=True).replace(":", "")
                val = cols[1].get_text(" ", strip=True)
                product_info[key] = val

    # Contact info
    phone = ""
    inquiry_link = ""

    phone_span = soup.find("span", string=lambda t: t and t.strip().isdigit())
    if phone_span:
        phone = phone_span.get_text(strip=True)

    inquiry = soup.find("a", href=True, string=lambda t: t and "Inquiry" in t)
    if inquiry:
        inquiry_link = inquiry["href"]

    # JSON structure
    return {
        "product_name": product_name,
        "description": description,
        "images": {
            "main_image": main_image,
            "secondary_images": secondary_imgs
        },
        "details": product_info,
        "contact": {
            "phone": phone,
            "inquiry_url": inquiry_link
        },
        "product_url": product_url,
        "suppliers": suppliers,
        "detailed_descriptions": detail_descriptions
    }


if __name__ == "__main__":
    try:
        with open("textilepages_categories.json", "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        print("❌ File textilepages_categories.json not found.")
        exit(1)
    except json.JSONDecodeError as e:
        print(f"❌ JSON decode error: {e}")
        exit(1)

    categories = data.get("categories", [])
    if not categories or not isinstance(categories, list):
        print("No categories found in textilepages_categories.json")
        exit(1)

    for i, cat in enumerate(categories, start=1):
        for j, sub_cat in enumerate(cat.get("subcategories", []), start=1):
            products_list = sub_cat.get("products", [])
            if not isinstance(products_list, list):
                continue
            for k, products in enumerate(products_list, start=1):
                if not isinstance(products, dict):
                    continue
                print(f"Scraping product {k}: {products.get('product_name', '')} -> {products.get('product_url', '')}")
                try:
                    prdt_details = scrape_product_details(products.get("product_url", ""))
                    products['product_details'] = prdt_details
                except Exception as e:
                    print(f"❌ Failed to scrape {products.get('product_url', '')}: {e}")

    output_file = "textilepages_categories.json"
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump({"categories": categories}, f, indent=4, ensure_ascii=False)
        print(f"✅ Scraping complete. Results saved to {output_file}")
    except Exception as e:
        print(f"❌ Failed to write output file: {e}")
