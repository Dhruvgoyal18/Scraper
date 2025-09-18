
from openai import OpenAI
import os
import json

# os.environ["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key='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')

# def load_json_schema(file_path):
#     try:
#         with open(file_path, 'r') as f:
#             schema_content = json.load(f)
#             return schema_content
#     except FileNotFoundError:
#         print(f"The specified file '{file_path}' was not found.")
#         return None
#     except json.JSONDecodeError:
#         print("Failed to decode JSON.")
#         return None
   

def products(schema):
    try:
        response = client.responses.create(
            model="gpt-4o",
            tools=[{"type": "web_search_preview"}],
            input='''You are an expert web scraper. Your task is to extract specific information from the provided URL. Adhere strictly to the following instructions:
                1. **Access the URL:** Navigate to the specified webpage.
                2. **Strict Extraction Only:** Extract *only* the information explicitly requested below. Do NOT generate, infer, summarize, or provide any content that is not directly visible and exactly as it appears on the page.
                3. **Exact Matching:** The extracted data must be an exact match to the text found on the webpage.
                **Information to Extract:**
                * **Company Name:** Locate the name of the company. This is typically found near the logo, at the top of the page, or associated with the product header.
                * **Product ID:** Identify the product's unique identifier. This is usually present in the main product title, prominently displayed near the product name, or can be found in the URL itself.
                * **Product Name:** Find the full name of the product. This is generally listed directly below the Product ID or as the primary product heading.
                * **Product Description:** Extract the concise description of the product. This should be the text appearing immediately after or below the Product Name. Do NOT expand on this description or include additional details not directly part of this specific descriptive text.
                **Negative Constraints (Crucial):**
                * Do NOT provide any introductory or concluding remarks.
                * Do NOT explain your process or reasoning.
                * Do NOT include any information outside of the requested fields.
                * Do NOT interpret or rephrase the content; extract it verbatim.
                **Example for Context:**
                **Input URL:** `https://www.arrow.com/en/products/1279.1001/mentor-gmbh-co`
                **Desired Output:**
                ```json
                {
                "Company Name": "MENTOR",
                "Product ID": "1279.1001",
                "Product Name": "LED Light Pipes",
                "Product Description": "LED Light Pipe Round Right Angle Rigid"
                }
                Now do it for this webpage -> https://www.arrow.com/en/products/929852-01-15-rb/3m
                And please stick to the provided info, no need to change even a word. I want the information correctly''',
            text={
                "format": {
                    "type": "json_schema",
                    "name": "product",
                    "schema": schema,
                    "strict": True
                }
            }
        )
        response_data = json.loads(response.output_text)
        return response_data
    except Exception as e:
        print(f"An error occurred: {e}")
        return None
   
if __name__ == "__main__":
    schema = {
        "type": "object",
        "properties": {
            "product" : {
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
                            "description": "This is going to diplay the unique Id that is associated to the product."
                        },
                        "product_name": {
                            "type": "string",
                            "description": "Going to display the name of the product listed on the website"
                        },
                        "product_description": {
                            "type": "string",
                            "description": "Going to look out for the description of the product."
                        }
                    },
                    "required": [
                        "company_name",
                        "product_id",
                        "product_name",
                        "product_description"
                    ],
                    "additionalProperties": False
                }  
            }
        },
        "required": ["product"],
        "additionalProperties": False
    }
   
    if schema:
        result = products(schema)
        print(result)
    else:
        print("Failed to load schema.")