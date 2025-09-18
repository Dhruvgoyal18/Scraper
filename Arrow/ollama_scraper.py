# Import necessary libraries
import json
import requests
import ollama
from playwright.sync_api import sync_playwright
from playwright_stealth import stealth
from bs4 import BeautifulSoup
import traceback
import sys
from urllib.parse import urljoin, urlparse

# Web Scraper class definition
class WebScraper:
    def __init__(self, headless=True, browser_type="chromium", chunk_size=256, max_tokens=1000):
        self.headless = headless
        self.browser_type = browser_type
        self.chunk_size = chunk_size
        self.max_tokens = max_tokens

    def scrape_page(self, url: str) -> str:
        """Scrape a web page and return raw HTML content."""
        try:
            with sync_playwright() as p:
                # Fix: Use proper browser selection
                if self.browser_type == "chromium":
                    browser = p.chromium.launch(
                        headless=self.headless,
                        args=["--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"]
                    )
                elif self.browser_type == "firefox":
                    browser = p.firefox.launch(headless=self.headless)
                elif self.browser_type == "webkit":
                    browser = p.webkit.launch(headless=self.headless)
                else:
                    browser = p.chromium.launch(
                        headless=self.headless,
                        args=["--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"]
                    )
                
                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
                )
                page = context.new_page()

                # Apply stealth mode
                try:
                    stealth(page)
                except Exception as stealth_error:
                    print(f"Stealth mode error (continuing anyway): {stealth_error}")
                
                # Navigate to the page with error handling
                try:
                    print(f"Navigating to: {url}")
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    print("Page loaded successfully")
                except Exception as nav_error:
                    print(f"Navigation error, trying with basic load: {nav_error}")
                    try:
                        page.goto(url, timeout=15000)
                    except Exception as final_nav_error:
                        print(f"Final navigation error: {final_nav_error}")
                        browser.close()
                        return ""

                # Wait for content to load
                try:
                    page.wait_for_timeout(3000)
                    print("Content loading wait completed")
                except Exception as wait_error:
                    print(f"Wait error (continuing): {wait_error}")
                
                # Get page content
                html_content = page.content()
                print(f"Retrieved HTML content: {len(html_content)} characters")
                
                browser.close()
                return html_content
                
        except Exception as e:
            print(f"Error scraping page: {e}")
            import traceback
            traceback.print_exc()
            return ""

    def extract_titles_articles_links(self, raw_html: str, base_url: str = "") -> list:
        """Extract titles, articles, and links from HTML content."""
        soup = BeautifulSoup(raw_html, 'html.parser')
        extracted_data = []
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()
        
        # Look for main content areas
        main_content = soup.find('main') or soup.find('body')
        if not main_content:
            main_content = soup
        
        # Extract articles, blog posts, and content sections
        content_selectors = [
            'article',
            'section',
            'div[class*="content"]',
            'div[class*="post"]',
            'div[class*="article"]',
            'div[class*="blog"]',
            '[role="main"]'
        ]
        
        found_elements = []
        for selector in content_selectors:
            found_elements.extend(main_content.select(selector))
        
        # Remove duplicates while preserving order
        seen = set()
        unique_elements = []
        for elem in found_elements:
            elem_id = id(elem)
            if elem_id not in seen:
                seen.add(elem_id)
                unique_elements.append(elem)
        
        for element in unique_elements:
            # Find title within the element
            title_tag = element.find(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
            
            # Find link within the element
            link_tag = element.find('a', href=True)
            
            # Get text content, cleaning it up
            content = element.get_text(separator="\n", strip=True)
            content = '\n'.join(line.strip() for line in content.split('\n') if line.strip())
            
            # Only include if we have meaningful content
            if title_tag and len(content) > 50:
                title = title_tag.get_text(strip=True)
                link = ""
                
                if link_tag:
                    link = link_tag.get('href', '')
                    # Convert relative URLs to absolute
                    if link and base_url:
                        link = urljoin(base_url, link)
                
                extracted_data.append({
                    'title': title,
                    'link': link,
                    'content': content[:500] + "..." if len(content) > 500 else content,
                    'content_length': len(content)
                })
        
        # Also extract standalone links with meaningful text
        all_links = main_content.find_all('a', href=True)
        for link_elem in all_links:
            link_text = link_elem.get_text(strip=True)
            if len(link_text) > 10 and len(link_text) < 100:  # Meaningful link text
                link_url = urljoin(base_url, link_elem.get('href', ''))
                
                # Check if this link isn't already captured
                already_exists = any(
                    item['link'] == link_url or link_text in item['title'] 
                    for item in extracted_data
                )
                
                if not already_exists:
                    extracted_data.append({
                        'title': link_text,
                        'link': link_url,
                        'content': link_text,
                        'content_length': len(link_text)
                    })
        
        # Sort by content length (longer content first) and limit results
        extracted_data.sort(key=lambda x: x['content_length'], reverse=True)
        return extracted_data[:20]  # Limit to top 20 results

    def query_page_content(self, url: str) -> dict:
        """Main method to scrape and structure page content."""
        print(f"Scraping: {url}")
        raw_html = self.scrape_page(url)
        
        if not raw_html:
            return {"url": url, "error": "Failed to scrape content", "extracted_data": []}
        
        structured_data = {
            "url": url,
            "extracted_data": self.extract_titles_articles_links(raw_html, url),
            "raw_html": raw_html,
            "status": "success"
        }
        return structured_data

# Function to check if Ollama is running
def check_ollama_connection():
    """Check if Ollama is running and accessible."""
    try:
        # Try to connect to Ollama
        response = ollama.list()
        return True
    except Exception as e:
        print(f"Ollama connection failed: {e}")
        return False

# Alternative simple scraper using requests (fallback option)
def simple_scrape_with_requests(url: str, retries=3) -> str:
    """Simple fallback scraper using requests instead of Playwright."""
    for attempt in range(retries):
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Cache-Control': 'max-age=0'
            }
            
            print(f"Attempting simple scrape of: {url} (attempt {attempt + 1}/{retries})")
            
            # Use a session for better connection handling
            session = requests.Session()
            session.headers.update(headers)
            
            # Try with different timeout settings
            timeouts = [10, 20, 30]
            timeout = timeouts[min(attempt, len(timeouts) - 1)]
            
            response = session.get(url, timeout=timeout, verify=True, allow_redirects=True)
            response.raise_for_status()
            
            print(f"Simple scrape successful: {len(response.text)} characters")
            return response.text
            
        except requests.exceptions.Timeout:
            print(f"Timeout error on attempt {attempt + 1}")
            if attempt < retries - 1:
                print(f"Retrying in 2 seconds...")
                import time
                time.sleep(2)
        except requests.exceptions.ConnectionError as e:
            print(f"Connection error on attempt {attempt + 1}: {e}")
            if attempt < retries - 1:
                print(f"Retrying in 2 seconds...")
                import time
                time.sleep(2)
        except requests.exceptions.HTTPError as e:
            print(f"HTTP error: {e}")
            break  # Don't retry HTTP errors
        except Exception as e:
            print(f"Unexpected error on attempt {attempt + 1}: {e}")
            if attempt < retries - 1:
                import time
                time.sleep(2)
    
    print(f"All {retries} attempts failed")
    return ""

