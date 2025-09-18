"""
SmartScraper — robust, fallback-first scraper that extracts product description,
specifications (size, material, weight, colors) and supplier contact details
(email, phone, address) from product pages.

Strategy:
1) Try a fast requests + BeautifulSoup pass (works for most static sites).
2) If the page looks dynamic or content is missing, automatically fall back to
   Playwright to render JS and re-run the same extraction logic.

Features:
- Structured JSON output ready for programmatic use
- Heuristics to extract specs from tables, lists, and definition lists
- Extracts emails, phone numbers, mailto/tel links, and heuristically finds addresses
- Verbose logging and configurable timeouts/retries

Requirements:
    pip install requests beautifulsoup4 playwright
    python -m playwright install

Usage examples:
    python smart_scraper_playwright.py "https://example.com/product" --headless
    python smart_scraper_playwright.py "https://example.com/product" --no-render

"""

import argparse
import json
import logging
import re
import sys
import time
from collections import defaultdict

import requests
from bs4 import BeautifulSoup

# Try importing Playwright but keep it optional
try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
    _HAS_PLAYWRIGHT = True
except Exception:
    _HAS_PLAYWRIGHT = False

# --------- Basic configuration ---------
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/116.0.0.0 Safari/537.36"
    )
}

PHONE_REGEX = re.compile(r"\+?\d[\d\-\.\s()]{6,}\d")
EMAIL_REGEX = re.compile(r"[\w\.-]+@[\w\.-]+\.[a-zA-Z]{2,}")

ADDRESS_KEYWORDS = [
    "Street", "St", "Avenue", "Ave", "Road", "Rd", "Boulevard", "Blvd",
    "Suite", "Ste", "Floor", "Floor", "Building", "Bldg", "P.O.", "PO Box",
    "Zip", "Postal", "City", "County", "District"
]

# --------- Helper extraction utilities ---------

def extract_ld_json(soup):
    """Extract and parse JSON-LD blocks from the page and return as list of dicts."""
    scripts = soup.find_all("script", type=lambda x: x and "ld+json" in x)
    results = []
    for s in scripts:
        text = s.string
        if not text:
            continue
        try:
            parsed = json.loads(text.strip())
            results.append(parsed)
        except Exception:
            # sometimes ld+json contains multiple objects or trailing commas; try a tolerant approach
            try:
                # try to find JSON objects via regex split
                objects = re.findall(r"\{.*?\}", text, flags=re.DOTALL)
                for o in objects:
                    try:
                        results.append(json.loads(o))
                    except Exception:
                        continue
            except Exception:
                continue
    return results


def get_text_snippets(soup, max_snippets=10):
    """Return useful visible text snippets from the page to help heuristic parsing."""
    # Choose candidates: product description containers, paragraphs, lists, table cells
    candidates = []
    for selector in ["article", "#product", ".product", ".product-info", ".description"]:
        for node in soup.select(selector):
            text = node.get_text(separator=" ", strip=True)
            if text:
                candidates.append(text)
    # fallback: paragraphs and list items
    if not candidates:
        for node in soup.find_all(["p", "li", "td", "dd"], limit=100):
            text = node.get_text(separator=" ", strip=True)
            if len(text) > 40:
                candidates.append(text)
    # dedupe and return top N longest snippets
    candidates = sorted(set(candidates), key=lambda s: -len(s))
    return candidates[:max_snippets]


def extract_emails(text):
    return list(set(EMAIL_REGEX.findall(text)))


def extract_phones(text):
    # Clean obvious false positives by filtering out long digit-only strings
    phones = set(m.group(0) for m in PHONE_REGEX.finditer(text))
    cleaned = []
    for p in phones:
        digits = re.sub(r"\D", "", p)
        if 6 <= len(digits) <= 20:
            cleaned.append(p.strip())
    return cleaned


def extract_addresses(text):
    lines = [l.strip() for l in re.split(r"[\n\r]+|\.|,", text) if l.strip()]
    candidates = []
    for line in lines:
        for kw in ADDRESS_KEYWORDS:
            if re.search(r"\b" + re.escape(kw) + r"\b", line, re.IGNORECASE):
                if len(line) > 10:
                    candidates.append(line)
                    break
    return list(dict.fromkeys(candidates))


