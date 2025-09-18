# import getpass
# import os

# from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint

# llm = HuggingFaceEndpoint(
#     repo_id="deepseek-ai/DeepSeek-R1-0528",
#     task="text-generation",
#     max_new_tokens=512,
#     do_sample=False,
#     repetition_penalty=1.03,
#     provider="auto",  # let Hugging Face choose the best provider for you
# )

# chat_model = ChatHuggingFace(llm=llm)

# from langchain_core.messages import (
#     HumanMessage,
#     SystemMessage,
# )

# messages = [
#     SystemMessage(content="You're a helpful assistant"),
#     HumanMessage(
#         content="I want to get the data of website named: www.rockauto.com"
#     ),
# ]

# ai_msg = chat_model.invoke(messages)
# print(ai_msg.content)

# from langchain.output_parsers import StructuredOutputParser, ResponseSchema
# from langchain.prompts import ChatPromptTemplate

# # Define JSON schema
# response_schemas = [
#     ResponseSchema(name="name", description="Full name of the cricket player"),
#     ResponseSchema(name="spouse", description="Name of the player's spouse/partner"),
#     ResponseSchema(name="age", description="Current age of the player"),
#     ResponseSchema(name="teams", description="List of teams the player has played for (international, domestic, IPL, etc.)"),
#     ResponseSchema(name="images", description="URLs or descriptions of notable images/photos of the player"),
#     ResponseSchema(name="daughter", description="Information about the player's daughter(s) if any"),
#     ResponseSchema(name="best_innings", description="Details of the player's best cricket innings including score, match details, and significance"),
#     ResponseSchema(name="style_of_play", description="Description of the player's batting/bowling style, playing position, and key characteristics")
# ]

# output_parser = StructuredOutputParser.from_response_schemas(response_schemas)
# format_instructions = output_parser.get_format_instructions()

# # Create prompt with instructions
# prompt = ChatPromptTemplate.from_messages([
#     ("system", "You are a helpful assistant."),
#     ("human", "{question}\n{format_instructions}")
# ])

# # Format prompt
# prompt_text = prompt.format_messages(question="Who is Virat Kohli?", format_instructions=format_instructions)

# ai_msg = chat_model.invoke(prompt_text)

# # Parse into JSON
# parsed = output_parser.parse(ai_msg.content)
# print(parsed)



import getpass
import os

from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from langchain.output_parsers import StructuredOutputParser, ResponseSchema
from langchain.prompts import ChatPromptTemplate

llm = HuggingFaceEndpoint(
    repo_id="deepseek-ai/DeepSeek-R1-0528",
    task="text-generation",
    max_new_tokens=512,
    do_sample=False,
    repetition_penalty=1.03,
    provider="auto",  # let Hugging Face choose the best provider for you
)

chat_model = ChatHuggingFace(llm=llm)

# Define JSON schema for rockauto.com product data
response_schemas = [
    ResponseSchema(name="product_name", description="Name of the auto part or product"),
    ResponseSchema(name="product_price", description="Price of the product"),
    ResponseSchema(name="product_description", description="Detailed description of the product"),
    ResponseSchema(name="brand", description="Brand or manufacturer of the product"),
    ResponseSchema(name="part_number", description="Part number or SKU of the product"),
    ResponseSchema(name="availability", description="Stock availability status"),
    ResponseSchema(name="images", description="List of product image URLs"),
    ResponseSchema(name="specifications", description="Technical specifications and details as a JSON object")
]

output_parser = StructuredOutputParser.from_response_schemas(response_schemas)
format_instructions = output_parser.get_format_instructions()

# Create prompt with instructions
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful assistant that extracts auto parts data from websites"),
    ("human", "{question}\n{format_instructions}")
])

# Format prompt
prompt_text = prompt.format_messages(
    question="I want to get the data of website named: https://web2.carparts-cat.com/default.aspx?30=5&32=0&330=25&31=4731&10=D0CEEB875ACD41A8A1BBE31D2A42F461348004&14=4&1271=0&1272=c8c4c746-fa97-4f03-a14d-fa1dc88a1992&12=102. Please provide sample auto parts data in the specified format.",
    format_instructions=format_instructions
)

ai_msg = chat_model.invoke(prompt_text)

# Parse into JSON
try:
    parsed = output_parser.parse(ai_msg.content)
    print("Parsed JSON:")
    print(parsed)
except Exception as e:
    print("Error parsing response:", e)
    print("Raw response:")
    print(ai_msg.content)