# Enhanced Playwright scraper with better error handling
def enhanced_playwright_scrape(url: str) -> str:
    """Enhanced Playwright scraper with better error handling and different browser options."""
    browsers_to_try = ['chromium', 'firefox']
    
    for browser_type in browsers_to_try:
        try:
            print(f"Trying {browser_type} browser...")
            
            with sync_playwright() as p:
                # Launch browser with different options
                if browser_type == "chromium":
                    browser = p.chromium.launch(
                        headless=True,
                        args=[
                            "--disable-gpu",
                            "--no-sandbox",
                            "--disable-dev-shm-usage",
                            "--disable-extensions",
                            "--disable-plugins",
                            "--disable-images",
                            "--disable-javascript",  # Try without JS first
                            "--no-first-run",
                            "--disable-default-apps",
                            "--disable-background-timer-throttling",
                            "--disable-renderer-backgrounding",
                            "--disable-backgrounding-occluded-windows"
                        ]
                    )
                else:  # firefox
                    browser = p.firefox.launch(headless=True)
                
                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
                    viewport={'width': 1920, 'height': 1080},
                    ignore_https_errors=True
                )
                
                page = context.new_page()
                
                # Set longer timeout and try different wait strategies
                page.set_default_timeout(45000)
                
                try:
                    print(f"Navigating to: {url}")
                    # Try different loading strategies
                    wait_strategies = ['load', 'domcontentloaded', 'networkidle']
                    
                    for strategy in wait_strategies:
                        try:
                            page.goto(url, wait_until=strategy, timeout=30000)
                            print(f"Successfully loaded with {strategy} strategy")
                            break
                        except Exception as strategy_error:
                            print(f"Failed with {strategy}: {strategy_error}")
                            if strategy == wait_strategies[-1]:  # Last strategy
                                raise strategy_error
                    
                    # Wait a bit more for dynamic content
                    page.wait_for_timeout(3000)
                    
                    # Get content
                    html_content = page.content()
                    print(f"Retrieved HTML content: {len(html_content)} characters")
                    
                    browser.close()
                    
                    if len(html_content) > 1000:  # Basic validation
                        return html_content
                    else:
                        print(f"Content too short ({len(html_content)} chars), trying next browser")
                        
                except Exception as nav_error:
                    print(f"Navigation failed with {browser_type}: {nav_error}")
                    browser.close()
                    
        except Exception as browser_error:
            print(f"Browser {browser_type} failed: {browser_error}")
    
    print("All browser attempts failed")
    return ""

