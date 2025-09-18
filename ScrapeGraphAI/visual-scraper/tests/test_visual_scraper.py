import unittest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from src.scraper.visual_scraper import VisualScraper

class TestVisualScraper(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.scraper = VisualScraper(headless=True)
        cls.url = "https://textilepages.com/home-textiles/sultan-peshtemal-premium-turkish-towel"
        cls.scraper.open_page(cls.url)

    def test_get_page_text(self):
        raw_text, html = self.scraper.get_page_text()
        self.assertIn("Sultan Peshtemal", raw_text)
        self.assertGreater(len(html), 0)

    def test_highlight_elements(self):
        selector = "div.product-description p"
        self.scraper.highlight_elements(selector)
        # Check if elements are highlighted (this would require a more sophisticated check in a real scenario)

    @classmethod
    def tearDownClass(cls):
        cls.scraper.driver.quit()

if __name__ == "__main__":
    unittest.main()