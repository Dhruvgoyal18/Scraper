from firecrawl import FirecrawlApp, ScrapeOptions
from typing import List, Dict
import json

# Initialize Firecrawl app with your API key
app = FirecrawlApp(api_key="fc-aae48dcf3ba142f6a1653941edd7855a")

def scrape_multiple_urls(urls: List[str], crawl: bool = False, limit: int = 100) -> Dict[str, dict]:

    results = {}
    scrape_options = ScrapeOptions(formats=['markdown', 'html'])

    for url in urls:
        try:
            if crawl:
                print(f"Crawling: {url}")
                result = app.crawl_url(url, limit=limit, scrape_options=scrape_options)
            else:
                print(f"Scraping: {url}")
                result = app.scrape_url(url, formats=['markdown', 'html'])
            results[url] = result
        except Exception as e:
            print(f"Error processing {url}: {e}")
            results[url] = {"error": str(e)}

    return results

# Example usage:
if __name__ == "__main__":
    urls_to_scrape = [
        'https://www.rockauto.com/en/catalog/'
    ]
    results = scrape_multiple_urls(urls_to_scrape, crawl=False)
    for url, content in results.items():
        print(f"\n--- Result for {url} ---")
        
        # Create safe filename base
        safe_filename_base = url.replace("https://", "").replace("http://", "").replace("/", "_").replace(":", "_")
        
        # Check if content has error
        if isinstance(content, dict) and "error" in content:
            print(f"Error: {content['error']}")
            continue
            
        # Extract HTML content separately
        if hasattr(content, 'html') and content.html:
            html_content = content.html
            html_filename = f"{safe_filename_base}.html"
            
            # Save HTML content to file
            with open(html_filename, "w", encoding="utf-8") as f:
                f.write(html_content)
            print(f"HTML content saved to {html_filename}")
        
        # Extract and save other information (metadata, markdown, etc.)
            
        # Save other information as JSON
        info_filename = f"{safe_filename_base}_info.json"
        # with open(info_filename, "w", encoding="utf-8") as f:
        #     json.dump(other_info, f, indent=2, ensure_ascii=False)
        print(f"Additional information saved to {info_filename}")
        
        # Optionally save markdown content separately if available
        if hasattr(content, 'markdown') and content.markdown:
            markdown_filename = f"{safe_filename_base}.md"
            with open(markdown_filename, "w", encoding="utf-8") as f:
                f.write(content.markdown)
            print(f"Markdown content saved to {markdown_filename}")
        
        print(f"Content type: {type(content)}")
        print(f"Available attributes: {dir(content) if hasattr(content, '__dict__') else 'No attributes'}")
