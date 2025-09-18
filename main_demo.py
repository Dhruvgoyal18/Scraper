import os
import json
from openai import OpenAI

# Load Prompt Template
PROMPT_TEMPLATE = """
You are an expert web data extractor. Extract accurate and verbatim product information from the given URL. Use **only** the visible, human-readable content — do not infer or guess anything. Follow these strict rules:

1. Extract **exactly** the following fields.
2. If a field is missing, return it as an empty string (""), NOT null.
3. Match the displayed formatting and text **exactly** — no paraphrasing.

**Target URL**: https://www.arrow.com/en/products/1258.7041/mentor-gmbh-co

### Fields to Extract:

- **company_name** → Appears near the product title (e.g., "MENTOR")
- **product_id** → "1258.7041"
- **product_name** → Appears under product_id; e.g., "LED Uni-Color Yellow 2-Pin T/R"
- **product_description** → If no distinct description is found, return the product_name again
- **image_link** → Extract direct `src` of the main image shown on the product page
- **product_inventory**:
  - **stock_available** → Appears as "In stock: XXX parts" → extract XXX as integer
  - **minimum_order_quantity** → Extract the "Minimum Y" value from “Increments of 1, Minimum Y”
  - **ship_from** → From “Ships from:” field
  - **country_of_origin** → From “Country Of Origin:” field
  - **date_code** → From “Date Code:” field
  - **manufacturer_lead_time** → From “Manufacturer Lead Time:” field
  - **price_breaks** → Table with tiered pricing. Extract all rows:
    - `quantity_range`: E.g. "81+", "100+"
    - `unit_price`: E.g. "$1.4002", **return only number part (1.4002) as float**

Return all results in valid JSON format under the root key `product`, which contains a list of one item.
"""

client = OpenAI(api_key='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')

def load_json_schema(file_path):
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[Error] Schema file not found: {file_path}")
        return None
    except json.JSONDecodeError:
        print("[Error] Failed to decode schema JSON.")
        return None


def products(schema):
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert web scraper that returns data strictly conforming to the JSON schema."},
                {"role": "user", "content": PROMPT_TEMPLATE}
            ],
            response_format="json"
        )
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        print(f"[Error] An error occurred: {e}")
        return None


if __name__ == "__main__":
    schema = load_json_schema('demo_schema.json')
    if schema:
        result = products(schema)
        if result:
            print(json.dumps(result, indent=4))
        else:
            print("[Error] No result returned from OpenAI.")
    else:
        print("[Error] Schema loading failed.")
