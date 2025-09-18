import nodriver as uc
import asyncio
import json
import pandas as pd
import random
import logging
import os
import time
import threading
import queue
from datetime import datetime
from urllib.parse import urljoin, urlparse
import requests
import math
from typing import List, Dict, Optional, Tuple
import numpy as np
from dataclasses import dataclass
import hashlib
import base64
import asyncio
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('advanced_scraper.log'),
        logging.StreamHandler()
    ]
)

@dataclass
class ProxyConfig:
    """Proxy configuration structure"""
    http: str
    https: str
    username: Optional[str] = None
    password: Optional[str] = None
    health_score: float = 1.0
    usage_count: int = 0
    max_usage: int = 100
    last_used: float = 0
    consecutive_failures: int = 0

class ProxyManager:
    """Advanced proxy management with health checking and rotation"""
    
    def __init__(self, proxy_list: List[Dict[str, str]]):
        self.proxies = []
        self.current_proxy_index = 0
        self.proxy_health_check_interval = 300  # 5 minutes
        self.last_health_check = 0
        
        # Initialize proxy configurations
        for proxy in proxy_list:
            proxy_config = ProxyConfig(
                http=proxy.get('http', ''),
                https=proxy.get('https', ''),
                username=proxy.get('username'),
                password=proxy.get('password')
            )
            self.proxies.append(proxy_config)
    
    def get_next_proxy(self) -> Optional[ProxyConfig]:
        """Get next available healthy proxy"""
        if not self.proxies:
            return None
        
        # Check proxy health periodically
        current_time = time.time()
        if current_time - self.last_health_check > self.proxy_health_check_interval:
            asyncio.create_task(self.health_check_all_proxies())
            self.last_health_check = current_time
        
        # Find best available proxy
        available_proxies = [
            p for p in self.proxies 
            if p.health_score > 0.3 and p.usage_count < p.max_usage
        ]
        
        if not available_proxies:
            # Reset usage counts if all proxies are exhausted
            for proxy in self.proxies:
                proxy.usage_count = 0
            available_proxies = self.proxies
        
        # Select proxy with best health score and lowest usage
        best_proxy = max(available_proxies, 
                        key=lambda p: p.health_score - (p.usage_count / p.max_usage))
        
        best_proxy.usage_count += 1
        best_proxy.last_used = current_time
        
        return best_proxy
    
    async def health_check_all_proxies(self):
        """Check health of all proxies"""
        tasks = [self.check_proxy_health(proxy) for proxy in self.proxies]
        await asyncio.gather(*tasks, return_exceptions=True)
    
    async def check_proxy_health(self, proxy: ProxyConfig):
        """Check individual proxy health"""
        try:
            # Simple health check using requests
            response = requests.get(
                'https://httpbin.org/ip',
                proxies={'http': proxy.http, 'https': proxy.https},
                timeout=10
            )
            if response.status_code == 200:
                proxy.health_score = min(1.0, proxy.health_score + 0.1)
                proxy.consecutive_failures = 0
            else:
                proxy.consecutive_failures += 1
                proxy.health_score = max(0.0, proxy.health_score - 0.2)
        except Exception:
            proxy.consecutive_failures += 1
            proxy.health_score = max(0.0, proxy.health_score - 0.3)

class BrowserFingerprintManager:
    """Advanced browser fingerprinting and stealth techniques"""
    
    def __init__(self):
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15"
        ]
        
        self.screen_resolutions = [
            (1920, 1080), (1366, 768), (1536, 864), (1440, 900),
            (1280, 720), (1600, 900), (2560, 1440), (1920, 1200)
        ]
        
        self.languages = ['en-US', 'en-GB', 'en-CA', 'en-AU']
        self.timezones = ['America/New_York', 'America/Los_Angeles', 'Europe/London', 'America/Chicago']
    
    def get_random_fingerprint(self) -> Dict:
        """Generate random browser fingerprint"""
        width, height = random.choice(self.screen_resolutions)
        
        return {
            'user_agent': random.choice(self.user_agents),
            'viewport': {'width': width, 'height': height},
            'screen': {'width': width, 'height': height},
            'language': random.choice(self.languages),
            'timezone': random.choice(self.timezones),
            'platform': random.choice(['Win32', 'MacIntel', 'Linux x86_64']),
            'memory': random.choice([2, 4, 8, 16]) * 1024,
            'hardware_concurrency': random.choice([2, 4, 6, 8, 12, 16])
        }
    
    async def apply_stealth_to_page(self, page):
        """Apply comprehensive stealth techniques to page"""
        fingerprint = self.get_random_fingerprint()
        
        # Override navigator properties
        await page.evaluate(f"""
            Object.defineProperty(navigator, 'webdriver', {{
                get: () => undefined,
            }});
            
            Object.defineProperty(navigator, 'languages', {{
                get: () => ['{fingerprint['language']}'],
            }});
            
            Object.defineProperty(navigator, 'platform', {{
                get: () => '{fingerprint['platform']}',
            }});
            
            Object.defineProperty(navigator, 'hardwareConcurrency', {{
                get: () => {fingerprint['hardware_concurrency']},
            }});
            
            Object.defineProperty(navigator, 'deviceMemory', {{
                get: () => {fingerprint['memory'] / 1024},
            }});
            
            // Spoof screen properties
            Object.defineProperty(screen, 'width', {{
                get: () => {fingerprint['screen']['width']},
            }});
            
            Object.defineProperty(screen, 'height', {{
                get: () => {fingerprint['screen']['height']},
            }});
            
            // Override WebGL fingerprinting
            const getParameter = WebGLRenderingContext.prototype.getParameter;
            WebGLRenderingContext.prototype.getParameter = function(parameter) {{
                if (parameter === 37445) {{
                    return 'Intel Inc.';
                }}
                if (parameter === 37446) {{
                    return 'Intel(R) Iris(TM) Graphics 6100';
                }}
                return getParameter.call(this, parameter);
            }};
            
            // Canvas fingerprinting protection
            const originalToDataURL = HTMLCanvasElement.prototype.toDataURL;
            HTMLCanvasElement.prototype.toDataURL = function(...args) {{
                const context = this.getContext('2d');
                if (context) {{
                    const imageData = context.getImageData(0, 0, this.width, this.height);
                    for (let i = 0; i < imageData.data.length; i += 4) {{
                        imageData.data[i] += Math.floor(Math.random() * 3) - 1;
                        imageData.data[i + 1] += Math.floor(Math.random() * 3) - 1;
                        imageData.data[i + 2] += Math.floor(Math.random() * 3) - 1;
                    }}
                    context.putImageData(imageData, 0, 0);
                }}
                return originalToDataURL.apply(this, args);
            }};
            
            // Remove automation indicators
            delete window.chrome;
            window.chrome = {{
                runtime: {{}},
            }};
            
            // Override plugins
            Object.defineProperty(navigator, 'plugins', {{
                get: () => [1, 2, 3, 4, 5],
            }});
        """)

