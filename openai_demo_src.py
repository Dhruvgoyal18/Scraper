from openai import OpenAI
import os
import json
from typing import Dict, Any, Optional

# Use environment variable for API key
client = OpenAI(api_key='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')

# Define the schema directly in the code (from your attached file)
PRODUCT_SCHEMA = {
    "type": "object",
    "properties": {
        "product": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "company_name": {
                        "type": "string",
                        "description": "Name of the company associated with the product."
                    },
                    "product_id": {
                        "type": "string",
                        "description": "This is going to display the unique Id that is associated to the product."
                    },
                    "product_name": {
                        "type": "string",
                        "description": "Going to display the name of the product listed on the website"
                    },
                    "product_description": {
                        "type": "string",
                        "description": "Going to look out for the description of the product."
                    },
                    "image_link": {
                        "type": "string",
                        "description": "This is going to fetch the link associated with the product"
                    },
                    "product_technical_specifications": {
                        "type": "object",
                        "description": "Dynamically maps the first column of the specification table to the second column as key-value pairs.",
                        "additionalProperties": {
                            "type": ["string", "number", "integer", "boolean"]
                        }
                    },
                    "product_inventory": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "stock_available": {
                                    "type": "integer",
                                    "description": "Total number of parts available in stock."
                                },
                                "minimum_order_quantity": {
                                    "type": "integer",
                                    "description": "Minimum quantity required to place an order."
                                },
                                "ship_from": {
                                    "type": "string",
                                    "description": "Location from where the product ships."
                                },
                                "country_of_origin": {
                                    "type": "string",
                                    "description": "Country where the product is manufactured or shipped from."
                                },
                                "date_code": {
                                    "type": "string",
                                    "description": "Manufacturing date code of the product."
                                },
                                "manufacturer_lead_time": {
                                    "type": "string",
                                    "description": "Manufacturer lead time for new stock."
                                },
                                "price_breaks": {
                                    "type": "array",
                                    "description": "Price tiers based on quantity ordered.",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "quantity_range": {
                                                "type": "string",
                                                "description": "The minimum quantity at which the price applies, e.g., '81+', '100+', etc."
                                            },
                                            "unit_price": {
                                                "type": "number",
                                                "description": "Unit price for the specified quantity range."
                                            }
                                        },
                                        "required": ["quantity_range", "unit_price"],
                                        "additionalProperties": False
                                    }
                                }
                            },
                            "required": [
                                "stock_available", "minimum_order_quantity", "ship_from",
                                "country_of_origin", "date_code", "manufacturer_lead_time",
                                "price_breaks"
                            ],
                            "additionalProperties": False
                        }
                    }
                },
                "required": [
                    "company_name", "product_id", "product_name", "product_description",
                    "image_link", "product_technical_specifications", "product_inventory"
                ],
                "additionalProperties": False
            }
        }
    },
    "required": ["product"],
    "additionalProperties": False
}

def create_prompt_template(url: str = None, html_content: str = None) -> str:
    """
    Create a prompt template for web scraping
    
    Args:
        url: URL to scrape (if using web search)
        html_content: HTML content to parse (if content is already available)
    """
    base_prompt = """
    You are an expert web scraper that extracts product information from e-commerce websites.
    Your task is to extract product data and return it in the exact JSON format specified by the schema.
    
    Instructions:
    1. Extract all product information including company name, product ID, name, description, and image links
    2. Parse technical specifications from tables, mapping column 1 to column 2 as key-value pairs
    3. Extract inventory information including stock, pricing, shipping details
    4. Parse price breaks/tiers based on quantity
    5. Return only valid JSON that matches the schema exactly
    
    """
    
    if url:
        return base_prompt + f"Please scrape product information from this URL: {url}"
    elif html_content:
        return base_prompt + f"Please extract product information from this HTML content:\n\n{html_content}"
    else:
        return base_prompt + "Please provide either a URL or HTML content to scrape."

def scrape_products(url: str = None, html_content: str = None) -> Optional[Dict[str, Any]]:
    """
    Scrape product data from a URL or HTML content
    
    Args:
        url: URL to scrape
        html_content: HTML content to parse
        
    Returns:
        Dictionary containing scraped product data or None if error
    """
    try:
        prompt = create_prompt_template(url, html_content)
        
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert web scraper that returns JSON strictly following a JSON Schema."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "product_data",
                    "schema": PRODUCT_SCHEMA,
                    "strict": True
                }
            }
        )
        
        response_data = json.loads(response.choices[0].message.content)
        return response_data
        
    except Exception as e:
        print(f"An error occurred: {e}")
        return None

def load_json_schema(file_path: str) -> Optional[Dict[str, Any]]:
    """
    Load JSON schema from file (optional - schema is already defined above)
    """
    try:
        with open(file_path, 'r') as f:
            schema_content = json.load(f)
            return schema_content
    except FileNotFoundError:
        print(f"The specified file '{file_path}' was not found.")
        return None
    except json.JSONDecodeError:
        print("Failed to decode JSON.")
        return None

def save_results(data: Dict[str, Any], filename: str = "scraped_products.json"):
    """
    Save scraped data to a JSON file
    """
    try:
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"Results saved to {filename}")
    except Exception as e:
        print(f"Failed to save results: {e}")

if __name__ == "__main__":
    # Example usage
    
    # Method 1: Scrape from URL
    url = "https://www.arrow.com/en/products/1258.7041/mentor-gmbh-co"
    result = scrape_products(url=url)
    print(result)
    
    # Method 2: Parse HTML content
    # html_content = "<html>...</html>"  # Your HTML content here
    # result = scrape_products(html_content=html_content)
    
    # # For testing - you'll need to provide actual URL or HTML content
    # print("Please provide a URL or HTML content to scrape.")
    # print("Example usage:")
    # print("result = scrape_products(url='https://example.com/product')")
    # print("or")
    # print("result = scrape_products(html_content='<html>...</html>')")
    
    # Uncomment below when you have actual data to scrape
    # if result:
    #     print("Scraped data:", json.dumps(result, indent=2))
    #     save_results(result)
    # else:
    #     print("Failed to scrape data.")