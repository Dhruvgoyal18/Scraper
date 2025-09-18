from scrapegraphai.graphs import SmartScraperGraph

graph_config = {
    "llm": {
        "model": "ollama/mistral",  # faster than llama3
        "temperature": 0,
        "format": "json",
        "base_url": "http://localhost:11434"
    },
    "embeddings": {
        "model": "ollama/nomic-embed-text",
        "temperature": 0,
        "base_url": "http://localhost:11434"
    },
    "verbose": True,
}

scraper = SmartScraperGraph(
    prompt="""
    From the RockAuto webpage, extract visible brand names and their corresponding part numbers.
    Output in JSON format like: [{"brand": "BrandName", "part_number": "XYZ123"}]
    Do not guess any data. Only use content from the current HTML.
    """,
    source="https://www.rockauto.com/en/catalog/",
    config=graph_config
)

result = scraper.run()
print(result)