class HumanBehaviorSimulator:
    """Advanced human behavior simulation"""
    
    def __init__(self):
        self.mouse_positions = []
        self.typing_patterns = {}
        
    async def simulate_mouse_movement(self, page, target_element=None):
        """Simulate realistic mouse movement with bezier curves"""
        try:
            current_pos = await page.evaluate("() => ({ x: 0, y: 0 })")
            
            if target_element:
                box = await target_element.bounding_box()
                if box:
                    target_x = box['x'] + box['width'] / 2
                    target_y = box['y'] + box['height'] / 2
                else:
                    target_x = random.randint(100, 800)
                    target_y = random.randint(100, 600)
            else:
                target_x = random.randint(100, 800)
                target_y = random.randint(100, 600)
            
            # Generate bezier curve points
            steps = random.randint(15, 30)
            control_points = [
                (current_pos['x'], current_pos['y']),
                (random.randint(min(current_pos['x'], target_x), max(current_pos['x'], target_x)),
                 random.randint(min(current_pos['y'], target_y), max(current_pos['y'], target_y))),
                (target_x, target_y)
            ]
            
            for i in range(steps):
                t = i / steps
                # Bezier curve calculation
                x = (1-t)**2 * control_points[0][0] + 2*(1-t)*t * control_points[1][0] + t**2 * control_points[2][0]
                y = (1-t)**2 * control_points[0][1] + 2*(1-t)*t * control_points[1][1] + t**2 * control_points[2][1]
                
                await page.mouse.move(x, y)
                await asyncio.sleep(random.uniform(0.01, 0.03))
                
        except Exception as e:
            logging.error(f"Error in mouse movement simulation: {e}")
    
    async def simulate_reading_time(self, content_length: int):
        """Simulate realistic reading time based on content length"""
        # Average reading speed: 200-300 words per minute
        words = content_length / 5  # Rough estimate: 5 characters per word
        reading_time = (words / 250) * 60  # 250 words per minute in seconds
        
        # Add randomness and minimum/maximum bounds
        actual_time = max(2, min(30, reading_time * random.uniform(0.5, 1.5)))
        
        print(f"📖 Simulating reading time: {actual_time:.1f}s for {words:.0f} words")
        await asyncio.sleep(actual_time)
    
    async def simulate_scroll_behavior(self, page):
        """Simulate natural scrolling patterns"""
        try:
            # Get page height
            page_height = await page.evaluate("() => document.body.scrollHeight")
            viewport_height = await page.evaluate("() => window.innerHeight")
            
            if page_height <= viewport_height:
                return
            
            scroll_positions = []
            current_scroll = 0
            
            # Generate natural scroll positions
            while current_scroll < page_height - viewport_height:
                scroll_jump = random.randint(100, 400)
                current_scroll = min(current_scroll + scroll_jump, page_height - viewport_height)
                scroll_positions.append(current_scroll)
            
            # Scroll through positions with natural timing
            for pos in scroll_positions:
                await page.evaluate(f"window.scrollTo(0, {pos})")
                await asyncio.sleep(random.uniform(0.5, 2.0))
                
                # Sometimes scroll back a bit (human behavior)
                if random.random() < 0.3:
                    back_scroll = max(0, pos - random.randint(50, 150))
                    await page.evaluate(f"window.scrollTo(0, {back_scroll})")
                    await asyncio.sleep(random.uniform(0.3, 0.8))
                    await page.evaluate(f"window.scrollTo(0, {pos})")
                    await asyncio.sleep(random.uniform(0.5, 1.0))
            
            # Random final scroll position
            final_pos = random.randint(0, max(0, page_height - viewport_height))
            await page.evaluate(f"window.scrollTo(0, {final_pos})")
            
        except Exception as e:
            logging.error(f"Error in scroll simulation: {e}")
    
    async def simulate_typing(self, element, text: str, include_errors: bool = True):
        """Simulate human-like typing with errors and corrections"""
        try:
            await element.click()
            await asyncio.sleep(random.uniform(0.1, 0.3))
            
            typed_text = ""
            i = 0
            
            while i < len(text):
                char = text[i]
                
                # Simulate typing errors occasionally
                if include_errors and random.random() < 0.05:  # 5% error rate
                    # Type wrong character
                    wrong_char = random.choice('abcdefghijklmnopqrstuvwxyz')
                    await element.type(wrong_char)
                    typed_text += wrong_char
                    await asyncio.sleep(random.uniform(0.05, 0.15))
                    
                    # Realize mistake and correct it
                    await element.press('Backspace')
                    typed_text = typed_text[:-1]
                    await asyncio.sleep(random.uniform(0.1, 0.2))
                
                # Type correct character
                await element.type(char)
                typed_text += char
                
                # Variable typing speed
                delay = random.uniform(0.05, 0.2)
                if char == ' ':
                    delay *= random.uniform(1.2, 2.0)  # Longer pause after words
                
                await asyncio.sleep(delay)
                i += 1
                
        except Exception as e:
            logging.error(f"Error in typing simulation: {e}")
    
    def human_delay(self, min_seconds: float = 1, max_seconds: float = 3):
        """Generate human-like delays"""
        delay = random.uniform(min_seconds, max_seconds)
        return delay

