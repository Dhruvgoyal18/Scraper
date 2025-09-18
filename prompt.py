# prompt.py

PROMPT_TEMPLATE = """
You are an expert web data extractor. Your task is to extract structured product data from the provided URL, conforming strictly to the required JSON format.

**Target URL**: https://www.arrow.com/en/products/1258.7041/mentor-gmbh-co

Follow these instructions precisely:
1.  Navigate to the URL and extract the information from the visible content.
2.  The extracted text must match the webpage content verbatim. Do not summarize or alter it.
3.  Format the final output by calling the required tool with the extracted data.

### Data Fields to Extract:

- **company_name**: The manufacturer's name, found near the product title (e.g., "MENTOR").
- **product_id**: The unique product identifier (e.g., "1258.7041").
- **product_name**: The full name of the product.
- **product_description**: The brief description below the product name. If not present, use the product_name.
- **image_link**: The direct `src` URL of the main product image.
- **product_technical_specifications**:
    - Locate the "Product Technical Specifications" table.
    - Convert every row into a key-value pair in a single JSON object. The left column is the key, and the right column is the value.
- **product_inventory**:
    - This must be an **array of objects**.
    - Find each inventory or shipping block on the page and create one object per block.
    - For each inventory object, extract:
        - **stock_available**: The integer value from "In stock: XXX parts".
        - **minimum_order_quantity**: The integer value 'Y' from "Minimum Y".
        - **ship_from**: The location from the "Ships from:" field.
        - **country_of_origin**: The value from the "Country Of Origin" field.
        - **date_code**: The value from the "Date Code:" field.
        - **manufacturer_lead_time**: The value from the "Manufacturer Lead Time" field.
        - **price_breaks**: An array of price tier objects. For each tier in the pricing table:
            - **quantity_range**: The quantity range as a string (e.g., "81+").
            - **unit_price**: The numeric part of the price as a float (e.g., for "$1.4002", extract `1.4002`).
"""