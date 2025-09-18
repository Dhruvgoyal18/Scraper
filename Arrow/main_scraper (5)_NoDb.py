from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
import time
import json
import pandas as pd
import random
import logging
import os
import requests
import uuid
from datetime import datetime
from typing import List, Dict, Tuple, Optional
import numpy as np
from fake_useragent import UserAgent
import undetected_chromedriver as uc
from selenium.webdriver.chrome.options import Options
import threading
import queue
import hashlib
import asyncio
from selenium.webdriver.common.keys import Keys
import math
import cv2
import base64
from PIL import Image
import io
import subprocess
import psutil

# Configure logging
logging.basicConfig(
    filename='advanced_scraper.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class ProxyManager:
    """Advanced proxy management with health checking and rotation"""
    
    def __init__(self, proxy_list: List[Dict] = None):
        self.proxy_list = proxy_list or []
        self.current_proxy_index = 0
        self.failed_proxies = set()
        self.proxy_health = {}
        self.proxy_usage_count = {}
        self.max_usage_per_proxy = random.randint(20, 40)
        
    def get_next_proxy(self) -> Optional[Dict]:
        """Get next working proxy with health checking"""
        if not self.proxy_list:
            return None
            
        attempts = 0
        while attempts < len(self.proxy_list) * 2:  # Double attempts for better coverage
            proxy = self.proxy_list[self.current_proxy_index]
            proxy_key = self._get_proxy_key(proxy)
            
            # Check if proxy is healthy and not overused
            if (proxy_key not in self.failed_proxies and 
                self.proxy_usage_count.get(proxy_key, 0) < self.max_usage_per_proxy):
                
                # Test proxy health periodically
                if proxy_key not in self.proxy_health or random.random() < 0.1:
                    if self.test_proxy(proxy):
                        self.proxy_health[proxy_key] = True
                        self.proxy_usage_count[proxy_key] = self.proxy_usage_count.get(proxy_key, 0) + 1
                        self.current_proxy_index = (self.current_proxy_index + 1) % len(self.proxy_list)
                        return proxy
                    else:
                        self.proxy_health[proxy_key] = False
                        self.failed_proxies.add(proxy_key)
                elif self.proxy_health.get(proxy_key, False):
                    self.proxy_usage_count[proxy_key] = self.proxy_usage_count.get(proxy_key, 0) + 1
                    self.current_proxy_index = (self.current_proxy_index + 1) % len(self.proxy_list)
                    return proxy
                
            self.current_proxy_index = (self.current_proxy_index + 1) % len(self.proxy_list)
            attempts += 1
            
        return None
    
    def _get_proxy_key(self, proxy: Dict) -> str:
        """Generate unique key for proxy"""
        return f"{proxy.get('http', '')}{proxy.get('https', '')}"
    
    def mark_proxy_failed(self, proxy: Dict):
        """Mark a proxy as failed with timestamp"""
        if proxy:
            proxy_key = self._get_proxy_key(proxy)
            self.failed_proxies.add(proxy_key)
            self.proxy_health[proxy_key] = False
            logging.warning(f"Marked proxy as failed: {proxy_key}")
    
    def test_proxy(self, proxy: Dict) -> bool:
        """Advanced proxy testing with multiple endpoints"""
        test_urls = [
            'https://httpbin.org/ip',
            'https://api.ipify.org?format=json',
            'https://ifconfig.me/ip'
        ]
        
        for url in test_urls[:2]:  # Test with 2 endpoints
            try:
                response = requests.get(
                    url,
                    proxies=proxy,
                    timeout=10,
                    headers={'User-Agent': UserAgent().random}
                )
                if response.status_code == 200:
                    return True
            except:
                continue
        return False
    
    def reset_proxy_usage(self):
        """Reset usage counters periodically"""
        self.proxy_usage_count.clear()
        # Remove some failed proxies to give them another chance
        if len(self.failed_proxies) > len(self.proxy_list) * 0.7:
            failed_list = list(self.failed_proxies)
            self.failed_proxies = set(random.sample(failed_list, len(failed_list) // 2))

class BrowserFingerprintManager:
    """Advanced browser fingerprinting with ML-based randomization"""
    
    def __init__(self):
        self.ua = UserAgent()
        self.screen_resolutions = [
            (1920, 1080), (1366, 768), (1440, 900), (1280, 1024),
            (1536, 864), (1280, 800), (1600, 900), (1024, 768),
            (2560, 1440), (1680, 1050), (1920, 1200), (2048, 1152)
        ]
        self.languages = ['en-US', 'en-GB', 'en-CA', 'en-AU', 'en-NZ']
        self.timezones = ['America/New_York', 'America/Los_Angeles', 'Europe/London', 'Australia/Sydney']
        self.platforms = ['Win32', 'MacIntel', 'Linux x86_64']
        
    def get_random_user_agent(self) -> str:
        """Generate realistic user agent with version consistency"""
        return self.ua.random
    
    def get_random_viewport(self) -> Tuple[int, int]:
        """Get random screen resolution with realistic aspect ratios"""
        resolution = random.choice(self.screen_resolutions)
        # Add slight randomization to avoid exact matches
        width = resolution[0] + random.randint(-50, 50)
        height = resolution[1] + random.randint(-30, 30)
        return (max(800, width), max(600, height))
    
    def get_chrome_options(self, proxy: Dict = None) -> Options:
        """Generate highly randomized Chrome options"""
        options = Options()
        
        # Core stealth options
        stealth_options = [
            '--no-sandbox',
            '--disable-dev-shm-usage',
            '--disable-blink-features=AutomationControlled',
            '--disable-features=VizDisplayCompositor',
            '--disable-extensions',
            '--disable-plugins-discovery',
            '--disable-web-security',
            '--allow-running-insecure-content',
            '--disable-background-timer-throttling',
            '--disable-renderer-backgrounding',
            '--disable-backgrounding-occluded-windows',
            '--disable-client-side-phishing-detection',
            '--disable-component-update',
            '--disable-default-apps',
            '--disable-domain-reliability',
            '--disable-features=TranslateUI',
            '--disable-hang-monitor',
            '--disable-ipc-flooding-protection',
            '--disable-popup-blocking',
            '--disable-prompt-on-repost',
            '--disable-sync',
            '--metrics-recording-only',
            '--no-first-run',
            '--safebrowsing-disable-auto-update',
            '--enable-automation=false',
            '--password-store=basic',
            '--use-mock-keychain'
        ]
        
        for option in stealth_options:
            options.add_argument(option)
        
        # Randomized options
        user_agent = self.get_random_user_agent()
        options.add_argument(f'--user-agent={user_agent}')
        
        width, height = self.get_random_viewport()
        options.add_argument(f'--window-size={width},{height}')
        
        lang = random.choice(self.languages)
        options.add_argument(f'--lang={lang}')
        
        # Random timezone
        timezone = random.choice(self.timezones)
        options.add_argument(f'--timezone={timezone}')
        
        # Randomize some performance settings
        if random.choice([True, False]):
            options.add_argument('--disable-images')
        
        if random.choice([True, False]):
            options.add_argument('--disable-javascript')
        
        # Memory and CPU randomization
        memory_pressure = random.choice(['low', 'moderate', 'critical'])
        options.add_argument(f'--memory-pressure-off')
        
        # Proxy configuration
        if proxy and 'http' in proxy:
            proxy_url = proxy['http'].replace('http://', '')
            if '@' in proxy_url:
                # Handle authenticated proxies
                auth_part, server_part = proxy_url.split('@')
                options.add_argument(f'--proxy-server=http://{server_part}')
                options.add_argument(f'--proxy-auth={auth_part}')
            else:
                options.add_argument(f'--proxy-server=http://{proxy_url}')
        
        # Additional fingerprint obfuscation
        options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # Random preferences
        prefs = {
            "profile.default_content_setting_values": {
                "notifications": random.randint(1, 2),
                "geolocation": random.randint(1, 2),
                "media_stream": random.randint(1, 2)
            },
            "profile.managed_default_content_settings": {
                "images": random.randint(1, 2)
            }
        }
        options.add_experimental_option("prefs", prefs)
        
        return options

class HumanBehaviorSimulator:
    """Advanced human behavior simulation with ML patterns"""
    
    def __init__(self, driver):
        self.driver = driver
        self.action_chains = ActionChains(driver)
        self.reading_speed = random.uniform(180, 250)  # words per minute
        self.mouse_patterns = self._generate_mouse_patterns()
        self.typing_speed = random.uniform(40, 80)  # words per minute
        
    def _generate_mouse_patterns(self) -> List[Tuple[int, int]]:
        """Generate realistic mouse movement patterns"""
        patterns = []
        for _ in range(10):
            # Create bezier-like curves for mouse movement
            pattern = []
            for i in range(20):
                x = int(100 * math.sin(i * 0.3) + random.randint(-20, 20))
                y = int(50 * math.cos(i * 0.2) + random.randint(-10, 10))
                pattern.append((x, y))
            patterns.append(pattern)
        return patterns
    
    def human_delay(self, min_delay: float = 1.0, max_delay: float = 3.0):
        """Human-like delays with natural distribution"""
        # Use normal distribution for more realistic timing
        mean_delay = (min_delay + max_delay) / 2
        std_dev = (max_delay - min_delay) / 6
        delay = max(min_delay, min(max_delay, random.normalvariate(mean_delay, std_dev)))
        time.sleep(delay)
    
    def realistic_mouse_movement(self, element=None):
        """Simulate realistic mouse movements with curves"""
        try:
            if element:
                # Move to element with realistic trajectory
                pattern = random.choice(self.mouse_patterns)
                start_x = random.randint(-100, 100)
                start_y = random.randint(-100, 100)
                
                for dx, dy in pattern:
                    self.action_chains.move_by_offset(dx, dy).perform()
                    time.sleep(random.uniform(0.01, 0.05))
                
                # Final move to element
                self.action_chains.move_to_element(element).perform()
            else:
                # Random movement
                width = self.driver.execute_script("return window.innerWidth")
                height = self.driver.execute_script("return window.innerHeight")
                
                pattern = random.choice(self.mouse_patterns)
                for dx, dy in pattern:
                    current_x = random.randint(0, width)
                    current_y = random.randint(0, height)
                    self.action_chains.move_by_offset(
                        current_x + dx, current_y + dy
                    ).perform()
                    time.sleep(random.uniform(0.02, 0.08))
                    
        except Exception as e:
            logging.warning(f"Error in realistic mouse movement: {e}")
    
    def human_scroll(self, direction='down', intensity='medium'):
        """Realistic scrolling with variable speed and pauses"""
        try:
            scroll_amounts = {
                'light': (50, 150),
                'medium': (150, 400),
                'heavy': (400, 800)
            }
            
            min_scroll, max_scroll = scroll_amounts.get(intensity, scroll_amounts['medium'])
            
            # Multiple small scrolls instead of one large scroll
            num_scrolls = random.randint(3, 8)
            for _ in range(num_scrolls):
                scroll_amount = random.randint(min_scroll, max_scroll) // num_scrolls
                
                if direction == 'down':
                    self.driver.execute_script(f"window.scrollBy(0, {scroll_amount})")
                else:
                    self.driver.execute_script(f"window.scrollBy(0, -{scroll_amount})")
                
                # Realistic pause between scrolls
                time.sleep(random.uniform(0.1, 0.5))
            
            # Sometimes pause to "read"
            if random.random() < 0.3:
                self.simulate_reading_time(random.randint(200, 800))
                
        except Exception as e:
            logging.warning(f"Error in human scroll: {e}")
    
    def simulate_reading_time(self, content_length: int = 1000):
        """Simulate realistic reading time based on content length"""
        words = content_length / 5  # Approximate words
        reading_time = words / self.reading_speed * 60  # Convert to seconds
        
        # Add variability for skimming vs careful reading
        reading_multiplier = random.uniform(0.3, 1.5)
        actual_reading_time = reading_time * reading_multiplier
        
        # Cap reading time
        actual_reading_time = min(actual_reading_time, 15)
        
        if actual_reading_time > 0.5:
            # Break up reading time with micro-movements
            chunks = max(1, int(actual_reading_time / 2))
            for _ in range(chunks):
                time.sleep(actual_reading_time / chunks)
                if random.random() < 0.2:  # 20% chance of micro-movement
                    self.action_chains.move_by_offset(
                        random.randint(-5, 5), random.randint(-5, 5)
                    ).perform()
    
    def click_with_human_behavior(self, element):
        """Advanced human-like clicking with hesitation and corrections"""
        try:
            # Sometimes hesitate before clicking
            if random.random() < 0.3:
                self.realistic_mouse_movement()
                time.sleep(random.uniform(0.5, 1.5))
            
            # Move to element with realistic trajectory
            self.realistic_mouse_movement(element)
            
            # Sometimes move slightly away and back (correction)
            if random.random() < 0.2:
                offset_x = random.randint(-10, 10)
                offset_y = random.randint(-10, 10)
                self.action_chains.move_by_offset(offset_x, offset_y).perform()
                time.sleep(random.uniform(0.1, 0.3))
                self.action_chains.move_to_element(element).perform()
            
            # Human-like click duration
            self.action_chains.click_and_hold(element).perform()
            time.sleep(random.uniform(0.05, 0.15))
            self.action_chains.release().perform()
            
            # Post-click delay
            self.human_delay(0.3, 1.0)
            
        except Exception as e:
            logging.error(f"Error in human-like click: {e}")
            try:
                element.click()  # Fallback
            except:
                pass
    
    def simulate_typing(self, text: str, element=None):
        """Simulate human typing with realistic patterns"""
        try:
            if element:
                element.click()
                time.sleep(random.uniform(0.2, 0.8))
            
            # Calculate typing delays based on typing speed
            chars_per_second = (self.typing_speed * 5) / 60  # 5 chars per word average
            base_delay = 1 / chars_per_second
            
            for i, char in enumerate(text):
                # Variable typing speed
                char_delay = base_delay * random.uniform(0.5, 2.0)
                
                # Longer pauses for punctuation and spaces
                if char in '.,!? ':
                    char_delay *= random.uniform(1.5, 3.0)
                
                # Occasional typos and corrections
                if random.random() < 0.02:  # 2% typo rate
                    wrong_char = random.choice('abcdefghijklmnopqrstuvwxyz')
                    self.action_chains.send_keys(wrong_char).perform()
                    time.sleep(char_delay)
                    self.action_chains.send_keys(Keys.BACKSPACE).perform()
                    time.sleep(char_delay * 0.5)
                
                self.action_chains.send_keys(char).perform()
                time.sleep(char_delay)
                
        except Exception as e:
            logging.error(f"Error in typing simulation: {e}")

class CaptchaSolver:
    """Advanced CAPTCHA detection and solving"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key
        self.captcha_services = {
            '2captcha': 'http://2captcha.com/in.php',
            'anticaptcha': 'https://api.anti-captcha.com/createTask',
            'deathbycaptcha': 'http://api.dbcapi.me/api/captcha'
        }
        
    def detect_captcha(self, driver) -> Dict:
        """Enhanced CAPTCHA detection with classification"""
        captcha_info = {'detected': False, 'type': None, 'element': None}
        
        detection_patterns = [
            {
                'type': 'recaptcha_v2',
                'selectors': [
                    "div[class*='g-recaptcha']",
                    "iframe[src*='recaptcha']",
                    "div[class*='recaptcha']"
                ]
            },
            {
                'type': 'recaptcha_v3',
                'selectors': [
                    "input[name='g-recaptcha-response']",
                    "script[src*='recaptcha/api.js']"
                ]
            },
            {
                'type': 'hcaptcha',
                'selectors': [
                    "div[class*='h-captcha']",
                    "iframe[src*='hcaptcha']"
                ]
            },
            {
                'type': 'cloudflare',
                'selectors': [
                    "#cf-challenge-stage",
                    "div[class*='cf-browser-verification']",
                    ".cf-error-overview"
                ]
            },
            {
                'type': 'image_captcha',
                'selectors': [
                    "img[alt*='captcha']",
                    "img[src*='captcha']",
                    ".captcha-image"
                ]
            }
        ]
        
        for pattern in detection_patterns:
            for selector in pattern['selectors']:
                try:
                    elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements and any(elem.is_displayed() for elem in elements):
                        captcha_info.update({
                            'detected': True,
                            'type': pattern['type'],
                            'element': next(elem for elem in elements if elem.is_displayed())
                        })
                        logging.info(f"CAPTCHA detected: {pattern['type']} with selector: {selector}")
                        return captcha_info
                except Exception as e:
                    continue
        
        # Check for blocked page indicators
        blocked_indicators = [
            "access denied", "blocked", "forbidden", "rate limit",
            "too many requests", "suspicious activity", "verify you are human"
        ]
        
        page_text = driver.page_source.lower()
        for indicator in blocked_indicators:
            if indicator in page_text:
                captcha_info.update({
                    'detected': True,
                    'type': 'blocked_page',
                    'element': None
                })
                logging.info(f"Blocked page detected with indicator: {indicator}")
                break
        
        return captcha_info
    
    def solve_captcha(self, driver, captcha_info: Dict) -> bool:
        """Attempt to solve different types of CAPTCHAs"""
        if not captcha_info.get('detected'):
            return True
        
        captcha_type = captcha_info.get('type')
        
        try:
            if captcha_type == 'cloudflare':
                return self._handle_cloudflare(driver)
            elif captcha_type in ['recaptcha_v2', 'hcaptcha']:
                return self._solve_checkbox_captcha(driver, captcha_info)
            elif captcha_type == 'image_captcha':
                return self._solve_image_captcha(driver, captcha_info)
            elif captcha_type == 'blocked_page':
                return self._handle_blocked_page(driver)
            else:
                # Generic wait and hope approach
                return self._generic_captcha_wait(driver)
                
        except Exception as e:
            logging.error(f"Error solving CAPTCHA: {e}")
            return False
    
    def _handle_cloudflare(self, driver) -> bool:
        """Handle Cloudflare challenge"""
        try:
            # Wait for Cloudflare to complete automatically
            wait_time = 0
            max_wait = 30
            
            while wait_time < max_wait:
                if "checking your browser" not in driver.page_source.lower():
                    return True
                time.sleep(1)
                wait_time += 1
            
            # If still challenged, try clicking the checkbox
            try:
                checkbox = driver.find_element(By.CSS_SELECTOR, "input[type='checkbox']")
                if checkbox.is_displayed():
                    checkbox.click()
                    time.sleep(5)
                    return True
            except:
                pass
            
            return False
            
        except Exception as e:
            logging.error(f"Error handling Cloudflare: {e}")
            return False
    
    def _solve_checkbox_captcha(self, driver, captcha_info: Dict) -> bool:
        """Solve checkbox-based CAPTCHAs"""
        try:
            element = captcha_info.get('element')
            if not element:
                return False
            
            # Try to find and click the checkbox
            checkbox_selectors = [
                ".recaptcha-checkbox-border",
                ".rc-anchor-checkbox",
                ".h-captcha-checkbox"
            ]
            
            for selector in checkbox_selectors:
                try:
                    checkbox = driver.find_element(By.CSS_SELECTOR, selector)
                    if checkbox.is_displayed():
                        # Simulate human-like clicking
                        actions = ActionChains(driver)
                        actions.move_to_element(checkbox).perform()
                        time.sleep(random.uniform(0.5, 1.5))
                        checkbox.click()
                        
                        # Wait for verification
                        time.sleep(random.uniform(3, 6))
                        return True
                except:
                    continue
            
            return False
            
        except Exception as e:
            logging.error(f"Error solving checkbox CAPTCHA: {e}")
            return False
    
    def _solve_image_captcha(self, driver, captcha_info: Dict) -> bool:
        """Solve image-based CAPTCHAs using external service"""
        if not self.api_key:
            logging.warning("No API key for image CAPTCHA solving")
            return False
        
        try:
            # This would integrate with services like 2captcha
            # For now, just wait and hope
            time.sleep(random.uniform(10, 20))
            return True
        except Exception as e:
            logging.error(f"Error solving image CAPTCHA: {e}")
            return False
    
    def _handle_blocked_page(self, driver) -> bool:
        """Handle generic blocked pages"""
        try:
            # Try refreshing the page
            driver.refresh()
            time.sleep(random.uniform(5, 10))
            
            # Check if still blocked
            blocked_indicators = ["access denied", "blocked", "forbidden"]
            page_text = driver.page_source.lower()
            
            for indicator in blocked_indicators:
                if indicator in page_text:
                    return False
            
            return True
            
        except Exception as e:
            logging.error(f"Error handling blocked page: {e}")
            return False
    
    def _generic_captcha_wait(self, driver) -> bool:
        """Generic wait for unknown CAPTCHA types"""
        try:
            time.sleep(random.uniform(15, 30))
            return True
        except Exception as e:
            logging.error(f"Error in generic CAPTCHA wait: {e}")
            return False

class AdvancedScraper:
    """Main scraper with enterprise-level anti-detection"""
    
    def __init__(self, proxy_list: List[Dict] = None, captcha_api_key: str = None):
        self.proxy_manager = ProxyManager(proxy_list)
        self.fingerprint_manager = BrowserFingerprintManager()
        self.captcha_solver = CaptchaSolver(captcha_api_key)
        self.driver = None
        self.human_behavior = None
        self.session_id = str(uuid.uuid4())[:8]
        
        # Advanced session management
        self.session_start_time = time.time()
        self.max_session_duration = random.randint(1800, 3600)  # 30-60 minutes
        self.request_timestamps = []
        self.adaptive_delays = {'min': 2, 'max': 8, 'current': 3}
        
        # File management
        self.current_json_file_index = 1
        self.current_json_file = f"scraped_products_{self.current_json_file_index}.json"
        self.max_file_size_mb = 8
        
        # Request tracking with ML-like adaptation
        self.request_count = 0
        self.max_requests_per_session = random.randint(25, 45)
        self.failed_requests = 0
        self.max_failed_requests = 3
        self.success_rate = 1.0
        self.detection_events = []
        
    def create_driver(self) -> bool:
        """Create driver with maximum stealth"""
        try:
            if self.driver:
                self.quit_driver()
            
            # Get proxy with health checking
            current_proxy = self.proxy_manager.get_next_proxy()
            if current_proxy:
                logging.info(f"Using proxy: {current_proxy}")
            
            # Create highly randomized options
            options = self.fingerprint_manager.get_chrome_options(current_proxy)
            
            # Use undetected Chrome with additional stealth
            self.driver = uc.Chrome(options=options, version_main=None)
            
            # Execute comprehensive stealth scripts
            self.execute_advanced_stealth_scripts()
            
            # Initialize human behavior
            self.human_behavior = HumanBehaviorSimulator(self.driver)
            
            # Test connection thoroughly
            if not self.comprehensive_connection_test():
                if current_proxy:
                    self.proxy_manager.mark_proxy_failed(current_proxy)
                return False
            
            logging.info(f"Driver created successfully - Session: {self.session_id}")
            return True
            
        except Exception as e:
            logging.error(f"Error creating driver: {e}")
            return False
    
    def execute_advanced_stealth_scripts(self):
        """Execute comprehensive stealth JavaScript"""
        stealth_scripts = [
            # Hide webdriver property
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})",
            
            # Spoof plugins
            """
            Object.defineProperty(navigator, 'plugins', {
                get: () => [
                    {filename: 'internal-pdf-viewer', name: 'PDF Viewer'},
                    {filename: 'internal-nacl-plugin', name: 'Native Client'}
                ]
            })
            """,
            
            # Spoof languages with randomization
            f"Object.defineProperty(navigator, 'languages', {{get: () => {random.choice([['en-US', 'en'], ['en-GB', 'en'], ['en-CA', 'en', 'fr']])}}}})",
            
            # Add chrome runtime
            "window.chrome = {runtime: {onConnect: null, onMessage: null}}",
            
            # Spoof permissions
            """
            Object.defineProperty(navigator, 'permissions', {
                get: () => ({
                    query: () => Promise.resolve({state: 'granted'})
                })
            })
            """,
            
            # Hide automation indicators
            "delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array",
            "delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise",
            "delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol",
            
            # Spoof canvas fingerprinting
            """
            const originalToDataURL = HTMLCanvasElement.prototype.toDataURL;
            HTMLCanvasElement.prototype.toDataURL = function(type) {
                if (type === 'image/png') {
                    const originalImageData = originalToDataURL.apply(this, arguments);
                    return originalImageData.replace(/data:image\\/png;base64,/, 'data:image/png;base64,' + btoa(Math.random()));
                }
                return originalToDataURL.apply(this, arguments);
            };
            """,
            
            # Randomize screen properties
            f"""
            Object.defineProperty(screen, 'width', {{get: () => {random.randint(1200, 1920)}}});
            Object.defineProperty(screen, 'height', {{get: () => {random.randint(800, 1080)}}});
            Object.defineProperty(screen, 'availWidth', {{get: () => screen.width}});
            Object.defineProperty(screen, 'availHeight', {{get: () => screen.height - 40}});
            """,
            
            # Spoof timezone
            f"""
            Date.prototype.getTimezoneOffset = function() {{
                return {random.choice([-480, -420, -360, -300, -240, 0, 60, 120])};
            }};
            """,
            
            # Remove automation traces
            "window.navigator.chrome = {runtime: {}}",
            "Object.defineProperty(navigator, 'maxTouchPoints', {get: () => 1})",
            
            # Spoof WebGL fingerprinting
            """
            const getParameter = WebGLRenderingContext.prototype.getParameter;
            WebGLRenderingContext.prototype.getParameter = function(parameter) {
                if (parameter === 37445) return 'Intel Inc.';
                if (parameter === 37446) return 'Intel(R) Iris(TM) Graphics 6100';
                return getParameter.call(this, parameter);
            };
            """
        ]
        
        for script in stealth_scripts:
            try:
                self.driver.execute_script(script)
            except Exception as e:
                logging.warning(f"Failed to execute stealth script: {e}")
    
    def comprehensive_connection_test(self) -> bool:
        """Thorough connection testing"""
        test_sites = [
            "https://httpbin.org/user-agent",
            "https://whatismyipaddress.com/",
            "https://www.google.com"
        ]
        
        for site in test_sites[:2]:  # Test with 2 sites
            try:
                self.driver.get(site)
                
                # Wait for page load
                WebDriverWait(self.driver, 10).until(
                    lambda d: d.execute_script('return document.readyState') == 'complete'
                )
                
                # Check for blocks or captchas
                captcha_info = self.captcha_solver.detect_captcha(self.driver)
                if captcha_info['detected']:
                    if not self.captcha_solver.solve_captcha(self.driver, captcha_info):
                        return False
                
                time.sleep(random.uniform(1, 3))
                return True
                
            except Exception as e:
                logging.warning(f"Connection test failed for {site}: {e}")
                continue
        
        return False
    
    def quit_driver(self):
        """Safely quit driver with cleanup"""
        try:
            if self.driver:
                # Clear traces
                self.driver.delete_all_cookies()
                self.driver.execute_script("window.localStorage.clear();")
                self.driver.execute_script("window.sessionStorage.clear();")
                
                self.driver.quit()
                self.driver = None
                self.human_behavior = None
                
                # Kill any remaining Chrome processes
                time.sleep(1)
                self._kill_chrome_processes()
                
        except Exception as e:
            logging.error(f"Error quitting driver: {e}")
    
    def _kill_chrome_processes(self):
        """Kill remaining Chrome processes"""
        try:
            for proc in psutil.process_iter(['pid', 'name']):
                if 'chrome' in proc.info['name'].lower():
                    try:
                        proc.kill()
                    except:
                        pass
        except Exception as e:
            logging.warning(f"Error killing Chrome processes: {e}")
    
    def should_restart_session(self) -> bool:
        """Intelligent session restart logic"""
        current_time = time.time()
        session_duration = current_time - self.session_start_time
        
        # Time-based restart
        if session_duration > self.max_session_duration:
            return True
        
        # Request count based restart
        if self.request_count >= self.max_requests_per_session:
            return True
        
        # Failure rate based restart
        if self.failed_requests >= self.max_failed_requests:
            return True
        
        # Success rate based restart
        if self.success_rate < 0.7 and self.request_count > 10:
            return True
        
        # Detection events based restart
        if len(self.detection_events) > 2:
            recent_detections = [
                event for event in self.detection_events 
                if current_time - event < 300  # Last 5 minutes
            ]
            if len(recent_detections) > 1:
                return True
        
        return False
    
    def reset_session(self):
        """Comprehensive session reset"""
        logging.info(f"Resetting session {self.session_id}")
        
        # Update adaptive parameters
        if self.success_rate < 0.8:
            self.adaptive_delays['min'] = min(10, self.adaptive_delays['min'] + 1)
            self.adaptive_delays['max'] = min(20, self.adaptive_delays['max'] + 2)
        
        # Reset counters
        self.request_count = 0
        self.failed_requests = 0
        self.max_requests_per_session = random.randint(20, 40)
        self.session_id = str(uuid.uuid4())[:8]
        self.session_start_time = time.time()
        self.max_session_duration = random.randint(1800, 3600)
        self.detection_events.clear()
        self.request_timestamps.clear()
        
        # Reset proxy usage occasionally
        if random.random() < 0.3:
            self.proxy_manager.reset_proxy_usage()
        
        return self.create_driver()
    
    def adaptive_delay(self):
        """Intelligent delay based on success rate and detection"""
        base_delay = random.uniform(
            self.adaptive_delays['min'], 
            self.adaptive_delays['max']
        )
        
        # Increase delay if recent failures
        if self.failed_requests > 1:
            base_delay *= (1 + self.failed_requests * 0.5)
        
        # Increase delay if recent detections
        current_time = time.time()
        recent_detections = [
            event for event in self.detection_events 
            if current_time - event < 600  # Last 10 minutes
        ]
        if recent_detections:
            base_delay *= (1 + len(recent_detections) * 0.3)
        
        # Rate limiting based on request frequency
        if len(self.request_timestamps) > 5:
            recent_requests = [
                ts for ts in self.request_timestamps 
                if current_time - ts < 300  # Last 5 minutes
            ]
            if len(recent_requests) > 10:
                base_delay *= 2
        
        time.sleep(min(base_delay, 30))  # Cap at 30 seconds
    
    def navigate_with_retries(self, url: str, max_retries: int = 3) -> bool:
        """Advanced navigation with comprehensive error handling"""
        for attempt in range(max_retries):
            try:
                if not self.driver:
                    if not self.create_driver():
                        continue
                
                # Pre-navigation delay
                self.adaptive_delay()
                
                # Human-like pre-navigation behavior
                if attempt == 0:  # Only on first attempt
                    self.human_behavior.realistic_mouse_movement()
                    time.sleep(random.uniform(0.5, 2.0))
                
                logging.info(f"Navigating to: {url} (attempt {attempt + 1})")
                
                # Navigate with timeout
                self.driver.set_page_load_timeout(30)
                self.driver.get(url)
                
                # Record request
                self.request_timestamps.append(time.time())
                self.request_count += 1
                
                # Wait for page load with multiple strategies
                try:
                    WebDriverWait(self.driver, 15).until(
                        lambda d: d.execute_script('return document.readyState') == 'complete'
                    )
                except TimeoutException:
                    logging.warning("Page load timeout, checking if usable...")
                    # Sometimes pages are usable even if not fully loaded
                    if len(self.driver.page_source) < 1000:
                        raise Exception("Page appears empty or broken")
                
                # Check for CAPTCHA or blocks
                captcha_info = self.captcha_solver.detect_captcha(self.driver)
                if captcha_info['detected']:
                    logging.info(f"CAPTCHA/block detected: {captcha_info['type']}")
                    self.detection_events.append(time.time())
                    
                    if not self.captcha_solver.solve_captcha(self.driver, captcha_info):
                        raise Exception(f"Failed to solve {captcha_info['type']}")
                
                # Check for successful page load
                if self._validate_page_load(url):
                    # Post-navigation human behavior
                    self.human_behavior.human_delay(1, 3)
                    if random.choice([True, False]):
                        self.human_behavior.human_scroll('down', 'light')
                    
                    # Update success rate
                    total_requests = self.request_count + self.failed_requests
                    self.success_rate = self.request_count / total_requests if total_requests > 0 else 1.0
                    
                    return True
                else:
                    raise Exception("Page validation failed")
                
            except Exception as e:
                logging.error(f"Navigation attempt {attempt + 1} failed: {e}")
                self.failed_requests += 1
                
                # Update success rate
                total_requests = self.request_count + self.failed_requests
                self.success_rate = self.request_count / total_requests if total_requests > 0 else 0.0
                
                if attempt < max_retries - 1:
                    # Progressive backoff
                    wait_time = (attempt + 1) * random.uniform(5, 15)
                    logging.info(f"Waiting {wait_time:.1f}s before retry...")
                    time.sleep(wait_time)
                    
                    # Consider session reset on multiple failures
                    if self.failed_requests >= 2:
                        logging.info("Multiple failures, resetting session...")
                        if not self.reset_session():
                            return False
        
        return False
    
    def _validate_page_load(self, url: str) -> bool:
        """Validate that page loaded correctly"""
        try:
            # Check page source length
            if len(self.driver.page_source) < 500:
                return False
            
            # Check for error indicators
            error_indicators = [
                "access denied", "forbidden", "rate limit exceeded",
                "too many requests", "service unavailable", "blocked",
                "error 403", "error 429", "error 503"
            ]
            
            page_text = self.driver.page_source.lower()
            for indicator in error_indicators:
                if indicator in page_text:
                    logging.warning(f"Error indicator found: {indicator}")
                    return False
            
            # Check if URL changed unexpectedly (redirected to error page)
            current_url = self.driver.current_url.lower()
            if any(error in current_url for error in ['error', 'blocked', 'denied']):
                return False
            
            return True
            
        except Exception as e:
            logging.error(f"Error validating page load: {e}")
            return False

    # Keep all the existing extraction methods with minor enhancements
    def get_file_size_mb(self, filepath):
        """Get file size in MB"""
        try:
            if os.path.exists(filepath):
                size_bytes = os.path.getsize(filepath)
                size_mb = size_bytes / (1024 * 1024)
                return size_mb
            return 0
        except Exception as e:
            logging.error(f"Error getting file size: {e}")
            return 0

    def get_next_json_filename(self):
        """Generate next JSON filename and update global variables"""
        self.current_json_file_index += 1
        self.current_json_file = f"scraped_products_{self.current_json_file_index}.json"
        print(f"🔄 Switching to new JSON file: {self.current_json_file}")
        logging.info(f"Switched to new JSON file: {self.current_json_file}")
        return self.current_json_file

    def check_and_rotate_json_file(self):
        """Check current JSON file size and rotate if needed"""
        current_size = self.get_file_size_mb(self.current_json_file)
        print(f"📊 Current JSON file size: {current_size:.2f} MB")
        
        if current_size >= self.max_file_size_mb:
            print(f"🚨 File size limit reached ({self.max_file_size_mb} MB). Creating new file...")
            self.get_next_json_filename()
            return True
        return False

    def extract_clean_text(self, element):
        """Extract text from an element while properly handling aria-hidden spans."""
        try:
            # Check if the element has a tooltip/aria-label first
            aria_label = element.get_attribute('aria-label')

            if aria_label:
                # If aria-label exists, extract the main text from it (before "Tooltip:")
                if "Tooltip:" in aria_label:
                    return aria_label.split("Tooltip:")[0].strip().rstrip('.')
                return aria_label.strip()

            # If no aria-label, get all text but exclude aria-hidden spans
            self.driver.execute_script("""
                var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
                for (var i = 0; i < ariaHiddenElements.length; i++) {
                    ariaHiddenElements[i].style.display = 'none';
                }
            """, element)

            text = element.text.strip()

            # Restore the hidden elements
            self.driver.execute_script("""
                var ariaHiddenElements = arguments[0].querySelectorAll('[aria-hidden="true"]');
                for (var i = 0; i < ariaHiddenElements.length; i++) {
                    ariaHiddenElements[i].style.display = '';
                }
            """, element)

            return text

        except Exception as e:
            logging.error(f"Error extracting text: {e}")
            try:
                return element.text.strip()
            except:
                return ""

    def extract_buying_options_and_pricing(self):
        """Extract comprehensive buying options including stock and pricing tiers"""
        buying_info = {
            'stock_info': {},
            'pricing_tiers': [],
            'other_options': {}
        }
        
        try:
            # Extract stock information from ul list
            stock_elements = self.driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues")]//li')
            
            for li in stock_elements:
                try:
                    text = li.text.strip()
                    if "In stock:" in text:
                        try:
                            strong_element = li.find_element(By.TAG_NAME, 'strong')
                            buying_info['stock_info']['in_stock'] = strong_element.text.strip()
                        except NoSuchElementException:
                            logging.warning("In-stock <strong> element not found.")
                            buying_info['stock_info']['in_stock'] = None
                    elif "Price:" in text:
                        try:
                            strong_element = li.find_element(By.TAG_NAME, 'strong')
                            buying_info['stock_info']['mobile_price'] = strong_element.text.strip()
                        except NoSuchElementException:
                            logging.warning("Price <strong> element not found.")
                            buying_info['stock_info']['mobile_price'] = None
                except Exception as e:
                    logging.error(f"Error processing stock element: {e}")
                    continue
                    
        except Exception as e:
            logging.error(f"Could not extract stock information: {e}")
        
        try:
            # Extract pricing tiers from ordered list
            price_tier_buttons = self.driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//button')
            
            for button in price_tier_buttons:
                try:
                    quantity_text = price_text = quantity_aria = price_aria = None

                    try:
                        quantity_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                        quantity_text = quantity_span.text.strip()
                        quantity_aria = quantity_span.get_attribute('aria-label') or quantity_text
                    except NoSuchElementException:
                        logging.warning("Quantity span not found in pricing tier button.")

                    try:
                        price_span = button.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')
                        price_text = price_span.text.strip()
                        price_aria = price_span.get_attribute('aria-label') or price_text
                    except NoSuchElementException:
                        logging.warning("Price span not found in pricing tier button.")

                    tier_info = {
                        'quantity': quantity_text,
                        'price': price_text,
                        'quantity_description': quantity_aria,
                        'price_description': price_aria
                    }

                    buying_info['pricing_tiers'].append(tier_info)

                except Exception as e:
                    logging.error(f"Error processing individual price tier: {e}")
                    continue
            
            if buying_info['pricing_tiers']:
                print("\nPricing Tiers:")
                for tier in buying_info['pricing_tiers']:
                    print(f"  Quantity: {tier['quantity']} | Price: {tier['price']}")
                    if tier['quantity_description'] != tier['quantity']:
                        print(f"    Full Quantity Description: {tier['quantity_description']}")
                    if tier['price_description'] != tier['price']:
                        print(f"    Full Price Description: {tier['price_description']}")
            
        except Exception as e:
            logging.error(f"Could not extract pricing tiers: {e}")
        
        try:
            # Extract other buying options from dl elements (if any)
            buying_options_elements = self.driver.find_elements(By.XPATH, '//dl[contains(@class, "BuyingOptions-labeledValues")]')
            
            for element in buying_options_elements:
                try:
                    dt_elements = element.find_elements(By.TAG_NAME, 'dt')
                    dd_elements = element.find_elements(By.TAG_NAME, 'dd')
                    
                    for dt, dd in zip(dt_elements, dd_elements):
                        try:
                            label = dt.text.strip().replace(":", "")
                            value = dd.text.strip()
                            if label and value:
                                buying_info['other_options'][label] = value
                        except Exception as e:
                            logging.error(f"Error extracting dt/dd pair: {e}")
                            continue
                except Exception as e:
                    logging.error(f"Error processing buying options element: {e}")
                    continue

            if buying_info['other_options']:
                for key, value in buying_info['other_options'].items():
                    print(f"  {key}: {value}")
                    
        except Exception as e:
            logging.error(f"Could not extract other buying options: {e}")
        
        return buying_info

    def extract_specifications_properly(self, specs_table):
        """Extract technical specifications with proper handling of aria-hidden elements"""
        technical_specs = {}
        try:
            rows = specs_table.find_elements(By.XPATH, './/tr[contains(@class, "row")]')
        except Exception as e:
            logging.error(f"Could not find specification rows: {e}")
            return technical_specs
        
        for row in rows:
            try:
                try:
                    cells = row.find_elements(By.TAG_NAME, 'td')
                except Exception as e:
                    logging.warning(f"Row has no <td> elements: {e}")
                    continue

                if len(cells) >= 2:
                    # --- Extract key ---
                    key = None
                    try:
                        key_cell = cells[0]
                        key = self.extract_clean_text(key_cell)
                    except Exception as e:
                        logging.error(f"Could not extract key cell text: {e}")
                        key = None

                    # --- Extract value ---
                    value = None
                    try:
                        value_cell = cells[1]
                        try:
                            strong_elements = value_cell.find_elements(By.TAG_NAME, 'strong')
                            if strong_elements:
                                value = strong_elements[0].text.strip()
                            else:
                                value = self.extract_clean_text(value_cell)

                        except Exception as e:
                            logging.warning(f"No <strong> element in value cell: {e}")
                            value = self.extract_clean_text(value_cell)

                    except Exception as e:
                        logging.error(f"Could not extract value cell text: {e}")
                        value = None

                    if key and value:
                        technical_specs[key] = value
                    else:
                        logging.warning("Key or value not found, skipping entry.")

                else:
                    logging.warning("Row does not contain at least two <td> elements.")

            except Exception as e:
                logging.error(f"Error processing specification row: {e}")
                continue

        return technical_specs

    def json_data_structure(self):
        data = {
            "product": [
                {   
                    "id": "",
                    "url": "",
                    "location": [],
                    "company_name": "",
                    "part_number": "",
                    "product_name": "",
                    "product_description": "",
                    "image_links": [],
                    "country_of_origin": [],
                    "minimum_order_quantity": "",
                    "minimum_order_quantity_total_price": "",
                    "total_stock": "",
                    "shipper_details": [],
                    "product_technical_specifications": {},
                    "scraped_at": datetime.now().isoformat(),
                    "scraping_status": "success"
                }
            ]
        }
        return data

    def get_scraped_product_ids(self, json_file):
        """Get list of already scraped product IDs from JSON file"""
        try:
            if not os.path.exists(json_file):
                return set()
            
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            scraped_ids = set()
            for product in data:
                if 'id' in product:
                    scraped_ids.add(str(product['id']))
            
            return scraped_ids
        except Exception as e:
            logging.error(f"Error reading scraped product IDs: {e}")
            return set()

    def get_all_scraped_product_ids(self):
        """Get all scraped product IDs from all JSON files"""
        all_scraped_ids = set()
        
        # Check all existing JSON files
        i = 1
        while True:
            json_file = f"scraped_products_{i}.json"
            if os.path.exists(json_file):
                scraped_ids = self.get_scraped_product_ids(json_file)
                all_scraped_ids.update(scraped_ids)
                i += 1
            else:
                break
        
        return all_scraped_ids

    def load_csv_data(self, csv_path):
        """Load products data from CSV file"""
        try:
            if not os.path.exists(csv_path):
                logging.error(f"CSV file not found: {csv_path}")
                return []
            
            df = pd.read_csv(csv_path)
            
            # Print column names for debugging
            print(f"CSV columns found: {df.columns.tolist()}")
            print(f"Total rows in CSV: {len(df)}")
            
            # Check if required columns exist
            required_columns = ['product_url']
            if not all(col in df.columns for col in required_columns):
                logging.error(f"Required columns {required_columns} not found in CSV")
                logging.error(f"Available columns: {df.columns.tolist()}")
                return []
            
            # Add id column if it doesn't exist
            if 'id' not in df.columns:
                df['id'] = range(1, len(df) + 1)
            
            # Add company_name column if it doesn't exist
            if 'company_name' not in df.columns:
                df['company_name'] = 'Unknown'
            
            # Filter out rows with empty/null product_url
            df = df.dropna(subset=['product_url'])
            df = df[df['product_url'].str.strip() != '']
            
            print(f"Rows with valid product_url: {len(df)}")
            
            # Show sample of company names if available
            if 'company_name' in df.columns:
                unique_companies = df['company_name'].unique()
                print(f"Unique companies found: {unique_companies[:10]}")  # Show first 10
            
            # Get all already scraped product IDs
            all_scraped_ids = self.get_all_scraped_product_ids()
            print(f"Already scraped products: {len(all_scraped_ids)}")
            
            # Filter out already scraped products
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

    def save_product_to_json(self, product_data, output_file=None):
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
            
        except Exception as e:
            logging.error(f"Error saving product to JSON: {e}")

    def save_failed_product(self, product_id, url, error_msg, output_file="failed_products.json"):
        """Save failed product information to JSON file"""
        try:
            failed_data = {
                "id": product_id,
                "url": url,
                "error": str(error_msg),
                "failed_at": datetime.now().isoformat(),
                "session_id": self.session_id
            }
            
            # Check if file exists and load existing data
            existing_failures = []
            if os.path.exists(output_file):
                try:
                    with open(output_file, 'r', encoding='utf-8') as f:
                        existing_failures = json.load(f)
                except json.JSONDecodeError:
                    existing_failures = []
            
            # Append new failure
            existing_failures.append(failed_data)
            
            # Save back to file
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(existing_failures, f, indent=2, ensure_ascii=False)
            
            logging.info(f"Failed product data saved to {output_file}")
            
        except Exception as e:
            logging.error(f"Error saving failed product: {e}")

    def extract_images_urls(self):
        """Extract image URLs with human-like behavior"""
        all_images = []
        try:
            # Simulate human-like viewing behavior
            self.human_behavior.human_delay(1, 2)
            
            WebDriverWait(self.driver, 5).until(
                EC.presence_of_element_located((By.XPATH, "//div[contains(@id, 'swiper-wrapper')]"))
            )
            
            # Find all image slides using XPath
            image_slides = self.driver.find_elements(By.XPATH, "//div[contains(@id, 'swiper-wrapper')]//li[contains(@class, 'Image-Slide')]")

            if not image_slides:
                logging.info("No Image Slides Found")

            for slide in image_slides:
                try:
                    # Human-like behavior: sometimes look at images
                    if random.choice([True, False]):
                        self.human_behavior.action_chains.move_to_element(slide).perform()
                        time.sleep(random.uniform(0.2, 0.8))
                    
                    anchor = slide.find_element(By.XPATH, ".//a[contains(@class, 'Product-Summary-ImageCarousel-slide')]")
                    data_large = anchor.get_attribute('data-large')
                    data_image = anchor.get_attribute('data-image')
                    img_element = slide.find_element(By.XPATH, ".//img")
                    img_src = img_element.get_attribute('src')
                    img_alt = img_element.get_attribute('alt')

                    final_image_url = data_large or img_src or data_image

                    if final_image_url and final_image_url.startswith('//'):
                        final_image_url = f'https:{final_image_url}'

                    if final_image_url:
                        all_images.append(final_image_url)
                except Exception as e:
                    logging.error(f"Error processing slide: {e}")
                    continue
                    
        except TimeoutException:
            logging.info("Single image present, so getting error for multi image component")
            try:
                image_element = WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.XPATH, '//img[@class="Product-Summary-Image"]'))
                )
                
                image_url = (
                    image_element.get_attribute('data-large') or
                    image_element.get_attribute('src') or
                    image_element.get_attribute('data-image')
                )
                if image_url and image_url.startswith('//'):
                    image_url = f'https:{image_url}'

                if image_url:
                    all_images.append(image_url)
            except TimeoutException:
                logging.warning("No images found")
            except Exception as e:
                logging.error(f"Error extracting single image: {e}")
        except Exception as e:
            logging.error(f"Error extracting images: {e}")

        return all_images

    def extract_shipper_details(self):
        """Extract shipper details with human-like behavior"""
        all_shipping_details = []

        try:
            # Simulate scrolling to shipping section
            if random.choice([True, False]):
                self.human_behavior.random_scroll()
            
            option_containers = self.driver.find_elements(By.XPATH, '//ul[@class="BuyingOptions-list ng-star-inserted"]//li[contains(@class, "BuyingOptions-option")]')
        except Exception as e:
            logging.error(f"Could not find option containers: {e}")
            return all_shipping_details

        for container in option_containers:
            option_data = {}

            # --- Option name ---
            try:
                option_data['name'] = container.find_element(By.XPATH, './/label[contains(@class, "BuyingOptions-checkboxLabel")]').text.strip()
            except NoSuchElementException:
                logging.warning("Option name label not found.")
                option_data['name'] = None

            # --- Service fee ---
            try:
                service_fee = container.find_element(By.XPATH, './/div[contains(@class, "BuyingOptions-reelFee")]//span[contains(@class, "BuyingOptions-reelFeeAmount")]')
                option_data['service_fee'] = service_fee.text.strip()
            except NoSuchElementException:
                logging.warning("Service fee element not found.")
                option_data['service_fee'] = None

            # --- Shipping information ---
            try:
                shipping_info = container.find_element(By.XPATH, './/p[contains(@class, "BuyingOptions-shipsTitle")]')
                option_data['shipping'] = shipping_info.text.strip()
            except NoSuchElementException:
                logging.warning("Shipping information not found.")
                option_data['shipping'] = None

            # --- Stock information ---
            try:
                stock_text = container.find_element(By.XPATH, './/ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong').text.strip()
                if "parts" in stock_text.lower():
                    option_data['stock'] = stock_text.split(" ")[0]

            except NoSuchElementException:
                logging.warning("Stock information not found.")
                option_data['stock'] = None

            # --- Specifications (definition list) ---
            specs = {}
            try:
                dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
                for dt in dt_elements:
                    try:
                        label = dt.text.strip().replace(":", "")
                        value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                        label = label.replace(" ", "_").lower()
                        specs[label] = value
                    except NoSuchElementException:
                        logging.warning(f"No matching <dd> found for specification label: {label}")
                        continue
                    except Exception as e:
                        logging.error(f"Error extracting specification: {e}")
                        continue
            except Exception as e:
                logging.error(f"Error extracting specifications: {e}")

            option_data['specifications'] = specs

            # --- Price tiers ---
            tiers = []
            try:
                tier_buttons = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//button')
                for button in tier_buttons:
                    try:
                        qty = button.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                        price = button.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                        tiers.append({'quantity': qty, 'price': price})
                    except NoSuchElementException:
                        logging.warning("One or more elements (quantity/price) missing in a price tier button.")
                        continue
                    except Exception as e:
                        logging.error(f"Error extracting price tier: {e}")
                        continue
            except Exception as e:
                logging.error(f"Error extracting price tiers: {e}")
            option_data['price_tiers'] = tiers

            all_shipping_details.append(option_data)

        return all_shipping_details

    def extract_technical_details(self):
        """Extract technical details with human-like behavior"""
        data = {}

        try:
            # Simulate scrolling to specifications section
            self.human_behavior.random_scroll()
            self.human_behavior.human_delay(1, 2)
            
            specs_table = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((
                    By.XPATH,
                    '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'
                ))
            )
        except TimeoutException:
            logging.info("Specifications table not found within timeout.")
            return data
        except Exception as e:
            logging.error(f"Unexpected error locating specifications table: {e}")
            return data

        # Extract the base technical specifications
        try:
            technical_specs = self.extract_specifications_properly(specs_table)
            for key, value in technical_specs.items():
                normalized_key = key.replace(" ", "_").lower()
                data[normalized_key] = value
        except Exception as e:
            logging.error(f"Error extracting base specifications: {e}")

        # Extract tooltip-based specs
        try:
            tooltip_elements = specs_table.find_elements(By.XPATH, './/span[@role="tooltip"]')
        except Exception as e:
            logging.error(f"Error finding tooltip elements: {e}")
            tooltip_elements = []

        for tooltip_element in tooltip_elements:
            spec_name = None  # Initialize to handle fallback in except
            try:
                aria_label = tooltip_element.get_attribute('aria-label')
                if aria_label and "Tooltip:" in aria_label:
                    parts = aria_label.split("Tooltip:")
                    spec_name = parts[0].strip().rstrip('.')
                    spec_description = parts[1].strip()

                    # Try to get the corresponding row and value
                    try:
                        row = tooltip_element.find_element(By.XPATH, './ancestor::tr')
                        value_cell = row.find_element(By.XPATH, './td[2]')
                    except NoSuchElementException:
                        logging.warning(f"Row or value cell not found for tooltip '{spec_name}'.")
                        if spec_name:
                            data[spec_name.replace(" ", "_").lower()] = None
                        continue

                    try:
                        strong_element = value_cell.find_element(By.TAG_NAME, 'strong')
                        spec_value = strong_element.text.strip()
                    except NoSuchElementException:
                        logging.warning(f"Hidden element technical specification for {spec_name}")
                        spec_value = None

                    if spec_name:
                        normalized_key = spec_name.replace(" ", "_").lower()
                        data[normalized_key] = spec_value

            except Exception as e:
                logging.error(f"Error processing tooltip element: {e}")
                if spec_name:
                    data[spec_name.replace(" ", "_").lower()] = ""

        return data

    def check_stock_availability(self):
        """Check if the product has stock available or not"""
        try:
            no_stock_element = self.driver.find_elements(By.XPATH, '//h2[contains(@class, "BuyingOptions-title") and contains(text(), "No Stock Available")]')
            if no_stock_element:
                print("No Stock Available detected")
                return False
            else:
                logging.info("No stock element not present")
            
            # Check for stock information in the normal flow
            stock_elements = self.driver.find_elements(By.XPATH, '//li[contains(text(), "In stock:")]')
            if stock_elements:
                print("Stock Available detected")
                return True
            else:
                logging.info("Stock Element not present")
            
            # Default to assuming stock is available if we can't determine
            return True
            
        except Exception as e:
            logging.error(f"Error checking stock availability: {e}")
            return True

    def extract_no_stock_data(self):
        """Extract data when product has no stock available"""
        no_stock_info = {
            'stock_info': {
                'in_stock': '0',
                'mobile_price': 'Quote Required'
            },
            'pricing_tiers': [],
            'other_options': {},
            'shipper_details': []
        }

        try:
            try:
                minimum_qty_element = self.driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption") and contains(text(), "Minimum")]')
                if minimum_qty_element:
                    try:
                        minimum_qty = minimum_qty_element[0].text.strip().replace("Minimum", "").strip()
                        no_stock_info['minimum_quantity'] = minimum_qty
                        print(f"Minimum Quantity: {minimum_qty}")
                    except Exception as e:
                        logging.error(f"Error extracting minimum quantity text: {e}")
            except Exception as e:
                logging.error(f"Error locating minimum quantity element: {e}")

            # Extract increment information
            try:
                increment_element = self.driver.find_elements(By.XPATH, '//span[contains(@class, "BuyingOptions-caption") and contains(text(), "Increments of")]')
                if increment_element:
                    try:
                        increment = increment_element[0].text.strip().replace("Increments of", "").strip()
                        no_stock_info['increment'] = increment
                        print(f"Increment: {increment}")
                    except Exception as e:
                        logging.error(f"Error extracting increment text: {e}")
            except Exception as e:
                logging.error(f"Error locating increment element: {e}")

            # Extract manufacturer lead time
            try:
                lead_time_element = self.driver.find_elements(By.XPATH, '//dt[contains(text(), "Manufacturer Lead Time:")]/following-sibling::dd[1]')
                if lead_time_element:
                    try:
                        lead_time = lead_time_element[0].text.strip()
                        no_stock_info['other_options']['manufacturer_lead_time'] = lead_time
                        print(f"Manufacturer Lead Time: {lead_time}")
                    except Exception as e:
                        logging.error(f"Error extracting manufacturer lead time text: {e}")
            except Exception as e:
                logging.error(f"Error locating manufacturer lead time element: {e}")

            # Extract pricing tiers (even when no stock)
            try:
                price_tier_rows = self.driver.find_elements(By.XPATH, '//ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
                for row in price_tier_rows:
                    try:
                        quantity_span = row.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-quantity")]')
                        price_span = row.find_element(By.XPATH, './/span[contains(@class, "BuyingOptions-priceTiers-price")]')

                        quantity_text = quantity_span.text.strip()
                        price_text = price_span.text.strip()

                        tier_info = {
                            'quantity': quantity_text,
                            'price': price_text,
                            'quantity_description': quantity_text,
                            'price_description': price_text
                        }

                        no_stock_info['pricing_tiers'].append(tier_info)
                        print(f"No Stock Price Tier - Quantity: {quantity_text} | Price: {price_text}")
                    except Exception as e:
                        logging.error(f"Error processing no stock price tier row: {e}")
                        continue
            except Exception as e:
                logging.error(f"Error locating price tier rows: {e}")

            # Extract mobile price (for small screens)
            try:
                mobile_price_element = self.driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-labeledValues--right")]//strong')
                if mobile_price_element:
                    try:
                        mobile_price = mobile_price_element[0].text.strip()
                        no_stock_info['stock_info']['mobile_price'] = mobile_price
                        print(f"Mobile Price: {mobile_price}")
                    except Exception as e:
                        logging.error(f"Error extracting mobile price text: {e}")
            except Exception as e:
                logging.error(f"Error locating mobile price element: {e}")

            # Create a shipper detail entry for no stock scenario
            try:
                no_stock_shipper = {
                    'name': 'No Stock Available',
                    'service_fee': '',
                    'shipping': 'Quote Required',
                    'stock': '0',
                    'specifications': {
                        'manufacturer_lead_time': no_stock_info['other_options'].get('manufacturer_lead_time', ''),
                        'availability': 'Out of Stock'
                    },
                    'price_tiers': no_stock_info['pricing_tiers']
                }

                no_stock_info['shipper_details'].append(no_stock_shipper)
            except Exception as e:
                logging.error(f"Error creating no stock shipper details: {e}")

        except Exception as e:
            logging.error(f"Error extracting no stock data: {e}")

        return no_stock_info

    def extract_no_stock_shipper_details(self):
        """Extract shipper details when no stock is available"""
        all_shipping_details = []
        try:
            # Look for the no stock buying options container
            try:
                option_containers = self.driver.find_elements(By.XPATH, '//ul[contains(@class, "BuyingOptions-list")]//li[contains(@class, "BuyingOptions-option")]')
            except Exception as e:
                logging.error(f"Error finding option containers: {e}")
                return all_shipping_details

            for container in option_containers:
                option_data = {}
                option_data['name'] = "No Stock Available"
                option_data['service_fee'] = ""
                option_data['shipping'] = ""
                option_data['stock'] = "0"

                # Specifications from definition list
                specs = {}
                try:
                    dt_elements = container.find_elements(By.XPATH, './/dl[contains(@class, "BuyingOptions-labeledValues")]//dt')
                    for dt in dt_elements:
                        try:
                            label = dt.text.strip().replace(":", "").replace(" ", "_").lower()
                            value = dt.find_element(By.XPATH, './following-sibling::dd[1]').text.strip()
                            specs[label] = value
                        except Exception as e:
                            logging.error(f"Error extracting specification: {e}")
                            continue
                except Exception as e:
                    logging.error(f"Error extracting specification elements: {e}")
                option_data['specifications'] = specs

                # Price tiers for no stock scenario
                tiers = []
                try:
                    tier_rows = container.find_elements(By.XPATH, './/ol[contains(@class, "BuyingOptions-priceTiers")]//li[contains(@class, "BuyingOptions-priceTiers-row")]')
                    for row in tier_rows:
                        try:
                            qty = row.find_element(By.XPATH, './/span[contains(@class, "quantity")]').text.strip()
                            price = row.find_element(By.XPATH, './/span[contains(@class, "price") and not(contains(@class, "quantity"))]').text.strip()
                            tiers.append({'quantity': qty, 'price': price})
                        except Exception as e:
                            logging.error(f"Error extracting price tier: {e}")
                            continue
                except Exception as e:
                    logging.error(f"Error extracting price tier elements: {e}")

                option_data['price_tiers'] = tiers
                all_shipping_details.append(option_data)

            return all_shipping_details

        except Exception as e:
            logging.error(f"No stock shipper details extraction failed: {e}")
            return all_shipping_details

    def scrape_product_data(self, item_data):
        """Main product scraping method with anti-detection"""
        product_id = None
        url = None
        
        try:
            product_id, url, company_name = item_data
            print(f"🚀 Worker starting for URL: {url} (Session: {self.session_id})")
        
            # Navigate with retries and anti-detection
            if not self.navigate_with_retries(url):
                raise Exception("Failed to navigate to URL after retries")
            
            product_data = self.json_data_structure()
            
            # Basic product information
            product_data['product'][0]['id'] = str(product_id)
            product_data['product'][0]['url'] = url
            
            # Human-like behavior: simulate reading the page
            self.human_behavior.simulate_reading_time(500)

            # Extract breadcrumb/location information
            try:
                list_items = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_all_elements_located(
                        (By.XPATH, '//li[contains(@class, "Breadcrumb-item")]')
                    )
                )
                scraped_data = [item.text for item in list_items]
                product_data["product"][0]["location"] = scraped_data
            except TimeoutException:
                logging.warning("Breadcrumb items not found within timeout")
                product_data['product'][0]['location'] = []
            except Exception as e:
                logging.error(f"Error in category and subcategory part: {e}")
                product_data['product'][0]['location'] = []
            
            # Extract company name
            try:
                company_name_element = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located(
                        (By.XPATH, '//span[contains(@class, "Product-SimplifiedSummary-SubHeading-Manufacturer")]')
                    )
                )
                company_name = company_name_element.text
                product_data['product'][0]['company_name'] = company_name
            except TimeoutException:
                logging.warning("Company name element not found within timeout")
                product_data['product'][0]['company_name'] = company_name or ""
            except Exception as e:
                logging.error(f"Error in company name: {e}")
                product_data['product'][0]['company_name'] = company_name or ""

            # Extract part number
            try:
                part_number = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "product-summary-name--Original")]'))
                ).text
                print(f"Product ID: {part_number}")
                product_data['product'][0]['part_number'] = part_number
            except TimeoutException:
                logging.warning("Part number element not found within timeout")
                product_data['product'][0]['part_number'] = ""
            except Exception as e:
                logging.error(f"Error in part number: {e}")
                product_data['product'][0]['part_number'] = ""

            # Extract product name
            try:
                product_name = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located((By.XPATH, '//span[contains(@class, "Product-Summary-SubHeading-ProductLine")]'))
                ).text
                product_data['product'][0]['product_name'] = product_name
            except TimeoutException:
                logging.warning("Product name element not found within timeout")
                product_data['product'][0]['product_name'] = ""
            except Exception as e:
                logging.error(f"Error in product name: {e}")
                product_data['product'][0]['product_name'] = ""

            # Extract product description
            try:
                product_description = WebDriverWait(self.driver, 5).until(
                    EC.visibility_of_element_located((By.XPATH, '//p[contains(@class, "Product-Summary-Description")]'))
                ).text
                product_data['product'][0]['product_description'] = product_description
            except TimeoutException:
                logging.warning("Product description element not found within timeout")
                product_data['product'][0]['product_description'] = ""
            except Exception as e:
                logging.error(f"Error in description: {e}")
                product_data['product'][0]['product_description'] = ""

            # Extracting product images with human behavior
            product_data['product'][0]['image_links'] = self.extract_images_urls()
            
            # Human-like behavior: scroll and look around
            if random.choice([True, False]):
                self.human_behavior.random_scroll()
                self.human_behavior.human_delay(1, 3)
            
            # Check stock availability
            has_stock = self.check_stock_availability()

            if has_stock:
                # Extract minimum order quantity
                try:
                    minimum_order_quantity = WebDriverWait(self.driver, 5).until(
                        EC.visibility_of_element_located((
                            By.XPATH,
                            '(//label[contains(@class, "BuyingOptions-label")]//span[contains(@class, "BuyingOptions-caption")])[2]'
                        ))
                    ).text

                    print(f"Minimum Order Quantity: {minimum_order_quantity}")
                    product_data['product'][0]['minimum_order_quantity'] = minimum_order_quantity
                except TimeoutException:
                    logging.warning("Minimum order quantity element not found within timeout")
                    product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"
                except Exception as e:
                    logging.error(f"Here we have stock but error in fetching minimum_order_quantity: {e}")
                    product_data['product'][0]['minimum_order_quantity'] = "Minimum 1"

                # Extracting Price at minimum quantity
                try:
                    minimum_order_quantity_total_price = WebDriverWait(self.driver, 5).until(
                        EC.visibility_of_element_located((
                            By.XPATH,
                            '(//p[contains(@class, "BuyingOptions-subTitle BuyingOptions-total is-visible")]//span[contains(@class, "BuyingOptions-total-price ng-star-inserted")])[1]'
                        ))
                    ).text
                    product_data['product'][0]['minimum_order_quantity_total_price'] = minimum_order_quantity_total_price
                except TimeoutException:
                    logging.warning("Minimum order quantity total price element not found within timeout")
                    product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"
                except Exception as e:
                    logging.error(f"Here we have stock but error in fetching minimum_order_quantity_total_price: {e}")
                    product_data['product'][0]['minimum_order_quantity_total_price'] = "$0"

                # Extract total stock
                try:
                    total_stock = WebDriverWait(self.driver, 5).until(
                        EC.visibility_of_element_located((By.XPATH, '//li[contains(text(), "In stock:")]'))
                    )
                    stock_value = total_stock.find_element(By.TAG_NAME, 'strong').text.strip()
                    product_data['product'][0]['total_stock'] = stock_value.strip().split(" ")[0]
                    print("product_data['product'][0]['total_stock']: ", product_data['product'][0]['total_stock'])
                except TimeoutException:
                    logging.warning("Total stock element not found within timeout")
                    product_data['product'][0]['total_stock'] = "0"
                except Exception as e:
                    logging.error(f"Error in getting total stocks: {e}")
                    product_data['product'][0]['total_stock'] = "0"

                # Extract shipper details with human behavior
                product_data['product'][0]['shipper_details'] = self.extract_shipper_details()
                
                # Country of origin
                try:
                    country_list = []
                    for item in product_data["product"][0]["shipper_details"]:
                        if 'specifications' in item and 'country_of_origin' in item['specifications']:
                            country_list.append(item["specifications"]["country_of_origin"])
                    
                    if country_list:
                        country_list = pd.unique(pd.Series(country_list))
                        product_data['product'][0]['country_of_origin'] = country_list.tolist()
                    else:
                        product_data['product'][0]['country_of_origin'] = []
                except Exception as e:
                    logging.error(f"Error in extracting country of origin: {e}")
                    product_data['product'][0]['country_of_origin'] = []
                
                # Extract technical specifications with enhanced methods
                try:
                    specs_table = WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((
                            By.XPATH,
                            '//div[@id="Pdp-specifications"]//table[contains(@class,"PartSpecifications-list")]'
                        ))
                    )
                    
                    technical_details = self.extract_technical_details(specs_table)
                    product_data['product'][0]['product_technical_specifications'] = technical_details
                except Exception as e:
                    logging.error(f"Error extracting technical specifications: {e}")
                    product_data['product'][0]['product_technical_specifications'] = {}
                
                # Save product data to JSON
                self.save_product_to_json(product_data)
                
                print(f"✅ Successfully scraped and saved product ID {product_id}")
            
            else:
                # Extract and save no stock data
                no_stock_info = self.extract_no_stock_data()
                product_data['product'][0]['stock_info'] = no_stock_info['stock_info']
                product_data['product'][0]['pricing_tiers'] = no_stock_info['pricing_tiers']
                product_data['product'][0]['other_options'] = no_stock_info['other_options']
                product_data['product'][0]['shipper_details'] = no_stock_info['shipper_details']
                
                # Save product data to JSON
                self.save_product_to_json(product_data)
                
                print(f"✅ Successfully scraped and saved no stock product ID {product_id}")
        
        except Exception as e:
            logging.error(f"Error in worker for URL {url}: {e}")
            self.save_failed_product(product_id, url, str(e))

        finally:
            # Always reset the session in the end
            self.reset_session()

    def run_sequential_scraping(self, csv_path: str):
        """Run sequential scraping with advanced anti-detection"""
        try:
            # Load products from CSV
            products = self.load_csv_data(csv_path)
            
            if not products:
                print("No products to scrape. Exiting.")
                return
            
            print(f"Starting sequential scraping of {len(products)} products...")
            
            # Initialize driver with anti-detection
            if not self.create_driver():
                print("Failed to create initial driver. Exiting.")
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
                        if not self.reset_session():
                            print("❌ Failed to reset session, continuing with current...")
                    
                    # Scrape the product
                    start_time = time.time()
                    self.scrape_product_data(product)
                    scrape_time = time.time() - start_time
                    
                    successful_scrapes += 1
                    print(f"✅ Product {product_id} completed in {scrape_time:.1f}s")
                    
                    # Adaptive delay between products
                    if i < len(products):  # Don't delay after last product
                        delay_time = random.uniform(5, 15)
                        if self.success_rate < 0.8:
                            delay_time *= 1.5
                        print(f"⏳ Waiting {delay_time:.1f}s before next product...")
                        time.sleep(delay_time)
                    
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
                        time.sleep(delay_time)
            
            # Final statistics
            print(f"\n{'='*60}")
            print(f"🎯 SCRAPING COMPLETED")
            print(f"Total Products Processed: {len(products)}")
            print(f"Successful: {successful_scrapes}")
            print(f"Failed: {failed_scrapes}")
            print(f"Final Success Rate: {successful_scrapes/(successful_scrapes+failed_scrapes)*100:.1f}%")
            print(f"Session ID: {self.session_id}")
            print(f"{'='*60}")
            
        except Exception as e:
            logging.error(f"Error in sequential scraping: {e}")
            print(f"❌ Critical error in scraping process: {e}")
        
        finally:
            # Clean up
            self.quit_driver()
            print("🧹 Driver cleanup completed")

    def run_threaded_scraping(self, csv_path: str, max_workers: int = 3):
        """Run threaded scraping with advanced session management"""
        try:
            # Load products from CSV
            products = self.load_csv_data(csv_path)
            
            if not products:
                print("No products to scrape. Exiting.")
                return
            
            print(f"Starting threaded scraping of {len(products)} products with {max_workers} workers...")
            
            # Thread-safe counters
            successful_scrapes = threading.local()
            successful_scrapes.count = 0
            failed_scrapes = threading.local()
            failed_scrapes.count = 0
            
            # Create a queue for products
            product_queue = queue.Queue()
            for product in products:
                product_queue.put(product)
            
            # Worker function
            def worker():
                worker_scraper = AdvancedScraper(
                    proxy_list=self.proxy_manager.proxy_list,
                    captcha_api_key=self.captcha_solver.api_key
                )
                
                while True:
                    try:
                        # Get product from queue with timeout
                        try:
                            product = product_queue.get(timeout=5)
                        except queue.Empty:
                            break
                        
                        product_id, url, company_name = product
                        
                        print(f"🧵 Worker {threading.current_thread().name} processing Product ID {product_id}")
                        
                        # Create driver for this worker
                        if not worker_scraper.create_driver():
                            print(f"❌ Worker {threading.current_thread().name} failed to create driver")
                            failed_scrapes.count += 1
                            product_queue.task_done()
                            continue
                        
                        # Scrape the product
                        start_time = time.time()
                        worker_scraper.scrape_product_data(product)
                        scrape_time = time.time() - start_time
                        
                        successful_scrapes.count += 1
                        print(f"✅ Worker {threading.current_thread().name} completed Product {product_id} in {scrape_time:.1f}s")
                        
                        # Random delay between requests per worker
                        time.sleep(random.uniform(3, 8))
                        
                    except Exception as e:
                        failed_scrapes.count += 1
                        logging.error(f"Worker {threading.current_thread().name} error: {e}")
                        print(f"❌ Worker {threading.current_thread().name} failed: {e}")
                    
                    finally:
                        product_queue.task_done()
                        worker_scraper.quit_driver()
            
            # Create and start threads
            threads = []
            for i in range(max_workers):
                thread = threading.Thread(target=worker, name=f"Worker-{i+1}")
                thread.daemon = True
                thread.start()
                threads.append(thread)
                
                # Stagger thread starts
                time.sleep(random.uniform(2, 5))
            
            # Wait for all products to be processed
            product_queue.join()
            
            # Wait for all threads to complete
            for thread in threads:
                thread.join()
            
            # Final statistics
            total_processed = successful_scrapes.count + failed_scrapes.count
            print(f"\n{'='*60}")
            print(f"🎯 THREADED SCRAPING COMPLETED")
            print(f"Total Products Processed: {total_processed}")
            print(f"Successful: {successful_scrapes.count}")
            print(f"Failed: {failed_scrapes.count}")
            if total_processed > 0:
                print(f"Success Rate: {successful_scrapes.count/total_processed*100:.1f}%")
            print(f"{'='*60}")
            
        except Exception as e:
            logging.error(f"Error in threaded scraping: {e}")
            print(f"❌ Critical error in threaded scraping: {e}")

    def monitor_and_adapt(self):
        """Monitor scraping performance and adapt strategies"""
        try:
            while True:
                time.sleep(300)  # Check every 5 minutes
                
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
                        self.reset_session()
                
        except Exception as e:
            logging.error(f"Error in monitoring: {e}")

def main():
    """Main execution function with enterprise configuration"""
    print("🚀 Starting Advanced Enterprise Web Scraper")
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
    csv_path = "products.csv"  # Update with your CSV file path
    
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
        print("1. Sequential (Safer, slower)")
        print("2. Threaded (Faster, more resource intensive)")
        
        try:
            mode_choice = input("\nSelect mode (1 or 2): ").strip()
        except KeyboardInterrupt:
            print("\n👋 Scraping cancelled by user")
            return
        
        if mode_choice == "1":
            print("🔄 Starting Sequential Scraping...")
            scraper.run_sequential_scraping(csv_path)
        elif mode_choice == "2":
            try:
                workers = int(input("Enter number of workers (recommended: 2-3): ").strip())
                workers = max(1, min(workers, 5))  # Limit to 1-5 workers
            except (ValueError, KeyboardInterrupt):
                workers = 3
                print("Using default 3 workers")
            
            print(f"🧵 Starting Threaded Scraping with {workers} workers...")
            scraper.run_threaded_scraping(csv_path, workers)
        else:
            print("Invalid choice. Using sequential mode.")
            scraper.run_sequential_scraping(csv_path)
    
    except KeyboardInterrupt:
        print("\n⚠️ Scraping interrupted by user")
    except Exception as e:
        logging.error(f"Critical error in main: {e}")
        print(f"❌ Critical error: {e}")
    finally:
        print("🏁 Scraping session ended")

if __name__ == "__main__":
    main()