import os
import asyncio
import json
import re
from typing import Type, Optional, Dict, Any, List
from dotenv import load_dotenv
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, LLMExtractionStrategy, CacheMode
from models import SCHEMAS, ENHANCED_PRODUCT_JSON_SCHEMA
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_llm_strategy(schema_model: Type, instruction: Optional[str] = None, model_name: str = "deepseek-r1-distill-llama-70b"):
    """Return an LLMExtractionStrategy configured for Groq + DeepSeek."""
    load_dotenv()

    provider = f"groq/{model_name}"
    api_token = os.getenv("GROQ_API_KEY")
    if not api_token:
        raise RuntimeError("GROQ_API_KEY not set. Put it in .env or your environment.")

    # Enhanced instruction for better extraction
    default_instruction = """
    Extract all product information from this webpage content and return it as valid JSON.
    
    Instructions:
    - Extract ALL visible product details, specifications, and features
    - For prices, keep the original format with currency symbols
    - For images, provide full URLs (convert relative to absolute if needed)
    - For specifications, extract all technical details into key-value pairs
    - If information is not available, use null for that field
    - Return only valid JSON that matches the provided schema
    - Be thorough and accurate in your extraction
    """
    instruction = instruction or default_instruction

    # Get JSON Schema from Pydantic model
    schema = schema_model.model_json_schema()

    return LLMExtractionStrategy(
        provider=provider,
        api_token=api_token,
        schema=schema,
        extraction_type="schema",
        instruction=instruction,
        input_format="markdown",
        verbose=True,
    )

async def run_crawl(url: str, schema_model: Type, instruction: Optional[str] = None, 
                   model_name: str = "deepseek-r1-distill-llama-70b", timeout: int = 30) -> Dict[str, Any]:
    """Fetch a URL with Crawl4AI and apply the LLM extraction strategy."""
    
    try:
        strategy = get_llm_strategy(schema_model, instruction, model_name)
        
        config = CrawlerRunConfig(
            extraction_strategy=strategy,
            cache_mode=CacheMode.BYPASS,
            word_count_threshold=1,
            only_text=False,
            verbose=True,
            delay_before_return_html=2.0,
            page_timeout=timeout * 1000,  # Convert to milliseconds
        )
        
        async with AsyncWebCrawler(verbose=True) as crawler:
            result = await crawler.arun(url=url, config=config)
            
            items = []
            error = None
            
            if result.success:
                if result.extracted_content:
                    try:
                        # Parse the extracted JSON content
                        extracted_data = json.loads(result.extracted_content)
                        
                        # Handle both single items and lists
                        if isinstance(extracted_data, list):
                            items = extracted_data
                        elif isinstance(extracted_data, dict):
                            items = [extracted_data]
                        else:
                            logger.warning(f"Unexpected extracted content type for {url}")
                            
                    except json.JSONDecodeError as e:
                        logger.error(f"Failed to parse JSON for {url}: {e}")
                        error = f"JSON parsing error: {e}"
                else:
                    logger.warning(f"No extracted content for {url}")
                    error = "No content extracted"
            else:
                error = result.error_message or "Crawling failed"
                logger.error(f"Crawling failed for {url}: {error}")
            
            return {
                "url": url,
                "success": result.success,
                "error": error,
                "items": items,
                "meta": {
                    "status_code": getattr(result, "status_code", None),
                    "elapsed_ms": getattr(result, "elapsed_ms", None),
                    "markdown_length": len(result.markdown) if result.markdown else 0,
                }
            }
            
    except Exception as e:
        logger.error(f"Exception while crawling {url}: {str(e)}")
        return {
            "url": url,
            "success": False,
            "error": str(e),
            "items": [],
            "meta": {}
        }

class ProductScraper:
    """Enhanced product scraper using Crawl4AI + Groq."""
    
    def __init__(self, schema: str = "enhanced_product", model: str = "deepseek-r1-distill-llama-70b"):
        self.schema = schema
        self.model = model
        self.schema_model = SCHEMAS[schema]
        
    async def scrape_single_product(self, url: str, instruction: Optional[str] = None, timeout: int = 30) -> Dict[str, Any]:
        """Scrape a single product URL and return structured data."""
        
        return await run_crawl(
            url=url,
            schema_model=self.schema_model,
            instruction=instruction,
            model_name=self.model,
            timeout=timeout
        )

async def scrape_multiple_products(urls: List[str], schema: str = "enhanced_product", 
                                 model: str = "deepseek-r1-distill-llama-70b",
                                 instruction: Optional[str] = None,
                                 timeout: int = 30,
                                 output_file: str = "scraped_products.json") -> List[Dict[str, Any]]:
    """Scrape multiple product URLs and save results."""
    
    scraper = ProductScraper(schema=schema, model=model)
    results = []
    
    logger.info(f"Starting to scrape {len(urls)} URLs with schema '{schema}'...")
    
    for i, url in enumerate(urls, 1):
        logger.info(f"Scraping {i}/{len(urls)}: {url}")
        
        try:
            result = await scraper.scrape_single_product(url, instruction, timeout)
            results.append(result)
            
            # Log extraction results
            if result['success'] and result['items']:
                logger.info(f"✅ Successfully extracted {len(result['items'])} items from {url}")
            else:
                logger.warning(f"⚠️ No items extracted from {url}: {result.get('error', 'Unknown error')}")
            
            # Small delay to be respectful to the server
            await asyncio.sleep(1)
            
        except Exception as e:
            logger.error(f"❌ Failed to scrape {url}: {str(e)}")
            results.append({
                "url": url,
                "success": False,
                "error": str(e),
                "items": [],
                "meta": {}
            })
    
    # Save results to file
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        logger.info(f"✅ Results saved to {output_file}")
    except Exception as e:
        logger.error(f"❌ Failed to save results: {str(e)}")
    
    return results

def load_urls_from_file(file_path: str = "urls.txt") -> List[str]:
    """Load URLs from a text file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            urls = [line.strip() for line in f if line.strip() and not line.startswith('#')]
        logger.info(f"Loaded {len(urls)} URLs from {file_path}")
        return urls
    except FileNotFoundError:
        logger.error(f"URLs file {file_path} not found")
        return []

# Batch processing utility
async def batched_extract(urls: List[str], schema: str = "enhanced_product",
                         model: str = "deepseek-r1-distill-llama-70b",
                         batch_size: int = 5, timeout: int = 30) -> List[Dict[str, Any]]:
    """Process URLs in batches to avoid overwhelming the API."""
    
    all_results = []
    
    for i in range(0, len(urls), batch_size):
        batch_urls = urls[i:i + batch_size]
        logger.info(f"Processing batch {i//batch_size + 1}: {len(batch_urls)} URLs")
        
        batch_results = await scrape_multiple_products(
            urls=batch_urls,
            schema=schema,
            model=model,
            timeout=timeout,
            output_file=f"batch_{i//batch_size + 1}_results.json"
        )
        
        all_results.extend(batch_results)
        
        # Longer delay between batches
        if i + batch_size < len(urls):
            logger.info("Waiting 5 seconds before next batch...")
            await asyncio.sleep(5)
    
    return all_results