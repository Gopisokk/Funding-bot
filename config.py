import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GROQ_API_KEY   = os.getenv("GROQ_API_KEY")
CHAT_ID        = os.getenv("CHAT_ID")
DB_PATH        = os.getenv("DB_PATH", "startups.db")

# ─────────────────────────────────────────────
# RSS FEEDS
# Rationale for each source in research_on_datasource.txt
# ─────────────────────────────────────────────
RSS_FEEDS = [
    # ── India ──────────────────────────────────────────────────────────
    # Entrackr: highest signal — early scoops, verifies via corporate filings
    {"url": "https://entrackr.com/feed/",                       "country": "India"},
    # Inc42: fastest real-time discovery of domestic rounds
    {"url": "https://inc42.com/feed/",                          "country": "India"},
    # YourStory: broadest India coverage (high noise, but wide net)
    {"url": "https://yourstory.com/feed/",                      "country": "India"},
    # Livemint Tech: high editorial quality, catches bigger deals
    {"url": "https://www.livemint.com/rss/technology",          "country": "India"},
    # TechCrunch India tag: international validation signal
    {"url": "https://techcrunch.com/tag/india/feed/",           "country": "India"},

    # ── US ─────────────────────────────────────────────────────────────
    # TechCrunch Startups: focused feed, fastest on US announcements
    {"url": "https://techcrunch.com/category/startups/feed/",   "country": "US"},
    # TechCrunch Funding tag: narrowest filter — funding-only articles
    {"url": "https://techcrunch.com/tag/funding/feed/",         "country": "US"},
    # VentureBeat: strong AI/deep tech deal coverage
    {"url": "https://venturebeat.com/feed/",                    "country": "US"},
    # Google News US boolean feed: catches press releases TechCrunch misses
    {"url": "https://news.google.com/rss/search?q=%22seed+funding%22+OR+%22Series+A%22+startup&hl=en-US&gl=US&ceid=US:en", "country": "US"},
]

# ─────────────────────────────────────────────
# SEC EDGAR CONFIG
# Free JSON API — no auth needed
# Every US VC-backed startup must file Form D within 15 days of first sale
# ─────────────────────────────────────────────
SEC_EDGAR_CONFIG = {
    "search_url": "https://efts.sec.gov/LATEST/search-index",
    "submissions_url": "https://data.sec.gov/submissions/CIK{cik}.json",
    "entity_search_url": "https://efts.sec.gov/LATEST/search-index?q=%22{company}%22&dateRange=custom&startdt={date}&forms=D",
    "lookback_days": 3,    # fetch Form D filings from last N days
    "max_results": 40,     # cap per cycle to stay polite
    "country": "US",
}

# ─────────────────────────────────────────────
# KEYWORD FILTER
# Applied to: title + first 200 chars of text
# ─────────────────────────────────────────────
FUNDING_KEYWORDS = [
    "raises", "raised", "raising",
    "funding", "funded",
    "seed", "series a", "series b", "series c", "series d",
    "pre-seed", "pre seed",
    "crore", "million", "billion",
    "investment", "invested", "invests",
    "backed", "backs",
    "venture", "capital",
    "round", "valuation",
    "angel", "incubat",
]

# ─────────────────────────────────────────────
# PIPELINE SETTINGS
# ─────────────────────────────────────────────
SCRAPE_INTERVAL_HOURS = 2
MORNING_REPORT_TIME   = "06:00"    # IST
CONFIDENCE_THRESHOLD  = 0.7
MAX_ARTICLE_LENGTH    = 4000       # chars passed to Groq
MAX_RETRY_COUNT       = 3