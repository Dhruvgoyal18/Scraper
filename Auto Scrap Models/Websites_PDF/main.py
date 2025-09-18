#!/usr/bin/env python3
"""
site_to_pdf.py

Crawl a website (internal links only) and save each page as a PDF using Playwright.
Optionally merge all PDFs into one combined PDF.

Usage:
    python site_to_pdf.py https://example.com --max-pages 1 --output-dir out --merge

Notes:
    - Respects robots.txt.
    - Polite delay between requests (configurable).
    - Requires `playwright` and browsers installed:
        python -m pip install playwright requests beautifulsoup4 pypdf tqdm
        python -m playwright install chromium
"""

import os
import sys
import time
import argparse
import logging
from urllib.parse import urlparse, urljoin, urldefrag

import requests
from bs4 import BeautifulSoup
from urllib import robotparser
from collections import deque

from tqdm import tqdm
from PyPDF2 import PdfMerger

# Playwright (sync API)
from playwright.sync_api import sync_playwright

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


def is_same_domain(base_netloc, url):
    try:
        return urlparse(url).netloc == base_netloc
    except Exception:
        return False


def normalize_url(base, link):
    # Remove fragments, join relative URLs
    joined = urljoin(base, link)
    clean, _ = urldefrag(joined)
    # remove trailing slash normalization (keep canonical)
    return clean.rstrip('/')


def get_links_from_html(base_url, html):
    soup = BeautifulSoup(html, "html.parser")
    links = set()
    for a in soup.find_all("a", href=True):
        href = a.get("href")
        if not href:
            continue
        normalized = normalize_url(base_url, href)
        links.add(normalized)
    return links


def allowed_by_robots(robots_parser, user_agent, url):
    try:
        return robots_parser.can_fetch(user_agent, url)
    except Exception:
        return False


def crawl(start_url, max_pages=50, delay=1.0, user_agent="site-to-pdf-bot"):
    """
    BFS crawl limited to same domain, obey robots.txt.
    Returns list of discovered URLs (up to max_pages).
    """
    parsed = urlparse(start_url)
    base_netloc = parsed.netloc
    base_scheme = parsed.scheme
    root = f"{base_scheme}://{base_netloc}"

    rp = robotparser.RobotFileParser()
    robots_url = urljoin(root, "/robots.txt")
    try:
        rp.set_url(robots_url)
        rp.read()
    except Exception:
        # If robots can't be read, treat as permissive but log warning
        logging.warning(f"Couldn't read robots.txt at {robots_url}; proceeding cautiously.")
        rp = None

    q = deque()
    q.append(start_url)
    visited = set()
    results = []

    while q and len(results) < max_pages:
        url = q.popleft()
        if url in visited:
            continue
        visited.add(url)

        if rp and not allowed_by_robots(rp, user_agent, url):
            logging.info(f"Skipped by robots: {url}")
            continue

        try:
            headers = {"User-Agent": user_agent}
            resp = requests.get(url, headers=headers, timeout=15)
            content_type = resp.headers.get("Content-Type", "")
            if resp.status_code != 200 or "text/html" not in content_type:
                logging.info(f"Skipping non-HTML or bad status: {url} ({resp.status_code})")
                continue

            results.append(url)
            logging.info(f"Discovered: {url} ({len(results)}/{max_pages})")

            # extract links and enqueue same-domain ones
            links = get_links_from_html(url, resp.text)
            for link in links:
                if is_same_domain(base_netloc, link) and link not in visited:
                    q.append(link)

            time.sleep(delay)
        except requests.RequestException as e:
            logging.warning(f"Failed to fetch {url}: {e}")
            continue

    return results


def save_page_as_pdf(playwright_browser, url, out_path, viewport_width=1200, timeout=60000):
    """
    Loads a page in Playwright, waits for network idle, computes full height and saves to PDF.
    Returns True on success.
    """
    try:
        context = playwright_browser.new_context(
            viewport={"width": viewport_width, "height": 800},
            user_agent="site-to-pdf-bot"
        )
        page = context.new_page()

        logging.info(f"Loading: {url}")
        page.goto(url, wait_until="networkidle", timeout=timeout)

        # Give page a small moment to finish rendering client-side JS
        time.sleep(0.5)

        # get full height of content
        height = page.evaluate("() => Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)")
        # Playwright expects strings like '1234px' for width/height when passing as strings, or numbers in inches? width/height in px is accepted.
        pdf_options = {
            "path": out_path,
            "print_background": True,
            "width": f"{viewport_width}px",
            "height": f"{height}px",  # capture full length
        }

        page.pdf(**pdf_options)
        logging.info(f"Saved PDF: {out_path}")
        page.close()
        context.close()
        return True
    except Exception as e:
        logging.error(f"Failed to save PDF for {url}: {e}")
        try:
            page.close()
        except Exception:
            pass
        try:
            context.close()
        except Exception:
            pass
        return False


def merge_pdfs(pdf_paths, out_file):
    merger = PdfMerger()
    for p in pdf_paths:
        merger.append(p)
    with open(out_file, "wb") as f:
        merger.write(f)
    merger.close()
    logging.info(f"Merged PDF written to {out_file}")


def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Crawl a site and save pages to PDF.")
    parser.add_argument("start_url", help="Starting URL (e.g. https://textilepages.com/apparel-garments/kids-cotton-tank-top-school-sports-wear)")
    parser.add_argument("--max-pages", type=int, default=1, help="Maximum pages to capture")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between crawled HTTP requests (seconds)")
    parser.add_argument("--output-dir", default="site_pdfs", help="Directory to save PDFs")
    parser.add_argument("--merge", action="store_true", help="Merge all PDFs into a single file called merged_site.pdf")
    parser.add_argument("--skip-crawl", action="store_true", help="Skip crawling and treat start_url as single page to capture")
    parser.add_argument("--verbose", action="store_true", help="Verbose logging")
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    ensure_dir(args.output_dir)

    if args.skip_crawl:
        urls = [args.start_url]
    else:
        logging.info("Starting crawl ...")
        urls = crawl(args.start_url, max_pages=args.max_pages, delay=args.delay)
        if not urls:
            logging.error("No pages found to capture. Exiting.")
            sys.exit(1)

    pdf_paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for i, url in enumerate(tqdm(urls, desc="Rendering pages")):
            safe_name = f"page_{i+1:03d}.pdf"
            out_path = os.path.join(args.output_dir, safe_name)
            success = save_page_as_pdf(browser, url, out_path)
            if success:
                pdf_paths.append(out_path)
            else:
                logging.warning(f"Failed to render {url} — skipping.")
        browser.close()

    if args.merge and pdf_paths:
        merged_out = os.path.join(args.output_dir, "merged_site.pdf")
        logging.info("Merging PDFs ...")
        merge_pdfs(pdf_paths, merged_out)
        logging.info(f"All done. Individual PDFs in {args.output_dir}, merged file: {merged_out}")
    else:
        logging.info(f"All done. PDFs saved in {args.output_dir}")


if __name__ == "__main__":
    main()
