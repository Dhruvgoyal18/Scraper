import json
import os 
from product_grps_copy import scrape_quickstart, replace_token, get_fresh_token
from products_grp_parts_copy import scrape_brake_parts, replace_token, get_fresh_token
# from integrate import new_product_grps_parts
from partnumber_details_copy import scrape_part_details, decode_cf_email, replace_token, get_fresh_token
import requests
from urllib.parse import urlparse, parse_qs
session = requests.Session()

INPUT_FOLDER = 'output_models'
OUTPUT_FOLDER = 'final_output_models'

def process_model_file(file_path, output_folder):
    # model_json_path = 'Models_3854_Abarth.json'
    with open(file_path, 'r', encoding='utf-8') as f:
        abarth = json.load(f)


    for car_model in abarth.get("Models", []):
        for model in car_model.get("Models", []):
            for detail in model.get("Model_Details", []):
                ktyp_nr = detail.get("KTypNr")
                if ktyp_nr:
                    fresh_url = session.get("https://web2.carparts-cat.com/default.aspx?32=28251&51=14401090268&55=025+237+0918%2fW&1131=1&1271=47&1272=dc3210d2-e02b-481a-800a-6b49da0cec3c&1276=1&1282=50&35=144&36=402&124=402&14=4&34=1002083948&1126=1&1146=402&1105=1&10=C2121B0835CC4C80AE3AFA195A2E5510348004&12=140", allow_redirects=True).url

                    qs = parse_qs(urlparse(fresh_url).query)
                    token = qs.get("10", [None])[0]
                    print(f"Fetched token: {token} for KTypNr: {ktyp_nr}")

                    url = f'https://web2.carparts-cat.com/default.aspx?10={token}&14=4&32={ktyp_nr}&12=110&1277=9997'

                    detail["product_url"] = url
                    scrap_products_grps_urls = scrape_quickstart(url)
                    detail["product_grps_urls"] = scrap_products_grps_urls

                    for grp in scrap_products_grps_urls:
                        grp_url = grp.get("url")
                        if grp_url:
                            parts = scrape_brake_parts(grp_url)
                            new_product_grps_parts = []
                            for i in range(0, len(parts) - 1, 2):
                                part_numbers = parts[i].get('part_numbers')
                                if part_numbers and isinstance(part_numbers, list):
                                    for pn in part_numbers:
                                        part_url = pn.get('url')
                                        if part_url:
                                            part_details = scrape_part_details(part_url)
                                            pn['details'] = part_details
                                            print(part_details)
                                parts[i + 1]['part_numbers'] = part_numbers
                                new_product_grps_parts.append(parts[i + 1])
                            grp["product_grps_parts"] = new_product_grps_parts


    with open(os.path.join(output_folder, file_path), 'w', encoding='utf-8') as f:
        json.dump(abarth, f, indent=4, ensure_ascii=False)


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    input_folder = os.path.join(os.path.dirname(script_dir), "output_models")
    output_folder = os.path.join(os.path.dirname(script_dir), "final_output_models")

    if not os.path.exists(input_folder):
        print(f"❌ Input folder not found: {input_folder}")
        return
    
    # Get all JSON files from the output_models folder
    json_files = [
        os.path.join(input_folder, f)
        for f in os.listdir(input_folder)
        if f.endswith('.json') and os.path.isfile(os.path.join(input_folder, f))
    ]
    
    print(f"📂 Found {len(json_files)} JSON files to process in {input_folder}")
    
    # Process each file one by one
    for json_file in json_files:
        try:
            processed_file = process_model_file(json_file, output_folder)
            print(f"Successfully processed {json_file} -> {processed_file}")
        except Exception as e:
            print(f"Failed to process {json_file}: {e}")
    
    print("All files processed!")


if __name__ == "__main__":
    main()

# https://web2.carparts-cat.com/default.aspx?10=09F5FCBB89E442148E106649DA7B8736348004&14=4&32=28251&12=110&1277=9997