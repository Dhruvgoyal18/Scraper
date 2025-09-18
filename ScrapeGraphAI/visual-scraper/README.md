# Visual Scraper Project

## Overview
The Visual Scraper project is designed to facilitate web scraping using Selenium and the Ollama model. It allows users to extract content from web pages based on specific queries and visually highlights the relevant elements on the page.

## Features
- **Selenium Integration**: Automates browser actions to navigate and interact with web pages.
- **Ollama Model**: Utilizes the Ollama model to interpret user queries and suggest CSS selectors for content extraction.
- **Visual Highlighting**: Highlights the extracted content on the web page for easy identification.

## Project Structure
```
visual-scraper
├── src
│   ├── client
│   │   └── ollama_client.py       # OllamaClient class for interacting with the Ollama model
│   ├── scraper
│   │   └── visual_scraper.py       # VisualScraper class for managing Selenium WebDriver
│   ├── utils
│   │   ├── html_processor.py        # Utility functions for processing HTML content
│   │   └── highlight.py             # Functions for creating visual highlights on the webpage
│   ├── config.py                    # Configuration settings for the project
│   └── main.py                      # Entry point for the application
├── tests
│   ├── test_ollama_client.py        # Unit tests for the OllamaClient class
│   └── test_visual_scraper.py       # Unit tests for the VisualScraper class
├── examples
│   └── example_queries.py           # Example queries for testing the visual scraper
├── requirements.txt                 # Project dependencies
├── .gitignore                       # Files and directories to ignore in version control
└── README.md                        # Documentation for the project
```

## Installation
1. Clone the repository:
   ```
   git clone <repository-url>
   ```
2. Navigate to the project directory:
   ```
   cd visual-scraper
   ```
3. Install the required dependencies:
   ```
   pip install -r requirements.txt
   ```

## Usage
To run the visual scraper, execute the `main.py` file:
```
python src/main.py
```
You can modify the queries in the `examples/example_queries.py` file to test different functionalities.

## Contributing
Contributions are welcome! Please submit a pull request or open an issue for any enhancements or bug fixes.

## License
This project is licensed under the MIT License. See the LICENSE file for more details.