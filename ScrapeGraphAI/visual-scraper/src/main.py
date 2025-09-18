"""
Main entry point for the Visual Scraper application.
This script orchestrates the workflow by initializing the VisualScraper,
processing user queries, and managing the interaction with the OllamaClient.
"""

from scraper.visual_scraper import VisualScraper
from client.ollama_client import OllamaClient

def run_visual_scraper(url: str, user_query: str, model="llama3"):
    scraper = VisualScraper(headless=False)
    scraper.open_page(url)

    raw_text, html = scraper.get_page_text()

    ollama = OllamaClient(model=model)
    prompt = f"""
    You are a web extraction assistant.
    The user asked: "{user_query}"
    Based on the following HTML snippet, return the most likely CSS selector
    that matches the content answering the query.

    HTML snippet:
    {html[:4000]}  # limit length

    Respond with ONLY a CSS selector string. Example: "div.product-description p"
    """

    selector = ollama.ask(prompt).strip().replace("\n", "")
    print("🔍 Ollama suggested selector:", selector)

    scraper.highlight_elements(selector)

    return selector

if __name__ == "__main__":
    url = "https://textilepages.com/home-textiles/sultan-peshtemal-premium-turkish-towel"
    query = "Find the product description"
    selector = run_visual_scraper(url, user_query=query, model="llama3")
    print("Final Selector:", selector)