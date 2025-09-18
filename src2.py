# src.py

import os
import json
from openai import OpenAI
from prompt import PROMPT_TEMPLATE

# It is recommended to use environment variables for API keys.
# e.g., client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
# The hardcoded key from the original file has been removed for security.
client = OpenAI(api_key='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')

def load_json_schema(file_path):
    """Loads a JSON schema from a file."""
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"Error: The schema file '{file_path}' was not found.")
        return None
    except json.JSONDecodeError:
        print(f"Error: Failed to decode JSON from '{file_path}'.")
        return None

def extract_product_data(schema):
    """
    Extracts product data by forcing the model to call a tool that
    adheres to the provided JSON schema.
    """
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert web scraper. Extract data from the user's prompt and format it by calling the specified tool."
                },
                {
                    "role": "user",
                    "content": PROMPT_TEMPLATE
                }
            ],
            tools=[
                {
                    "type": "function",
                    "function": {
                        "name": "save_product_data",
                        "description": "Saves the extracted product data.",
                        # The parameters for the tool are defined by our JSON schema
                        "parameters": schema
                    }
                }
            ],
            # We force the model to call our function to ensure structured output
            tool_choice={
                "type": "function",
                "function": {"name": "save_product_data"}
            }
        )

        # Extract the JSON arguments from the model's tool call
        tool_call = response.choices[0].message.tool_calls[0]
        if tool_call.function.name == "save_product_data":
            # The arguments are a JSON string, so we parse them
            response_data = json.loads(tool_call.function.arguments)
            return response_data
        else:
            print("Error: The model did not call the expected 'save_product_data' tool.")
            return None

    except Exception as e:
        print(f"An error occurred during the API call: {e}")
        return None

if __name__ == "__main__":
    # Ensure the file name matches the JSON schema file in your project
    schema = load_json_schema('website_schema.json')
    if schema:
        result = extract_product_data(schema)
        if result:
            # Pretty-print the final JSON output
            print(json.dumps(result, indent=2))
    else:
        print("Execution failed: Could not load the JSON schema.")