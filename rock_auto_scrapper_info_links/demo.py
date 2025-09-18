from tbselenium.tbdriver import TorBrowserDriver
import os
import time
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)

def test_tor_browser_path():
    """Test your specific Tor Browser path with correct parameters"""
    
    # Your Tor Browser path
    manual_tbb_path = r"C:\Users\Dhruv Goyal\Desktop\Tor Browser\Browser"
    
    logger.info("="*60)
    logger.info("TESTING TOR BROWSER PATH")
    logger.info("="*60)
    logger.info(f"Testing path: {manual_tbb_path}")
    
    # Check if path exists
    if not os.path.exists(manual_tbb_path):
        logger.error(f"❌ Path does not exist: {manual_tbb_path}")
        return False
    
    logger.info("✓ Path exists")
    
    # Check for firefox.exe
    firefox_exe = os.path.join(manual_tbb_path, "firefox.exe")
    if not os.path.exists(firefox_exe):
        logger.error(f"❌ firefox.exe not found at: {firefox_exe}")
        return False
    
    logger.info("✓ firefox.exe found")
    
    # Find profile path
    profile_path = None
    tor_browser_data = os.path.join(manual_tbb_path, "TorBrowser", "Data", "Browser")
    
    if os.path.exists(tor_browser_data):
        # Look for profile folders
        for item in os.listdir(tor_browser_data):
            if item.startswith("profile.") or item == "profile.default":
                profile_path = os.path.join(tor_browser_data, item)
                break
        
        # If no profile found, check for any folder
        if not profile_path:
            for item in os.listdir(tor_browser_data):
                item_path = os.path.join(tor_browser_data, item)
                if os.path.isdir(item_path):
                    profile_path = item_path
                    break
    
    if profile_path and os.path.exists(profile_path):
        logger.info(f"✓ Profile found: {profile_path}")
    else:
        logger.warning("⚠️ Profile path not found, will try without it")
    
    # Try to start Tor Browser
    logger.info("🚀 Attempting to start Tor Browser...")
    
    driver = None
    try:
        # Kill any existing processes
        os.system("taskkill /f /im tor.exe >nul 2>&1")
        os.system("taskkill /f /im firefox.exe >nul 2>&1")
        time.sleep(3)
        
        # Based on error messages, try these corrected methods:
        initialization_methods = []
        
        # Method 1: TBB path only (correct parameter name from error)
        initialization_methods.append(
            ("TBB Path", lambda: TorBrowserDriver(tbb_path=manual_tbb_path))
        )
        
        # Method 2: Firefox binary and profile (from error message suggestion)
        if profile_path:
            initialization_methods.append(
                ("Binary + Profile", lambda: TorBrowserDriver(
                    executable_path=firefox_exe,
                    tbb_profile_path=profile_path
                ))
            )
        
        # Method 3: Just executable path
        initialization_methods.append(
            ("Executable only", lambda: TorBrowserDriver(executable_path=firefox_exe))
        )
        
        # Method 4: Try with parent directory (one level up)
        parent_path = os.path.dirname(manual_tbb_path)  # This would be "C:\Users\Dhruv Goyal\Desktop\Tor Browser"
        initialization_methods.append(
            ("Parent Path", lambda: TorBrowserDriver(tbb_path=parent_path))
        )
        
        driver_created = False
        working_method = None
        
        for method_name, method in initialization_methods:
            try:
                logger.info(f"Trying method: {method_name}...")
                driver = method()
                driver_created = True
                working_method = method_name
                logger.info(f"✅ SUCCESS with method: {method_name}")
                break
            except Exception as e:
                logger.warning(f"❌ {method_name} failed: {e}")
                continue
        
        if not driver_created:
            raise Exception("All initialization methods failed")
        
        # Set timeouts
        driver.implicitly_wait(20)
        driver.set_page_load_timeout(60)
        
        # Test connection
        logger.info("🔍 Testing Tor connection...")
        driver.get("https://check.torproject.org/")
        time.sleep(10)
        
        page_source = driver.page_source
        if "Congratulations" in page_source and "using Tor" in page_source:
            logger.info("✅ SUCCESS! Connected through Tor network")
            logger.info(f"🎯 Working method: {working_method}")
            
            # Test opening RockAuto
            logger.info("🌐 Testing RockAuto website...")
            driver.get("https://www.rockauto.com")
            time.sleep(5)
            logger.info(f"✓ RockAuto loaded: {driver.title}")
            
            # Show working configuration
            logger.info("🔧 WORKING CONFIGURATION:")
            logger.info(f"   Method: {working_method}")
            logger.info(f"   TBB Path: {manual_tbb_path}")
            if profile_path:
                logger.info(f"   Profile: {profile_path}")
            
            return True
        else:
            logger.warning("⚠️ Connected but may not be using Tor properly")
            return False
            
    except Exception as e:
        logger.error(f"❌ Failed to start Tor Browser: {e}")
        return False
    
    finally:
        if driver:
            try:
                # Keep browser open longer for inspection
                logger.info("🔍 Browser will stay open for 10 seconds for inspection...")
                time.sleep(10)
                driver.quit()
                logger.info("🔒 Browser closed")
            except:
                pass

