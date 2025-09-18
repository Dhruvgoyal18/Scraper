"""
Chain-of-Thought Scraping Agent
================================
Updated to work with the latest LlamaIndex API.
"""

import time
import re
import json
from typing import List, Dict, Any

from playwright.sync_api import sync_playwright
from langchain.llms import HuggingFacePipeline
from langchain.agents import initialize_agent, Tool
from langchain.agents import AgentType
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
from llama_index.core import Document, VectorStoreIndex

MODEL_NAME = "mistralai/Mistral-7B-Instruct-v0.3"
DEVICE = "cuda"
REQUEST_DELAY = 2.0
MAX_PAGES = 50

def make_llm_pipeline(model_name: str = MODEL_NAME, device: str = DEVICE):
    tokenizer = AutoTokenizer.from_pretrained(model_name, use_fast=True)
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        device_map="auto" if device == "cuda" else None,
        torch_dtype=None if device == "cpu" else "auto",
        low_cpu_mem_usage=True,
    )
    gen_pipeline = pipeline(
        "text-generation",
        model=model,
        tokenizer=tokenizer,
        truncation=True,
        max_length=1024,
        do_sample=True,
        top_k=50,
        top_p=0.95,
        temperature=0.2
        # device=0 if device == "cuda" else -1,
    )
    return HuggingFacePipeline(pipeline=gen_pipeline)

class BrowserAgent:
    def __init__(self, headless: bool = True):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=headless)
        self.context = self.browser.new_context()
        self.page = self.context.new_page()

    def human_wait(self, min_s=1.0, max_s=2.5):
        time.sleep(min_s + (max_s - min_s) * 0.5)

    def goto(self, url: str):
        self.page.goto(url, wait_until="domcontentloaded")
        self.human_wait(REQUEST_DELAY, REQUEST_DELAY + 1.5)

    def click(self, selector: str):
        try:
            self.page.click(selector)
            self.human_wait(1.0, 2.0)
        except Exception as e:
            print("Click failed:", e)

    def extract_text(self, selector: str) -> str:
        try:
            elements = self.page.query_selector_all(selector)
            texts = [el.inner_text().strip() for el in elements]
            return "\n".join(texts)
        except Exception as e:
            print("extract_text failed:", e)
            return ""

    def current_html(self) -> str:
        return self.page.content()

    def close(self):
        self.context.close()
        self.browser.close()
        self.playwright.stop()

class Toolbox:
    def __init__(self, browser: BrowserAgent):
        self.browser = browser

    def open_url(self, url: str) -> str:
        try:
            self.browser.goto(url)
            return f"Opened {url}"
        except Exception as e:
            return f"Error opening {url}: {e}"

    def click(self, selector: str) -> str:
        self.browser.click(selector)
        return f"Clicked {selector}"

    def get_text(self, selector: str) -> str:
        return self.browser.extract_text(selector)

    def get_html(self, _prompt: str) -> str:
        return self.browser.current_html()

def build_tools(toolbox: Toolbox) -> List[Tool]:
    return [
        Tool(name="open_url", func=toolbox.open_url, description="Open a URL in the browser."),
        Tool(name="click", func=toolbox.click, description="Click a CSS selector."),
        Tool(name="get_text", func=toolbox.get_text, description="Extract visible text for a CSS selector."),
        Tool(name="get_html", func=toolbox.get_html, description="Get full page HTML."),
    ]

def run_chain_of_thought_scraper(start_url: str, section_selector: str, next_selector: str, max_pages: int = 10, headless: bool = True):
    browser = BrowserAgent(headless=headless)
    toolbox = Toolbox(browser)
    tools = build_tools(toolbox)
    llm = make_llm_pipeline()
    agent_executor = initialize_agent(tools, llm, agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION, verbose=True)

    results: List[Dict[str, Any]] = []
    current_url = start_url
    pages_crawled = 0

    while pages_crawled < max_pages:
        agent_executor.run(f"open_url {current_url}")
        text_block = agent_executor.run(f"get_text {section_selector}")
        items = parse_extracted_text_to_items(text_block)
        results.extend(items)
        pages_crawled += 1

        res = agent_executor.run(f"get_text {next_selector}")
        if not res.strip():
            break
        agent_executor.run(f"click {next_selector}")
        time.sleep(REQUEST_DELAY + 1.0)
        current_url = browser.page.url

    browser.close()
    with open("scraped_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    build_llama_index_from_results(results)
    return results

def parse_extracted_text_to_items(text_block: str) -> List[Dict[str, str]]:
    lines = [ln.strip() for ln in text_block.splitlines() if ln.strip()]
    items = []
    for ln in lines:
        url_match = re.search(r"(https?://\S+)", ln)
        url = url_match.group(1) if url_match else ""
        items.append({"title": ln, "url": url, "snippet": ""})
    return items

def build_llama_index_from_results(results: List[Dict[str, Any]]):
    docs = [Document(text=f"Title: {r.get('title')}\nURL: {r.get('url')}\nSnippet: {r.get('snippet')}") for r in results]
    if not docs:
        return None
    index = VectorStoreIndex.from_documents(docs)
    index.storage_context.persist(persist_dir="./index_store")
    return index

if __name__ == "__main__":
    START_URL = "https://www.rockauto.com/en/catalog/"
    SECTION_SELECTOR = "article h2"
    NEXT_SELECTOR = "a.pagination-next"
    results = run_chain_of_thought_scraper(START_URL, SECTION_SELECTOR, NEXT_SELECTOR, max_pages=5, headless=False)
    print(json.dumps(results, indent=2, ensure_ascii=False))
