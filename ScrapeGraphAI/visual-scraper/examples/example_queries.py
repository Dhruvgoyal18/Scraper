"""
Example Queries for Visual Scraper
------------------------------------
This file contains example queries that can be used to test the functionality of the visual scraper.
Each query demonstrates how to interact with the scraper and what kind of results to expect.
"""

from src.scraper.visual_scraper import run_visual_scraper

def main():
    queries = [
        {
            "url": "https://textilepages.com/home-textiles/sultan-peshtemal-premium-turkish-towel",
            "query": "Find the product description"
        },
        {
            "url": "https://example.com",
            "query": "Locate the main heading"
        },
        {
            "url": "https://example.com",
            "query": "Get the price of the product"
        }
    ]

    for item in queries:
        url = item["url"]
        query = item["query"]
        print(f"Running query: '{query}' on {url}")
        run_visual_scraper(url, query)

if __name__ == "__main__":
    main()