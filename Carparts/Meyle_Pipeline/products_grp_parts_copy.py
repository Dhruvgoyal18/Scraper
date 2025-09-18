import requests
from bs4 import BeautifulSoup
import json
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

# Shared session for all requests
session = requests.Session()


def replace_token(href: str, token: str) -> str:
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


def get_fresh_token(url: str, headers: dict | None = None) -> tuple[str, str | None]:
    """
    Resolve a fresh token by letting the server redirect to a valid page.
    Returns the fresh URL and token.
    """
    try:
        resp = session.get(url, headers=headers or {}, allow_redirects=True, timeout=15)
        resp.raise_for_status()

        fresh_url = resp.url
        qs = parse_qs(urlparse(fresh_url).query)
        token = qs.get("10", [None])[0]

        if token:
            print(f"✅ Extracted fresh token: {token}")
        else:
            print("⚠️ No token found in redirected URL.")

        return fresh_url, token
    except requests.RequestException as e:
        print(f"❌ Could not fetch fresh token: {e}")
        return url, None


def scrape_brake_parts(url: str) -> list[dict]:
    """
    Scrape brake part categories and items from the given URL.
    Ensures a valid token is present before scraping.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/115.0 Safari/537.36"
        )
    }

    print(f"🔍 Checking token for: {url}")
    fresh_url, fresh_token = get_fresh_token(url, headers)

    if fresh_token:
        url_with_token = replace_token(url, fresh_token)
        print(f"Using fresh token: {fresh_token}")
        print(f"Updated URL: {url_with_token}")
    else:
        url_with_token = url
        print("⚠️ No valid token found, proceeding without token replacement.")

    try:
        response = session.get(url_with_token, headers=headers, timeout=15)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"❌ Request error: {e}")
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    results = []

    # Find category rows
    category_rows = soup.select("tr.main_artikel_panel_tr_genart")
    if not category_rows:
        print("⚠️ No categories found on the page.")
        return []

    for category_row in category_rows:
        category_name = category_row.get_text(strip=True) if category_row else "Unknown Category"

        next_row = category_row.find_next_sibling("tr")
        while next_row and "main_artikel_panel_tr_genart" not in (next_row.get("class") or []):
            if "main_artikel_panel_tr_artikel" in (next_row.get("class") or []):
                item = {"category": category_name}

                # Description
                desc = next_row.select_one("tr.tr_bez span")
                item["description"] = desc.get_text(strip=True) if desc else None

                # Specs
                specs = {}
                krit_panels = next_row.select("div.al_kritpanel")
                for krit in krit_panels:
                    spans = [span.get_text(strip=True) for span in krit.select("span[kritval]")]
                    if len(spans) >= 2:
                        key, value = spans[0], spans[1]
                        if "Equipment Code" in key:
                            specs.setdefault("Equipment Code", []).append(value)
                        else:
                            specs.setdefault(key, []).append(value)
                item["specs"] = specs

                # Utility number and link
                util_anchor = next_row.select_one("div.pnl_customNumbers a")
                if util_anchor:
                    item["utility_no"] = util_anchor.get_text(strip=True)
                    item["utility_url"] = requests.compat.urljoin(url_with_token, util_anchor.get("href", ""))
                else:
                    item["utility_no"] = None
                    item["utility_url"] = None

                # Part numbers
                part_numbers = []
                for pn_anchor in next_row.select("a[title='Part Number']"):
                    part_num = pn_anchor.get_text(strip=True)
                    part_url = requests.compat.urljoin(url_with_token, pn_anchor.get("href", ""))
                    part_numbers.append({
                        "part_number": part_num,
                        "url": part_url
                    })
                item["part_numbers"] = part_numbers

                results.append(item)

            next_row = next_row.find_next_sibling("tr")

    return results


if __name__ == "__main__":
    target_url = "https://web2.carparts-cat.com/default.aspx?14=4&32=28251&230=30&34=1002083970&1271=47&1272=f6f1e327-5da9-4d12-85a2-929856a96203&10=09F5FCBB89E442148E106649DA7B8736348004&12=130"

    print("🚀 Starting brake parts scraping...")
    data = scrape_brake_parts(target_url)

    if data:
        with open("product_grps_parts.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        print(f"✅ Scraped {len(data)} items. Saved to product_grps_parts.json")
    else:
        print("⚠️ No data scraped.")
