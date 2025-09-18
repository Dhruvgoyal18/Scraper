#!/usr/bin/env python3
"""
visual_ollama_scraper.py

Interactive Selenium + Ollama visual scraping assistant.

Features:
- Launches Chrome via Selenium and keeps it open for interactive queries.
- Sends compact page context to local Ollama model and asks for
  a CSS selector, XPath or a short text snippet in a strict format.
- Parses model output, finds matching elements and highlights them.
- Handles noisy Chrome logs (suppresses them).
- Fallback heuristics when model output is not a valid selector.

Requirements:
    pip install selenium beautifulsoup4 webdriver-manager

Also:
    - Ollama must be installed locally and accessible via `ollama` CLI.
    - Chromedriver will be installed automatically by webdriver-manager.

Usage:
    python visual_ollama_scraper.py
"""

import os
import sys
import time
import subprocess
import tempfile
import platform
from typing import Optional, Tuple, List

from bs4 import BeautifulSoup

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

# ----------------- Configuration -----------------
OLLAMA_MODEL = "llama3"            # change to your local model name if needed
PAGE_TEXT_LIMIT = 3000            # characters of text to include in prompt (reduce if model context issues)
HTML_SNIPPET_LIMIT = 6000        # characters of HTML to include in prompt
SLEEP_AFTER_LOAD = 2.5           # seconds to wait after page load
SCROLL_TIMEOUT = 0.5             # seconds after scroll into view
HIGHLIGHT_JS = """
arguments[0].scrollIntoView({behavior:'auto', block:'center', inline:'center'});
arguments[0].style.outline = '4px solid rgba(255,0,0,0.9)';
arguments[0].style.backgroundColor = 'rgba(255,255,0,0.25)';
"""
# -------------------------------------------------

def devnull_path() -> str:
    return "NUL" if platform.system() == "Windows" else os.devnull


class OllamaError(Exception):
    pass


class OllamaClient:
    def __init__(self, model: str = OLLAMA_MODEL, timeout: int = 30):
        self.model = model
        self.timeout = timeout

    def ask(self, prompt: str) -> str:
        """
        Call local Ollama with `ollama run <model>` and pass prompt via stdin.
        Ollama must be in PATH and model must exist locally.
        """
        try:
            proc = subprocess.run(
                ["ollama", "run", self.model],
                input=prompt,
                capture_output=True,
                text=True,
                timeout=self.timeout
            )
        except FileNotFoundError:
            raise OllamaError("OLLAMA CLI not found. Please ensure `ollama` is installed and in PATH.")
        except subprocess.TimeoutExpired:
            raise OllamaError("Ollama call timed out.")

        # Ollama may output on stdout; but sometimes prints logs on stderr; include stderr when helpful
        stderr = proc.stderr.strip()
        stdout = proc.stdout.strip()
        if proc.returncode != 0:
            raise OllamaError(f"Ollama returned non-zero exit code ({proc.returncode}). Stderr: {stderr}")

        # Some models echo additional metadata; return stdout (prefer) and fallback to stderr if stdout empty
        return stdout if stdout else stderr


