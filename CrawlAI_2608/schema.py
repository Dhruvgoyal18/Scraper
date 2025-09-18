from scrapegraphai.graphs import JSONScraperGraph

# Define your JSON schema here (example schema)
json_schema = {
    "type": "object",
    "properties": {
        "product_name": {"type": "string"},
        "product_price": {"type": "string"},
        "product_description": {"type": "string"},
        "brand": {"type": "string"},
        "part_number": {"type": "string"},
        "availability": {"type": "string"},
        "images": {"type": "array", "items": {"type": "string"}},
        "specifications": {"type": "object"}
    }
}

# Graph configuration for local Ollama instance
graph_config = {
    "llm": {
        "model": "ollama/llama3",
        "temperature": 0,
        "format": "json",
        "base_url": "http://localhost:11434",
    },
    "embeddings": {
        "model": "ollama/nomic-embed-text",
        "temperature": 0,
        "base_url": "http://localhost:11434",
    },
    "verbose": True,
}

def convert_text_to_json(text: str, schema: dict):
    """
    Converts the given text into JSON following the provided schema using JSONScraperGraph.
    
    :param text: The raw text you want to extract structured data from.
    :param schema: The JSON schema dict that defines the structure of the output.
    :return: Parsed JSON as per the schema.
    """
    # Create prompt dynamically based on schema
    prompt = f"""
    Extract the information from the given text and output it as JSON that matches this schema:
    {schema}

    Text to process:
    {text}
    """

    # Initialize JSONScraperGraph
    json_scraper_graph = JSONScraperGraph(
        prompt=prompt,
        source=text,  # Pass text instead of URL
        config=graph_config,
    )

    # Execute and return the result
    return json_scraper_graph.run()


if __name__ == "__main__":
    # Example text input
    input_text = """
            [![DAYCO](https://www.rockauto.com/logos/daycoLogo.jpg)](https://www.daycoaftermarket.com/en/product-category/car-lcv/)
        [![Go to RockAuto Home Page](https://www.rockauto.com/Images/logoNoLine.png)](https://www.rockauto.com/)
        ---
        More Information for DAYCO 15310DR
        {Alternate Inventory Numbers: 15310DR:8, 31013}
        ![](https://www.rockauto.com/Images/mobile/left_arrow_white.png)Continue Shopping
        **DAYCO** 15310DR |  | ![](https://www.rockauto.com/Images/mobile/qty_down_white.png) |  Quantity | ![](https://www.rockauto.com/Images/mobile/qty_up_white.png)
        ---|---|---
        $1.43 Price |  [$0.00](https://www.rockauto.com/help/?page=2#CORE) Core |  + Sold in packs of 1x1 Pack |  $1.43 Total |  [Add to Cart![](https://www.rockauto.com/Images/mobile/right_arrow_white.png)](https://www.rockauto.com/en/moreinfo.php?pk=5263290&cc=1438893&pt=8900&jsn=362) 

        [[Wholesaler Closeout](https://www.rockauto.com/lang/en/answersTab2.html#closeout) - Private Label Pkg. - 30 Day Warranty] (Only 1 Remaining)
        |  ![Zoom Lens](https://www.rockauto.com/catalog/images/transpurple100.png) |  DAYCO 15310DR![close](https://www.rockauto.com/catalog/images/close12_1.gif) | ![<](https://www.rockauto.com/catalog/images/prevIMGbig.png) | Point to Zoom | ![>](https://www.rockauto.com/catalog/images/nextIMGbig.png)
        ---|---|---
        ![Part image](https://www.rockauto.com/info/33/DY_15310DR_Fro.jpg)    
        ---
        ![](https://www.rockauto.com/catalog/images/clear100.png) |  | Drive Rite
        ---
        The Drive Rite® line provides the best value of cost/performance for most popular applications in Fans, Compressors, and Pumps.

        **Features & Benefits:**
        * The specialized rubber compound incorporates a high temperature polymer formulated to maximize load carrying requirements and belt life.

        * This Drive Rite belt is made with specially treated polyester cords to insure length and tension stability.
        * This belt has been constructed and engineered to meet the stringent demands of today's automotive drive systems.
        * The Drive Rite v-ribbed belt delivers long-lasting dependable belt life.

        ![](https://www.rockauto.com/Images/MoreInfo/star.png)Which Belt Is Right For You?
        | Type | Durability | Quiet Operation | Performance
        ---|---|---|---
        Economy
        | ★ | ★ | ★
        Standard Replacement
        | ★★ | ★★★ | ★★
        Heavy Duty
        | ★★★ | ★★ | ★★★
        High Performance
        | ★★ | ★★★ | ★★★
        OEM / Interchange Numbers: 12731838199, 14853G340001, 167218381A, 1752163221, 2052627, 2737E8620A, 313918, 313918A, 3748034, 3764346, ... Show All3845642, 3850962, 3881886, 3953733, 554709, 56992PH30033, 56992PH30041, 56992PM30014, 56992PM30031, 56992PM30033, 56992PM30041, 56992PM5A110, 56992PM5A110M1, 56992PM5A111, 676626R1, 71899, 77TF8620AA, 883921, 8942179210, 8943623431, 8943633711, 9004832040, 9086007600, 94204639, 94217921, 9433612, 9433715, 966897, 966954, 967021, 9782686, 99919234550, B13311, B13311A, B13315A, BH14, BH14A, C6OE8620C, C6OZ8620C, C7ZE8620G, C9PZ8620B, D11021159, D20E8620SA, D2ZE8620BA, E0TE8620AA, F40922400, FM31, FM311, G11250, GFB10788, MF1310, REMF1310, T10552T Show Fewer
        ---

        Closeout Inventory Warranty Information:
        Wholesaler Closeout items have a 30 day warranty (but still are covered by our [Return Policy](https://www.rockauto.com/lang/en/answersTab4.html#Returns)).

        Regular Inventory Warranty Information:
        12 Months/12,000 Miles
---

    """

    # Call the function
    result = convert_text_to_json(input_text, json_schema)

    # Display result
    print("Structured JSON Output:")
    print(result)
