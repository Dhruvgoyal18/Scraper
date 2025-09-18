import asyncio
from crawl4ai import AsyncWebCrawler
from crawl4ai.async_configs import BrowserConfig, CrawlerRunConfig
from crawl4ai.content_filter_strategy import PruningContentFilter
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
import json



async def main():
    browser_config = BrowserConfig()  # Default browser configuration
    run_config = CrawlerRunConfig(
        markdown_generator=DefaultMarkdownGenerator(
            content_filter=PruningContentFilter(threshold=0.6),
            options={"ignore_links": True}
        )
    )   

    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(
            url="https://www.rockauto.com/en/catalog/",
            config=run_config
        )
        # print(result.html)         
        # print(result.cleaned_html) 
        # print(result.markdown.raw_markdown) 
        # print(result.markdown.fit_markdown) 

        # Check success status
        # print(result.success)      
        # print(result.status_code)  
        # print(result.media)       
        # print(result.links)  
        links_json = json.dumps(result.links, indent=2, ensure_ascii=False)
        # print(links_json)
        with open('links.json', 'w', encoding='utf-8') as f:
            json.dump(result.links, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    asyncio.run(main())