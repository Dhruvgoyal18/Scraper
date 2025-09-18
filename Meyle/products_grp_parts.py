import requests
from bs4 import BeautifulSoup
import json


# def scrape_brake_parts(url):
#     headers = {
#         "User-Agent": (
#             "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
#             "AppleWebKit/537.36 (KHTML, like Gecko) "
#             "Chrome/115.0 Safari/537.36"
#         )
#     }

#     response = requests.get(url, headers=headers)
#     response.raise_for_status()
#     soup = BeautifulSoup(response.text, "html.parser")

#     categories = {}

#     for category_row in soup.select("tr.main_artikel_panel_tr_genart"):
#         category_name = category_row.get_text(strip=True)
#         if category_name not in categories:
#             categories[category_name] = {
#                 "category": category_name,
#                 "description": None,
#                 "specs": {},
#                 "utility_no": None,
#                 "utility_url": None,
#                 "part_numbers": []
#             }

#         next_row = category_row.find_next_sibling("tr")
#         while next_row and "main_artikel_panel_tr_genart" not in next_row.get("class", []):
#             if "main_artikel_panel_tr_artikel" in next_row.get("class", []):
#                 desc = next_row.select_one("tr.tr_bez span")
#                 if desc:
#                     categories[category_name]["description"] = desc.get_text(strip=True)

#                 specs = {}
#                 for krit in next_row.select("div.al_kritpanel"):
#                     parts = [span.get_text(strip=True) for span in krit.select("span[kritval]")]
#                     if len(parts) >= 2:
#                         specs[f"{parts[0]}:{parts[1]}"] = " ".join(parts)
#                 if specs:
#                     categories[category_name]["specs"] = specs

#                 util_anchor = next_row.select_one("div.pnl_customNumbers a")
#                 if util_anchor:
#                     categories[category_name]["utility_no"] = util_anchor.get_text(strip=True)
#                     categories[category_name]["utility_url"] = requests.compat.urljoin(url, util_anchor["href"])

#                 for pn_anchor in next_row.select("a[title='Part Number']"):
#                     part_num = pn_anchor.get_text(strip=True)
#                     part_url = requests.compat.urljoin(url, pn_anchor["href"])
#                     categories[category_name]["part_numbers"].append({
#                         "part_number": part_num,
#                         "url": part_url
#                     })

#             next_row = next_row.find_next_sibling("tr")

#     # Convert categories dict to list
#     results = list(categories.values())
#     return results

def scrape_brake_parts(url):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/115.0 Safari/537.36"
        )
    }

    response = requests.get(url, headers=headers)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    results = []

    for category_row in soup.select("tr.main_artikel_panel_tr_genart"):
        category_name = category_row.get_text(strip=True)

        next_row = category_row.find_next_sibling("tr")
        while next_row and "main_artikel_panel_tr_genart" not in next_row.get("class", []):
            if "main_artikel_panel_tr_artikel" in next_row.get("class", []):
                item = {"category": category_name}

                desc = next_row.select_one("tr.tr_bez span")
                item["description"] = desc.get_text(strip=True) if desc else None

                specs = {}
                for krit in next_row.select("div.al_kritpanel"):
                    parts = [span.get_text(strip=True) for span in krit.select("span[kritval]")]
                    if len(parts) >= 2:
                        specs[f"{parts[0]}:{parts[1]}"] = " ".join(parts)
                item["specs"] = specs

                util_anchor = next_row.select_one("div.pnl_customNumbers a")
                if util_anchor:
                    item["utility_no"] = util_anchor.get_text(strip=True)
                    item["utility_url"] = requests.compat.urljoin(url, util_anchor["href"])

                part_numbers = []
                for pn_anchor in next_row.select("a[title='Part Number']"):
                    part_num = pn_anchor.get_text(strip=True)
                    part_url = requests.compat.urljoin(url, pn_anchor["href"])
                    part_numbers.append({
                        "part_number": part_num,
                        "url": part_url
                    })
                item["part_numbers"] = part_numbers

                results.append(item)

            next_row = next_row.find_next_sibling("tr")

    return results

if __name__ == "__main__":
    target_url = "https://web2.carparts-cat.com/default.aspx?14=4&32=28251&230=30&34=1002083948&1271=47&1272=154ea9f3-373e-471a-93a8-dd365224a5b7&10=C2121B0835CC4C80AE3AFA195A2E5510348004&12=130"

    data = scrape_brake_parts(target_url)

    with open("product_grps_parts.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    # print(json.dumps(data, indent=4, ensure_ascii=False))
