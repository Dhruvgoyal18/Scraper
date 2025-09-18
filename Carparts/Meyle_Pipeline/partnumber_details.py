import requests
from bs4 import BeautifulSoup
import json
import re

def decode_cf_email(encoded_string: str) -> str:
    r = int(encoded_string[:2], 16)
    email = ''.join(
        chr(int(encoded_string[i:i+2], 16) ^ r)
        for i in range(2, len(encoded_string), 2)
    )
    return email

def scrape_part_details(url):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/115.0 Safari/537.36"
        )
    }

    result = {}

    print('Scraping Part Details from:', url)

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
    except Exception as e:
        print(f"Error fetching or parsing URL {url}: {e}")
        result["error"] = str(e)
        return result

    # --- Extract details table ---
    details = {}
    table = soup.select_one("#ad_tbl_main_allg_info")
    if table:
        for row in table.select("tr.ad_artlist_row"):
            cells = row.find_all("td")
            if len(cells) == 2:
                key = cells[0].get_text(strip=True)
                value = cells[1].get_text(strip=True)
                details[key] = value
    else:
        print("Details table not found.")
    result["part_details"] = details

    # --- Extract utility numbers ---
    utility_numbers = []
    utility_section = soup.select_one("#pnl_gebrauchsnummern")
    if utility_section:
        for a in utility_section.select("a.ad_reference_nr"):
            number = a.get_text(strip=True)
            href = a.get("href")
            if href and not href.startswith("http"):
                href = "https://web2.carparts-cat.com" + href
            utility_numbers.append({
                "utility_number": number,
                "url": href
            })
    else:
        print("Utility numbers section not found.")
    result["utility_numbers"] = utility_numbers

    # --- Extract OE numbers ---
    oe_numbers = []
    oem_sections = soup.select("tr.ad_tbl_oenr_keyBez")
    if oem_sections:
        for section in oem_sections:
            brand = section.get_text(strip=True)
            numbers = []

            for sib in section.find_next_siblings("tr"):
                if "ad_tbl_oenr_keyBez" in (sib.get("class") or []):
                    break
                for a in sib.select("a.ad_reference_nr"):
                    num = a.get_text(strip=True)
                    href = a.get("href")
                    if href and not href.startswith("http"):
                        href = "https://web2.carparts-cat.com" + href
                    numbers.append({
                        "oe_number": num,
                        "url": href
                    })

            if brand and numbers:
                oe_numbers.append({
                    "brand": brand,
                    "numbers": numbers
                })
    else:
        print("OE numbers section not found.")
    result["oe_numbers"] = oe_numbers

    # --- Extract Properties vehicle (equipment codes) ---
    equipment_codes = []
    properties_section = soup.select_one("#ad_pnl_vkn_kriterien")
    if properties_section:
        for span in properties_section.select("span.tooltipHoverArea"):
            code = span.get_text(strip=True)
            if code:
                equipment_codes.append(code)
    else:
        print("Properties vehicle section not found.")
    result["properties_vehicle"] = equipment_codes

    # --- Extract Characteristics ---
    characteristics = {}
    char_section = soup.select_one("#ad_pnl_artikel_kriterien")
    if char_section:
        for row in char_section.select("tr.ad_artlist_row"):
            cells = row.find_all("td")
            if len(cells) == 2:
                key = cells[0].get_text(strip=True)
                value = cells[1].get_text(strip=True)
                if key and value:
                    characteristics[key] = value
    else:
        print("Characteristics section not found.")
    result["characteristics"] = characteristics

    #--- Extract Documents---
    documents = []
    doc_section = soup.select_one("#ad_tbl_documents")
    if doc_section:
        for div in doc_section.select("div.documentLinkButton"):
            onclick = div.get("onclick", "")
            match = re.search(r"window\.open\('([^']+)'", onclick)
            doc_url = match.group(1) if match else None
            if doc_url and not doc_url.startswith("http"):
                doc_url = "https://web2.carparts-cat.com" + doc_url

            title = div.get_text(strip=True)
            if doc_url:
                documents.append({
                    "title": title,
                    "url": doc_url
                })
    else:
        print("Documents section not found.")
    result["documents"] = documents

    # --- Extract Images (main + thumbnails) ---
    images = []
    image_section = soup.select_one("#ad_tbl_bilder")
    if image_section:
        main_img = image_section.select_one("img#ad_img_main_picture")
        if main_img:
            images.append({
                "type": "main",
                "title": main_img.get("title", ""),
                "src": main_img.get("src", ""),
                "alt": main_img.get("alt", "")
            })

        for thumb in image_section.select("img.adimg_preview.articleThumbNail"):
            images.append({
                "type": "thumbnail",
                "title": thumb.get("title", ""),
                "src": thumb.get("src", ""),
                "alt": thumb.get("alt", ""),
                "main_picture_path": thumb.get("main_picture_path", "")
            })
    else:
        print("Images section not found.")
    result["images"] = images

    # --- Extract Supplier Info ---
    supplier_info = {}
    supplier_section = soup.select_one("table.tp_ad_suplieraddress_Tbl")
    if supplier_section:
        for row in supplier_section.select("tr.ad_artlist_row"):
            cells = row.find_all("td")
            if len(cells) == 2:
                key = cells[0].get_text(strip=True).rstrip(":")
                value = ""
                cf_email = cells[1].select_one("a.__cf_email__")
                if cf_email and cf_email.has_attr("data-cfemail"):
                    encoded = cf_email["data-cfemail"]
                    value = decode_cf_email(encoded)
                else:
                    value = cells[1].get_text(strip=True)
                supplier_info[key] = value
    else:
        print("Supplier info section not found.")
    result["supplier_info"] = supplier_info

    return result


if __name__ == "__main__":
    url = "https://web2.carparts-cat.com/default.aspx?32=28251&51=14400771774&55=025+237+0918%2fPD&1131=1&1271=47&1272=9c81724f-eefd-4172-819e-dce9537d2bfb&1276=1&1282=50&35=144&36=402&124=402&14=4&34=1002083948&1126=1&1146=402&1105=1&10=EEF5091DF2CD455E94F9ED8B5885DB0D348004&12=140"

    data = scrape_part_details(url)

    # Save JSON
    with open("part_details.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    print(json.dumps(data, indent=4, ensure_ascii=False))