# Create a manual test data function for demonstration
def create_demo_data(url: str) -> dict:
    """Create demo data when scraping fails - for testing the rest of the pipeline."""
    demo_data = {
        "url": url,
        "extracted_data": [
            {
                "title": "Demo: Product Information",
                "link": url,
                "content": "This is demo content created because the website could not be scraped. The website may be blocking automated requests or experiencing technical issues.",
                "content_length": 120
            },
            {
                "title": "Demo: Technical Specifications",
                "link": url + "#specs",
                "content": "Demo technical specifications would appear here if the scraping was successful.",
                "content_length": 80
            },
            {
                "title": "Demo: Pricing Information",
                "link": url + "#pricing",
                "content": "Demo pricing and availability information would be shown here.",
                "content_length": 70
            }
        ],
        "raw_html": "<html><body><h1>Demo Content</h1><p>This is demo HTML content.</p></body></html>",
        "status": "demo_mode",
        "method": "demo"
    }
    return demo_data

# Enhanced scraper function with multiple fallbacks
def query_web_scraper(url: str) -> dict:
    """Wrapper function for the web scraper with multiple fallback options."""
    print("Attempting enhanced Playwright scraping...")
    
    # Try enhanced Playwright first
    html_content = enhanced_playwright_scrape(url)
    
    if html_content:
        print("Playwright scraping successful, processing content...")
        # Process with the existing extraction logic
        scraper = WebScraper(headless=True)
        extracted_data = scraper.extract_titles_articles_links(html_content, url)
        
        return {
            "url": url,
            "extracted_data": extracted_data,
            "raw_html": html_content,
            "status": "success_playwright",
            "method": "playwright"
        }
    
    print("Enhanced Playwright failed, trying requests fallback...")
    
    # Try requests fallback
    html_content = simple_scrape_with_requests(url)
    if html_content:
        print("Requests scraping successful, processing content...")
        # Process with BeautifulSoup
        soup = BeautifulSoup(html_content, 'html.parser')
        
        extracted_data = []
        
        # Look for main content
        main_content = soup.find('main') or soup.find('article') or soup.find('body')
        
        if main_content:
            # Remove unwanted elements
            for unwanted in main_content.find_all(['script', 'style', 'nav', 'footer']):
                unwanted.decompose()
            
            # Find headings and associated content
            headings = main_content.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
            
            for heading in headings:
                title = heading.get_text(strip=True)
                if len(title) > 5:  # Meaningful titles only
                    # Find associated link
                    link = ""
                    link_elem = heading.find('a', href=True)
                    if not link_elem and heading.parent:
                        link_elem = heading.parent.find('a', href=True)
                    
                    if link_elem:
                        link = urljoin(url, link_elem.get('href', ''))
                    
                    # Get surrounding content
                    content = title
                    next_elem = heading.find_next_sibling()
                    if next_elem:
                        sibling_text = next_elem.get_text(strip=True)
                        if sibling_text:
                            content += "\n" + sibling_text[:300]
                    
                    extracted_data.append({
                        'title': title,
                        'link': link,
                        'content': content,
                        'content_length': len(content)
                    })
            
            # Also extract meaningful links
            all_links = soup.find_all('a', href=True)
            for link_elem in all_links[:10]:  # Limit to avoid too many links
                link_text = link_elem.get_text(strip=True)
                if 10 < len(link_text) < 100:
                    link_url = urljoin(url, link_elem.get('href', ''))
                    
                    if not any(item['link'] == link_url for item in extracted_data):
                        extracted_data.append({
                            'title': link_text,
                            'link': link_url,
                            'content': link_text,
                            'content_length': len(link_text)
                        })
        
        return {
            "url": url,
            "extracted_data": extracted_data[:15],
            "raw_html": html_content,
            "status": "success_requests",
            "method": "requests"
        }
    
    print("All scraping methods failed. Using demo data for testing...")
    
    # Return demo data to test the rest of the pipeline
    return create_demo_data(url)

