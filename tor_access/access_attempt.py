import os
import time
import subprocess
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.proxy import Proxy, ProxyType
import tempfile
import atexit
import socket
import psutil
import signal

class TorSeleniumScraper:
    def __init__(self, country_code=None, tor_path=None):
        """
        Initialize Tor Selenium Scraper
        
        Args:
            country_code (str): 2-letter country code for exit nodes (e.g., 'US', 'DE', 'GB')
            tor_path (str): Path to Tor installation directory
        """
        self.country_code = country_code
        self.tor_process = None
        self.driver = None
        self.tor_port = 9050
        self.control_port = 9051
        self.data_dir = None
        
        # Kill any existing Tor processes
        self.kill_existing_tor()
        
        # Default Tor paths - adjust based on your installation
        if tor_path:
            self.tor_path = tor_path
        else:
            # Common Tor Browser paths
            possible_paths = [
                r"C:\Users\{}\Desktop\Tor Browser\Browser\TorBrowser".format(os.getenv('USERNAME')),
                r"C:\Users\{}\AppData\Local\Tor Browser\Browser\TorBrowser".format(os.getenv('USERNAME')),
                r"C:\Tor Browser\Browser\TorBrowser",
                r"C:\Program Files\Tor Browser\Browser\TorBrowser",
                "/Applications/Tor Browser.app/Contents/Resources/TorBrowser",
                "/usr/bin",  # For system-installed Tor
                "/opt/tor"
            ]
            
            self.tor_path = None
            for path in possible_paths:
                if os.path.exists(path):
                    self.tor_path = path
                    break
                    
        if not self.tor_path:
            raise Exception("Tor installation not found. Please install Tor Browser or specify tor_path parameter.")
            
        # Create data directory
        self.data_dir = tempfile.mkdtemp(prefix="tor_data_")
        
        # Register cleanup function
        atexit.register(self.cleanup)
    
    def kill_existing_tor(self):
        """Kill any existing Tor processes"""
        try:
            for proc in psutil.process_iter(['pid', 'name']):
                if 'tor' in proc.info['name'].lower():
                    try:
                        proc.kill()
                        print(f"Killed existing Tor process: {proc.info['pid']}")
                    except:
                        pass
        except:
            pass
        
        # Also try to free up the ports
        self.kill_process_on_port(self.tor_port)
        self.kill_process_on_port(self.control_port)
    
    def kill_process_on_port(self, port):
        """Kill process using specified port"""
        try:
            for conn in psutil.net_connections():
                if conn.laddr.port == port and conn.status == 'LISTEN':
                    try:
                        proc = psutil.Process(conn.pid)
                        proc.kill()
                        print(f"Killed process on port {port}")
                    except:
                        pass
        except:
            pass
    
    def is_port_free(self, port):
        """Check if port is free"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', port))
                return True
            except:
                return False
    
    def find_free_ports(self):
        """Find free ports for Tor"""
        base_port = 9050
        while not self.is_port_free(base_port):
            base_port += 1
        self.tor_port = base_port
        
        control_port = base_port + 1
        while not self.is_port_free(control_port):
            control_port += 1
        self.control_port = control_port
        
        print(f"Using Tor port: {self.tor_port}, Control port: {self.control_port}")
    
    def create_torrc_config(self):
        """Create custom torrc configuration file"""
        # Find free ports
        self.find_free_ports()
        
        torrc_content = f"""# Basic Tor configuration
SocksPort 127.0.0.1:{self.tor_port}
ControlPort 127.0.0.1:{self.control_port}

# Data directory
DataDirectory {self.data_dir.replace(os.sep, '/')}

# Security and performance settings
CookieAuthentication 0
HashedControlPassword 16:872860B76453A77D60CA2BB8C1A7042072093276A3D701AD684053EC4C

# Connection settings
SocksTimeout 30
CircuitBuildTimeout 30
KeepalivePeriod 60
NewCircuitPeriod 30
MaxCircuitDirtiness 600

# Performance settings
NumEntryGuards 3
NumDirectoryGuards 3
GuardLifetime 30 days

# Disable some features for better performance
DisableDebuggerAttachment 0
SafeLogging 0

# Bridge settings (uncomment if needed)
# UseBridges 1
# Bridge obfs4 [bridge_address]

"""
        
        if self.country_code:
            torrc_content += f"""# Exit node settings
