from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from langchain.output_parsers import StructuredOutputParser, ResponseSchema
from langchain.prompts import ChatPromptTemplate
import os

class LLMDataExtractor:
    
    def __init__(self, huggingface_token: str = None):
        self.huggingface_token = huggingface_token or os.getenv('HUGGINGFACEHUB_API_TOKEN')
        self.setup_llm()
    
    def setup_llm(self):
        """Initialize the LLM and output parser"""
        self.llm = HuggingFaceEndpoint(
            repo_id="deepseek-ai/DeepSeek-R1-0528",
            task="text-generation",
            max_new_tokens=512,
            do_sample=False,
            repetition_penalty=1.03,
            provider="auto",
            huggingfacehub_api_token=self.huggingface_token
        )
        
        self.chat_model = ChatHuggingFace(llm=self.llm)
        
        # Define response schema for auto parts data
        self.response_schemas = [
            ResponseSchema(name="product_name", description="Name of the auto part or product"),
            ResponseSchema(name="product_price", description="Price of the product"),
            ResponseSchema(name="product_description", description="Detailed description of the product"),
            ResponseSchema(name="brand", description="Brand or manufacturer of the product"),
            ResponseSchema(name="part_number", description="Part number or SKU of the product"),
            ResponseSchema(name="availability", description="Stock availability status"),
            ResponseSchema(name="images", description="List of product image URLs"),
            ResponseSchema(name="specifications", description="Technical specifications and details as a JSON object")
        ]
        
        self.output_parser = StructuredOutputParser.from_response_schemas(self.response_schemas)
        self.format_instructions = self.output_parser.get_format_instructions()
        
        # Create prompt template
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful assistant that extracts auto parts data from HTML content. "
                      "Extract all available product information and format it according to the schema. "
                      "If a field is not available, use 'N/A' or empty list/dict as appropriate."),
            ("human", "Extract auto parts data from this HTML content:\n\n{html_content}\n\n{format_instructions}")
        ])