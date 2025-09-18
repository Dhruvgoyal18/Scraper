from scrapegraphai.graphs import JSONScraperGraph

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


# with open("brand_data.json", "r", encoding="utf-8") as file:
#     text = file.read()


json_scraper_graph = JSONScraperGraph(
    prompt="List me all the brand urls from the website names and their respective urls that are listed in the given website : 'https://www.rockauto.com/en/catalog/'",
    source='https://www.rockauto.com/en/catalog/',
    config=graph_config,
)

# Execute the scraping and processing of JSON data
result = json_scraper_graph.run()

# Display the result in the console
print(result)

