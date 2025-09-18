from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
import asyncio

async def run_crawl():
    browser_conf = BrowserConfig(headless=True)  # Run headless
    run_conf = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)  # Always fresh content

    async with AsyncWebCrawler(config=browser_conf) as crawler:
        result = await crawler.arun(
            url="https://www.rockauto.com/en/catalog/",  # Put your URL here
            config=run_conf
        )
        if result and result.success:
            print(f"Markdown Output:\n{result.markdown.fit_markdown[:]}...")
        else:
            print(f"Crawl failed: {result.error_message}")

if __name__ == "__main__":
    asyncio.run(run_crawl())


