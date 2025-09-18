import json
import time
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse
import logging

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import TimeoutException, WebDriverException
from bs4 import BeautifulSoup
import ollama

from config import Config
from utils import (
    URLManager, ContentProcessor, CacheManager, 
    get_random_delay, is_valid_url, extract_links_from_soup, logger
)

class IntelligentWebScraper:
    """
    Intelligent web scraper using Ollama LLM and Selenium WebDriver
    Iteratively explores websites in depth to find answers to user queries
    """
    
    def __init__(self, config: Config = None):
        self.config = config or Config()
        self.driver = None
        self.url_manager = URLManager()
        self.content_processor = ContentProcessor()
        self.cache_manager = CacheManager(self.config.CACHE_DIR) if self.config.ENABLE_CACHE else None
        
        # Results storage
        self.scraped_data: List[Dict] = []
        self.relevant_content: List[Dict] = []
        self.final_answer: Optional[str] = None
        
        # Statistics
        self.stats = {
            'pages_visited': 0,
            'pages_relevant': 0,
            'total_links_found': 0,
            'start_time': None,
            'end_time': None
        }
        
        logger.info(f"🚀 Initialized scraper with model: {self.config.OLLAMA_MODEL}")
    
    def _setup_driver(self) -> webdriver.Chrome:
        """Setup Chrome WebDriver with optimal settings with multiple fallback methods"""
        options = Options()
        
        if self.config.HEADLESS:
            options.add_argument('--headless=new')  # Updated for newer Chrome versions
        
        # Performance and stealth options
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--disable-web-security')
        options.add_argument('--disable-features=VizDisplayCompositor')
        options.add_argument('--disable-extensions')
        options.add_argument('--disable-plugins')
        options.add_argument('--disable-images')  # Speed up loading
        options.add_argument('--disable-javascript')  # We'll handle JS separately if needed
        
        # User agent rotation
        try:
            from fake_useragent import UserAgent
            ua = UserAgent()
            options.add_argument(f'--user-agent={ua.random}')
        except Exception as e:
            logger.warning(f"⚠️ Could not set random user agent: {e}")
            # Use a default user agent if fake_useragent fails
            options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.110 Safari/537.36')
        
        # Window size
        options.add_argument('--window-size=1920,1080')
        
        # Add option to ignore certificate errors
        options.add_argument('--ignore-certificate-errors')
        options.add_argument('--ignore-ssl-errors')
        
        # Try multiple methods to initialize the WebDriver
        errors = []
        
        # Method 1: Try direct Chrome instantiation with automatic driver management
        try:
            logger.info("Attempting to initialize Chrome WebDriver directly with automatic driver management...")
            driver = webdriver.Chrome(options=options)
            logger.info("✅ Chrome WebDriver initialized successfully.")
            
            # Set timeouts
            driver.implicitly_wait(self.config.IMPLICIT_WAIT)
            driver.set_page_load_timeout(self.config.PAGE_LOAD_TIMEOUT)
            return driver
        except Exception as e:
            errors.append(f"Method 1 failed: {str(e)}")
            logger.warning(f"⚠️ Direct Chrome initialization failed: {e}")
        
        # Method 2: Try with ChromeDriverManager
        try:
            logger.info("Attempting to initialize Chrome WebDriver with ChromeDriverManager...")
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=options)
            logger.info("✅ Chrome WebDriver initialized successfully with ChromeDriverManager.")
            
            # Set timeouts
            driver.implicitly_wait(self.config.IMPLICIT_WAIT)
            driver.set_page_load_timeout(self.config.PAGE_LOAD_TIMEOUT)
            return driver
        except Exception as e:
            errors.append(f"Method 2 failed: {str(e)}")
            logger.warning(f"⚠️ ChromeDriverManager failed: {e}")
        
        # Method 3: Try with specific ChromeDriver version that's known to work
        try:
            logger.info("Attempting to use a specific ChromeDriver version...")
            # List of ChromeDriver versions to try
            versions_to_try = ["114.0.5735.90", "115.0.5790.170", "116.0.5845.96", "117.0.5938.92", "118.0.5993.70"]
            
            for version in versions_to_try:
                try:
                    logger.info(f"Trying ChromeDriver version: {version}")
                    service = Service(ChromeDriverManager(version=version).install())
                    driver = webdriver.Chrome(service=service, options=options)
                    logger.info(f"✅ Chrome WebDriver initialized successfully with version {version}.")
                    
                    # Set timeouts
                    driver.implicitly_wait(self.config.IMPLICIT_WAIT)
                    driver.set_page_load_timeout(self.config.PAGE_LOAD_TIMEOUT)
                    return driver
                except Exception as inner_e:
                    logger.warning(f"⚠️ ChromeDriver version {version} failed: {inner_e}")
                    continue
            
            # If we got here, none of the versions worked
            errors.append("Method 3 failed: All ChromeDriver versions failed")
        except Exception as e:
            errors.append(f"Method 3 failed: {str(e)}")
            logger.warning(f"⚠️ Specific ChromeDriver versions method failed: {e}")
        
        # Method 4: Try with Firefox as fallback
        try:
            logger.info("Attempting to use Firefox as fallback...")
            from selenium.webdriver.firefox.service import Service as FirefoxService
            from selenium.webdriver.firefox.options import Options as FirefoxOptions
            from webdriver_manager.firefox import GeckoDriverManager
            
            firefox_options = FirefoxOptions()
            if self.config.HEADLESS:
                firefox_options.add_argument('--headless')
            
            firefox_service = FirefoxService(GeckoDriverManager().install())
            driver = webdriver.Firefox(service=firefox_service, options=firefox_options)
            logger.info("✅ Firefox WebDriver initialized successfully as fallback.")
            
            # Set timeouts
            driver.implicitly_wait(self.config.IMPLICIT_WAIT)
            driver.set_page_load_timeout(self.config.PAGE_LOAD_TIMEOUT)
            return driver
        except Exception as e:
            errors.append(f"Method 4 failed: {str(e)}")
            logger.warning(f"⚠️ Firefox fallback failed: {e}")
        
        # If we got here, all methods failed
        error_messages = "\n".join(errors)
        raise Exception(f"All WebDriver initialization methods failed:\n{error_messages}")
    
    def _query_ollama(self, prompt: str, temperature: float = 0.1) -> Optional[str]:
        """Query Ollama model with error handling"""
        try:
            response = ollama.generate(
                model=self.config.OLLAMA_MODEL,
                prompt=prompt,
                options={
                    "temperature": temperature,
                    "top_p": 0.9,
                    "top_k": 40
                }
            )
            return response.get('response', '').strip()
        except Exception as e:
            logger.error(f"❌ Ollama query failed: {e}")
            return None
    
    def _evaluate_content_relevance(self, content: str, user_query: str) -> Dict:
        """Use Ollama to evaluate content relevance to user query"""
        # Ensure content is not too long to avoid overwhelming the LLM
        if not content or len(content) < 10:
            return self._fallback_relevance_score("", user_query)
            
        # Truncate content if needed
        safe_content = content[:2000] + "..." if len(content) > 2000 else content
        
        prompt = f"""
        TASK: Evaluate if the given content contains information relevant to the user's question.

        USER QUESTION: {user_query}

        CONTENT TO ANALYZE:
        {safe_content}

        INSTRUCTIONS:
        - Analyze the content carefully
        - Rate relevance from 0-10 (10 = perfect match, 0 = completely irrelevant)
        - Determine if this content contains a direct answer to the question
        - Extract key information if relevant

        RESPOND WITH ONLY THIS JSON FORMAT:
        {{
            "relevance_score": <integer 0-10>,
            "contains_direct_answer": <boolean>,
            "key_information": "<extracted key info or empty string>",
            "reasoning": "<brief explanation>",
            "should_explore_deeper": <boolean>
        }}
        """
        
        response = self._query_ollama(prompt, temperature=0.1)
        
        if response:
            try:
                # Clean response and parse JSON
                response = response.strip()
                if response.startswith('```'):
                    response = response[response.find('{'):]
                if response.endswith('```'):
                    response = response[:response.rfind('}')+1]
                
                # Find JSON in the response if it contains other text
                json_start = response.find('{')
                json_end = response.rfind('}') + 1
                if json_start >= 0 and json_end > json_start:
                    response = response[json_start:json_end]
                
                result = json.loads(response)
                
                # Validate required fields
                required_fields = ['relevance_score', 'contains_direct_answer', 'key_information', 'reasoning']
                if all(field in result for field in required_fields):
                    # Ensure boolean fields are actually booleans
                    result['contains_direct_answer'] = bool(result['contains_direct_answer'])
                    if 'should_explore_deeper' in result:
                        result['should_explore_deeper'] = bool(result['should_explore_deeper'])
                    else:
                        result['should_explore_deeper'] = result['relevance_score'] >= 4
                    
                    # Ensure relevance_score is an integer
                    if not isinstance(result['relevance_score'], int):
                        result['relevance_score'] = int(float(result['relevance_score']))
                    
                    return result
                    
            except (json.JSONDecodeError, ValueError, TypeError) as e:
                logger.warning(f"⚠️ JSON parsing failed: {e}, Response: {response[:100]}...")
        
        # Fallback to keyword-based scoring
        return self._fallback_relevance_score(content, user_query)
    
    def _fallback_relevance_score(self, content: str, query: str) -> Dict:
        """Fallback relevance scoring using keyword matching"""
        query_words = set(query.lower().split())
        content_words = set(content.lower().split())
        
        # Calculate overlap
        overlap = len(query_words.intersection(content_words))
        score = min(10, int((overlap / len(query_words)) * 10)) if query_words else 0
        
        return {
            "relevance_score": score,
            "contains_direct_answer": score >= 8,
            "key_information": content[:300] + "..." if score > 5 else "",
            "reasoning": f"Keyword overlap: {overlap}/{len(query_words)} words",
            "should_explore_deeper": score >= 4
        }
    
    def _prioritize_links(self, links: List[str], user_query: str, current_url: str) -> List[Tuple[str, int]]:
        """Use Ollama to prioritize links by relevance to query"""
        if not links or len(links) == 0:
            return []
        
        # Ensure links are valid and unique
        filtered_links = []
        seen_links = set()
        for link in links:
            if is_valid_url(link) and link not in seen_links:
                filtered_links.append(link)
                seen_links.add(link)
        
        if not filtered_links:
            return []
            
        # Limit to first 15 links to avoid overwhelming the LLM
        sample_links = filtered_links[:15]
        
        # Extract just the path/filename for analysis
        link_descriptions = []
        for i, link in enumerate(sample_links):
            try:
                parsed = urlparse(link)
                path_parts = parsed.path.split('/')
                filename = path_parts[-1] if path_parts[-1] else path_parts[-2] if len(path_parts) > 1 else ""
                description = f"{i+1}. {filename} (Path: {parsed.path})"
                link_descriptions.append(description)
            except Exception:
                # In case of malformed URLs
                link_descriptions.append(f"{i+1}. {link}")
        
        prompt = f"""
        TASK: Prioritize links most likely to contain information about the user's question.

        USER QUESTION: {user_query}
        CURRENT PAGE: {current_url}

        AVAILABLE LINKS:
        {chr(10).join(link_descriptions)}

        INSTRUCTIONS:
        - Rate each link's potential relevance (1-10 scale)
        - Consider URL structure, filenames, and paths
        - Prioritize specific/detailed pages over general ones
        - Look for keywords related to the query

        RESPOND WITH ONLY THIS FORMAT:
        1:<score>
        2:<score>
        3:<score>
        ...etc

        Example:
        1:8
        2:3
        5:7
        """
        
        response = self._query_ollama(prompt, temperature=0.2)
        
        # Parse priorities
        priorities = {}
        if response:
            for line in response.split('\n'):
                if ':' in line:
                    try:
                        idx, score = line.split(':')
                        idx_num = int(idx.strip())
                        score_num = int(float(score.strip()))  # Handle decimal scores
                        if 1 <= idx_num <= len(sample_links):  # Ensure index is valid
                            priorities[idx_num] = score_num
                    except (ValueError, TypeError):
                        continue
        
        # Create prioritized list
        prioritized_links = []
        for i, link in enumerate(sample_links):
            priority = priorities.get(i + 1, 5)  # Default priority 5
            prioritized_links.append((link, priority))
        
        # Sort by priority (higher first)
        prioritized_links.sort(key=lambda x: x[1], reverse=True)
        
        # Add remaining links with default priority
        remaining_links = [(link, 3) for link in filtered_links[15:]]
        
        return prioritized_links + remaining_links
    
    def _scrape_page(self, url: str) -> Optional[Dict]:
        """Scrape a single page and return structured data"""
        try:
            logger.info(f"🌐 Scraping: {url}")
            
            # Navigate to page
            self.driver.get(url)
            
            # Wait for page to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            # Get page source and create BeautifulSoup object
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            
            # Extract content
            main_content = self.content_processor.extract_main_content(soup)
            
            # Filter out very short or very long content
            if (len(main_content) < self.config.MIN_CONTENT_LENGTH or 
                len(main_content) > self.config.MAX_CONTENT_LENGTH):
                logger.warning(f"⚠️ Content length outside bounds: {len(main_content)} chars")
                return None
            
            # Extract links
            links = extract_links_from_soup(soup, url, same_domain_only=True)
            
            # Get page title
            title = soup.find('title')
            title_text = title.get_text().strip() if title else "No title"
            
            page_data = {
                'url': url,
                'title': title_text,
                'content': main_content,
                'links': links,
                'content_length': len(main_content),
                'timestamp': time.time()
            }
            
            self.stats['pages_visited'] += 1
            self.stats['total_links_found'] += len(links)
            
            return page_data
            
        except TimeoutException:
            logger.error(f"⏰ Timeout loading: {url}")
            return None
        except WebDriverException as e:
            logger.error(f"🚫 WebDriver error for {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Unexpected error scraping {url}: {e}")
            return None
    
    def _synthesize_final_answer(self, user_query: str) -> str:
        """Synthesize final answer from all relevant content"""
        if not self.relevant_content:
            return "No relevant information found to answer your question."
        
        # Combine all key information
        all_info = []
        sources = []
        
        for content in self.relevant_content:
            if content.get('key_information'):
                all_info.append(content['key_information'])
                sources.append(content['url'])
        
        combined_info = '\n\n'.join(all_info)
        
        synthesis_prompt = f"""
        TASK: Provide a comprehensive answer to the user's question based on the collected information.

        USER QUESTION: {user_query}

        COLLECTED INFORMATION FROM MULTIPLE SOURCES:
        {combined_info}

        INSTRUCTIONS:
        - Synthesize the information into a clear, comprehensive answer
        - If information is contradictory, note the discrepancies
        - If information is insufficient, clearly state what's missing
        - Be factual and cite specific details when possible
        - Structure the answer logically

        PROVIDE YOUR ANSWER:
        """
        
        response = self._query_ollama(synthesis_prompt, temperature=0.3)
        
        if response:
            # Add source information
            source_list = '\n\nSources:\n' + '\n'.join([f"- {url}" for url in sources[:5]])
            return response + source_list
        else:
            return f"Information collected but synthesis failed. Raw data:\n\n{combined_info[:1000]}..."
    
    def scrape_iteratively(self, start_url: str, user_query: str) -> Dict:
        """
        Main method: Iteratively scrape website to find answer to user query
        """
        # Initialize result dictionary with default values
        result_dict = {
            'query': user_query,
            'answer': "An error occurred during processing.",
            'relevant_pages': 0,
            'total_pages_visited': 0,
            'total_links_found': 0,
            'scraping_duration': 0,
            'sources': [],
            'statistics': self.stats,
            'error': None
        }
        
        self.stats['start_time'] = time.time()
        
        logger.info(f"🎯 Starting iterative scrape")
        logger.info(f"📍 Start URL: {start_url}")
        logger.info(f"❓ Query: {user_query}")
        
        # Validate start URL
        if not is_valid_url(start_url):
            result_dict['error'] = "Invalid start URL provided"
            result_dict['answer'] = "Failed to process query: Invalid start URL provided."
            return result_dict
        
        # Setup driver
        try:
            self.driver = self._setup_driver()
        except Exception as e:
            error_msg = f"Failed to setup WebDriver: {e}"
            logger.error(f"❌ {error_msg}")
            result_dict['error'] = error_msg
            result_dict['answer'] = f"Failed to process query: {error_msg}"
            return result_dict
        
        try:
            # Initialize with start URL
            self.url_manager.add_url(start_url, depth=0, priority=10)
            
            answer_found = False
            high_confidence_answer = False
            
            while (self.url_manager.url_queue and 
                   self.stats['pages_visited'] < self.config.MAX_TOTAL_PAGES and
                   not high_confidence_answer):
                
                # Get next URL to scrape
                url_data = self.url_manager.get_next_url()
                if not url_data:
                    break
                
                url = url_data['url']
                depth = url_data['depth']
                
                # Skip if max depth exceeded
                if depth > self.config.MAX_DEPTH:
                    continue
                
                # Check cache first
                if self.cache_manager:
                    cache_key = self.cache_manager.get_cache_key(url, user_query)
                    cached_result = self.cache_manager.load_from_cache(cache_key)
                    if cached_result:
                        logger.info(f"📦 Using cached result for {url}")
                        self.relevant_content.append(cached_result)
                        continue
                
                # Scrape the page
                page_data = self._scrape_page(url)
                if not page_data:
                    self.url_manager.mark_failed(url)
                    continue
                
                self.url_manager.mark_visited(url)
                
                # Process content in chunks for better LLM handling
                content_chunks = self.content_processor.chunk_content(page_data['content'])
                
                page_relevance_scores = []
                page_key_info = []
                contains_answer = False
                
                for chunk in content_chunks:
                    relevance_result = self._evaluate_content_relevance(chunk, user_query)
                    
                    if relevance_result['relevance_score'] >= self.config.RELEVANCE_THRESHOLD:
                        page_relevance_scores.append(relevance_result['relevance_score'])
                        
                        if relevance_result['key_information']:
                            page_key_info.append(relevance_result['key_information'])
                        
                        if relevance_result['contains_direct_answer']:
                            contains_answer = True
                            answer_found = True
                            
                            if relevance_result['relevance_score'] >= self.config.ANSWER_CONFIDENCE_THRESHOLD:
                                high_confidence_answer = True
                                logger.info(f"🎉 HIGH CONFIDENCE ANSWER FOUND at {url}!")
                
                # Store results if relevant
                if page_relevance_scores:
                    avg_relevance = sum(page_relevance_scores) / len(page_relevance_scores)
                    max_relevance = max(page_relevance_scores)
                    
                    result_data = {
                        'url': url,
                        'title': page_data['title'],
                        'depth': depth,
                        'avg_relevance': avg_relevance,
                        'max_relevance': max_relevance,
                        'key_information': ' '.join(page_key_info),
                        'contains_direct_answer': contains_answer,
                        'timestamp': page_data['timestamp']
                    }
                    
                    self.relevant_content.append(result_data)
                    self.stats['pages_relevant'] += 1
                    
                    # Cache the result
                    if self.cache_manager:
                        cache_key = self.cache_manager.get_cache_key(url, user_query)
                        self.cache_manager.save_to_cache(cache_key, result_data)
                    
                    logger.info(f"✅ Relevant content found (score: {max_relevance}/10)")
                
                # Add new links to queue if we should explore deeper
                if (depth < self.config.MAX_DEPTH and 
                    not high_confidence_answer and
                    len([d for d in self.url_manager.url_queue if d['depth'] == depth]) < self.config.MAX_PAGES_PER_DEPTH):
                    
                    # Prioritize links
                    prioritized_links = self._prioritize_links(page_data['links'], user_query, url)
                    
                    # Add top links to queue
                    added_links = 0
                    for link, priority in prioritized_links:
                        if added_links >= 3:  # Limit links per page
                            break
                        
                        if priority >= 6:  # Only add high-priority links
                            self.url_manager.add_url(link, depth + 1, url, priority)
                            added_links += 1
                    
                    if added_links > 0:
                        logger.info(f"🔗 Added {added_links} high-priority links to queue")
                
                # Polite delay
                delay = get_random_delay(self.config.MIN_DELAY, self.config.MAX_DELAY)
                time.sleep(delay)
            
            # Synthesize final answer
            try:
                self.final_answer = self._synthesize_final_answer(user_query)
            except Exception as e:
                logger.error(f"❌ Error synthesizing final answer: {e}", exc_info=True)
                self.final_answer = "Failed to synthesize answer from collected information."
                
            self.stats['end_time'] = time.time()
            
            # Compile results
            final_results = self._compile_results(user_query)
            return final_results
            
        except Exception as e:
            logger.error(f"❌ Error during scraping process: {e}", exc_info=True)
            self.stats['end_time'] = time.time() if self.stats['start_time'] else time.time()
            self.final_answer = f"An error occurred during the scraping process: {str(e)}"
            
            return self._compile_results(user_query)
        finally:
            # Always close the driver
            if self.driver:
                try:
                    self.driver.quit()
                except Exception as e:
                    logger.warning(f"⚠️ Error closing WebDriver: {e}")
    
    def _compile_results(self, user_query: str) -> Dict:
        """Compile final results dictionary"""
        try:
            # Calculate duration safely
            if self.stats.get('end_time') and self.stats.get('start_time'):
                duration = self.stats['end_time'] - self.stats['start_time'] 
            else:
                duration = 0
            
            # Ensure we always have an answer, even if it's an error message
            if not self.final_answer:
                self.final_answer = "No answer could be generated. The scraping process may have failed."
            
            # Sort relevant content safely
            sources = []
            if self.relevant_content:
                try:
                    sorted_content = sorted(self.relevant_content, 
                                           key=lambda x: x.get('max_relevance', 0), 
                                           reverse=True)[:10]
                    
                    sources = [
                        {
                            'url': content.get('url', ''),
                            'title': content.get('title', 'No title'),
                            'relevance_score': content.get('max_relevance', 0),
                            'depth': content.get('depth', 0)
                        }
                        for content in sorted_content
                    ]
                except Exception as e:
                    logger.error(f"Error sorting content: {e}")
            
            return {
                'query': user_query,
                'answer': self.final_answer,
                'relevant_pages': len(self.relevant_content),
                'total_pages_visited': self.stats.get('pages_visited', 0),
                'total_links_found': self.stats.get('total_links_found', 0),
                'scraping_duration': round(duration, 2),
                'sources': sources,
                'statistics': self.stats
            }
        except Exception as e:
            logger.error(f"Error compiling results: {e}", exc_info=True)
            # Return a minimal valid result if everything else fails
            return {
                'query': user_query,
                'answer': "An error occurred while processing your query.",
                'relevant_pages': 0,
                'total_pages_visited': 0,
                'scraping_duration': 0,
                'sources': [],
                'statistics': {}
            }

# Example usage and testing
if __name__ == "__main__":
    # Example usage
    scraper = IntelligentWebScraper()
    
    result = scraper.scrape_iteratively(
        start_url="https://textilepages.com/apparel-garments/kids-cotton-tank-top-school-sports-wear",
        user_query="Give me the detailed information about the product?"
    )
    
    print(f"\n🎯 FINAL ANSWER:")
    print(f"{result['answer']}")
    print(f"\n📊 STATISTICS:")
    print(f"- Pages visited: {result['total_pages_visited']}")
    print(f"- Relevant pages: {result['relevant_pages']}")
    print(f"- Duration: {result['scraping_duration']} seconds")
    print(f"- Sources: {len(result['sources'])}")
