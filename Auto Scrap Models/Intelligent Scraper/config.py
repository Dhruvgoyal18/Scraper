import os
from pathlib import Path

class Config:
    # Ollama settings
    OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'llama3.1:8b')
    OLLAMA_HOST = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
    
    # Scraping settings
    MAX_DEPTH = int(os.getenv('MAX_DEPTH', '4'))
    MAX_PAGES_PER_DEPTH = int(os.getenv('MAX_PAGES_PER_DEPTH', '5'))
    MAX_TOTAL_PAGES = int(os.getenv('MAX_TOTAL_PAGES', '50'))
    
    # Selenium settings
    HEADLESS = os.getenv('HEADLESS', 'True').lower() == 'true'
    IMPLICIT_WAIT = int(os.getenv('IMPLICIT_WAIT', '10'))
    PAGE_LOAD_TIMEOUT = int(os.getenv('PAGE_LOAD_TIMEOUT', '30'))
    
    # Delays and politeness
    MIN_DELAY = float(os.getenv('MIN_DELAY', '1.0'))
    MAX_DELAY = float(os.getenv('MAX_DELAY', '3.0'))
    
    # Content filtering
    MIN_CONTENT_LENGTH = int(os.getenv('MIN_CONTENT_LENGTH', '100'))
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_LENGTH', '10000'))
    
    # Answer evaluation thresholds
    RELEVANCE_THRESHOLD = int(os.getenv('RELEVANCE_THRESHOLD', '6'))
    ANSWER_CONFIDENCE_THRESHOLD = int(os.getenv('ANSWER_CONFIDENCE_THRESHOLD', '8'))
    
    # Cache settings
    CACHE_DIR = Path(os.getenv('CACHE_DIR', './cache'))
    ENABLE_CACHE = os.getenv('ENABLE_CACHE', 'True').lower() == 'true'