# Function to write raw HTML to file
def write_raw_html_to_file(raw_html: str, filename: str = "scraped_content.html"):
    """Save raw HTML content to a file."""
    try:
        with open(filename, "w", encoding="utf-8") as f:
            f.write(raw_html)
        print(f"Raw HTML content has been written to {filename}")
    except Exception as e:
        print(f"Error writing HTML file: {e}")

# Function to save JSON data
def save_json_data(data, filename: str = "scraped_data.json"):
    """Save structured data to JSON file."""
    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Structured data has been written to {filename}")
    except Exception as e:
        print(f"Error writing JSON file: {e}")

# Alternative processing without Ollama
def process_scraped_data_locally(scraped_data):
    """Process scraped data without using Ollama."""
    if not scraped_data.get('extracted_data'):
        return {"error": "No data to process"}
    
    # Create a structured summary
    summary = {
        "website_url": scraped_data['url'],
        "total_items_found": len(scraped_data['extracted_data']),
        "main_content": []
    }
    
    for item in scraped_data['extracted_data']:
        if item['content_length'] > 100:  # Focus on substantial content
            summary["main_content"].append({
                "title": item['title'],
                "link": item['link'],
                "preview": item['content'][:200] + "..." if len(item['content']) > 200 else item['content']
            })
    
    return summary