def create_working_script():
    """Create a working script based on successful configuration"""
    working_script = '''
from tbselenium.tbdriver import TorBrowserDriver
import time

class WorkingTorScript:
    def __init__(self):
        # Your working Tor Browser configuration
        self.tbb_path = r"C:\\Users\\Dhruv Goyal\\Desktop\\Tor Browser\\Browser"
        self.driver = None
    
    def start_tor_browser(self):
        """Start Tor Browser with working configuration"""
        try:
            # Use the method that worked in testing
            self.driver = TorBrowserDriver(tbb_path=self.tbb_path)
            self.driver.implicitly_wait(20)
            self.driver.set_page_load_timeout(60)
            print("✅ Tor Browser started successfully")
            return True
        except Exception as e:
            print(f"❌ Failed to start: {e}")
            return False
    
    def open_url(self, url):
        """Open a URL"""
        if not self.driver:
            return False
        try:
            self.driver.get(url)
            time.sleep(3)
            print(f"✅ Opened: {url}")
            return True
        except Exception as e:
            print(f"❌ Failed to open {url}: {e}")
            return False
    
    def close(self):
        """Close browser"""
        if self.driver:
            self.driver.quit()
            print("🔒 Browser closed")

# Example usage:
if __name__ == "__main__":
    script = WorkingTorScript()
    if script.start_tor_browser():
        script.open_url("https://www.rockauto.com")
        input("Press Enter to close...")
    script.close()
'''
    
    with open("working_tor_script.py", "w") as f:
        f.write(working_script)
    
    logger.info("📝 Created working_tor_script.py for future use")

def main():
    """Main test function"""
    print("Testing Tor Browser setup with corrected parameters...")
    
    success = test_tor_browser_path()
    
    print("\n" + "="*60)
    if success:
        print("🎉 SUCCESS! Your Tor Browser setup is working correctly!")
        print("Creating a working script for you...")
        create_working_script()
        print("✅ Created: working_tor_script.py")
        print("You can now use this configuration in your scraping scripts.")
    else:
        print("❌ FAILED! Let's try some additional troubleshooting:")
        print("\n1. First, verify your Tor Browser folder structure:")
        
        manual_tbb_path = r"C:\Users\Dhruv Goyal\Desktop\Tor Browser\Browser"

        print(f"   Main folder: {manual_tbb_path}")
        print(f"   Firefox: {os.path.join(manual_tbb_path, 'firefox.exe')}")
        print(f"   TorBrowser: {os.path.join(manual_tbb_path, 'TorBrowser')}")
        
        print("\n2. Try these commands:")
        print("   pip uninstall tbselenium")
        print("   pip install tbselenium==0.6.0")
        
        print("\n3. Alternative: Try stem + selenium approach")
        print("   pip install stem")
    print("="*60)

if __name__ == "__main__":
    main()