from scrapegraphai.graphs import SmartScraperGraph


graph_config = {
    "llm": {
        "model": "ollama/deepseek-r1:7b",  # Changed to DeepSeek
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
    prompt="Extract brand names and their corresponding part numbers from the RockAuto website.",
    source="https://www.rockauto.com/",
    config=graph_config
)

result = scraper.run()
print(result)
