import json

def extract_part_info(json_data):
    """
    Extract part_number and url from JSON data with proper error handling.
    """
    extracted_parts = []
    
    # Handle different input types
    if isinstance(json_data, str):
        try:
            data = json.loads(json_data)
        except json.JSONDecodeError:
            with open(json_data, 'r', encoding='utf-8') as file:
                data = json.load(file)
    elif isinstance(json_data, dict):
        data = json_data
    else:
        raise ValueError("Input must be JSON string, file path, or dictionary")

    # Navigate through the JSON structure with proper error handling
    if 'products' in data:
        for i, product in enumerate(data['products']):
            try:
                # Skip products with null data
                if product.get('data') is None:
                    # print(f"Skipping product {i}: data is null")
                    continue
                
                # Check if product has the required structure
                if not isinstance(product.get('data'), dict):
                    # print(f"Skipping product {i}: data is not a dictionary")
                    continue
                
                # Safely extract header information
                header = product.get('data', {}).get('header', {})
                if not isinstance(header, dict):
                    print(f"Skipping product {i}: header is not a dictionary")
                    continue
                
                # Extract part number with fallback options
                part_number = header.get('part_number')
                if not part_number:
                    # Try alternative key names if part_number is missing
                    part_number = header.get('partNumber') or header.get('part_num') or "N/A"
                
                # Extract URL
                part_url = product.get('url', "N/A")
                
                # Only add if we have meaningful data
                if part_number != "N/A" and part_url != "N/A":
                    part_info = {
                        'part_number': part_number,
                        'url': part_url
                    }
                    print(f"Extracted: {part_info}")
                    extracted_parts.append(part_info)
                else:
                    print(f"Skipping product {i}: missing part_number or url")
                    
            except Exception as e:
                print(f"Error processing product {i}: {e}")
                continue
    else:
        print("No 'products' key found in JSON data")
    
    return extracted_parts


def extract_part_info_tuples(json_data):
    """
    Extract part_number and url from JSON data as tuples with error handling.
    
    Returns:
        list: List of tuples (part_number, url)
    """
    if isinstance(json_data, str):
        try:
            data = json.loads(json_data)
        except json.JSONDecodeError:
            with open(json_data, 'r', encoding='utf-8') as file:
                data = json.load(file)
    elif isinstance(json_data, dict):
        data = json_data
    else:
        raise ValueError("Input must be JSON string, file path, or dictionary")
    
    extracted_parts = []
    
    if 'products' in data:
        for i, product in enumerate(data['products']):
            try:
                # Skip products with null data
                if product.get('data') is None:
                    continue
                
                # Check if product has the required structure
                if not isinstance(product.get('data'), dict):
                    continue
                
                # Safely extract header information
                header = product.get('data', {}).get('header', {})
                if not isinstance(header, dict):
                    continue
                
                # Extract part number with fallback options
                part_number = header.get('part_number')
                if not part_number:
                    part_number = header.get('partNumber') or header.get('part_num') or "N/A"
                
                # Extract URL
                part_url = product.get('url', "N/A")
                
                # Only add if we have meaningful data
                if part_number != "N/A" and part_url != "N/A":
                    extracted_parts.append((part_number, part_url))
                    
            except Exception as e:
                print(f"Error processing product {i}: {e}")
                continue
    
    return extracted_parts


def extract_detailed_part_info(json_data):
    """
    Extract detailed part information including brand, description, etc.
    """
    extracted_parts = []
    
    # Handle different input types
    if isinstance(json_data, str):
        try:
            data = json.loads(json_data)
        except json.JSONDecodeError:
            with open(json_data, 'r', encoding='utf-8') as file:
                data = json.load(file)
    elif isinstance(json_data, dict):
        data = json_data
    else:
        raise ValueError("Input must be JSON string, file path, or dictionary")

    if 'products' in data:
        for i, product in enumerate(data['products']):
            try:
                # Skip products with null data
                if product.get('data') is None:
                    continue
                
                product_data = product.get('data', {})
                if not isinstance(product_data, dict):
                    continue
                
                # Extract header information
                header = product_data.get('header', {})
                if not isinstance(header, dict):
                    continue
                
                # Build detailed part info
                part_info = {
                    'part_number': header.get('part_number', 'N/A'),
                    'brand': header.get('brand', 'N/A'),
                    'url': product.get('url', 'N/A'),
                    'description': product_data.get('header_description', 'N/A'),
                    'product_description': product_data.get('product_description', 'N/A'),
                    'status': product.get('status', 'N/A'),
                    'scraped_at': product.get('scraped_at', 'N/A')
                }
                
                # Only add if we have a part number and URL
                if part_info['part_number'] != 'N/A' and part_info['url'] != 'N/A':
                    extracted_parts.append(part_info)
                    
            except Exception as e:
                print(f"Error processing detailed info for product {i}: {e}")
                continue
    
    return extracted_parts


def save_extracted_parts(parts_list, filename):
    """
    Save extracted parts to a JSON file.
    """
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(parts_list, f, indent=2, ensure_ascii=False)
        print(f"Extracted parts saved to: {filename}")
        return True
    except Exception as e:
        print(f"Error saving file: {e}")
        return False


# Example usage:
if __name__ == "__main__":
    try:
        # Using with file path
        # print("Extracting part information...")
        parts_info = extract_part_info('rockauto_products_tor_complete.json')
        
        print(f"\nFound {len(parts_info)} valid parts")
        
        # Print first few results
        for i, part in enumerate(parts_info[:5]):  # Show first 5
            print(f"{i+1}. Part Number: {part['part_number']}")
            print(f"   URL: {part['url']}")
            print()
        
        if len(parts_info) > 5:
            print(f"... and {len(parts_info) - 5} more parts")
        
        # Save extracted parts to new file
        if parts_info:
            save_extracted_parts(parts_info, 'extracted_parts.json')
        
        # Also try extracting detailed information
        # print("\nExtracting detailed part information...")
        # detailed_parts = extract_detailed_part_info('rockauto_products_tor_complete.json')
        
        # if detailed_parts:
        #     print(f"Found {len(detailed_parts)} parts with detailed info")
        #     save_extracted_parts(detailed_parts, 'detailed_parts.json')
            
        #     # Show sample detailed info
        #     print("\nSample detailed info:")
        #     for part in detailed_parts[:2]:  # Show first 2 detailed
        #         print(f"Part: {part['part_number']}")
        #         print(f"Brand: {part['brand']}")
        #         print(f"Description: {part['description'][:100]}...")
        #         print(f"Status: {part['status']}")
        #         print("-" * 50)
        
    except FileNotFoundError:
        print("Error: rockauto_products_tor_complete.json file not found")
    except Exception as e:
        print(f"Error: {e}")