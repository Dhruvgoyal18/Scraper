import os
import json
import json 
from Meyle_Pipeline.product_grps import scrape_quickstart
from Meyle_Pipeline.products_grp_parts import scrape_brake_parts
# from integrate import new_product_grps_parts
from Meyle_Pipeline.partnumber_details import scrape_part_details, decode_cf_email

output_models_folder = os.path.join(os.path.dirname(__file__), 'output_models')
json_files = [f for f in os.listdir(output_models_folder) if f.endswith('.json')]
updated_json_folder = os.path.join(os.path.dirname(__file__), 'updated_output_models')
os.makedirs(updated_json_folder, exist_ok=True)

for filename in json_files:
    file_path = os.path.join(output_models_folder, filename)
    print(f"Processing file: {file_path}")
    with open(file_path, 'r', encoding='utf-8') as f:
        brand = json.load(f)


    for car_model in brand.get("Models", []):
        for model in car_model.get("Models", []):
            for detail in model.get("Model_Details", []):
                ktyp_nr = detail.get("KTypNr")
                if ktyp_nr:
                    url = f'https://web2.carparts-cat.com/default.aspx?10=C2121B0835CC4C80AE3AFA195A2E5510348004&14=4&32={ktyp_nr}&12=110&1277=9997'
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
                                part_url = part_numbers[0].get('url')
                                # print(part_url)
                                part_details = scrape_part_details(part_url)
                                parts[i + 1]['part_numbers'] = part_numbers
                                new_product_grps_parts.append(parts[i + 1])
                                
                            grp["product_grps_parts"] = new_product_grps_parts
                            
    updated_file_path = os.path.join(updated_json_folder, filename)
    with open(updated_file_path, 'w', encoding='utf-8') as f:
        json.dump(brand, f, indent=4, ensure_ascii=False)