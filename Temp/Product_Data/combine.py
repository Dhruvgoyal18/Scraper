import os
import json
import re

def extract_subcategories(data):
    """
    Extracts only the 'subcategories' field from each record if present.
    Supports both dict and list structures.
    """
    subcategories = []
    if isinstance(data, dict):
        if 'subcategories' in data and isinstance(data['subcategories'], list):
            subcategories.extend(data['subcategories'])
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and 'subcategories' in item and isinstance(item['subcategories'], list):
                subcategories.extend(item['subcategories'])
    return subcategories

def combine_json_files(input_folder, output_file):
    combined_subcategories = []

    # Get all JSON files except the output file
    json_files = [
        f for f in os.listdir(input_folder)
        if f.endswith(".json") and f != os.path.basename(output_file)
    ]

    # Sort files by numeric part in the filename if present
    json_files.sort(
        key=lambda x: int(re.search(r'(\d+)', x).group()) if re.search(r'(\d+)', x) else 0
    )

    for filename in json_files:
        file_path = os.path.join(input_folder, filename)
        print(f"Processing: {filename}")

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                subcats = extract_subcategories(data)
                combined_subcategories.extend(subcats)
        except json.JSONDecodeError as e:
            print(f"Skipping {filename} due to JSON error: {e}")
        except Exception as e:
            print(f"Skipping {filename} due to unexpected error: {e}")

    # Write combined subcategories to output file
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(combined_subcategories, f, indent=4, ensure_ascii=False)

    print(f"\n✅ Combined {len(json_files)} files into: {output_file}")
    print(f"Total subcategories: {len(combined_subcategories)}")

if __name__ == "__main__":
    input_folder = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(input_folder, "rockauto_brands_ACURA_products_part_final.json")
    combine_json_files(input_folder, output_file)
