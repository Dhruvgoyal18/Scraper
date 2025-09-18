import json
import math

def split_json_into_thirds(input_file, output_prefix):
    """
    Split the JSON data into 3 roughly equal parts based on total number of products
    """
    # Read the original JSON file
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Calculate total products across all brands
    total_products = sum(len(brand['products']) for brand in data)
    target_products_per_part = math.ceil(total_products / 3)
    
    print(f"Total brands: {len(data)}")
    print(f"Total products: {total_products}")
    print(f"Target products per part: {target_products_per_part}")
    
    # Split into 3 parts
    parts = [[], [], []]
    current_part = 0
    current_part_products = 0
    
    for brand in data:
        brand_product_count = len(brand['products'])
        
        # If adding this brand would exceed target and we're not on the last part
        if (current_part_products + brand_product_count > target_products_per_part 
            and current_part < 2 
            and current_part_products > 0):
            current_part += 1
            current_part_products = 0
        
        parts[current_part].append(brand)
        current_part_products += brand_product_count
    
    # Save each part to a separate file
    for i, part in enumerate(parts, 1):
        output_file = f"{output_prefix}_part{i}.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(part, f, indent=2, ensure_ascii=False)
        
        part_products = sum(len(brand['products']) for brand in part)
        print(f"Part {i}: {len(part)} brands, {part_products} products -> {output_file}")

if __name__ == "__main__":
    input_file = "product_data copy.json"
    output_prefix = "product_data"
    
    split_json_into_thirds(input_file, output_prefix)
    print("\nSplitting completed!")