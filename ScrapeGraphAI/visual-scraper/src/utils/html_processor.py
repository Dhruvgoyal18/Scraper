def extract_relevant_text(html: str) -> str:
    """Extracts relevant text from the provided HTML content."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    # Example: Extract all paragraph text
    paragraphs = soup.find_all('p')
    relevant_text = ' '.join([p.get_text(strip=True) for p in paragraphs])
    return relevant_text


def clean_html(html: str) -> str:
    """Cleans up the HTML content by removing unnecessary tags."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    # Example: Remove script and style tags
    for script_or_style in soup(['script', 'style']):
        script_or_style.decompose()
    return str(soup)