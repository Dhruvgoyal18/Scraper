
# DeepSeek + Crawl4AI (Groq) — Structured Web Scraper

End‑to‑end example that **scrapes any website for free** using
- **Crawl4AI** for page fetching & content normalization (Markdown),
- **Groq** as the LLM provider,
- **DeepSeek (R1 distill Llama‑70B)** model for **schema‑based extraction**.

> Works for: articles, products, venues, generic items — simply change the Pydantic model or pass your own schema.

---

## 1) Quickstart

```bash
# 0) Python 3.10+ recommended
python -V

# 1) Create & activate a virtualenv (optional but recommended)
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2) Install deps
pip install -r requirements.txt

# 3) Add your Groq key
cp .env.example .env
# edit .env and set GROQ_API_KEY=...

# 4) Run (single URL)
python main.py --url https://example.com --schema generic --out out.json

# Or: multiple URLs from a file (one per line)
python main.py --url-file urls.txt --schema venue --out venues.json
```

The script outputs a JSON array with structured items.

---

## 2) Project Layout

```
.
├── main.py                # CLI entrypoint — runs the crawler + extraction
├── scraper_utils.py       # Strategy & crawling utilities
├── models.py              # Pydantic schemas (GenericItem, Venue, Article, Product)
├── requirements.txt
├── .env.example
└── README.md
```

---

## 3) How it works (high level)

1. **Crawl4AI** fetches the URL and converts the page to normalized **Markdown** (and keeps raw HTML).
2. We pass the Markdown + our **schema** + **instructions** into an
   `LLMExtractionStrategy` configured with provider `groq/deepseek-r1-distill-llama-70b`.
3. The LLM returns JSON that is validated against the Pydantic schema.
4. Results for all URLs are saved into a single JSON file.

> Tip: Tune `--instruction` or create your own model in `models.py` to target different sites/content.

---

## 4) Notes

- If a site uses heavy client-side rendering or blocks scraping, consider running Crawl4AI with a headful browser or adding delays/headers.
- This demo focuses on **schema extraction**; Crawl4AI also supports chunking, RAG‑friendly output, and more.
- The code mirrors the shape shown in your screenshot (see `get_llm_strategy()` in `scraper_utils.py`).

---

## 5) Safety & Respect

Only scrape content you’re allowed to access. Respect each website’s robots.txt, terms of service, and rate limits.
```

