
from openai import OpenAI
import os
import json
from prompt import PROMPT_TEMPLATE

# os.environ["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key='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')

def load_json_schema(file_path):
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
   

def products(schema):
    try:
        response = client.responses.create(
            model="gpt-4o",
            tools=[{"type": "web_search_preview"}],
            input=PROMPT_TEMPLATE,
            text={
                "format": {
                    "type": "json_schema",
                    "name": "product",
                    "schema": schema,
                    "strict": True
                }
            }
        )
        # response = client.chat.completions.create(
        #     model="gpt-4o",
        #     messages=[
        #         {
        #             "role": "system",
        #             "content": "You are an expert web scraper that returns JSON strictly following a JSON Schema."
        #         },
        #         {
        #             "role": "user",
        #             "content": PROMPT_TEMPLATE
        #         }
        #     ],
        #     response_format="json",
        #     tools=[{"type": "web_search_preview"}],
        #     tool_choice="auto"
        # )

        response_data = json.loads(response.output_text)
        return response_data
    except Exception as e:
        print(f"An error occurred: {e}")
        return None
   
if __name__ == "__main__":
    schema = load_json_schema('website_schema.json')
    # print(schema)
    if schema:
        result = products(schema)
        print(result)
    else:
        print("Failed to load schema.")