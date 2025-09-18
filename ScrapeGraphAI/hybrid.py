"""
Hybrid Product Scraper with Specialized Agents (Selenium + CrewAI)
------------------------------------------------------------------
Workflow:
1. Selenium loads the page -> extracts raw HTML/text.
2. CrewAI runs multiple specialized agents:
   - Spec Extractor
   - Supplier Extractor
   - Description Agent
   - Normalizer Agent
   - Validator Agent
3. JSON schema validation ensures consistent output.

Requirements:
    pip install selenium beautifulsoup4 jsonschema openai crewai webdriver-manager
"""

import json
import time
from bs4 import BeautifulSoup
from jsonschema import validate, ValidationError
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from crewai import Agent, Task, Crew

# ---------------- JSON Schema ----------------
PRODUCT_SCHEMA = {
    "type": "object",
    "properties": {
        "url": {"type": "string", "description": "Source webpage URL"},
        "title": {"type": "string", "description": "Product title"},
        "description": {"type": "string", "description": "Product description"},
        "specifications": {
            "type": "object",
            "description": "Product specifications in key-value pairs"
        },
        "supplier": {
            "type": "object",
            "properties": {
                "emails": {"type": "array", "items": {"type": "string"}},
                "phones": {"type": "array", "items": {"type": "string"}},
                "addresses": {"type": "array", "items": {"type": "string"}}
            }
        }
    },
    "required": ["url", "title", "description"]
}

# ---------------- Selenium Scraper ----------------
class SeleniumScraper:
    def __init__(self, headless=True):
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument("--headless")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        self.driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    def fetch(self, url):
        self.driver.get(url)
        time.sleep(3)  # wait for JS to render
        return self.driver.page_source

    def extract_raw(self, url):
        html = self.fetch(url)
        soup = BeautifulSoup(html, "html.parser")

        raw_data = {
            "url": url,
            "title": soup.title.string.strip() if soup.title else None,
            "description": None,
            "raw_text": soup.get_text(" ", strip=True),
        }

        # fallback for description
        desc = soup.find("meta", {"name": "description"})
        if desc and desc.get("content"):
            raw_data["description"] = desc["content"].strip()
        elif soup.find("p"):
            raw_data["description"] = soup.find("p").get_text(strip=True)

        return raw_data

# ---------------- CrewAI Specialized Agents ----------------
spec_extractor_agent = Agent(
    role="Spec Extractor",
    goal="Extract product specifications like Size, Weight, Material, Dimensions, and Color into JSON format.",
    backstory="An expert at identifying product specifications from messy text.",
    llm="gpt-4o-mini"
)

supplier_extractor_agent = Agent(
    role="Supplier Extractor",
    goal="Extract supplier details (emails, phone numbers, addresses) from raw text.",
    backstory="Knows how to detect and structure supplier contact details.",
    llm="gpt-4o-mini"
)

description_agent = Agent(
    role="Description Agent",
    goal="Extract and enrich the product description into a clear, marketing-ready text.",
    backstory="A creative agent that writes good product descriptions.",
    llm="gpt-4o-mini"
)

normalizer_agent = Agent(
    role="Normalizer",
    goal="Combine extracted fields into the defined JSON schema format.",
    backstory="Organizes scattered data into clean JSON schema output.",
    llm="gpt-4o-mini"
)

validator_agent = Agent(
    role="Validator",
    goal="Validate the JSON against schema and fix any inconsistencies.",
    backstory="Strict schema enforcer ensuring all keys are present and correct.",
    llm="gpt-4o-mini"
)

# ---------------- Hybrid Workflow ----------------
def hybrid_scrape(url: str, headless=True):
    # Step 1: Selenium scraping
    scraper = SeleniumScraper(headless=headless)
    raw_data = scraper.extract_raw(url)
    scraper.driver.quit()

    # Step 2: CrewAI workflow
    crew = Crew(
        agents=[spec_extractor_agent, supplier_extractor_agent, description_agent, normalizer_agent, validator_agent],
        tasks=[
            Task(description="Extract specifications in JSON form from raw text.", agent=spec_extractor_agent, context=raw_data),
            Task(description="Extract supplier contact details in JSON from raw text.", agent=supplier_extractor_agent, context=raw_data),
            Task(description="Enrich and finalize product description.", agent=description_agent, context=raw_data),
            Task(description="Merge extracted details into schema.", agent=normalizer_agent, context=PRODUCT_SCHEMA),
            Task(description="Validate against schema and correct missing fields.", agent=validator_agent, context=PRODUCT_SCHEMA),
        ]
    )

    result = crew.kickoff()

    # Step 3: Validate final JSON
    try:
        validate(instance=result, schema=PRODUCT_SCHEMA)
    except ValidationError as e:
        print("Schema validation error:", e)

    return result

# ---------------- Run Example ----------------
if __name__ == "__main__":
    url = "https://textilepages.com/home-textiles/sultan-peshtemal-premium-turkish-towel"
    data = hybrid_scrape(url, headless=True)
    print(json.dumps(data, indent=2, ensure_ascii=False))