# Main execution function
def main():
    """Main execution function with error handling."""
    # Target URL - you can change this to any URL you want to test
    # target_url = 'https://ollama.com/blog/tool-support'  # Changed back to a more accessible URL
    
    # If you want to test with the Arrow URL, uncomment this line:
    target_url = 'https://textilepages.com/apparel-garments/kids-cotton-tank-top-school-sports-wear'
    
    print("Starting web scraping process...")
    print(f"Target URL: {target_url}")
    
    # Step 1: Scrape the website
    try:
        scraped_data = query_web_scraper(target_url)
        
        if scraped_data.get('error'):
            print(f"Scraping failed: {scraped_data['error']}")
            return
        
        print(f"Successfully processed with method: {scraped_data.get('method', 'unknown')}")
        print(f"Found {len(scraped_data['extracted_data'])} items")
        
        # Save raw HTML if available
        if scraped_data.get('raw_html'):
            write_raw_html_to_file(scraped_data['raw_html'])
        
        # Save structured data
        save_json_data(scraped_data, "raw_scraped_data.json")
        
        # Print a preview of what was found
        print("\nPreview of extracted data:")
        print("-" * 50)
        for i, item in enumerate(scraped_data['extracted_data'][:3]):  # Show first 3 items
            print(f"{i+1}. Title: {item['title']}")
            print(f"   Link: {item['link']}")
            print(f"   Content: {item['content'][:100]}...")
            print()
        
    except Exception as e:
        print(f"Error during scraping: {e}")
        traceback.print_exc()
        return
    
    # Step 2: Check if Ollama is available
    if check_ollama_connection():
        print("\nOllama is running. Processing with AI...")
        
        # Initialize model and messages
        model = 'llama3.1'
        
        system_message = {
            'role': 'system',
            'content': '''You are an AI assistant specialized in processing web content and returning structured JSON data. 
            Always provide your response as valid, well-formatted JSON without any additional text or comments. 
            Focus on extracting and organizing the most relevant information from websites, including main sections, 
            key services or products, and primary navigation links. Structure the response to highlight the most 
            important content first.'''
        }
        
        user_message = {
            'role': 'user',
            'content': f'Please analyze the scraped content from {target_url} and provide a structured JSON response focusing on the most important and relevant information. Organize by relevance and importance.'
        }
        
        messages = [system_message, user_message]
        
        try:
            # First API call with function
            response = ollama.chat(
                model=model,
                messages=messages,
                tools=[
                    {
                        'type': 'function',
                        'function': {
                            'name': 'query_web_scraper',
                            'description': 'Scrapes the content of a web page and returns structured JSON object with titles, articles, and associated links.',
                            'parameters': {
                                'type': 'object',
                                'properties': {
                                    'url': {
                                        'type': 'string',
                                        'description': 'The URL of the web page to scrape.',
                                    },
                                },
                                'required': ['url'],
                            },
                        },
                    },
                ]
            )
            
            messages.append(response['message'])
            
            if not response['message'].get('tool_calls'):
                print("The model didn't use the function. Its response was:")
                print(response['message']['content'])
            else:
                # Process function calls
                available_functions = {'query_web_scraper': query_web_scraper}
                
                for tool in response['message']['tool_calls']:
                    function_name = tool['function']['name']
                    function_args = tool['function']['arguments']
                    
                    print(f"AI called function '{function_name}' with URL: {function_args['url']}")
                    
                    # Add function response to conversation
                    messages.append({
                        'role': 'function',
                        'name': function_name,
                        'content': json.dumps(scraped_data),
                    })
                
                # Final processing instruction
                final_instruction = {
                    'role': 'user',
                    'content': '''Using the scraped data, create a clean, structured JSON response that includes:
                    1. Main topics/sections from the webpage
                    2. Key links and their descriptions
                    3. Important content summaries
                    4. Navigation elements
                    
                    Focus only on the most relevant information. Exclude HTML tags, navigation clutter, and repetitive content.
                    Ensure your response is valid JSON format without any additional text.'''
                }
                messages.append(final_instruction)
                
                # Get final structured response
                final_response = ollama.chat(model=model, messages=messages)
                
                print("\n" + "="*50)
                print("FINAL AI-PROCESSED OUTPUT:")
                print("="*50)
                print(final_response['message']['content'])
                
                # Save the AI-processed result
                try:
                    ai_result = json.loads(final_response['message']['content'])
                    save_json_data(ai_result, "ai_processed_data.json")
                except json.JSONDecodeError:
                    print("Warning: AI response was not valid JSON. Saving as text.")
                    with open("ai_processed_data.txt", "w", encoding="utf-8") as f:
                        f.write(final_response['message']['content'])
                        
        except Exception as e:
            print(f"Error with Ollama processing: {e}")
            print("Falling back to local processing...")
            
            # Fallback to local processing
            local_result = process_scraped_data_locally(scraped_data)
            print("\n" + "="*50)
            print("LOCAL PROCESSING RESULT:")
            print("="*50)
            print(json.dumps(local_result, indent=2))
            save_json_data(local_result, "local_processed_data.json")
    
    else:
        print("\nOllama is not running. Using local processing...")
        
        # Process locally without Ollama
        local_result = process_scraped_data_locally(scraped_data)
        print("\n" + "="*50)
        print("LOCAL PROCESSING RESULT:")
        print("="*50)
        print(json.dumps(local_result, indent=2))
        save_json_data(local_result, "local_processed_data.json")
    
    print("\nProcess completed successfully!")
    print("\nFiles created:")
    print("- scraped_content.html (raw HTML)")
    print("- raw_scraped_data.json (structured scraped data)")
    print("- local_processed_data.json or ai_processed_data.json (final processed data)")
    
    # Additional suggestions
    print("\nTips for better results:")
    print("1. Some websites block automated requests - this is normal")
    print("2. Try different URLs if one doesn't work")
    print("3. The demo mode shows how the pipeline works when scraping succeeds")
    print("4. Check the generated JSON files to see the structured data")

if __name__ == "__main__":
    main()