ExitNodes {{{self.country_code}}}
StrictNodes 1
"""
        
        # Create temporary torrc file
        self.torrc_file = tempfile.NamedTemporaryFile(mode='w', suffix='.torrc', delete=False)
        self.torrc_file.write(torrc_content)
        self.torrc_file.close()
        
        print(f"Torrc config created: {self.torrc_file.name}")
        return self.torrc_file.name
    
    def start_tor(self):
        """Start Tor process with custom configuration"""
        try:
            torrc_path = self.create_torrc_config()
            
            # Determine Tor executable path
            if os.name == 'nt':  # Windows
                tor_exe_paths = [
                    os.path.join(self.tor_path, "Tor", "tor.exe"),
                    os.path.join(self.tor_path, "tor.exe"),
                    "tor.exe"  # If in PATH
                ]
            else:  # Linux/Mac
                tor_exe_paths = [
                    os.path.join(self.tor_path, "tor"),
                    "/usr/bin/tor",
                    "/usr/local/bin/tor",
                    "tor"  # If in PATH
                ]
            
            tor_exe = None
            for path in tor_exe_paths:
                if os.path.exists(path) or path in ["tor", "tor.exe"]:
                    tor_exe = path
                    break
            
            if not tor_exe:
                raise Exception(f"Tor executable not found. Searched paths: {tor_exe_paths}")
            
            print(f"Using Tor executable: {tor_exe}")
            
            # Start Tor process
            cmd = [tor_exe, "-f", torrc_path]
            
            if os.name == 'nt':
                # Windows
                self.tor_process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    cwd=os.path.dirname(tor_exe) if os.path.dirname(tor_exe) else None
                )
            else:
                # Linux/Mac
                self.tor_process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    preexec_fn=os.setsid
                )
            
            print("Starting Tor...")
            
            # Wait for Tor to start and check periodically
            max_wait_time = 60  # Maximum wait time in seconds
            check_interval = 2  # Check every 2 seconds
            waited = 0
            
            while waited < max_wait_time:
                if self.tor_process.poll() is not None:
                    # Process has terminated
                    stdout, stderr = self.tor_process.communicate()
                    print(f"Tor process terminated. Stdout: {stdout.decode()[:500]}")
                    print(f"Stderr: {stderr.decode()[:500]}")
                    raise Exception("Tor process terminated unexpectedly")
                
                # Check if we can connect to the SOCKS port
                if self.check_socks_port():
                    print(f"Tor SOCKS proxy is ready on port {self.tor_port}")
                    
                    # Now check actual connectivity
                    if self.check_tor_connection():
                        print("Tor connection verified!")
                        return True
                
                time.sleep(check_interval)
                waited += check_interval
                print(f"Waiting for Tor... ({waited}s)")
            
            raise Exception(f"Tor failed to start within {max_wait_time} seconds")
                
        except Exception as e:
            print(f"Error starting Tor: {e}")
            if self.tor_process:
                try:
                    self.tor_process.terminate()
                    self.tor_process.wait(timeout=5)
                except:
                    try:
                        self.tor_process.kill()
                    except:
                        pass
            return False
    
    def check_socks_port(self):
        """Check if SOCKS port is accessible"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('127.0.0.1', self.tor_port))
            sock.close()
            return result == 0
        except:
            return False
    
    def check_tor_connection(self):
        """Check if Tor is running and accessible"""
        try:
            import socks
            import urllib3.contrib.socks
            
            # Configure SOCKS proxy
            session = requests.Session()
            session.proxies = {
                'http': f'socks5://127.0.0.1:{self.tor_port}',
                'https': f'socks5://127.0.0.1:{self.tor_port}'
            }
            
            # Test connection with a simple HTTP site first
            try:
                response = session.get('http://httpbin.org/ip', timeout=15)
                if response.status_code == 200:
                    ip_info = response.json()
                    print(f"Tor IP (HTTP): {ip_info.get('origin', 'Unknown')}")
                    return True
            except:
                pass
            
            # Try with a different test site
            try:
                response = session.get('http://icanhazip.com', timeout=15)
                if response.status_code == 200:
                    ip = response.text.strip()
                    print(f"Tor IP: {ip}")
                    return True
            except:
                pass
                
            return False
                
        except ImportError:
            print("Installing required packages...")
            try:
                subprocess.check_call([
                    "pip", "install", "requests[socks]", "PySocks"
                ])
                return self.check_tor_connection()  # Retry after installation
            except:
                print("Failed to install required packages. Please run: pip install requests[socks] PySocks")
                return False
        except Exception as e:
            print(f"Tor connection check failed: {e}")
            return False
    
    def setup_chrome_with_tor(self):
        """Setup Chrome browser with Tor proxy"""
        chrome_options = Options()
        
        # Tor proxy configuration
        chrome_options.add_argument(f'--proxy-server=socks5://127.0.0.1:{self.tor_port}')
        
        # Additional Chrome options
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--disable-plugins')
        chrome_options.add_argument('--disable-web-security')
        chrome_options.add_argument('--allow-running-insecure-content')
        chrome_options.add_argument('--ignore-certificate-errors')
        chrome_options.add_argument('--ignore-ssl-errors')
        chrome_options.add_argument('--ignore-certificate-errors-spki-list')
        
        # Privacy options
        chrome_options.add_argument('--incognito')
        chrome_options.add_argument('--disable-logging')
        chrome_options.add_argument('--disable-default-browser-check')
        chrome_options.add_argument('--disable-infobars')
        
        # User agent
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        # Performance options
        chrome_options.add_argument('--disable-images')
        chrome_options.add_argument('--disable-javascript')  # Remove this line if you need JavaScript
        
        # Headless mode (uncomment if needed)
        # chrome_options.add_argument('--headless')
        
        try:
            # Try to find ChromeDriver
            chrome_driver_paths = [
                "chromedriver",  # If in PATH
                "chromedriver.exe",  # Windows
                r"C:\Program Files (x86)\chromedriver.exe",
                r"C:\chromedriver.exe",
                "/usr/local/bin/chromedriver",
                "/usr/bin/chromedriver"
            ]
            
            driver_path = None
            for path in chrome_driver_paths:
                try:
                    if path in ["chromedriver", "chromedriver.exe"]:
                        # Test if it's in PATH
                        subprocess.check_output([path, "--version"])
                        driver_path = path
                        break
                    elif os.path.exists(path):
                        driver_path = path
                        break
                except:
                    continue
            
            if driver_path:
                self.driver = webdriver.Chrome(executable_path=driver_path, options=chrome_options)
            else:
                # Try without specifying path (newer selenium versions)
                self.driver = webdriver.Chrome(options=chrome_options)
            
            print("Chrome browser started with Tor proxy")
            
            # Test the proxy connection
            try:
                self.driver.get("http://httpbin.org/ip")
                time.sleep(3)
                if "origin" in self.driver.page_source:
                    print("Chrome-Tor proxy connection verified!")
                    return True
            except Exception as e:
                print(f"Chrome-Tor proxy test failed: {e}")
                
            return True
            
        except Exception as e:
            print(f"Error starting Chrome: {e}")
            print("Make sure ChromeDriver is installed and in PATH")
            print("Download from: https://chromedriver.chromium.org/")
            return False
    
    def scrape_website(self, url, scraping_function=None):
        """
        Scrape a website using Tor
        
        Args:
            url (str): URL to scrape
            scraping_function (callable): Custom function to extract data from the page
        
        Returns:
            dict: Scraped data
        """
        if not self.driver:
            raise Exception("Browser not initialized. Call start_tor() and setup_chrome_with_tor() first.")
        
        try:
            print(f"Navigating to: {url}")
            self.driver.get(url)
            time.sleep(5)  # Wait for page to load
            
            # Default scraping if no custom function provided
            if scraping_function:
                return scraping_function(self.driver)
            else:
                return {
                    'title': self.driver.title,
                    'url': self.driver.current_url,
                    'page_source': self.driver.page_source[:1000] + "..." if len(self.driver.page_source) > 1000 else self.driver.page_source
                }
                
        except Exception as e:
            print(f"Error scraping {url}: {e}")
            return None
    
    def change_tor_identity(self):
        """Request new Tor identity (new circuit)"""
        try:
            s = socket.socket()
            s.settimeout(5)
            s.connect(('127.0.0.1', self.control_port))
            s.send(b'AUTHENTICATE "password"\r\n')
            response = s.recv(1024)
            s.send(b'SIGNAL NEWNYM\r\n')
            response = s.recv(1024)
            s.close()
            
            time.sleep(10)  # Wait for new circuit
            print("New Tor identity requested")
            return True
            
        except Exception as e:
            print(f"Error changing Tor identity: {e}")
            return False
    
    def cleanup(self):
        """Clean up resources"""
        print("Cleaning up...")
        
        if self.driver:
            try:
                self.driver.quit()
                print("Browser closed")
            except:
                pass
        
        if self.tor_process:
            try:
                if os.name == 'nt':
                    self.tor_process.terminate()
                else:
                    os.killpg(os.getpgid(self.tor_process.pid), signal.SIGTERM)
                
                self.tor_process.wait(timeout=5)
                print("Tor process terminated")
            except:
                try:
                    if os.name == 'nt':
                        self.tor_process.kill()
                    else:
                        os.killpg(os.getpgid(self.tor_process.pid), signal.SIGKILL)
                except:
                    pass
        
        # Clean up temporary files
        if hasattr(self, 'torrc_file'):
            try:
                os.unlink(self.torrc_file.name)
            except:
                pass
        
        if self.data_dir and os.path.exists(self.data_dir):
            try:
                import shutil
                shutil.rmtree(self.data_dir)
            except:
                pass