class VisualScraper:
    def __init__(self, headless: bool = False):
        chrome_opts = webdriver.ChromeOptions()
        if not headless:
            chrome_opts.add_argument("--start-maximized")
        # Reduce automation banners and logs
        chrome_opts.add_experimental_option("excludeSwitches", ["enable-logging", "enable-automation"])
        chrome_opts.add_argument("--disable-logging")
        chrome_opts.add_argument("--log-level=3")
        chrome_opts.add_argument("--no-sandbox")
        chrome_opts.add_argument("--disable-dev-shm-usage")
        # Avoid headless detection oddities if you choose headless
        # chrome_opts.add_argument("--disable-blink-features=AutomationControlled")

        # Provide a quiet service log path
        service = Service(executable_path=ChromeDriverManager().install(), log_path=devnull_path())

        self.driver = webdriver.Chrome(service=service, options=chrome_opts)

    def open(self, url: str):
        print(f"[browser] opening: {url}")
        self.driver.get(url)
        time.sleep(SLEEP_AFTER_LOAD)

    def page_html_and_text(self) -> Tuple[str, str]:
        html = self.driver.page_source or ""
        soup = BeautifulSoup(html, "html.parser")
        # produce trimmed text (join the largest text blocks rather than entire page)
        blocks = self._largest_text_blocks(soup, top_n=3)
        joined = "\n\n".join(blocks)
        # fallback: some pages don't have large blocks; include some limited text
        if not joined.strip():
            joined = soup.get_text(" ", strip=True)[:PAGE_TEXT_LIMIT]
        return html, joined

    def _largest_text_blocks(self, soup: BeautifulSoup, top_n: int = 3) -> List[str]:
        # Score candidate nodes by text length
        candidates = []
        for tag in soup.find_all(["article", "main", "section", "div", "p"], limit=300):
            text = tag.get_text(" ", strip=True)
            if text and len(text) > 80:
                candidates.append((len(text), text))
        candidates.sort(reverse=True, key=lambda t: t[0])
        return [t[1] for t in candidates[:top_n]]

    def highlight_by_css(self, selector: str) -> int:
        try:
            els = self.driver.find_elements(By.CSS_SELECTOR, selector)
        except Exception as e:
            print(f"[highlight] invalid CSS selector: {e}")
            return 0
        return self._highlight_elements(els)

    def highlight_by_xpath(self, xpath: str) -> int:
        try:
            els = self.driver.find_elements(By.XPATH, xpath)
        except Exception as e:
            print(f"[highlight] invalid XPath: {e}")
            return 0
        return self._highlight_elements(els)

    def highlight_by_text(self, snippet: str) -> int:
        """
        Fuzzy search for elements containing the snippet. We search for elements where
        innerText includes the snippet (case-insensitive). To avoid overly slow queries,
        we split snippet into a short phrase (first 30-60 characters).
        """
        text = snippet.strip()
        if not text:
            return 0
        # choose a compact phrase to search for
        search_phrase = text if len(text) <= 80 else text[:80]
        # create safe lower-case phrase for translation-based contains()
        lowered = search_phrase.lower().replace("'", "\\'")
        # XPath: use translate to do case-insensitive contains
        xpath = f"//*[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{lowered}')]"
        try:
            els = self.driver.find_elements(By.XPATH, xpath)
            count = self._highlight_elements(els)
            if count == 0:
                # fallback: find links and paragraphs that contain any of the top words
                words = [w for w in search_phrase.split() if len(w) > 3][:4]  # up to 4 meaningful words
                if words:
                    # build an AND condition using contains() for each word
                    conditions = " and ".join([f"contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{w.lower()}')" for w in words])
                    xpath2 = f"//*[{conditions}]"
                    els2 = self.driver.find_elements(By.XPATH, xpath2)
                    return self._highlight_elements(els2)
            return count
        except Exception as e:
            print(f"[highlight] text-search error: {e}")
            return 0

    def _highlight_elements(self, els: List) -> int:
        if not els:
            return 0
        count = 0
        for el in els:
            try:
                # scroll and apply styles
                self.driver.execute_script(HIGHLIGHT_JS, el)
                count += 1
                time.sleep(0.05)
            except Exception:
                continue
        # small delay to let user see the last highlight position
        time.sleep(SCROLL_TIMEOUT)
        print(f"[highlight] {count} element(s) highlighted.")
        return count

    def screenshot(self, filename="page_highlight.png"):
        try:
            self.driver.save_screenshot(filename)
            print(f"[screenshot] saved to: {filename}")
        except Exception as e:
            print(f"[screenshot] failed: {e}")

    def show_short_html(self, limit=2000):
        html = self.driver.page_source or ""
        print(html[:limit] + ("\n\n... (truncated)" if len(html) > limit else ""))

    def quit(self):
        try:
            self.driver.quit()
        except Exception:
            pass


def build_prompt(user_query: str, title: str, html_snippet: str, text_snippet: str) -> str:
    """
    We ask Ollama to respond in a strict one-line form:
      SELECTOR: <css selector>
      XPATH: <xpath expression>
      TEXT: <short exact text snippet that appears on the page>
    This makes it easy to parse and robust to model variation.
    """
    prompt = f"""
You are a web page assistant. The user asked: "{user_query}"

Provide ONLY one of these three options (in UPPERCASE label followed by a single space and the value):
 - SELECTOR: a CSS selector that matches the element(s) answering the query (example: div.product-description p)
 - XPATH: an XPath expression that matches the element(s) answering the query (example: //div[@class='product-description']//p)
 - TEXT: a short exact text snippet (one or two sentences) that appears on the page and answers the user's query

Important:
 - Do NOT include any other explanation or JSON—ONLY a single line that starts with SELECTOR: or XPATH: or TEXT:
 - Prefer a CSS selector if possible. If providing TEXT, keep it short (<= 260 characters).
 - If multiple possible selectors match, return the selector that most directly targets the product content (no overly generic selectors).

Page title:
{title}

HTML snippet (truncated to reduce prompt size):
{html_snippet[:HTML_SNIPPET_LIMIT]}

Text snippet (extracted top blocks, truncated):
{text_snippet[:PAGE_TEXT_LIMIT]}

Respond now.
"""
    return prompt.strip()