def extract_specifications(soup):
    """Heuristic extraction for specifications found in tables, dl, or lists."""
    specs = {}
    # Tables with two columns
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        for r in rows:
            cols = r.find_all(["th", "td"])
            if len(cols) >= 2:
                key = cols[0].get_text(separator=" ", strip=True)
                val = cols[1].get_text(separator=" ", strip=True)
                if key and val:
                    specs[key] = val
    # definition lists
    for dl in soup.find_all("dl"):
        terms = dl.find_all("dt")
        defs = dl.find_all("dd")
        for t, d in zip(terms, defs):
            k = t.get_text(strip=True)
            v = d.get_text(strip=True)
            if k and v:
                specs[k] = v
    # lists where items look like "Key: Value"
    for li in soup.find_all("li"):
        text = li.get_text(" ", strip=True)
        if ":" in text:
            k, v = text.split(":", 1)
            if len(k) < 60:
                specs[k.strip()] = v.strip()
    # common fields from specs text
    # Look for typical keywords in the whole page text
    text = soup.get_text(" ", strip=True)
    for field in ["Material", "Size", "Weight", "Color", "Colors", "Dimensions"]:
        m = re.search(rf"({field})[:\s\-]*([A-Za-z0-9,\.\s%°×x/]+)", text, re.IGNORECASE)
        if m:
            specs[m.group(1).strip()] = m.group(2).strip()
    return specs


def parse_with_bs4(html, url=None):
    soup = BeautifulSoup(html, "html.parser")
    out = {"url": url, "title": None, "description": None, "specifications": {}, "supplier": {"emails": [], "phones": [], "addresses": []}, "ldjson": [], "snippets": []}

    # title
    if soup.title and soup.title.string:
        out["title"] = soup.title.string.strip()

    # meta description
    md = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
    if md and md.get("content"):
        out["description"] = md["content"].strip()

    # LD+JSON
    try:
        ld = extract_ld_json(soup)
        if ld:
            out["ldjson"] = ld
            # try to pluck product / organization info
            for obj in ld:
                if isinstance(obj, dict):
                    t = obj.get("@type") or obj.get("type")
                    if isinstance(t, str) and "Product" in t:
                        # prefer product description
                        if not out["description"]:
                            out["description"] = obj.get("description") or out["description"]
                        # pick name and specs
                        out["title"] = out.get("title") or obj.get("name")
                        if "offers" in obj and isinstance(obj["offers"], dict):
                            out["specifications"].update(obj["offers"])    
                    if isinstance(t, str) and ("Organization" in t or "Brand" in t or "LocalBusiness" in t):
                        # try contact point
                        cp = obj.get("contactPoint") or obj.get("contactPoints")
                        if cp:
                            # normalize into supplier
                            if isinstance(cp, dict):
                                emails = cp.get("email")
                                phones = cp.get("telephone")
                                if emails:
                                    out["supplier"]["emails"].append(emails)
                                if phones:
                                    out["supplier"]["phones"].append(phones)
    except Exception:
        pass

    # content snippets
    snippets = get_text_snippets(soup)
    out["snippets"] = snippets
    if not out["description"] and snippets:
        out["description"] = snippets[0]

    # specifications
    try:
        specs = extract_specifications(soup)
        out["specifications"].update(specs)
    except Exception:
        pass

    # supplier contact detection: mailto, tel, and heuristics
    text = soup.get_text(" \n ", strip=True)
    # mailto and tel links
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("mailto:"):
            out["supplier"]["emails"].append(href.replace("mailto:", "").split("?")[0])
        if href.startswith("tel:"):
            out["supplier"]["phones"].append(href.replace("tel:", ""))
    # regex extractions
    out["supplier"]["emails"].extend(extract_emails(text))
    out["supplier"]["phones"].extend(extract_phones(text))
    out["supplier"]["addresses"].extend(extract_addresses(text))

    # dedupe
    for k in ["emails", "phones", "addresses"]:
        if out["supplier"].get(k):
            out["supplier"][k] = list(dict.fromkeys([s.strip() for s in out["supplier"][k] if s and len(s) > 0]))

    return out

# --------- Fetching functions ---------

