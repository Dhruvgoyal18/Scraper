
from crawler.fetcher import fetch_page
from crawler.parser import parse_links
from crawler.frontier import URLFrontier
from crawler.storage import save_content
from crawler.ai_classifier import classify_page
from utils.logger import logger
from config import START_URLS, MAX_PAGES

def main():
    frontier = URLFrontier()
    for url in START_URLS:
        frontier.add_url(url)

    pages_crawled = 0

    while not frontier.is_empty() and pages_crawled < MAX_PAGES:
        url = frontier.get_next_url()
        logger.info(f"Crawling URL: {url}")
        html = fetch_page(url)

        if html:
            links = parse_links(url, html)
            for link in links:
                frontier.add_url(link)

            label = classify_page(html)
            save_content(url, html, label)
            pages_crawled += 1

    logger.info("Crawling completed.")

if __name__ == "__main__":
    main()