def parse_model_response(resp: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Parses model output and returns a tuple (selector, xpath, text).
    Only one of these should be non-None based on model response.
    """
    if not resp:
        return None, None, None
    # normalize response one-line
    line = resp.strip().splitlines()[0].strip()
    # try to find labels
    if line.upper().startswith("SELECTOR:"):
        return line[len("SELECTOR:"):].strip(), None, None
    if line.upper().startswith("XPATH:"):
        return None, line[len("XPATH:"):].strip(), None
    if line.upper().startswith("TEXT:"):
        return None, None, line[len("TEXT:"):].strip()
    # fallback heuristics: if looks like xpath (starts with // or /), treat as xpath
    if line.startswith("//") or line.startswith("/"):
        return None, line, None
    # if looks like css (has spaces, dots, # or tag name), treat as css selector
    if any(ch in line for ch in (".", "#", " ")):
        return line, None, None
    # otherwise treat as TEXT
    return None, None, line


def interactive_loop(start_url: str, model: str = OLLAMA_MODEL, headless: bool = False):
    client = OllamaClient(model=model)
    browser = VisualScraper(headless=headless)

    try:
        browser.open(start_url)
        while True:
            cmd = input("\nEnter query (or 'help'): ").strip()
            if not cmd:
                continue
            if cmd.lower() in ("exit", "quit"):
                print("[exit] quitting.")
                break
            if cmd.lower().startswith("screenshot"):
                parts = cmd.split(maxsplit=1)
                filename = parts[1] if len(parts) > 1 else f"screenshot_{int(time.time())}.png"
                browser.screenshot(filename)
                continue
            if cmd.lower() == "showhtml":
                browser.show_short_html()
                continue
            if cmd.lower() == "reload":
                browser.open(start_url)
                continue
            if cmd.lower() == "help":
                print("""
Commands:
 - Any natural language query, e.g. "Find the product description" or "Where is the supplier email?"
 - screenshot [filename]   -> save a screenshot
 - showhtml                -> print a short HTML snippet (helpful for debugging)
 - reload                  -> reload the start URL
 - exit / quit             -> exit program
""")
                continue

            # get compact page content for prompt
            html, page_text = browser.page_html_and_text()
            prompt = build_prompt(cmd, title=browser.driver.title or "", html_snippet=html, text_snippet=page_text)

            # call Ollama
            try:
                resp = client.ask(prompt)
            except OllamaError as e:
                print(f"[ollama] error: {e}")
                print("[fallback] doing local text search only.")
                # fallback: highlight text by searching for the user query itself
                count = browser.highlight_by_text(cmd)
                if count == 0:
                    print("[fallback] nothing found for query using local heuristics.")
                continue

            # parse model response
            selector, xpath, text_snippet = parse_model_response(resp)
            print(f"[model] response parsed -> SELECTOR:{selector} XPATH:{xpath} TEXT:{text_snippet}")

            matched = 0
            # try CSS selector first
            if selector:
                matched = browser.highlight_by_css(selector)
                if matched == 0:
                    print("[info] model CSS matched nothing; attempting XPath fallback (if plausible).")
            # try xpath
            if matched == 0 and xpath:
                matched = browser.highlight_by_xpath(xpath)
            # try text snippet
            if matched == 0 and text_snippet:
                matched = browser.highlight_by_text(text_snippet)
            # final fallback: try searching for user query words
            if matched == 0:
                print("[fallback] model suggestion didn't match anything. Searching page text for query words.")
                matched = browser.highlight_by_text(cmd)

            if matched == 0:
                print("[result] No elements highlighted. You can try a different query or 'showhtml' to debug.")
            else:
                print("[result] Highlighting complete. Use 'screenshot <file>' to save a screenshot.")

    finally:
        # keep browser open? We'll politely ask user whether to quit driver or leave open.
        want_quit = input("\nDo you want to close the browser and quit (yes/no)? ").strip().lower()
        if want_quit in ("y", "yes"):
            browser.quit()
        else:
            print("Browser left open. You can close it manually.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        url_arg = sys.argv[1]
    else:
        url_arg = input("Start URL: ").strip() or "https://textilepages.com/home-textiles/sultan-peshtemal-premium-turkish-towel"
    print("Starting interactive visual scraper.")
    print("If you see Chrome log noise (DEPRECATED_ENDPOINT), it's suppressed as much as possible.")
    interactive_loop(url_arg, model=OLLAMA_MODEL, headless=False)
