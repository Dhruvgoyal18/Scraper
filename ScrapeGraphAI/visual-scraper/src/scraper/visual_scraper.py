"""
Selenium + Ollama Interactive Visual Scraper
--------------------------------------------
Workflow:
1. Launch Selenium browser (stays open).
2. Extract raw text + HTML.
3. In interactive loop: User sends queries ("find product description").
4. Ollama analyzes HTML and returns CSS selector.
5. Selenium highlights the matching elements.

Requirements:
    pip install selenium beautifulsoup4 webdriver-manager
    # Ollama must be installed and running locally.
"""

import time
import subprocess
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager


# ---------------- Ollama Client ----------------
class OllamaClient:
    def __init__(self, model="llama3"):
        self.model = model

    def ask(self, prompt: str) -> str:
        """Send prompt to Ollama and return response"""
        process = subprocess.Popen(
            ["ollama", "run", self.model],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        stdout, stderr = process.communicate(input=prompt)
        if stderr:
            print("⚠️ Ollama stderr:", stderr.strip())
        return stdout.strip()


# ---------------- Selenium Controller ----------------
class VisualScraper:
    def __init__(self, headless=False):
        options = webdriver.ChromeOptions()
        if not headless:
            options.add_argument("--start-maximized")

        # Suppress extra Chrome logs and deprecation warnings
        options.add_experimental_option("excludeSwitches", ["enable-logging"])
        options.add_argument("--log-level=3")

        self.driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )

    def open_page(self, url: str):
        self.driver.get(url)
        time.sleep(3)

    def get_page_text(self):
        html = self.driver.page_source
        soup = BeautifulSoup(html, "html.parser")
        return soup.get_text(" ", strip=True), html

    def highlight_elements(self, selector: str):
        """Highlights elements on the page using CSS selector"""
        try:
            elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
        except Exception as e:
            print(f"⚠️ Invalid selector returned: {selector}\nError: {e}")
            return

        if not elements:
            print("⚠️ No elements matched the selector:", selector)
            return

        for el in elements:
            self.driver.execute_script(
                "arguments[0].style.border='3px solid red'; "
                "arguments[0].style.backgroundColor='yellow';",
                el
            )
        print(f"✅ Highlighted {len(elements)} element(s) for selector: {selector}")


# ---------------- Interactive Workflow ----------------
def run_visual_scraper(url: str, model="llama3"):
    # Step 1: Start browser
    scraper = VisualScraper(headless=False)
    scraper.open_page(url)

    # Step 2: Get page content
    raw_text, html = scraper.get_page_text()

    # Step 3: Create Ollama client
    ollama = OllamaClient(model=model)

    # Step 4: Interactive loop
    while True:
        user_query = input("\n🔍 Enter your query (or 'exit' to quit): ").strip()
        if user_query.lower() == "exit":
            print("👋 Exiting...")
            break

        prompt = f"""
        You are a web extraction assistant.
        The user asked: "{user_query}"
        Based on the following HTML snippet, return the most likely CSS selector
        that matches the content answering the query.

        HTML snippet (truncated):
        {html[:4000]}

        Respond with ONLY a CSS selector string.
        Example: "div.product-description p"
        """

        selector = ollama.ask(prompt).strip().replace("\n", "")
        print("👉 Ollama suggested selector:", selector)

        scraper.highlight_elements(selector)


# ---------------- Run Example ----------------
if __name__ == "__main__":
    url = "https://textilepages.com/home-textiles/sultan-peshtemal-premium-turkish-towel"
    run_visual_scraper(url, model="llama3")