class CaptchaSolver:
    """CAPTCHA detection and solving capabilities"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.captcha_services = {
            '2captcha': 'https://2captcha.com/in.php',
            'anticaptcha': 'https://api.anti-captcha.com'
        }
    
    async def detect_captcha(self, page) -> Optional[str]:
        """Detect various types of CAPTCHAs on the page"""
        captcha_selectors = [
            'iframe[src*="recaptcha"]',
            '.g-recaptcha',
            '.h-captcha',
            '.cf-challenge-form',
            '[data-sitekey]',
            '.captcha',
            '#captcha'
        ]
        
        for selector in captcha_selectors:
            try:
                element = await page.query_selector(selector)
                if element:
                    return selector
            except:
                continue
        
        return None
    
    async def solve_cloudflare_challenge(self, page):
        """Handle Cloudflare challenges"""
        try:
            # Wait for Cloudflare challenge to complete
            challenge_selectors = [
                '.cf-challenge-form',
                '.cf-loading',
                '#challenge-form'
            ]
            
            for selector in challenge_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        print("🛡️ Cloudflare challenge detected, waiting...")
                        # Wait for challenge to resolve naturally
                        await asyncio.sleep(random.uniform(5, 10))
                        
                        # Check if challenge is resolved
                        max_wait = 30
                        waited = 0
                        while waited < max_wait:
                            challenge_still_present = await page.query_selector(selector)
                            if not challenge_still_present:
                                print("✅ Cloudflare challenge resolved")
                                return True
                            await asyncio.sleep(1)
                            waited += 1
                        
                        print("⏰ Cloudflare challenge timeout")
                        return False
                except:
                    continue
            
            return True
        except Exception as e:
            logging.error(f"Error handling Cloudflare challenge: {e}")
            return False

class AdvancedScraper:
    """Advanced web scraper with enterprise-level anti-detection capabilities using nodriver"""
    
    def __init__(self, proxy_list: List[Dict[str, str]] = None, captcha_api_key: str = None):
        # Core components
        self.proxy_manager = ProxyManager(proxy_list or [])
        self.fingerprint_manager = BrowserFingerprintManager()
        self.human_behavior = HumanBehaviorSimulator()
        self.captcha_solver = CaptchaSolver(captcha_api_key)
        
        # Browser and session management
        self.browser = None
        self.page = None
        self.session_id = self.generate_session_id()
        self.session_start_time = time.time()
        self.current_proxy = None
        
        # Performance tracking
        self.request_count = 0
        self.success_count = 0
        self.failed_requests = 0
        self.request_timestamps = []
        self.detection_events = []
        
        # Adaptive behavior
        self.adaptive_delays = {'min': 3, 'max': 8}
        self.success_rate = 1.0
        self.consecutive_failures = 0
        self.max_consecutive_failures = 3
        
        # File management
        self.current_json_file_index = 1
        self.current_json_file = f"scraped_products_{self.current_json_file_index}.json"
        self.max_file_size_mb = 8
        
        print(f"🚀 Advanced Scraper initialized with Session ID: {self.session_id}")
    
    def generate_session_id(self) -> str:
        """Generate unique session identifier"""
        timestamp = str(int(time.time()))
        random_part = ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=8))
        return f"session_{timestamp}_{random_part}"
    
    async def create_browser(self) -> bool:
        """Create browser instance with advanced anti-detection"""
        try:
            # Get fingerprint for this session
            fingerprint = self.fingerprint_manager.get_random_fingerprint()
            
            # Browser configuration with stealth
            browser_args = [
                '--no-first-run',
                '--no-default-browser-check',
                '--disable-blink-features=AutomationControlled',
                '--disable-web-security',
                '--disable-features=VizDisplayCompositor',
                '--disable-extensions',
                '--disable-plugins',
                '--disable-images',  # For faster loading
                '--disable-javascript-harmony-shipping',
                '--disable-background-timer-throttling',
                '--disable-renderer-backgrounding',
                '--disable-backgrounding-occluded-windows',
                '--disable-ipc-flooding-protection',
                f'--window-size={fingerprint["viewport"]["width"]},{fingerprint["viewport"]["height"]}',
                f'--user-agent={fingerprint["user_agent"]}'
            ]
            
            # Add proxy if available
            if self.current_proxy is None and self.proxy_manager.proxies:
                self.current_proxy = self.proxy_manager.get_next_proxy()
            
            if self.current_proxy:
                proxy_url = self.current_proxy.http
                if '://' in proxy_url:
                    proxy_url = proxy_url.split('://', 1)[1]
                browser_args.append(f'--proxy-server={proxy_url}')
                print(f"🌐 Using proxy: {proxy_url[:50]}...")
            
            # Create browser with nodriver
            self.browser = await uc.start(
                headless=False,  # Set to True for headless mode
                args=browser_args,
                user_data_dir=None  # Use temporary profile
            )
            
            # Get the main page
            pages = await self.browser.pages
            if pages:
                self.page = pages[0]
            else:
                self.page = await self.browser.get_page('about:blank')
            
            # Apply advanced stealth techniques
            await self.fingerprint_manager.apply_stealth_to_page(self.page)
            
            # Set viewport
            await self.page.set_viewport_size(
                fingerprint["viewport"]["width"], 
                fingerprint["viewport"]["height"]
            )
            
            print(f"✅ Browser created successfully with fingerprint")
            return True
            
        except Exception as e:
            logging.error(f"Error creating browser: {e}")
            print(f"❌ Failed to create browser: {e}")
            return False
    
    async def navigate_with_retries(self, url: str, max_retries: int = 3) -> bool:
        """Navigate to URL with retries and anti-detection"""
        for attempt in range(max_retries):
            try:
                print(f"🌐 Navigating to: {url} (Attempt {attempt + 1})")
                
                # Pre-navigation delay
                delay = random.uniform(self.adaptive_delays['min'], self.adaptive_delays['max'])
                print(f"⏳ Pre-navigation delay: {delay:.1f}s")
                await asyncio.sleep(delay)
                
                # Navigate to page
                response = await self.page.goto(url, timeout=30000)
                
                if response and response.status < 400:
                    print(f"✅ Successfully navigated to page (Status: {response.status})")
                    
                    # Check for Cloudflare or other challenges
                    await self.captcha_solver.solve_cloudflare_challenge(self.page)
                    
                    # Detect and handle CAPTCHAs
                    captcha_type = await self.captcha_solver.detect_captcha(self.page)
                    if captcha_type:
                        print(f"🔍 CAPTCHA detected: {captcha_type}")
                        # Wait for manual solving or implement automated solving
                        await asyncio.sleep(random.uniform(10, 20))
                    
                    # Simulate human behavior
                    await self.human_behavior.simulate_reading_time(500)
                    
                    # Random scroll behavior
                    if random.random() < 0.7:  # 70% chance to scroll
                        await self.human_behavior.simulate_scroll_behavior(self.page)
                    
                    self.request_count += 1
                    self.success_count += 1
                    self.request_timestamps.append(time.time())
                    self.consecutive_failures = 0
                    
                    return True
                else:
                    print(f"⚠️ Received status code: {response.status if response else 'No response'}")
                    
            except Exception as e:
                logging.error(f"Navigation attempt {attempt + 1} failed: {e}")
                print(f"❌ Navigation attempt {attempt + 1} failed: {e}")
                
                self.failed_requests += 1
                self.consecutive_failures += 1
                
                if attempt < max_retries - 1:
                    # Exponential backoff with jitter
                    retry_delay = (2 ** attempt) * random.uniform(1, 3)
                    print(f"⏳ Retrying in {retry_delay:.1f}s...")
                    await asyncio.sleep(retry_delay)
                    
                    # Consider switching proxy on failure
                    if self.consecutive_failures >= 2 and self.proxy_manager.proxies:
                        print("🔄 Switching proxy due to failures...")
                        await self.switch_proxy()
        
        print(f"❌ Failed to navigate after {max_retries} attempts")
        return False
    
    async def switch_proxy(self):
        """Switch to a different proxy"""
        try:
            if self.current_proxy:
                self.current_proxy.consecutive_failures += 1
                self.current_proxy.health_score = max(0.0, self.current_proxy.health_score - 0.3)
            
            self.current_proxy = self.proxy_manager.get_next_proxy()
            
            if self.current_proxy:
                print(f"🔄 Switched to new proxy: {self.current_proxy.http[:50]}...")
                # Restart browser with new proxy
                await self.close_browser()
                await asyncio.sleep(random.uniform(2, 5))
                await self.create_browser()
            
        except Exception as e:
            logging.error(f"Error switching proxy: {e}")
    
    async def close_browser(self):
        """Close browser and cleanup"""
        try:
            if self.browser:
                await self.browser.stop()
                self.browser = None
                self.page = None
                print("🧹 Browser closed successfully")
        except Exception as e:
            logging.error(f"Error closing browser: {e}")
    
    def should_restart_session(self) -> bool:
        """Determine if session should be restarted"""
        current_time = time.time()
        session_duration = current_time - self.session_start_time
        
        # Calculate success rate
        if self.request_count > 0:
            self.success_rate = self.success_count / self.request_count
        
        # Restart conditions
        restart_reasons = []
        
        if session_duration > 3600:  # 1 hour
            restart_reasons.append("Session duration exceeded 1 hour")
        
        if self.consecutive_failures >= self.max_consecutive_failures:
            restart_reasons.append(f"Too many consecutive failures: {self.consecutive_failures}")
        
        if self.success_rate < 0.6 and self.request_count > 10:
            restart_reasons.append(f"Low success rate: {self.success_rate:.2%}")
        
        if len(self.detection_events) > 5:
            recent_detections = [e for e in self.detection_events if current_time - e < 1800]  # 30 min
            if len(recent_detections) > 3:
                restart_reasons.append("High detection rate")
        
        if restart_reasons:
            print(f"🔄 Session restart needed: {'; '.join(restart_reasons)}")
            return True
        
        return False
    
    async def reset_session(self) -> bool:
        """Reset the entire session"""
        try:
            print(f"🔄 Resetting session {self.session_id}...")
            
            # Close current browser
            await self.close_browser()
            
            # Reset session variables
            self.session_id = self.generate_session_id()
            self.session_start_time = time.time()
            self.request_count = 0
            self.success_count = 0
            self.failed_requests = 0
            self.consecutive_failures = 0
            self.request_timestamps = []
            self.detection_events = []
            
            # Reset adaptive delays
            self.adaptive_delays = {'min': 3, 'max': 8}
            
            # Switch proxy
            if self.proxy_manager.proxies:
                self.current_proxy = self.proxy_manager.get_next_proxy()
            
            # Extended delay before restart
            delay = random.uniform(10, 30)
            print(f"⏳ Extended session reset delay: {delay:.1f}s")
            await asyncio.sleep(delay)
            
            # Create new browser
            success = await self.create_browser()
            
            if success:
                print(f"✅ Session reset successful. New session: {self.session_id}")
            else:
                print("❌ Session reset failed")
            
            return success
            
        except Exception as e:
            logging.error(f"Error resetting session: {e}")
            print(f"❌ Error resetting session: {e}")
            return False
    
    def check_and_rotate_json_file(self):
        """Check current JSON file size and rotate if needed"""
        try:
            current_size = self.get_file_size_mb(self.current_json_file)
            print(f"📊 Current JSON file size: {current_size:.2f} MB")
            
            if current_size >= self.max_file_size_mb:
                print(f"🚨 File size limit reached ({self.max_file_size_mb} MB). Creating new file...")
                self.current_json_file_index += 1
                self.current_json_file = f"scraped_products_{self.current_json_file_index}.json"
                print(f"🔄 Switched to new JSON file: {self.current_json_file}")
                logging.info(f"Switched to new JSON file: {self.current_json_file}")
                return True
        except Exception as e:
            logging.error(f"Error rotating JSON file: {e}")
        return False
    
    def get_file_size_mb(self, filepath: str) -> float:
        """Get file size in MB"""
        try:
            if os.path.exists(filepath):
                size_bytes = os.path.getsize(filepath)
                return size_bytes / (1024 * 1024)
            return 0
        except Exception as e:
            logging.error(f"Error getting file size: {e}")
            return 0
    
    def json_data_structure(self) -> Dict:
        """Create the base JSON data structure"""
        return {
            "scraping_info": {
                "timestamp": datetime.now().isoformat(),
                "session_id": self.session_id,
                "scraper_version": "2.0.0"
            },
            "product": [{
                "id": "",
                "url": "",
                "company_name": "",
                "part_number": "",
                "product_name": "",
                "product_description": "",
                "image_links": [],
                "stock_info": {},
                "pricing_tiers": [],
                "shipper_details": {},
                "technical_specifications": {},
                "other_options": {},
                "country_of_origin": ""
            }]
        }
    
    def load_csv_data(self, csv_path: str) -> List[Tuple]:
        """Load products data from CSV file"""
        try:
            if not os.path.exists(csv_path):
                logging.error(f"CSV file not found: {csv_path}")
                return []
            
            df = pd.read_csv(csv_path)
            
            print(f"CSV columns found: {df.columns.tolist()}")
            print(f"Total rows in CSV: {len(df)}")
            
            # Check required columns
            required_columns = ['product_url']
            if not all(col in df.columns for col in required_columns):
                logging.error(f"Required columns {required_columns} not found in CSV")
                return []
            
            # Add missing columns
            if 'id' not in df.columns:
                df['id'] = range(1, len(df) + 1)
            if 'company_name' not in df.columns:
                df['company_name'] = 'Unknown'
            
            # Filter valid URLs
            df = df.dropna(subset=['product_url'])
            df = df[df['product_url'].str.strip() != '']
            
            print(f"Rows with valid product_url: {len(df)}")
            
            # Get already scraped products
            all_scraped_ids = self.get_all_scraped_product_ids()
            print(f"Already scraped products: {len(all_scraped_ids)}")
            
            # Filter out already scraped
            df_filtered = df[~df['id'].astype(str).isin(all_scraped_ids)]
            print(f"Products remaining to scrape: {len(df_filtered)}")
            
            if len(df_filtered) == 0:
                print("🎉 All products have been scraped!")
                return []
            
            # Convert to list of tuples
            products = []
            for _, row in df_filtered.iterrows():
                products.append((row['id'], row['product_url'], row.get('company_name', 'Unknown')))
            
            return products
            
        except Exception as e:
            logging.error(f"Error loading CSV data: {e}")
            return []
    
    def get_all_scraped_product_ids(self) -> set:
        """Get all scraped product IDs from all JSON files"""
        all_scraped_ids = set()
        
        try:
            i = 1
            while True:
                json_file = f"scraped_products_{i}.json"
                if not os.path.exists(json_file):
                    break
                
                scraped_ids = self.get_scraped_product_ids(json_file)
                all_scraped_ids.update(scraped_ids)
                i += 1
        except Exception as e:
            logging.error(f"Error getting all scraped product IDs: {e}")
        
        return all_scraped_ids
    
    def get_scraped_product_ids(self, json_file: str) -> set:
        """Get list of already scraped product IDs from JSON file"""
        try:
            if not os.path.exists(json_file):
                return set()
            
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            scraped_ids = set()
            for item in data:
                if 'product' in item and len(item['product']) > 0:
                    product_id = item['product'][0].get('id', '')
                    if product_id:
                        scraped_ids.add(str(product_id))
            
            return scraped_ids
        except Exception as e:
            logging.error(f"Error reading scraped product IDs from {json_file}: {e}")
            return set()
    
    def save_product_to_json(self, product_data: Dict, output_file: str = None):
        """Save single product data to JSON file with automatic file rotation"""
        if output_file is None:
            output_file = self.current_json_file
        
        try:
            # Check if we need to rotate the file before saving
            self.check_and_rotate_json_file()
            
            # Use the current file (might have been updated by rotation)
            output_file = self.current_json_file
            
            # Check if file exists and load existing data
            existing_data = []
            if os.path.exists(output_file):
                try:
                    with open(output_file, 'r', encoding='utf-8') as f:
                        existing_data = json.load(f)
                except json.JSONDecodeError:
                    logging.warning(f"Could not decode existing JSON file {output_file}, starting fresh")
                    existing_data = []
            
            # Append new product data
            existing_data.append(product_data)
            
            # Save back to file
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(existing_data, f, indent=2, ensure_ascii=False)
            
            logging.info(f"Product data saved to {output_file}")
            print(f"💾 Product data saved to {output_file}")
            
        except Exception as e:
            logging.error(f"Error saving product to JSON: {e}")
            print(f"❌ Error saving product: {e}")
    
    def save_failed_product(self, product_id: str, url: str, error_msg: str, output_file: str = "failed_products.json"):
        """Save failed product information to JSON file"""
        try:
            failed_data = {
                "product_id": str(product_id),
                "url": url,
                "error": error_msg,
                "timestamp": datetime.now().isoformat(),
                "session_id": self.session_id
            }
            
            # Load existing failed products
            existing_failed = []
            if os.path.exists(output_file):
                try:
                    with open(output_file, 'r', encoding='utf-8') as f:
                        existing_failed = json.load(f)
                except json.JSONDecodeError:
                    existing_failed = []
            
            # Append new failure
            existing_failed.append(failed_data)
            
            # Save back to file
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(existing_failed, f, indent=2, ensure_ascii=False)
            
            logging.info(f"Failed product saved: {product_id}")
            print(f"💾 Failed product logged: {product_id}")
            
        except Exception as e:
            logging.error(f"Error saving failed product: {e}")
    
    async def extract_clean_text(self, element) -> str:
        """Extract clean text from an element handling aria-hidden spans"""
        try:
            if not element:
                return ""
            
            # Check for aria-label first
            aria_label = await element.get_attribute('aria-label')
            if aria_label:
                if "Tooltip:" in aria_label:
                    return aria_label.split("Tooltip:")[0].strip()
                return aria_label.strip()
            
            # Hide aria-hidden elements temporarily
            await self.page.evaluate("""
                (element) => {
                    const ariaHiddenElements = element.querySelectorAll('[aria-hidden="true"]');
                    ariaHiddenElements.forEach(el => el.style.display = 'none');
                }
            """, element)
            
            text = await element.inner_text()
            
            # Restore aria-hidden elements
            await self.page.evaluate("""
                (element) => {
                    const ariaHiddenElements = element.querySelectorAll('[aria-hidden="true"]');
                    ariaHiddenElements.forEach(el => el.style.display = '');
                }
            """, element)
            
            return text.strip() if text else ""
            
        except Exception as e:
            logging.error(f"Error extracting clean text: {e}")
            try:
                return await element.inner_text() if element else ""
            except:
                return ""

    async def wait_for_element(self, selector: str, timeout: int = 10000) -> Optional[object]:
        """Wait for element with timeout"""
        try:
            element = await self.page.wait_for_selector(selector, timeout=timeout)
            return element
        except Exception as e:
            logging.debug(f"Element not found: {selector} - {e}")
            return None

    async def extract_breadcrumb_info(self) -> Dict[str, str]:
        """Extract breadcrumb/location information"""
        breadcrumb_info = {
            'breadcrumb_text': '',
            'category_path': '',
            'location': ''
        }
        
        try:
            # Common breadcrumb selectors
            breadcrumb_selectors = [
                'nav[aria-label="breadcrumb"]',
                '.breadcrumb',
                '.breadcrumbs',
                '[data-testid="breadcrumb"]',
                '.navigation-path'
            ]
            
            for selector in breadcrumb_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    breadcrumb_text = await self.extract_clean_text(element)
                    if breadcrumb_text:
                        breadcrumb_info['breadcrumb_text'] = breadcrumb_text
                        breadcrumb_info['category_path'] = breadcrumb_text
                        print(f"📍 Breadcrumb found: {breadcrumb_text[:100]}...")
                        break
            
            # Try to extract specific location info
            location_selectors = [
                '[data-testid="location"]',
                '.location',
                '.origin',
                '.country-origin'
            ]
            
            for selector in location_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    location_text = await self.extract_clean_text(element)
                    if location_text:
                        breadcrumb_info['location'] = location_text
                        break
                        
        except Exception as e:
            logging.error(f"Error extracting breadcrumb info: {e}")
        
        return breadcrumb_info

    async def extract_company_name(self) -> str:
        """Extract company/manufacturer name"""
        try:
            company_selectors = [
                '[data-testid="company-name"]',
                '.company-name',
                '.manufacturer',
                '.brand',
                '.supplier',
                'h1 .company',
                '.product-brand'
            ]
            
            for selector in company_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    company_name = await self.extract_clean_text(element)
                    if company_name and len(company_name) > 2:
                        print(f"🏢 Company found: {company_name}")
                        return company_name
            
            # Fallback: try to extract from URL or page title
            current_url = self.page.url
            if current_url:
                # Extract potential company name from URL path
                from urllib.parse import urlparse
                parsed_url = urlparse(current_url)
                path_parts = [part for part in parsed_url.path.split('/') if part]
                if path_parts:
                    potential_company = path_parts[0].replace('-', ' ').title()
                    if len(potential_company) > 2:
                        print(f"🏢 Company from URL: {potential_company}")
                        return potential_company
                        
        except Exception as e:
            logging.error(f"Error extracting company name: {e}")
        
        return "Unknown"

    async def extract_part_number(self) -> str:
        """Extract product part number"""
        try:
            part_number_selectors = [
                '[data-testid="part-number"]',
                '.part-number',
                '.product-code',
                '.sku',
                '.model-number',
                '[class*="part"]',
                '[class*="sku"]'
            ]
            
            for selector in part_number_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    part_number = await self.extract_clean_text(element)
                    if part_number and len(part_number) > 2:
                        print(f"🔢 Part number found: {part_number}")
                        return part_number
            
            # Try to extract from meta tags
            meta_selectors = [
                'meta[name="product:retailer_item_id"]',
                'meta[property="product:retailer_item_id"]',
                'meta[name="product:sku"]'
            ]
            
            for selector in meta_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    content = await element.get_attribute('content')
                    if content:
                        print(f"🔢 Part number from meta: {content}")
                        return content
                        
        except Exception as e:
            logging.error(f"Error extracting part number: {e}")
        
        return ""

    async def extract_product_name(self) -> str:
        """Extract product name/title"""
        try:
            name_selectors = [
                'h1',
                '[data-testid="product-name"]',
                '.product-name',
                '.product-title',
                '.title',
                'h1.name',
                '.product-header h1'
            ]
            
            for selector in name_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    product_name = await self.extract_clean_text(element)
                    if product_name and len(product_name) > 5:
                        print(f"📦 Product name found: {product_name[:100]}...")
                        return product_name
            
            # Fallback to page title
            title = await self.page.title()
            if title and len(title) > 5:
                print(f"📦 Product name from title: {title[:100]}...")
                return title
                
        except Exception as e:
            logging.error(f"Error extracting product name: {e}")
        
        return ""

    async def extract_product_description(self) -> str:
        """Extract product description"""
        try:
            description_selectors = [
                '[data-testid="product-description"]',
                '.product-description',
                '.description',
                '.product-details',
                '.overview',
                '.product-summary',
                '.content .description'
            ]
            
            for selector in description_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    description = await self.extract_clean_text(element)
                    if description and len(description) > 20:
                        print(f"📝 Description found: {len(description)} characters")
                        return description[:1000] + "..." if len(description) > 1000 else description
            
            # Try meta description
            meta_desc = await self.page.query_selector('meta[name="description"]')
            if meta_desc:
                content = await meta_desc.get_attribute('content')
                if content and len(content) > 20:
                    print(f"📝 Description from meta: {len(content)} characters")
                    return content
                    
        except Exception as e:
            logging.error(f"Error extracting product description: {e}")
        
        return ""

    async def extract_images_urls(self) -> List[str]:
        """Extract product image URLs"""
        image_urls = []
        
        try:
            # Simulate human behavior before extracting images
            await self.human_behavior.simulate_reading_time(200)
            
            image_selectors = [
                '.product-images img',
                '.gallery img',
                '.product-gallery img',
                '[data-testid="product-image"]',
                '.image-gallery img',
                '.product-photo img'
            ]
            
            for selector in image_selectors:
                elements = await self.page.query_selector_all(selector)
                for element in elements:
                    src = await element.get_attribute('src')
                    data_src = await element.get_attribute('data-src')
                    
                    # Use data-src if available (lazy loading)
                    image_url = data_src or src
                    
                    if image_url:
                        # Convert relative URLs to absolute
                        if image_url.startswith('//'):
                            image_url = 'https:' + image_url
                        elif image_url.startswith('/'):
                            base_url = f"{self.page.url.split('/')[0]}//{self.page.url.split('/')[2]}"
                            image_url = base_url + image_url
                        
                        if image_url not in image_urls and image_url.startswith('http'):
                            image_urls.append(image_url)
                
                if image_urls:  # If we found images with this selector, break
                    break
            
            print(f"🖼️ Found {len(image_urls)} product images")
            return image_urls[:10]  # Limit to 10 images
            
        except Exception as e:
            logging.error(f"Error extracting image URLs: {e}")
        
        return image_urls

    async def check_stock_availability(self) -> bool:
        """Check if product is in stock"""
        try:
            # Stock indicators
            in_stock_indicators = [
                'in stock',
                'available',
                'in-stock',
                'ships today',
                'ready to ship',
                'qty available'
            ]
            
            out_of_stock_indicators = [
                'out of stock',
                'not available',
                'discontinued',
                'no stock',
                'unavailable',
                'sold out'
            ]
            
            # Check various stock-related selectors
            stock_selectors = [
                '[data-testid="stock-status"]',
                '.stock-status',
                '.availability',
                '.product-availability',
                '.stock-info',
                '.inventory-status'
            ]
            
            for selector in stock_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    stock_text = (await self.extract_clean_text(element)).lower()
                    
                    # Check for out of stock indicators first
                    for indicator in out_of_stock_indicators:
                        if indicator in stock_text:
                            print(f"❌ Out of stock detected: {stock_text}")
                            return False
                    
                    # Check for in stock indicators
                    for indicator in in_stock_indicators:
                        if indicator in stock_text:
                            print(f"✅ In stock detected: {stock_text}")
                            return True
            
            # Check for quantity input field (often indicates availability)
            qty_input = await self.page.query_selector('input[name*="qty"], input[name*="quantity"], .quantity-input')
            if qty_input:
                disabled = await qty_input.get_attribute('disabled')
                if not disabled:
                    print("✅ Quantity input available - assuming in stock")
                    return True
            
            # Check for add to cart button
            add_to_cart_selectors = [
                'button[data-testid*="add-to-cart"]',
                '.add-to-cart',
                'button[name*="add"]',
                '.buy-button'
            ]
            
            for selector in add_to_cart_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    disabled = await element.get_attribute('disabled')
                    button_text = (await self.extract_clean_text(element)).lower()
                    
                    if not disabled and 'add' in button_text:
                        print(f"✅ Active add to cart button found: {button_text}")
                        return True
            
            # Default assumption if no clear indicators
            print("⚠️ Stock status unclear - assuming available")
            return True
            
        except Exception as e:
            logging.error(f"Error checking stock availability: {e}")
            return True  # Default to available on error

    async def extract_pricing_info(self) -> Dict:
        """Extract pricing information"""
        pricing_info = {
            'price_at_min_qty': '',
            'currency': 'USD',
            'pricing_tiers': []
        }
        
        try:
            # Price selectors
            price_selectors = [
                '[data-testid="price"]',
                '.price',
                '.product-price',
                '.current-price',
                '.unit-price',
                '.price-current'
            ]
            
            for selector in price_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    price_text = await self.extract_clean_text(element)
                    if price_text and any(char.isdigit() for char in price_text):
                        pricing_info['price_at_min_qty'] = price_text
                        print(f"💰 Price found: {price_text}")
                        break
            
            # Extract pricing tiers/quantity breaks
            tier_selectors = [
                '.pricing-tiers tr',
                '.quantity-breaks tr',
                '.price-breaks tr',
                '.tier-pricing tr'
            ]
            
            for selector in tier_selectors:
                elements = await self.page.query_selector_all(selector)
                for element in elements:
                    tier_text = await self.extract_clean_text(element)
                    if tier_text and any(char.isdigit() for char in tier_text):
                        pricing_info['pricing_tiers'].append({
                            'tier_info': tier_text
                        })
                
                if pricing_info['pricing_tiers']:
                    break
            
            print(f"💰 Found {len(pricing_info['pricing_tiers'])} pricing tiers")
            
        except Exception as e:
            logging.error(f"Error extracting pricing info: {e}")
        
        return pricing_info

    async def extract_stock_quantity(self) -> str:
        """Extract total stock quantity"""
        try:
            stock_qty_selectors = [
                '[data-testid="stock-quantity"]',
                '.stock-quantity',
                '.qty-available',
                '.inventory-count',
                '.available-qty'
            ]
            
            for selector in stock_qty_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    qty_text = await self.extract_clean_text(element)
                    if qty_text and any(char.isdigit() for char in qty_text):
                        print(f"📦 Stock quantity found: {qty_text}")
                        return qty_text
            
        except Exception as e:
            logging.error(f"Error extracting stock quantity: {e}")
        
        return ""

    async def extract_shipper_details(self) -> Dict:
        """Extract shipping/shipper information"""
        shipper_info = {
            'shipping_info': '',
            'delivery_time': '',
            'shipping_cost': '',
            'shipper_name': ''
        }
        
        try:
            # Shipping info selectors
            shipping_selectors = [
                '[data-testid="shipping-info"]',
                '.shipping-info',
                '.delivery-info',
                '.shipping-details',
                '.fulfillment-info'
            ]
            
            for selector in shipping_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    shipping_text = await self.extract_clean_text(element)
                    if shipping_text:
                        shipper_info['shipping_info'] = shipping_text
                        print(f"🚚 Shipping info found: {shipping_text[:100]}...")
                        break
            
            # Delivery time
            delivery_selectors = [
                '.delivery-time',
                '.shipping-time',
                '.lead-time',
                '[data-testid="delivery-time"]'
            ]
            
            for selector in delivery_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    delivery_text = await self.extract_clean_text(element)
                    if delivery_text:
                        shipper_info['delivery_time'] = delivery_text
                        break
            
        except Exception as e:
            logging.error(f"Error extracting shipper details: {e}")
        
        return shipper_info

    async def extract_country_of_origin(self) -> str:
        """Extract country of origin"""
        try:
            origin_selectors = [
                '[data-testid="country-origin"]',
                '.country-origin',
                '.origin-country',
                '.made-in',
                '.country-of-origin'
            ]
            
            for selector in origin_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    origin_text = await self.extract_clean_text(element)
                    if origin_text and len(origin_text) > 2:
                        print(f"🌍 Country of origin found: {origin_text}")
                        return origin_text
            
        except Exception as e:
            logging.error(f"Error extracting country of origin: {e}")
        
        return ""

    async def extract_technical_specifications(self) -> Dict:
        """Extract technical specifications"""
        specs = {}
        
        try:
            # Specifications table selectors
            spec_selectors = [
                '.specifications table tr',
                '.specs table tr',
                '.technical-specs tr',
                '.product-specs tr',
                '[data-testid="specifications"] tr'
            ]
            
            for selector in spec_selectors:
                elements = await self.page.query_selector_all(selector)
                for element in elements:
                    cells = await element.query_selector_all('td, th')
                    if len(cells) >= 2:
                        key_elem = cells[0]
                        value_elem = cells[1]
                        
                        key = await self.extract_clean_text(key_elem)
                        value = await self.extract_clean_text(value_elem)
                        
                        if key and value and len(key.strip()) > 0:
                            specs[key.strip()] = value.strip()
                
                if specs:  # If we found specs with this selector, break
                    break
            
            # Also try definition lists
            if not specs:
                dl_elements = await self.page.query_selector_all('.specifications dl, .specs dl')
                for dl in dl_elements:
                    dt_elements = await dl.query_selector_all('dt')
                    dd_elements = await dl.query_selector_all('dd')
                    
                    for i, dt in enumerate(dt_elements):
                        if i < len(dd_elements):
                            key = await self.extract_clean_text(dt)
                            value = await self.extract_clean_text(dd_elements[i])
                            
                            if key and value:
                                specs[key.strip()] = value.strip()
            
            print(f"🔧 Found {len(specs)} technical specifications")
            
        except Exception as e:
            logging.error(f"Error extracting technical specifications: {e}")
        
        return specs

    async def extract_no_stock_data(self) -> Dict:
        """Extract data for out-of-stock products"""
        no_stock_data = {
            'stock_info': {'status': 'Out of Stock'},
            'pricing_tiers': [],
            'other_options': {},
            'shipper_details': {}
        }
        
        try:
            # Still try to get pricing info even if out of stock
            pricing_info = await self.extract_pricing_info()
            no_stock_data['pricing_tiers'] = pricing_info['pricing_tiers']
            
            # Get shipper details
            no_stock_data['shipper_details'] = await self.extract_shipper_details()
            
            # Look for alternative options or notifications
            alt_selectors = [
                '.alternatives',
                '.similar-products',
                '.recommendations',
                '.notify-when-available'
            ]
            
            for selector in alt_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    alt_text = await self.extract_clean_text(element)
                    if alt_text:
                        no_stock_data['other_options']['alternatives'] = alt_text
                        break
            
        except Exception as e:
            logging.error(f"Error extracting no-stock data: {e}")
        
        return no_stock_data

    async def scrape_product_data(self, item_data: Tuple) -> None:
        """Main product scraping method with anti-detection"""
        product_id = None
        url = None
        
        try:
            product_id, url, company_name = item_data
            print(f"🚀 Starting scrape for Product ID: {product_id}")
            print(f"🌐 URL: {url}")
            print(f"🏢 Company: {company_name}")
            print(f"🆔 Session: {self.session_id}")
            
            # Navigate with retries and anti-detection
            if not await self.navigate_with_retries(url):
                raise Exception("Failed to navigate to product page")
            
            # Initialize product data structure
            product_data = self.json_data_structure()
            
            # Basic product information
            product_data['product'][0]['id'] = str(product_id)
            product_data['product'][0]['url'] = url
            
            # Human-like behavior: simulate reading the page
            await self.human_behavior.simulate_reading_time(500)
            
            # Extract breadcrumb/location information
            try:
                breadcrumb_info = await self.extract_breadcrumb_info()
                product_data['product'][0]['breadcrumb'] = breadcrumb_info
                print("✅ Breadcrumb information extracted")
            except Exception as e:
                logging.error(f"Error extracting breadcrumb: {e}")
                print("⚠️ Could not extract breadcrumb information")
            
            # Extract company name
            try:
                extracted_company = await self.extract_company_name()
                product_data['product'][0]['company_name'] = extracted_company or company_name
                print("✅ Company name extracted")
            except Exception as e:
                logging.error(f"Error extracting company name: {e}")
                product_data['product'][0]['company_name'] = company_name
                print("⚠️ Using CSV company name")
            
            # Extract part number
            try:
                part_number = await self.extract_part_number()
                product_data['product'][0]['part_number'] = part_number
                print("✅ Part number extracted")
            except Exception as e:
                logging.error(f"Error extracting part number: {e}")
                print("⚠️ Could not extract part number")
            
            # Extract product name
            try:
                product_name = await self.extract_product_name()
                product_data['product'][0]['product_name'] = product_name
                print("✅ Product name extracted")
            except Exception as e:
                logging.error(f"Error extracting product name: {e}")
                print("⚠️ Could not extract product name")
            
            # Extract product description
            try:
                description = await self.extract_product_description()
                product_data['product'][0]['product_description'] = description
                print("✅ Product description extracted")
            except Exception as e:
                logging.error(f"Error extracting description: {e}")
                print("⚠️ Could not extract product description")
            
            # Extract product images with human behavior
            try:
                image_links = await self.extract_images_urls()
                product_data['product'][0]['image_links'] = image_links
                print("✅ Product images extracted")
            except Exception as e:
                logging.error(f"Error extracting images: {e}")
                print("⚠️ Could not extract product images")
            
            # Human-like behavior: scroll and look around
            if random.choice([True, False]):
                await self.human_behavior.simulate_scroll_behavior(self.page)
            
            # Check stock availability
            has_stock = await self.check_stock_availability()
            
            if has_stock:
                print("✅ Product is in stock - extracting full details")
                
                # Extract pricing information
                try:
                    pricing_info = await self.extract_pricing_info()
                    product_data['product'][0]['price_at_min_qty'] = pricing_info['price_at_min_qty']
                    product_data['product'][0]['pricing_tiers'] = pricing_info['pricing_tiers']
                    print("✅ Pricing information extracted")
                except Exception as e:
                    logging.error(f"Error extracting pricing: {e}")
                    print("⚠️ Could not extract pricing information")
                
                # Extract stock quantity
                try:
                    stock_qty = await self.extract_stock_quantity()
                    product_data['product'][0]['stock_info'] = {'total_stock': stock_qty}
                    print("✅ Stock quantity extracted")
                except Exception as e:
                    logging.error(f"Error extracting stock quantity: {e}")
                    print("⚠️ Could not extract stock quantity")
                
                # Extract shipper details
                try:
                    shipper_details = await self.extract_shipper_details()
                    product_data['product'][0]['shipper_details'] = shipper_details
                    print("✅ Shipper details extracted")
                except Exception as e:
                    logging.error(f"Error extracting shipper details: {e}")
                    print("⚠️ Could not extract shipper details")
                
                # Extract country of origin
                try:
                    country_origin = await self.extract_country_of_origin()
                    product_data['product'][0]['country_of_origin'] = country_origin
                    print("✅ Country of origin extracted")
                except Exception as e:
                    logging.error(f"Error extracting country of origin: {e}")
                    print("⚠️ Could not extract country of origin")
                
                # Extract technical specifications
                try:
                    tech_specs = await self.extract_technical_specifications()
                    product_data['product'][0]['technical_specifications'] = tech_specs
                    print("✅ Technical specifications extracted")
                except Exception as e:
                    logging.error(f"Error extracting technical specs: {e}")
                    print("⚠️ Could not extract technical specifications")
                
            else:
                print("❌ Product is out of stock - extracting limited details")
                
                # Extract limited data for out-of-stock products
                no_stock_info = await self.extract_no_stock_data()
                product_data['product'][0]['stock_info'] = no_stock_info['stock_info']
                product_data['product'][0]['pricing_tiers'] = no_stock_info['pricing_tiers']
                product_data['product'][0]['other_options'] = no_stock_info['other_options']
                product_data['product'][0]['shipper_details'] = no_stock_info['shipper_details']
            
            # Save product data to JSON
            self.save_product_to_json(product_data)
            
            print(f"✅ Successfully scraped and saved product ID {product_id}")
            
        except Exception as e:
            error_msg = str(e)
            logging.error(f"Error scraping product {product_id}: {error_msg}")
            print(f"❌ Error scraping product {product_id}: {error_msg}")
            self.save_failed_product(product_id or "unknown", url or "unknown", error_msg)
        
        finally:
            # Human-like delay between products
            delay = random.uniform(self.adaptive_delays['min'], self.adaptive_delays['max'])
            print(f"⏳ Post-scrape delay: {delay:.1f}s")
            await asyncio.sleep(delay)
    
    async def run_sequential_scraping(self, csv_path: str):
        """Run sequential scraping with advanced anti-detection"""
        try:
            # Load products from CSV
            products = self.load_csv_data(csv_path)
            
            if not products:
                print("No products to scrape. Exiting.")
                return
            
            print(f"Starting sequential scraping of {len(products)} products...")
            
            # Initialize browser with anti-detection
            if not await self.create_browser():
                print("Failed to create initial browser. Exiting.")
                return
            
            successful_scrapes = 0
            failed_scrapes = 0
            
            for i, product in enumerate(products, 1):
                try:
                    product_id, url, company_name = product
                    
                    print(f"\n{'='*60}")
                    print(f"Processing {i}/{len(products)}: Product ID {product_id}")
                    print(f"URL: {url}")
                    print(f"Company: {company_name}")
                    print(f"Session: {self.session_id}")
                    print(f"Success Rate: {self.success_rate:.2%}")
                    print(f"{'='*60}")
                    
                    # Check if session needs restart before processing
                    if self.should_restart_session():
                        print("🔄 Session restart required...")
                        if not await self.reset_session():
                            print("❌ Failed to reset session, continuing with current...")
                    
                    # Scrape the product
                    start_time = time.time()
                    await self.scrape_product_data(product)
                    scrape_time = time.time() - start_time
                    
                    successful_scrapes += 1
                    print(f"✅ Product {product_id} completed in {scrape_time:.1f}s")
                    
                    # Adaptive delay between products
                    if i < len(products):  # Don't delay after last product
                        delay_time = random.uniform(5, 15)
                        if self.success_rate < 0.8:
                            delay_time *= 1.5
                        print(f"⏳ Waiting {delay_time:.1f}s before next product...")
                        await asyncio.sleep(delay_time)
                    
                except KeyboardInterrupt:
                    print("\n⚠️ Scraping interrupted by user")
                    break
                except Exception as e:
                    failed_scrapes += 1
                    logging.error(f"Error processing product {product_id}: {e}")
                    print(f"❌ Failed to process product {product_id}: {e}")
                    
                    # Save failure and continue
                    try:
                        self.save_failed_product(product_id, url, str(e))
                    except:
                        pass
                    
                    # Extended delay on failure
                    if i < len(products):
                        delay_time = random.uniform(10, 20)
                        print(f"⏳ Extended wait {delay_time:.1f}s after failure...")
                        await asyncio.sleep(delay_time)
            
            # Final statistics
            print(f"\n{'='*60}")
            print(f"🎯 SCRAPING COMPLETED")
            print(f"Total Products Processed: {len(products)}")
            print(f"Successful: {successful_scrapes}")
            print(f"Failed: {failed_scrapes}")
            if successful_scrapes + failed_scrapes > 0:
                print(f"Final Success Rate: {successful_scrapes/(successful_scrapes+failed_scrapes)*100:.1f}%")
            print(f"Session ID: {self.session_id}")
            print(f"{'='*60}")
            
        except Exception as e:
            logging.error(f"Error in sequential scraping: {e}")
            print(f"❌ Critical error in scraping process: {e}")
        
        finally:
            # Clean up
            await self.close_browser()
            print("🧹 Browser cleanup completed")

    async def run_concurrent_scraping(self, csv_path: str, max_concurrent: int = 2):
        """Run concurrent scraping with multiple browser instances"""
        try:
            # Load products from CSV
            products = self.load_csv_data(csv_path)
            
            if not products:
                print("No products to scrape. Exiting.")
                return
            
            print(f"Starting concurrent scraping of {len(products)} products with {max_concurrent} concurrent sessions...")
            
            # Create semaphore to limit concurrent operations
            semaphore = asyncio.Semaphore(max_concurrent)
            
            # Statistics tracking
            results = {'successful': 0, 'failed': 0}
            results_lock = asyncio.Lock()
            
            async def scrape_single_product(product_data):
                """Scrape a single product with its own browser instance"""
                async with semaphore:
                    # Create individual scraper instance for this product
                    worker_scraper = AdvancedScraper(
                        proxy_list=self.proxy_manager.proxies,
                        captcha_api_key=self.captcha_solver.api_key
                    )
                    
                    try:
                        product_id, url, company_name = product_data
                        
                        print(f"🧵 Worker starting for Product ID {product_id}")
                        
                        # Create browser for this worker
                        if not await worker_scraper.create_browser():
                            print(f"❌ Worker failed to create browser for Product {product_id}")
                            async with results_lock:
                                results['failed'] += 1
                            return
                        
                        # Scrape the product
                        start_time = time.time()
                        await worker_scraper.scrape_product_data(product_data)
                        scrape_time = time.time() - start_time
                        
                        async with results_lock:
                            results['successful'] += 1
                        
                        print(f"✅ Worker completed Product {product_id} in {scrape_time:.1f}s")
                        
                        # Random delay between requests per worker
                        await asyncio.sleep(random.uniform(3, 8))
                        
                    except Exception as e:
                        async with results_lock:
                            results['failed'] += 1
                        logging.error(f"Worker error for Product {product_id}: {e}")
                        print(f"❌ Worker failed for Product {product_id}: {e}")
                    
                    finally:
                        await worker_scraper.close_browser()
            
            # Create tasks for all products
            tasks = [scrape_single_product(product) for product in products]
            
            # Run with progress tracking
            print(f"🚀 Starting {len(tasks)} concurrent scraping tasks...")
            
            # Execute all tasks concurrently
            await asyncio.gather(*tasks, return_exceptions=True)
            
            # Final statistics
            print(f"\n{'='*60}")
            print(f"🎯 CONCURRENT SCRAPING COMPLETED")
            print(f"Total Products Processed: {len(products)}")
            print(f"Successful: {results['successful']}")
            print(f"Failed: {results['failed']}")
            if results['successful'] + results['failed'] > 0:
                success_rate = results['successful'] / (results['successful'] + results['failed']) * 100
                print(f"Success Rate: {success_rate:.1f}%")
            print(f"{'='*60}")
            
        except Exception as e:
            logging.error(f"Error in concurrent scraping: {e}")
            print(f"❌ Critical error in concurrent scraping: {e}")

    async def run_batch_scraping(self, csv_path: str, batch_size: int = 10, delay_between_batches: int = 30):
        """Run batch scraping with intelligent batch management"""
        try:
            # Load products from CSV
            products = self.load_csv_data(csv_path)
            
            if not products:
                print("No products to scrape. Exiting.")
                return
            
            # Split products into batches
            batches = [products[i:i + batch_size] for i in range(0, len(products), batch_size)]
            
            print(f"Starting batch scraping: {len(products)} products in {len(batches)} batches")
            print(f"Batch size: {batch_size}, Delay between batches: {delay_between_batches}s")
            
            total_successful = 0
            total_failed = 0
            
            for batch_num, batch in enumerate(batches, 1):
                try:
                    print(f"\n{'='*60}")
                    print(f"🚀 BATCH {batch_num}/{len(batches)}")
                    print(f"Processing {len(batch)} products in this batch")
                    print(f"{'='*60}")
                    
                    # Create browser for this batch
                    if not await self.create_browser():
                        print(f"❌ Failed to create browser for batch {batch_num}")
                        total_failed += len(batch)
                        continue
                    
                    batch_successful = 0
                    batch_failed = 0
                    
                    # Process each product in the batch
                    for i, product in enumerate(batch, 1):
                        try:
                            product_id, url, company_name = product
                            
                            print(f"\n--- Batch {batch_num}, Product {i}/{len(batch)}: ID {product_id} ---")
                            
                            # Check if session needs restart
                            if self.should_restart_session():
                                print("🔄 Session restart required during batch...")
                                if not await self.reset_session():
                                    print("❌ Failed to reset session")
                                    raise Exception("Session reset failed")
                            
                            # Scrape the product
                            start_time = time.time()
                            await self.scrape_product_data(product)
                            scrape_time = time.time() - start_time
                            
                            batch_successful += 1
                            print(f"✅ Batch {batch_num}, Product {i} completed in {scrape_time:.1f}s")
                            
                            # Delay between products in batch
                            if i < len(batch):
                                delay = random.uniform(3, 8)
                                print(f"⏳ Inter-product delay: {delay:.1f}s")
                                await asyncio.sleep(delay)
                            
                        except KeyboardInterrupt:
                            print("\n⚠️ Scraping interrupted by user")
                            return
                        except Exception as e:
                            batch_failed += 1
                            logging.error(f"Error in batch {batch_num}, product {product_id}: {e}")
                            print(f"❌ Batch {batch_num}, Product {i} failed: {e}")
                            
                            # Save failure
                            try:
                                self.save_failed_product(product_id, url, str(e))
                            except:
                                pass
                    
                    total_successful += batch_successful
                    total_failed += batch_failed
                    
                    # Batch completion summary
                    print(f"\n📊 BATCH {batch_num} COMPLETED")
                    print(f"Successful: {batch_successful}/{len(batch)}")
                    print(f"Failed: {batch_failed}/{len(batch)}")
                    if len(batch) > 0:
                        batch_success_rate = (batch_successful / len(batch)) * 100
                        print(f"Batch Success Rate: {batch_success_rate:.1f}%")
                    
                    # Close browser after batch (fresh start for next batch)
                    await self.close_browser()
                    
                    # Delay between batches (except for last batch)
                    if batch_num < len(batches):
                        print(f"⏳ Inter-batch delay: {delay_between_batches}s")
                        await asyncio.sleep(delay_between_batches)
                
                except Exception as e:
                    logging.error(f"Error processing batch {batch_num}: {e}")
                    print(f"❌ Batch {batch_num} failed: {e}")
                    total_failed += len(batch)
                    
                    # Close browser on batch failure
                    await self.close_browser()
                    
                    # Extended delay after batch failure
                    if batch_num < len(batches):
                        extended_delay = delay_between_batches * 2
                        print(f"⏳ Extended delay after batch failure: {extended_delay}s")
                        await asyncio.sleep(extended_delay)
            
            # Final statistics
            print(f"\n{'='*60}")
            print(f"🎯 BATCH SCRAPING COMPLETED")
            print(f"Total Products: {len(products)}")
            print(f"Total Batches: {len(batches)}")
            print(f"Successful: {total_successful}")
            print(f"Failed: {total_failed}")
            if len(products) > 0:
                final_success_rate = (total_successful / len(products)) * 100
                print(f"Overall Success Rate: {final_success_rate:.1f}%")
            print(f"{'='*60}")
            
        except Exception as e:
            logging.error(f"Error in batch scraping: {e}")
            print(f"❌ Critical error in batch scraping: {e}")
        
        finally:
            await self.close_browser()

    async def monitor_and_adapt(self):
        """Monitor scraping performance and adapt strategies"""
        try:
            while True:
                await asyncio.sleep(300)  # Check every 5 minutes
                
                current_time = time.time()
                session_duration = current_time - self.session_start_time
                
                # Calculate recent success rate
                if len(self.request_timestamps) > 10:
                    recent_requests = [
                        ts for ts in self.request_timestamps 
                        if current_time - ts < 1800  # Last 30 minutes
                    ]
                    
                    if len(recent_requests) > 5:
                        recent_success_rate = len(recent_requests) / (len(recent_requests) + self.failed_requests)
                        
                        # Adapt delays based on performance
                        if recent_success_rate < 0.7:
                            self.adaptive_delays['min'] = min(15, self.adaptive_delays['min'] + 2)
                            self.adaptive_delays['max'] = min(30, self.adaptive_delays['max'] + 3)
                            logging.info(f"Increased delays due to low success rate: {recent_success_rate:.2%}")
                        elif recent_success_rate > 0.9:
                            self.adaptive_delays['min'] = max(2, self.adaptive_delays['min'] - 1)
                            self.adaptive_delays['max'] = max(8, self.adaptive_delays['max'] - 1)
                            logging.info(f"Decreased delays due to high success rate: {recent_success_rate:.2%}")
                
                # Check for detection patterns
                if len(self.detection_events) > 0:
                    recent_detections = [
                        event for event in self.detection_events 
                        if current_time - event < 3600  # Last hour
                    ]
                    
                    if len(recent_detections) > 3:
                        logging.warning(f"High detection rate: {len(recent_detections)} in last hour")
                        # Force session reset
                        await self.reset_session()
                
        except Exception as e:
            logging.error(f"Error in monitoring: {e}")

async def main():
    """Main execution function with enterprise configuration"""
    print("🚀 Starting Advanced Enterprise Web Scraper with NoDriver")
    print("="*60)
    
    # Example proxy configuration (replace with your proxies)
    proxy_list = [
        # Add your residential proxy list here
        # {'http': 'http://username:password@proxy1.com:8000', 'https': 'https://username:password@proxy1.com:8000'},
        # {'http': 'http://username:password@proxy2.com:8000', 'https': 'https://username:password@proxy2.com:8000'},
    ]
    
    # CAPTCHA API key (optional - add your 2captcha or similar service key)
    captcha_api_key = None  # "your_captcha_api_key_here"
    
    # CSV file path
    csv_path = "company_product_links(in).csv"  # Update with your CSV file path

    try:
        # Initialize the advanced scraper
        scraper = AdvancedScraper(
            proxy_list=proxy_list,
            captcha_api_key=captcha_api_key
        )
        
        # Check if CSV file exists
        if not os.path.exists(csv_path):
            print(f"❌ CSV file not found: {csv_path}")
            print("Please ensure your CSV file exists and contains 'product_url' column")
            return
        
        # Choose scraping mode
        print("\nScraping Mode Options:")
        print("1. Sequential (Safest, one product at a time)")
        print("2. Concurrent (Faster, multiple browser instances)")
        print("3. Batch (Balanced, process in batches with fresh sessions)")
        
        try:
            mode_choice = input("\nSelect mode (1, 2, or 3): ").strip()
        except KeyboardInterrupt:
            print("\n👋 Scraping cancelled by user")
            return
        
        if mode_choice == "1":
            print("🔄 Starting Sequential Scraping...")
            await scraper.run_sequential_scraping(csv_path)
            
        elif mode_choice == "2":
            try:
                concurrent_count = int(input("Enter number of concurrent sessions (recommended: 2-3): ").strip())
                concurrent_count = max(1, min(concurrent_count, 5))  # Limit to 1-5
            except (ValueError, KeyboardInterrupt):
                concurrent_count = 2
                print("Using default 2 concurrent sessions")
            
            print(f"🧵 Starting Concurrent Scraping with {concurrent_count} sessions...")
            await scraper.run_concurrent_scraping(csv_path, concurrent_count)
            
        elif mode_choice == "3":
            try:
                batch_size = int(input("Enter batch size (recommended: 10-20): ").strip())
                batch_size = max(5, min(batch_size, 50))  # Limit to 5-50
                
                delay = int(input("Enter delay between batches in seconds (recommended: 30-60): ").strip())
                delay = max(10, min(delay, 300))  # Limit to 10-300 seconds
                
            except (ValueError, KeyboardInterrupt):
                batch_size = 10
                delay = 30
                print("Using default batch size: 10, delay: 30s")
            
            print(f"📦 Starting Batch Scraping with batch size {batch_size} and {delay}s delay...")
            await scraper.run_batch_scraping(csv_path, batch_size, delay)
            
        else:
            print("Invalid choice. Using sequential mode.")
            await scraper.run_sequential_scraping(csv_path)
    
    except KeyboardInterrupt:
        print("\n⚠️ Scraping interrupted by user")
    except Exception as e:
        logging.error(f"Critical error in main: {e}")
        print(f"❌ Critical error: {e}")
    finally:
        print("🏁 Scraping session ended")

def run_scraper():
    """Entry point function to run the async scraper"""
    try:
        # Run the async main function
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        logging.error(f"Fatal error: {e}")

if __name__ == "__main__":
    run_scraper()

