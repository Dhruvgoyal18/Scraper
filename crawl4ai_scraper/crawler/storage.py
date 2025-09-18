
import os
import hashlib

def save_content(url, html, label=None):
    os.makedirs("output", exist_ok=True)
    filename = hashlib.md5(url.encode()).hexdigest() + ".html"
    path = os.path.join("output", filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"<!-- {label} -->\n" if label else "")
        f.write(html)
