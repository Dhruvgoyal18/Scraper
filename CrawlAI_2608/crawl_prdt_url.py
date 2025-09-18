import asyncio
import os
import time
from crawl4ai import AsyncWebCrawler
from crawl4ai.async_configs import BrowserConfig, CrawlerRunConfig, VirtualScrollConfig
from crawl4ai.extraction_strategy import ExtractionStrategy
from crawl4ai import AsyncWebCrawler, AdaptiveCrawler

async def arrow_prodt_tech_info():

    target_selector = "table.PartSpecifications-list.SimpleAccordion.is-active"

    virtual_config = VirtualScrollConfig(
        container_selector=target_selector, 
        scroll_count=2,                 
        scroll_by="container_height",     
        wait_after_scroll=1.0              
    )

    extraction_strategy = ExtractionStrategy(
        selector=target_selector,
        name="product_specifications",
        return_type="html"  # Return raw HTML; can also use "text" or "markdown"
    )

    config = CrawlerRunConfig(
        virtual_scroll_config=virtual_config,
        extractor_configs=[extraction_strategy]
    )

    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url="https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices",
            config=config
        )

        print(result.extracted_content["product_specifications"])




async def prdt_tech_table_specifications(i, url):
    config = CrawlerRunConfig(
        css_selector="table.PartSpecifications-list.SimpleAccordion.is-active"  
    )
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url=url,
            config=config
        )
        # print("Partial HTML length:", result.cleaned_html)
        # print("Partial HTML length:", len(result.cleaned_html))

        folder_name = f'Product_{i}'
        os.makedirs(folder_name, exist_ok=True)

        file_path = os.path.join(folder_name, "prdt_tech_table_specifications.html")
        with open(file_path, 'w', encoding='utf-8') as file:
            file.write(result.cleaned_html)


async def prdt_header_description(i,url):
    config = CrawlerRunConfig(
        css_selector="div.col-7"  
    )
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url=url,
            config=config
        )
        # print("Partial HTML length:", result.cleaned_html)
        # print("Partial HTML length:", len(result.cleaned_html))

        folder_name = f'Product_{i}'
        os.makedirs(folder_name, exist_ok=True)

        file_path = os.path.join(folder_name, "prdt_header_description.html")
        with open(file_path, 'w', encoding='utf-8') as file:
            file.write(result.cleaned_html)


async def prdt_shipper_details(i,url):
    config = CrawlerRunConfig(
        css_selector="div.BuyingOptions-contentColumn"  
    )
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url=url, 
            config=config
        )
        folder_name = f'Product_{i}'
        os.makedirs(folder_name, exist_ok=True)

        file_path = os.path.join(folder_name, "prdt_shipper_details.html")
        with open(file_path, 'w', encoding='utf-8') as file:
            file.write(result.cleaned_html)



async def prdt_quantity_details(i, url):
    config = CrawlerRunConfig(
        css_selector="div.BuyingOptions-content.ng-star-inserted"  
    )
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url=url,
            config=config
        )
        # print("Partial HTML length:", result.cleaned_html)
        # print("Partial HTML length:", len(result.cleaned_html))

        folder_name = f'Product_{i}'
        os.makedirs(folder_name, exist_ok=True)

        file_path = os.path.join(folder_name, "prdt_quantity_details.html")
        with open(file_path, 'w', encoding='utf-8') as file:
            file.write(result.cleaned_html)




async def main2():
    async with AsyncWebCrawler() as crawler:
        # Create an adaptive crawler (config is optional)
        adaptive = AdaptiveCrawler(crawler)

        # # Start crawling with a query
        # result = await adaptive.digest(
        #     start_url="https://docs.python.org/3/",
        #     query="async context managers"
        # )

        # # View statistics
        # adaptive.print_stats()

        # # Get the most relevant content
        # relevant_pages = adaptive.get_relevant_content(top_k=5)
        # for page in relevant_pages:
        #     print(f"- {page['url']} (score: {page['score']:.2f})")




    # queries = [
    #     "supervised learning algorithms",
    #     "neural network architectures", 
    #     "model evaluation metrics"
    # ]

    # for query in queries:
    #     await adaptive.digest(
    #         start_url="https://scikit-learn.org/stable/",
    #         query=query
    #     )

    # # Export combined knowledge base
    # adaptive.export_knowledge_base("ml_knowledge.jsonl")


