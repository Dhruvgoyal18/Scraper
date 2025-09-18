import requests
from bs4 import BeautifulSoup
import json



def scrape_brake_parts(url):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/115.0 Safari/537.36"
        )
    }

    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code != 200:
            print(f"Failed to fetch {url}, status: {response.status_code}")
            return []
    except requests.RequestException as e:
        print(f"Request error: {e}")
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    results = []

    category_rows = soup.select("tr.main_artikel_panel_tr_genart")
    if not category_rows:
        print("No categories found on the page.")
        return []

    for category_row in category_rows:
        category_name = category_row.get_text(strip=True) if category_row else "Unknown Category"

        next_row = category_row.find_next_sibling("tr")
        while next_row and "main_artikel_panel_tr_genart" not in (next_row.get("class") or []):
            if "main_artikel_panel_tr_artikel" in (next_row.get("class") or []):
                item = {"category": category_name}

                # Description
                desc = next_row.select_one("tr.tr_bez span")
                if desc:
                    item["description"] = desc.get_text(strip=True)
                else:
                    item["description"] = None

                # Specs
                specs = {}
                krit_panels = next_row.select("div.al_kritpanel")
                if krit_panels:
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
                    item["utility_url"] = requests.compat.urljoin(url, util_anchor.get("href", ""))
                else:
                    item["utility_no"] = None
                    item["utility_url"] = None

                # Part numbers
                part_numbers = []
                part_anchors = next_row.select("a[title='Part Number']")
                if part_anchors:
                    for pn_anchor in part_anchors:
                        part_num = pn_anchor.get_text(strip=True)
                        part_url = requests.compat.urljoin(url, pn_anchor.get("href", ""))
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

    data = scrape_brake_parts(target_url)

    if data:
        with open("product_grps_parts.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        print(f"Scraped {len(data)} items successfully.")
    else:
        print("No data scraped.")
