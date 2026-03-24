import os
from dotenv import load_dotenv

# Load all environment variables using python-dotenv
load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
CHAT_ID = os.getenv("CHAT_ID")
DB_PATH = os.getenv("DB_PATH", "startups.db")

RSS_FEEDS = [
  {"url": "https://techcrunch.com/feed/",         "country": "US"},
  {"url": "https://venturebeat.com/feed/",        "country": "US"},
  {"url": "https://news.crunchbase.com/feed/",    "country": "US"},
  {"url": "https://yourstory.com/feed",           "country": "India"},
  {"url": "https://inc42.com/feed/",              "country": "India"},
  {"url": "https://entrackr.com/feed/",           "country": "India"},
]

FUNDING_KEYWORDS = [
  "raises", "raised", "funding", "seed", "series",
  "crore", "million", "billion", "investment", "backed"
]

SCRAPE_INTERVAL_HOURS = 2
MORNING_REPORT_TIME = "06:00"   # IST
CONFIDENCE_THRESHOLD = 0.7
MAX_ARTICLE_LENGTH = 3000