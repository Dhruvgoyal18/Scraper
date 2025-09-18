import requests
from bs4 import BeautifulSoup
import json
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

session = requests.Session()

def replace_token(href, token):
    """
    Replace or insert the token (query param '10') into href.
    """
    parsed_href = urlparse(href)
    qs = parse_qs(parsed_href.query)

    # Inject/replace the token
    qs["10"] = [token]

    new_query = urlencode(qs, doseq=True)
    new_href = urlunparse((
        parsed_href.scheme,
        parsed_href.netloc,
        parsed_href.path,
        parsed_href.params,
        new_query,
        parsed_href.fragment
    ))
    return new_href

def get_fresh_token(url, headers):
    """
    Resolve a fresh token by letting the server redirect to a valid page.
    Returns the fresh URL and token.
    """
    try:
        resp = session.get(url, headers=headers, allow_redirects=True)
        resp.raise_for_status()
        fresh_url = resp.url
        qs = parse_qs(urlparse(fresh_url).query)
        token = qs.get("10", [None])[0]
        if token:
            print(f"Extracted fresh token: {token}")
        return fresh_url, token
    except Exception as e:
        print(f"⚠️ Could not fetch fresh token: {e}")
        return url, None

def scrape_quickstart(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/115.0 Safari/537.36"
    }

    print(f"Getting Product Group URLs: {url}")
    
    # Get fresh URL and token
    fresh_url, fresh_token = get_fresh_token(url, headers)
    
    # If we have a fresh token, update the URL we're working with
    if fresh_token:
        # Update the URL with the fresh token
        url_with_token = replace_token(url, fresh_token)
        print(f"Using fresh token: {fresh_token}")
        print(f"Updated URL with fresh token: {url_with_token}")
    else:
        url_with_token = url
        print("⚠️ No valid token found, proceeding without token replacement.")

    data = []
    try:
        # Use the URL with the fresh token
        response = session.get(url_with_token, headers=headers)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
    except Exception as e:
        print(f"Error fetching or parsing URL {url_with_token}: {e}")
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
                href = requests.compat.urljoin(url_with_token, href)
                
                # Replace token in the new href if we have a fresh token
                if fresh_token:
                    href = replace_token(href, fresh_token)
                
                print(f"Normalized URL: {href}")

            if title and href:
                data.append({
                    "title": title,
                    "url": href
                })
    else:
        print("No quickstart blocks found.")

    return data

if __name__ == "__main__":
    page_url = "https://web2.carparts-cat.com/default.aspx?10=09F5FCBB89E442148E106649DA7B8736348004&14=4&32=28251&12=110&1277=9997"

    print(f"Scraping: {page_url}")
    scraped = scrape_quickstart(page_url)

    output_file = 'product_grps_urls.json'

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(scraped, f, indent=4, ensure_ascii=False)

    print(f"✅ Scraped {len(scraped)} items. Saved to {output_file}")
