import requests
from bs4 import BeautifulSoup
import json
import os


def scrape_sections(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/115.0 Safari/537.36"
    }

    response = requests.get(url, headers=headers)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    sections = []

    for panel in soup.select(".panel_baugru"):
        header = panel.select_one(".baugr_header_1 span")
        header_text = header.get_text(strip=True) if header else "Unknown"

        for link in panel.select(".panel_baugru_data_1 a"):
            name = link.get_text(strip=True)
            href = link.get("href")

            if href and href.startswith("/"):
                href = requests.compat.urljoin(url, href)

            if name and href:
                sections.append({
                    "section": header_text,
                    "name": name,
                    "url": href
                })

    return sections


if __name__ == "__main__":
    base_url_1 = "https://web2.carparts-cat.com/default.aspx?10=5B042EE7A8444792BC4A0B5BB1F27CD7348004&14=4&32=28251&12=110&1277=9997"
    base_url = 'https://web2.carparts-cat.com/default.aspx?10=6BCDAE872B814A819A849EFDBD1C9366348004&14=4&32=28251&12=110&1277=9997'

    print(f"Scraping: {base_url}")
    scraped_data = scrape_sections(base_url)
    
    os.makedirs("scraped_output", exist_ok=True)
    output_file = os.path.join("scraped_output", "sections_bs.json")

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(scraped_data, f, indent=4, ensure_ascii=False)

    print(f"✅ Scraped {len(scraped_data)} entries. Saved to {output_file}")