if __name__ == "__main__":

    urls = [ 'https://www.arrow.com/en/products/lt4356mpms-3/analog-devices', 'https://www.arrow.com/en/products/ltc4217cdhc-12pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4227iufd-1pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4227iufd-2pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4252a-2imspbf/analog-devices', 'https://www.arrow.com/en/products/ltc4257idd-1pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4260cuhpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4313idd-1pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4313ims8-3pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4352hddtrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1321csw/analog-devices', 'https://www.arrow.com/en/products/ltc2844igpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2850mpms8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc2854cddpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2855hdepbf/analog-devices', 'https://www.arrow.com/en/products/lt1009iz/analog-devices', 'https://www.arrow.com/en/products/lt1054mj8/analog-devices', 'https://www.arrow.com/en/products/ltc4365iddb-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4366mpts8-2trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4412es6trm/analog-devices', 'https://www.arrow.com/en/products/ltc4413edd-2pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4413edd-1trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4413edd-2trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4416ims-1/analog-devices', 'https://www.arrow.com/en/products/ltc4440ems8e/analog-devices', 'https://www.arrow.com/en/products/ltc1518is/analog-devices', 'https://www.arrow.com/en/products/ltc1642ign/analog-devices', 'https://www.arrow.com/en/products/ltc1647-3ign/analog-devices', 'https://www.arrow.com/en/products/ltc1694is5trm/analog-devices', 'https://www.arrow.com/en/products/ltc1771is8/analog-devices', 'https://www.arrow.com/en/products/ltc1798cs8-5/analog-devices', 'https://www.arrow.com/en/products/ltc1844es5-2.5trm/analog-devices', 'https://www.arrow.com/en/products/ltc1873eg/analog-devices', 'https://www.arrow.com/en/products/ltc1929ig-pg/analog-devices', 'https://www.arrow.com/en/products/ltc2052hvis/analog-devices', 'https://www.arrow.com/en/products/ltc2901-1cgn/analog-devices', 'https://www.arrow.com/en/products/ltc1064-4mj/analog-devices', 'https://www.arrow.com/en/products/ltc1435aig/analog-devices', 'https://www.arrow.com/en/products/lt580kh/analog-devices', 'https://www.arrow.com/en/products/lt1963est-1.5/analog-devices', 'https://www.arrow.com/en/products/lt1172mk/analog-devices', 'https://www.arrow.com/en/products/lt1172mj8/analog-devices', 'https://www.arrow.com/en/products/lm10blj8/analog-devices', 'https://www.arrow.com/en/products/lt3080estpbf/analog-devices', 'https://www.arrow.com/en/products/lt3080edd-1pbf/analog-devices', 'https://www.arrow.com/en/products/lt3080eddtrpbf/analog-devices', 'https://www.arrow.com/en/products/lt3080eddpbf/analog-devices', 'https://www.arrow.com/en/products/lt3060mpts8-3.3trmpbf/analog-devices', 'https://www.arrow.com/en/products/lt3060edctrmpbf/analog-devices', 'https://www.arrow.com/en/products/lt3060edctrpbf/analog-devices', 'https://www.arrow.com/en/products/lt3050iddbtrmpbf/analog-devices', 'https://www.arrow.com/en/products/lt3048idc-15trmpbf/analog-devices', 'https://www.arrow.com/en/products/lt3048edc-15trmpbf/analog-devices', 'https://www.arrow.com/en/products/lt3050eddbtrmpbf/analog-devices', 'https://www.arrow.com/en/products/lt3042hddpbf/analog-devices', 'https://www.arrow.com/en/products/lt3042eddtrpbf/analog-devices', 'https://www.arrow.com/en/products/lt3032edepbf/analog-devices', 'https://www.arrow.com/en/products/lt3029edepbf/analog-devices', 'https://www.arrow.com/en/products/lt3023emsepbf/analog-devices', 'https://www.arrow.com/en/products/lt8640iudctrpbf/analog-devices', 'https://www.arrow.com/en/products/lt8640iudcpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1050cs8trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1144cs8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc1144is8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc1150cs8trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1151cswpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1153cs8trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4411es5trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4412hvis6trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4413eddpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4413eddtrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4415emsepbf/analog-devices', 'https://www.arrow.com/en/products/ltc1326cs8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc1334igtrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1386istrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1386ispbf/analog-devices', 'https://www.arrow.com/en/products/ltc1440cs8trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1440is8trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1477cs8trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6652ahms8-2.5pbf/analog-devices', 'https://www.arrow.com/en/products/ltc1517es5-5trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc1536cs8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc1540iddpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3824imsetrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3862ife-1pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4050ems-4.1pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4065ledctrmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4222iuhpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4267cgnpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4269idkd-1trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4311csc6trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4311isc6trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4311csc6trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4311isc6trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4316imspbf/analog-devices', 'https://www.arrow.com/en/products/ltc4361hdc-2trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4364ide-2pbf/analog-devices', 'https://www.arrow.com/en/products/ltc4365its8-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4366its8-2trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc4441imsepbf/analog-devices', 'https://www.arrow.com/en/products/max8556etet/analog-devices', 'https://www.arrow.com/en/products/12226-5100-00fr/3m', 'https://www.arrow.com/en/products/max3100eeet/analog-devices', 'https://www.arrow.com/en/products/tda04h0jb1/ck', 'https://www.arrow.com/en/products/12226-5150-00pl/3m', 'https://www.arrow.com/en/products/adau1761bcpz-r7/analog-devices', 'https://www.arrow.com/en/products/ada4940-2acpz-r7/analog-devices', 'https://www.arrow.com/en/products/ad8403aruz10/analog-devices', 'https://www.arrow.com/en/products/max3232euet/analog-devices', 'https://www.arrow.com/en/products/ad8037arz/analog-devices', 'https://www.arrow.com/en/products/ad8213yrmz-r7/analog-devices', 'https://www.arrow.com/en/products/ad9513bcpz/analog-devices', 'https://www.arrow.com/en/products/ad9512bcpz-reel7/analog-devices', 'https://www.arrow.com/en/products/ad9512bcpz/analog-devices', 'https://www.arrow.com/en/products/op290gpz/analog-devices', 'https://www.arrow.com/en/products/op4177arz/analog-devices', 'https://www.arrow.com/en/products/adum5000arwz/analog-devices', 'https://www.arrow.com/en/products/adp160aujz-3.3-r7/analog-devices', 'https://www.arrow.com/en/products/adp1607acpzn001-r7/analog-devices', 'https://www.arrow.com/en/products/adm7172acpz-5.0-r7/analog-devices', 'https://www.arrow.com/en/products/adf4002bruz/analog-devices', 'https://www.arrow.com/en/products/ade9078acpz-rl/analog-devices', 'https://www.arrow.com/en/products/ade7978acpz-rl/analog-devices', 'https://www.arrow.com/en/products/max6138cexr25t/analog-devices', 'https://www.arrow.com/en/products/max3221eaet/analog-devices', 'https://www.arrow.com/en/products/max3222ecwnt/analog-devices', 'https://www.arrow.com/en/products/max793tese/analog-devices', 'https://www.arrow.com/en/products/max8215csd/analog-devices', 'https://www.arrow.com/en/products/max821must/analog-devices', 'https://www.arrow.com/en/products/max8215esd/analog-devices', 'https://www.arrow.com/en/products/max8902aatat/analog-devices', 'https://www.arrow.com/en/products/max865euat/analog-devices', 'https://www.arrow.com/en/products/ds1722str/analog-devices', 'https://www.arrow.com/en/products/max38902batat/analog-devices', 'https://www.arrow.com/en/products/max3392eeudt/analog-devices', 'https://www.arrow.com/en/products/max6070aaut50t/analog-devices', 'https://www.arrow.com/en/products/max6837fxsd3t/analog-devices', 'https://www.arrow.com/en/products/max6316luk29axt/analog-devices', 'https://www.arrow.com/en/products/max7311awgt/analog-devices', 'https://www.arrow.com/en/products/max5430aekat/analog-devices', 'https://www.arrow.com/en/products/ada4522-4aruz/analog-devices', 'https://www.arrow.com/en/products/adf4351bcpz-rl7/analog-devices', 'https://www.arrow.com/en/products/adm1184armz/analog-devices', 'https://www.arrow.com/en/products/adm3251earwz/analog-devices', 'https://www.arrow.com/en/products/adm3483arz/analog-devices', 'https://www.arrow.com/en/products/adm6711zaksz-reel7/analog-devices', 'https://www.arrow.com/en/products/adm8611n263acbz-r7/analog-devices', 'https://www.arrow.com/en/products/adum5212arsz-rl7/analog-devices', 'https://www.arrow.com/en/products/max627csat/analog-devices', 'https://www.arrow.com/en/products/max6018aeur16t/analog-devices', 'https://www.arrow.com/en/products/thcv213-5t/california-eastern-laboratories', 'https://www.arrow.com/en/products/lt1056s8pbf/analog-devices', 'https://www.arrow.com/en/products/lt1054cs8trpbf/analog-devices', 'https://www.arrow.com/en/products/lt1054cs8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc3589eujpbf/analog-devices', 'https://www.arrow.com/en/products/lt1032iswpbf/analog-devices', 'https://www.arrow.com/en/products/lt1019cs8-2.5pbf/analog-devices', 'https://www.arrow.com/en/products/lt1019cs8-2.5trpbf/analog-devices', 'https://www.arrow.com/en/products/lt1019acn8-2.5pbf/analog-devices', 'https://www.arrow.com/en/products/lt1014iswpbf/analog-devices', 'https://www.arrow.com/en/products/lt1014inpbf/analog-devices', 'https://www.arrow.com/en/products/lt5400bcms8e-1pbf/analog-devices', 'https://www.arrow.com/en/products/ltc3618ifepbf/analog-devices', 'https://www.arrow.com/en/products/ltc3621edcbtrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3621edcbtrmpbf/analog-devices', 'https://www.arrow.com/en/products/lt4363is-2pbf/analog-devices', 'https://www.arrow.com/en/products/lt4430is6trpbf/analog-devices', 'https://www.arrow.com/en/products/lt4363hms-2trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2850iddpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2850is8trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2850is8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc2854cddtrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2854iddpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2855idepbf/analog-devices', 'https://www.arrow.com/en/products/ltc2875mps8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc2900-1imstrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2903cs6-a1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2909iddb-3.3trmpbf/analog-devices', 'https://www.arrow.com/en/products/max6006beurt/analog-devices', 'https://www.arrow.com/en/products/ltc2801idetrpbf/analog-devices', 'https://www.arrow.com/en/products/max6035baur50t/analog-devices', 'https://www.arrow.com/en/products/max6125eurt/analog-devices', 'https://www.arrow.com/en/products/max6126aasa30/analog-devices', 'https://www.arrow.com/en/products/max6854uk29d3t/analog-devices', 'https://www.arrow.com/en/products/max4080sauat/analog-devices', 'https://www.arrow.com/en/products/max256asa/analog-devices', 'https://www.arrow.com/en/products/max3486eesa/analog-devices', 'https://www.arrow.com/en/products/max3387eeug/analog-devices', 'https://www.arrow.com/en/products/max3378eetdt/analog-devices', 'https://www.arrow.com/en/products/max3323eeue/analog-devices', 'https://www.arrow.com/en/products/ds2505ptr/analog-devices', 'https://www.arrow.com/en/products/max13047eevbt/analog-devices', 'https://www.arrow.com/en/products/max253esat/analog-devices', 'https://www.arrow.com/en/products/max2671eutt/analog-devices', 'https://www.arrow.com/en/products/max4173heutt/analog-devices', 'https://www.arrow.com/en/products/max3160capt/analog-devices', 'https://www.arrow.com/en/products/lt4356hs-2pbf/analog-devices', 'https://www.arrow.com/en/products/lt4356hms-3trpbf/analog-devices', 'https://www.arrow.com/en/products/lt4356hms-1trpbf/analog-devices', 'https://www.arrow.com/en/products/lt4356cms-1trpbf/analog-devices', 'https://www.arrow.com/en/products/lt4256-2cs8trpbf/analog-devices', 'https://www.arrow.com/en/products/lt5534esc6trpbf/analog-devices', 'https://www.arrow.com/en/products/lt5581iddbtrmpbf/analog-devices', 'https://www.arrow.com/en/products/lt6003hdctrmpbf/analog-devices', 'https://www.arrow.com/en/products/lt6221cs8trpbf/analog-devices', 'https://www.arrow.com/en/products/lt6230cs6trpbf/analog-devices', 'https://www.arrow.com/en/products/lt6650is5trmpbf/analog-devices', 'https://www.arrow.com/en/products/lt6654ahs6-2.048trmpbf/analog-devices', 'https://www.arrow.com/en/products/lt6654ahs6-2.048trpbf/analog-devices', 'https://www.arrow.com/en/products/lt6654ahs6-2.5trmpbf/analog-devices', 'https://www.arrow.com/en/products/lt6654ahs6-3.3trmpbf/analog-devices', 'https://www.arrow.com/en/products/lt6654ahs6-5trmpbf/analog-devices', 'https://www.arrow.com/en/products/lt6654amps6-2.5trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3851aiudtrpbf/analog-devices', 'https://www.arrow.com/en/products/thcv213-5t-b/california-eastern-laboratories', 'https://www.arrow.com/en/products/thcv214-5t/california-eastern-laboratories', 'https://www.arrow.com/en/products/thcv214/california-eastern-laboratories', 'https://www.arrow.com/en/products/12226-8200-00fr/3m', 'https://www.arrow.com/en/products/ltc490cs8trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc490is8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc5532es6trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6101ais5trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2912its8-1trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2916hddb-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2916its8-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2917ims-b1trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2918ims-a1pbf/analog-devices', 'https://www.arrow.com/en/products/ltc2955cddb-2trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2955iddb-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc2990imspbf/analog-devices', 'https://www.arrow.com/en/products/ltc3026eddtrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3026emsetrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3105emspbf/analog-devices', 'https://www.arrow.com/en/products/ltc3118iufdpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3127emsetrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3240edc-3.3trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3402emstrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3406es5trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3407aeddtrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc3409eddtrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6240is5trpbf/analog-devices', 'https://www.arrow.com/en/products/thcv213-b/california-eastern-laboratories', 'https://www.arrow.com/en/products/max7311atg/analog-devices', 'https://www.arrow.com/en/products/max7500muat/analog-devices', 'https://www.arrow.com/en/products/max973esat/analog-devices', 'https://www.arrow.com/en/products/max98090aetl/analog-devices', 'https://www.arrow.com/en/products/max9010extt/analog-devices', 'https://www.arrow.com/en/products/max9017bekat/analog-devices', 'https://www.arrow.com/en/products/max9022asa/analog-devices', 'https://www.arrow.com/en/products/max9021axkt/analog-devices', 'https://www.arrow.com/en/products/max9032akat/analog-devices', 'https://www.arrow.com/en/products/max9075eukt/analog-devices', 'https://www.arrow.com/en/products/max9100eukt/analog-devices', 'https://www.arrow.com/en/products/max9174eubt/analog-devices', 'https://www.arrow.com/en/products/max942csat/analog-devices', 'https://www.arrow.com/en/products/max8686etlt/analog-devices', 'https://www.arrow.com/en/products/maxm17635amgt/analog-devices', 'https://www.arrow.com/en/products/max6126basa25/analog-devices', 'https://www.arrow.com/en/products/max6731utld3t/analog-devices', 'https://www.arrow.com/en/products/max6359ltutt/analog-devices', 'https://www.arrow.com/en/products/max5903aaeutt/analog-devices', 'https://www.arrow.com/en/products/max7300aax/analog-devices', 'https://www.arrow.com/en/products/max983esa/analog-devices', 'https://www.arrow.com/en/products/max5982cete/analog-devices', 'https://www.arrow.com/en/products/maxm17504aljt/analog-devices', 'https://www.arrow.com/en/products/max6390xs29d4t/analog-devices', 'https://www.arrow.com/en/products/max836eust/analog-devices', 'https://www.arrow.com/en/products/max691acwet/analog-devices', 'https://www.arrow.com/en/products/max9850eti/analog-devices', 'https://www.arrow.com/en/products/max5902nneutt/analog-devices', 'https://www.arrow.com/en/products/ltc6244hms8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc6244hvims8pbf/analog-devices', 'https://www.arrow.com/en/products/ltc6257imspbf/analog-devices', 'https://www.arrow.com/en/products/ltc6900cs5trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6906hs6trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6908cs6-1trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6908hs6-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6908is6-2trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6909cmstrpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6909hmspbf/analog-devices', 'https://www.arrow.com/en/products/ltc6990hs6trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6993hs6-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6994cdcb-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6994cs6-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6994hs6-1trpbf/analog-devices', 'https://www.arrow.com/en/products/ltc6995cs6-1trmpbf/analog-devices', 'https://www.arrow.com/en/products/max869leee/analog-devices', 'https://www.arrow.com/en/products/max232ecse/analog-devices', 'https://www.arrow.com/en/products/max3221eeue/analog-devices', 'https://www.arrow.com/en/products/max485csat/analog-devices', 'https://www.arrow.com/en/products/max4989etdt/analog-devices', 'https://www.arrow.com/en/products/max3188eeutt/analog-devices', 'https://www.arrow.com/en/products/max4952bctpt/analog-devices', 'https://www.arrow.com/en/products/thcv216/california-eastern-laboratories', 'https://www.arrow.com/en/products/max3370exkt/analog-devices', 'https://www.arrow.com/en/products/max3430epa/analog-devices', 'https://www.arrow.com/en/products/max3736etet/analog-devices', 'https://www.arrow.com/en/products/max3097ecee/analog-devices', 'https://www.arrow.com/en/products/max251esdt/analog-devices', 'https://www.arrow.com/en/products/max2688ewst/analog-devices', 'https://www.arrow.com/en/products/ds1411-009/analog-devices', 'https://www.arrow.com/en/products/max263bewit/analog-devices', 'https://www.arrow.com/en/products/max1556aetbt/analog-devices', 'https://www.arrow.com/en/products/max13171eetu/analog-devices', 'https://www.arrow.com/en/products/max1735euk30t/analog-devices', 'https://www.arrow.com/en/products/ds2417ptr/analog-devices', 'https://www.arrow.com/en/products/icl7660esa/analog-devices', 'https://www.arrow.com/en/products/max1232epa/analog-devices', 'https://www.arrow.com/en/products/icl7662epa/analog-devices', 'https://www.arrow.com/en/products/ds3232mz/analog-devices', 'https://www.arrow.com/en/products/ds1631u/analog-devices', 'https://www.arrow.com/en/products/ds1302zn/analog-devices', 'https://www.arrow.com/en/products/max1674euat/analog-devices', 'https://www.arrow.com/en/products/ds1306en/analog-devices', 'https://www.arrow.com/en/products/ds4303rtr/analog-devices', 'https://www.arrow.com/en/products/ds620u/analog-devices', 'https://www.arrow.com/en/products/ds3234s/analog-devices', 'https://www.arrow.com/en/products/ds12c887/analog-devices', 'https://www.arrow.com/en/products/ds2480b/analog-devices', 'https://www.arrow.com/en/products/max1682eukt/analog-devices']

    # print(len(urls))

    for i, url in enumerate(urls):
        time.sleep(5)
        asyncio.run(prdt_tech_table_specifications(i,url))
        time.sleep(5)
        asyncio.run(prdt_header_description(i,url))
        time.sleep(5)
        asyncio.run(prdt_shipper_details(i,url))
        time.sleep(5)
        asyncio.run(prdt_quantity_details(i,url))
        time.sleep(5)
    # asyncio.run(arrow_prodt_tech_info())