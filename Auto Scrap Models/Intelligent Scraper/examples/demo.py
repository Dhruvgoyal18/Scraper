from main import IntelligentWebScraper
from config import Config
import json

def demo_basic_scraping():
    """Basic scraping demo"""
    print("🚀 Starting Basic Scraping Demo")
    
    scraper = IntelligentWebScraper()
    
    result = scraper.scrape_iteratively(
        start_url="https://python.org",
        user_query="What are the latest Python features and releases?"
    )
    
    print(f"\n✅ Scraping completed!")
    print(f"Answer: {result['answer'][:500]}...")
    print(f"Pages visited: {result['total_pages_visited']}")
    print(f"Relevant pages: {result['relevant_pages']}")

def demo_custom_config():
    """Demo with custom configuration"""
    print("🔧 Starting Custom Config Demo")
    
    # Custom configuration
    config = Config()
    config.MAX_DEPTH = 2
    config.MAX_TOTAL_PAGES = 15
    config.RELEVANCE_THRESHOLD = 5
    config.HEADLESS = False  # Show browser
    
    scraper = IntelligentWebScraper(config)
    
    result = scraper.scrape_iteratively(
        start_url="https://docs.python.org",
        user_query="How to use asyncio in Python?"
    )
    
    # Save results
    with open('scraping_results.json', 'w') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    
    print(f"\n✅ Results saved to scraping_results.json")

def demo_multiple_queries():
    """Demo scraping with multiple queries"""
    print("🔄 Starting Multiple Queries Demo")
    
    queries = [
        "What is machine learning?",
        "How to install Python packages?",
        "What are Python decorators?"
    ]
    
    scraper = IntelligentWebScraper()
    
    for i, query in enumerate(queries, 1):
        print(f"\n📝 Query {i}/{len(queries)}: {query}")
        
        result = scraper.scrape_iteratively(
            start_url='https://textilepages.com/apparel-garments/kids-cotton-tank-top-school-sports-wear.html',
            user_query=query
        )
        
        print(f"Answer: {result['answer'][:200]}...")
        print(f"Sources: {len(result['sources'])}")

if __name__ == "__main__":
    # Run demos
    demo_basic_scraping()
    # demo_custom_config()
    # demo_multiple_queries()
