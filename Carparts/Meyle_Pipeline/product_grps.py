import requests
from bs4 import BeautifulSoup
import json
import os

def scrape_quickstart(url):
    """
    Scrape title and link from quickstart blocks on carparts-cat page.
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/115.0 Safari/537.36"
    }

    data = []
    print(f"Getting Product Group URLs: {url}")
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
    except Exception as e:
        print(f"Error fetching or parsing URL {url}: {e}")
        return data

    blocks = soup.select("div.quickstart a")
    if blocks:
        for block in blocks:
            title = None
            href = block.get("href")

            # If an <img> exists inside, get its title
            img = block.select_one("img")
            if img and img.get("title"):
                title = img["title"]

            # Normalize full URL
            if href and href.startswith("/"):
                href = requests.compat.urljoin(url, href)

            if title and href:
                data.append({
                    "title": title,
                    "url": href
                })
    else:
        print("No quickstart blocks found.")

    return data


if __name__ == "__main__":
    page_url = "https://web2.carparts-cat.com/default.aspx?10=DE40A9D737074AAA9CE45FCC85131EC6348004&14=4&32=58731&12=110&1277=9997"

    print(f"Scraping: {page_url}")
    scraped = scrape_quickstart(page_url)

    output_file = 'product_grps_urls.json'

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(scraped, f, indent=4, ensure_ascii=False)

    print(f"✅ Scraped {len(scraped)} items. Saved to {output_file}")
