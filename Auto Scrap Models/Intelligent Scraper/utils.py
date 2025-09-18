import hashlib
import json
import pickle
import time
import random
from pathlib import Path
from urllib.parse import urljoin, urlparse
from typing import List, Dict, Optional, Set
from fake_useragent import UserAgent
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class URLManager:
    """Manages URL queue and visited URLs tracking"""
    
    def __init__(self):
        self.visited_urls: Set[str] = set()
        self.url_queue: List[Dict] = []  # [{'url': str, 'depth': int, 'parent': str, 'priority': int}]
        self.failed_urls: Set[str] = set()
    
    def add_url(self, url: str, depth: int, parent: str = None, priority: int = 5):
        """Add URL to queue if not already visited"""
        if url not in self.visited_urls and url not in self.failed_urls:
            self.url_queue.append({
                'url': url,
                'depth': depth,
                'parent': parent,
                'priority': priority
            })
    
    def get_next_url(self) -> Optional[Dict]:
        """Get next URL from queue, prioritized by relevance"""
        if not self.url_queue:
            return None
        
        # Sort by priority (higher first), then by depth (lower first)
        self.url_queue.sort(key=lambda x: (-x['priority'], x['depth']))
        return self.url_queue.pop(0)
    
    def mark_visited(self, url: str):
        """Mark URL as visited"""
        self.visited_urls.add(url)
    
    def mark_failed(self, url: str):
        """Mark URL as failed"""
        self.failed_urls.add(url)
    
    def is_same_domain(self, url1: str, url2: str) -> bool:
        """Check if two URLs are from the same domain"""
        return urlparse(url1).netloc == urlparse(url2).netloc

class ContentProcessor:
    """Processes and cleans scraped content"""
    
    @staticmethod
    def clean_text(text: str) -> str:
        """Clean and normalize text content"""
        import re
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove special characters but keep punctuation
        text = re.sub(r'[^\w\s\.\,\!\?\;\:\-\(\)\"\'\/]', '', text)
        
        return text.strip()
    
    @staticmethod
    def extract_main_content(soup) -> str:
        """Extract main content from BeautifulSoup object"""
        from bs4 import BeautifulSoup
        
        # Remove unwanted elements
        for element in soup(["script", "style", "nav", "footer", "header", 
                           "aside", "advertisement", "ads", "cookie"]):
            element.decompose()
        
        # Try to find main content areas
        main_selectors = [
            'main', 'article', '[role="main"]', '.main-content', 
            '#main-content', '.content', '#content', '.post-content'
        ]
        
        main_content = None
        for selector in main_selectors:
            main_content = soup.select_one(selector)
            if main_content:
                break
        
        if not main_content:
            main_content = soup.find('body') or soup
        
        return ContentProcessor.clean_text(main_content.get_text())
    
    @staticmethod
    def chunk_content(text: str, chunk_size: int = 1500, overlap: int = 200) -> List[str]:
        """Split content into overlapping chunks"""
        if len(text) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            
            # Try to break at sentence boundary
            if end < len(text):
                last_period = chunk.rfind('.')
                last_space = chunk.rfind(' ')
                
                if last_period > len(chunk) * 0.8:
                    chunk = chunk[:last_period + 1]
                elif last_space > len(chunk) * 0.8:
                    chunk = chunk[:last_space]
            
            chunks.append(chunk.strip())
            start += len(chunk) - overlap
            
            if start >= len(text):
                break
        
        return chunks

class CacheManager:
    """Manages caching of scraping results"""
    
    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(exist_ok=True)
    
    def get_cache_key(self, url: str, query: str = "") -> str:
        """Generate cache key for URL and query combination"""
        content = f"{url}:{query}"
        return hashlib.md5(content.encode()).hexdigest()
    
    def save_to_cache(self, key: str, data: Dict):
        """Save data to cache"""
        try:
            cache_file = self.cache_dir / f"{key}.json"
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")
    
    def load_from_cache(self, key: str) -> Optional[Dict]:
        """Load data from cache"""
        try:
            cache_file = self.cache_dir / f"{key}.json"
            if cache_file.exists():
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load cache: {e}")
        return None

def get_random_delay(min_delay: float, max_delay: float) -> float:
    """Get random delay between min and max"""
    return random.uniform(min_delay, max_delay)

def is_valid_url(url: str) -> bool:
    """Check if URL is valid"""
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except:
        return False

def extract_links_from_soup(soup, base_url: str, same_domain_only: bool = True) -> List[str]:
    """Extract valid links from BeautifulSoup object"""
    links = []
    base_domain = urlparse(base_url).netloc
    
    for link_tag in soup.find_all('a', href=True):
        href = link_tag.get('href', '').strip()
        if not href:
            continue
        
        # Convert relative URLs to absolute
        full_url = urljoin(base_url, href)
        
        # Filter valid links
        parsed_url = urlparse(full_url)
        
        # Skip invalid URLs
        if not parsed_url.netloc or parsed_url.scheme not in ['http', 'https']:
            continue
        
        # Skip same domain check if disabled
        if same_domain_only and parsed_url.netloc != base_domain:
            continue
        
        # Skip file downloads and fragments
        if (full_url.endswith(('.pdf', '.doc', '.zip', '.exe', '.dmg', '.jpg', '.png', '.gif', '.mp4')) or
            full_url.find('#') != -1 and full_url.find('#') > full_url.rfind('/')):
            continue
        
        links.append(full_url)
    
    return list(set(links))  # Remove duplicates