# Custom scraping function
def custom_scraping_function(driver):
    """
    Custom function to extract specific data from a webpage
    """
    try:
        # Extract all links
        links = driver.find_elements("tag name", "a")
        extracted_links = [link.get_attribute("href") for link in links if link.get_attribute("href")]
        
        # Extract page title
        title = driver.title
        
        # Extract meta description
        meta_desc = ""
        try:
            meta_element = driver.find_element("xpath", "//meta[@name='description']")
            meta_desc = meta_element.get_attribute("content")
        except:
            pass
        
        # Extract page text
        try:
            body_text = driver.find_element("tag name", "body").text
        except:
            body_text = ""
        
        return {
            'title': title,
            'meta_description': meta_desc,
            'links': extracted_links[:10],  # First 10 links
            'page_text': body_text[:500] + "..." if len(body_text) > 500 else body_text,
            'page_length': len(driver.page_source)
        }
        
    except Exception as e:
        print(f"Error in custom scraping: {e}")
        return None


def main():
    """Main function demonstrating usage"""
    
    # Initialize scraper
    print("Initializing Tor Selenium Scraper...")
    scraper = TorSeleniumScraper(country_code="US")  # Change country code as needed
    
    try:
        # Start Tor
        print("\n=== Starting Tor ===")
        if not scraper.start_tor():
            print("Failed to start Tor. Exiting.")
            return
        
        # Setup Chrome
        print("\n=== Setting up Chrome ===")
        if not scraper.setup_chrome_with_tor():
            print("Failed to setup Chrome. Exiting.")
            return
        
        # URLs to scrape
        urls_to_scrape = [
            "http://httpbin.org/ip",  # Check IP
            "https://www.rockauto.com/",     # Simple test site
            # Add your URLs here
        ]
        
        results = []
        
        print("\n=== Starting Scraping ===")
        for i, url in enumerate(urls_to_scrape):
            print(f"\n--- Scraping {i+1}/{len(urls_to_scrape)}: {url} ---")
            
            data = scraper.scrape_website(url, custom_scraping_function)
            
            if data:
                results.append({
                    'url': url,
                    'data': data
                })
                print(f"✓ Successfully scraped: {url}")
            else:
                print(f"✗ Failed to scrape: {url}")
            
            # Wait between requests
            time.sleep(3)
        
        # Print results
        print("\n" + "="*50)
        print("SCRAPING RESULTS")
        print("="*50)
        for result in results:
            print(f"\nURL: {result['url']}")
            print(f"Title: {result['data'].get('title', 'N/A')}")
            print(f"Links found: {len(result['data'].get('links', []))}")
            print(f"Page size: {result['data'].get('page_length', 0)} characters")
    
    except KeyboardInterrupt:
        print("\nScraping interrupted by user")
    
    except Exception as e:
        print(f"Error in main: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        scraper.cleanup()


if __name__ == "__main__":
    # Install required packages if not present
    try:
        import socks
    except ImportError:
        print("Installing required packages...")
        subprocess.check_call([
            "pip", "install", "requests[socks]", "PySocks", "psutil"
        ])
    
    main()