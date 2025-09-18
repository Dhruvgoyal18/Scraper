
import requests
import time
from config import USER_AGENT, DELAY_BETWEEN_REQUESTS
from utils.logger import logger

def fetch_page(url):
    headers = {"User-Agent": USER_AGENT}
    try:
        time.sleep(DELAY_BETWEEN_REQUESTS)
        response = requests.get(url, headers=headers, timeout=5)
        if response.status_code == 200:
            return response.text
        else:
            logger.warning(f"Non-200 response for {url}: {response.status_code}")
    except Exception as e:
        logger.error(f"Error fetching {url}: {e}")
    return None
