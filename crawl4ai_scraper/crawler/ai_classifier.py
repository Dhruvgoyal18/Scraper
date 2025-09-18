
def classify_page(html):
    if "about" in html.lower():
        return "about"
    elif "contact" in html.lower():
        return "contact"
    else:
        return "general"
