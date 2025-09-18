#!/usr/bin/env python3
"""
Simple ScrapeGraphAI scraper with minimal configuration
"""

import json
from scrapegraphai.graphs import SmartScraperGraph

def main():
    """Simple scraper with minimal config"""
    print("🚀 Running Simple ScrapeGraphAI Scraper...")
    
    # Minimal configuration
    graph_config = {
        "llm": {
            "model": "ollama/llama3",
        }
    }
    
    # Simple prompt
    prompt = """
    Please extract the following information from this webpage:
    1. Product name and description
    2. Key specifications or features
    3. Contact information (company name, phone, email)
    4. Any pricing information
    """
    
    url = "https://textilepages.com/home-textiles/sultan-peshtemal-premium-turkish-towel"
    
    try:
        # Create and run scraper
        scraper = SmartScraperGraph(
            prompt=prompt,
            source=url,
            config=graph_config
        )
        
        print("⏳ Scraping in progress...")
        result = scraper.run()
        
        if result:
            print("✅ Success! Extracted data:")
            print("=" * 50)
            
            # Display result
            if isinstance(result, dict):
                for key, value in result.items():
                    print(f"{key}: {value}")
                    print("-" * 30)
            else:
                print(result)
            
            # Save to file
            with open('simple_scraped_data.json', 'w', encoding='utf-8') as f:
                if isinstance(result, dict):
                    json.dump(result, f, indent=2, ensure_ascii=False)
                else:
                    json.dump({"content": str(result)}, f, indent=2)
            
            print("\n💾 Data saved to 'simple_scraped_data.json'")
            
        else:
            print("❌ No data extracted")
            
    except Exception as e:
        print(f"❌ Error occurred: {e}")
        print("\nTroubleshooting:")
        print("1. Make sure Ollama is running: ollama serve")
        print("2. Check if llama3 model is available: ollama list")
        print("3. Try pulling the model: ollama pull llama3")

if __name__ == "__main__":
    main()