def fetch_with_requests(url, timeout=15, retries=2, headers=None):
    headers = headers or DEFAULT_HEADERS
    s = requests.Session()
    for attempt in range(1, retries + 1):
        try:
            r = s.get(url, headers=headers, timeout=timeout)
            r.raise_for_status()
            return r.text
        except Exception as e:
            logging.warning(f"requests attempt {attempt} failed: {e}")
            time.sleep(0.5 * attempt)
    return None


def fetch_with_playwright(url, headless=True, timeout=30000, wait_until="networkidle", slow_mo=0, extra_wait=0):
    if not _HAS_PLAYWRIGHT:
        raise RuntimeError("Playwright is not installed. Install with `pip install playwright` and run `playwright install`.")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless, slow_mo=slow_mo)
        context = browser.new_context(user_agent=DEFAULT_HEADERS["User-Agent"])
        page = context.new_page()
        try:
            page.goto(url, timeout=timeout, wait_until=wait_until)
        except PlaywrightTimeoutError:
            logging.warning("Playwright navigation timed out; attempting to continue and grab whatever loaded.")
        if extra_wait:
            time.sleep(extra_wait)
        html = page.content()
        # gather some links for debugging
        # optionally take a screenshot for debugging
        try:
            screenshot = page.screenshot(full_page=True)
        except Exception:
            screenshot = None
        browser.close()
    return html, screenshot

# --------- High-level scraping flow ---------

def scrape(url, use_render=True, headless=True, verbose=True, max_retries=2):
    if verbose:
        logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    else:
        logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")

    # 1) try quick requests + bs4
    logging.info("Attempting requests + BeautifulSoup (fast)")
    html = fetch_with_requests(url, retries=max_retries)
    result = None
    if html:
        result = parse_with_bs4(html, url=url)
        # heuristics: if descriptions, specs or supplier info found, return
        has_content = bool(result.get("description")) or bool(result["specifications"]) or any(result["supplier"].values())
        if has_content:
            logging.info("Sufficient content found with static parsing; returning result.")
            result["_rendered_with"] = "requests"
            return result
        else:
            logging.info("Static parsing didn't find robust content. Will fall back to rendering if enabled.")
    else:
        logging.info("Requests fetch failed or returned no content.")

    # 2) fallback to Playwright rendering if allowed
    if use_render:
        if not _HAS_PLAYWRIGHT:
            logging.error("Playwright is not available; falling back without rendering.")
            if result:
                result["_rendered_with"] = "requests_partial"
                return result
            return {"url": url, "error": "playwright_not_installed_and_requests_failed"}

        logging.info("Falling back to Playwright rendering (slower, but robust)")
        html, screenshot = fetch_with_playwright(url, headless=headless, extra_wait=1)
        if not html:
            logging.error("Rendering failed to produce HTML.")
            if result:
                result["_rendered_with"] = "requests_partial"
                return result
            return {"url": url, "error": "render_failed"}
        result2 = parse_with_bs4(html, url=url)
        # merge: prefer rendered result but keep ldjson from both if useful
        merged = result2
        merged["_rendered_with"] = "playwright"
        if screenshot:
            merged["_screenshot_bytes_present"] = True
        return merged
    else:
        logging.info("Rendering disabled by user; returning best-effort result from requests.")
        if result:
            result["_rendered_with"] = "requests_partial"
            return result
        return {"url": url, "error": "no_content_found"}

# --------- CLI entrypoint ---------

def main(argv=None):
    p = argparse.ArgumentParser(description="Robust scraper for product pages.\nReturns JSON with description, specifications and supplier contact details.")
    p.add_argument("url", help="Product page URL to scrape")
    p.add_argument("--no-render", dest="render", action="store_false", help="Don't render JS; use requests only")
    p.add_argument("--headless", dest="headless", action="store_true", help="Run browser in headless mode (Playwright)")
    p.add_argument("--no-headless", dest="headless", action="store_false", help="Run browser headed (useful for debugging)")
    p.add_argument("--verbose", action="store_true", help="Verbose logging")
    p.add_argument("--retries", type=int, default=2, help="Number of retries for requests fetching")
    args = p.parse_args(argv)

    result = scrape(args.url, use_render=args.render, headless=args.headless, verbose=args.verbose, max_retries=args.retries)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
