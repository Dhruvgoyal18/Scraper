#!/usr/bin/env python3
"""
Enhanced Product Scraper using Crawl4AI + Groq
Scrapes product data from URLs and outputs structured JSON data.
"""

import asyncio
import json
import argparse
from pathlib import Path
from scraper_utils import scrape_multiple_products, load_urls_from_file, ProductScraper
from models import ENHANCED_PRODUCT_JSON_SCHEMA, SCHEMAS
import logging

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def main():
    parser = argparse.ArgumentParser(description='Enhanced Product Scraper with Crawl4AI + Groq')
    parser.add_argument('--url', help='Single URL to scrape')
    parser.add_argument('--url-file', default='urls.txt', help='File containing URLs to scrape')
    parser.add_argument('--output', default='scraped_products.json', help='Output JSON file')
    parser.add_argument('--schema', default='enhanced_product', 
                       choices=list(SCHEMAS.keys()), 
                       help='Schema to use for extraction')
    parser.add_argument('--model', default='deepseek-r1-distill-llama-70b', 
                       help='Groq model to use')
    parser.add_argument('--instruction', help='Custom extraction instruction')
    parser.add_argument('--timeout', type=int, default=30, help='Request timeout in seconds')
    parser.add_argument('--print-schema', action='store_true', help='Print the JSON schema and exit')
    
    args = parser.parse_args()
    
    if args.print_schema:
        schema_model = SCHEMAS[args.schema]
        print(f"JSON Schema for {args.schema}:")
        print(json.dumps(schema_model.model_json_schema(), indent=2))
        return
    
    # Load URLs
    if args.url:
        urls = [args.url]
    else:
        urls = load_urls_from_file(args.url_file)
        if not urls:
            logger.error(f"No URLs found in {args.url_file}")
            return
    
    logger.info(f"Found {len(urls)} URLs to scrape")
    logger.info(f"Using schema: {args.schema}")
    logger.info(f"Using model: groq/{args.model}")
    logger.info(f"Output file: {args.output}")
    
    # Scrape products
    results = await scrape_multiple_products(
        urls=urls,
        schema=args.schema,
        model=args.model,
        instruction=args.instruction,
        timeout=args.timeout,
        output_file=args.output
    )
    
    # Print summary
    successful_scrapes = sum(1 for r in results if r.get('items') and len(r['items']) > 0)
    total_items = sum(len(r.get('items', [])) for r in results)
    
    logger.info(f"Scraping completed:")
    logger.info(f"  Total URLs: {len(urls)}")
    logger.info(f"  Successful extractions: {successful_scrapes}")
    logger.info(f"  Total items extracted: {total_items}")
    logger.info(f"  Results saved to: {args.output}")
    
    # Print sample result
    if results and results[0].get('items'):
        logger.info("\nSample extracted data:")
        print(json.dumps(results[0]['items'][0] if results[0]['items'] else {}, indent=2))

async def test_single_product():
    """Test function for development."""
    test_url = "https://www.rockauto.com/en/moreinfo.php?pk=5263290&cc=1438893&pt=8900&jsn=362"
    
    scraper = ProductScraper()
    result = await scraper.scrape_single_product(test_url)
    
    print("Test Result:")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    # Uncomment for testing
    # asyncio.run(test_single_product())
    
    # Main execution
    asyncio.run(main())