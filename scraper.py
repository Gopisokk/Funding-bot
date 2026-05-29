import feedparser
import requests
from bs4 import BeautifulSoup
import logging
import re
import socket
import threading
from html import unescape
from config import RSS_FEEDS, MAX_ARTICLE_LENGTH, FUNDING_KEYWORDS
from database import save_raw_article

logger = logging.getLogger(__name__)

FEED_TIMEOUT_SECONDS = 20   # max time to wait for any single RSS feed


def _parse_feed_with_timeout(url: str, timeout: int = FEED_TIMEOUT_SECONDS):
    """
    feedparser.parse() has no built-in timeout — it can hang forever.
    This wrapper runs it in a thread and returns None if it exceeds `timeout` seconds.
    """
    result = [None]
    error  = [None]

    def _worker():
        try:
            result[0] = feedparser.parse(url)
        except Exception as e:
            error[0] = e

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout)

    if t.is_alive():
        logger.warning(f"  [TIMEOUT] feedparser timed out after {timeout}s for: {url[:60]}")
        return None
    if error[0]:
        logger.error(f"  [ERROR] feedparser raised: {error[0]} for {url[:60]}")
        return None
    return result[0]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}

# Feeds that block article scraping (403/paywall) — use RSS summary only
NO_SCRAPE_DOMAINS = [
    "techcrunch.com",
    "livemint.com",
    "economictimes.indiatimes.com",
]


def _is_no_scrape(url: str) -> bool:
    return any(domain in url for domain in NO_SCRAPE_DOMAINS)


def _clean_html(raw: str) -> str:
    """Strip HTML tags and collapse whitespace from RSS summary."""
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = unescape(text)
    return " ".join(text.split())


def _get_rss_summary(entry) -> str:
    """Extract the best available text from the RSS entry itself (no HTTP needed)."""
    parts = []

    # content:encoded (full body in some feeds)
    for c in getattr(entry, "content", []):
        val = _clean_html(c.get("value", ""))
        if val:
            parts.append(val)

    # summary / description
    summary = getattr(entry, "summary", "") or getattr(entry, "description", "")
    if summary:
        parts.append(_clean_html(summary))

    combined = " ".join(parts)
    return combined[:MAX_ARTICLE_LENGTH]


def get_article_text(url: str, rss_fallback: str = "") -> str:
    """
    Try to fetch full article text.
    Falls back to RSS summary if:
      - domain is in NO_SCRAPE_DOMAINS
      - request fails (403, timeout, etc.)
    Always returns a string (never None).
    """
    if _is_no_scrape(url):
        logger.debug(f"  [NO-SCRAPE] Using RSS summary for: {url[:60]}")
        return rss_fallback

    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.content, "html.parser")

        for tag in soup(["script", "style", "nav", "footer", "header",
                          "aside", "form", "iframe", "noscript"]):
            tag.decompose()

        text = soup.get_text(separator=" ", strip=True)
        text = " ".join(text.split())

        if len(text) < 100:
            # Too short — probably a JS wall; use RSS fallback
            return rss_fallback or text

        return text[:MAX_ARTICLE_LENGTH]

    except Exception as e:
        logger.debug(f"  [SCRAPE-FAIL] {url[:60]}: {e}")
        return rss_fallback   # graceful fallback


def fetch_all_feeds() -> tuple[int, int]:
    """
    Fetch ALL entries from every RSS feed.
    - Uses RSS summary as text when full scrape is blocked/slow
    - Saves each article to raw_articles (url UNIQUE → auto-dedup)
    Returns (new_count, skipped_count).
    """
    new_count     = 0
    skipped_count = 0

    for feed_cfg in RSS_FEEDS:
        feed_url = feed_cfg["url"]
        country  = feed_cfg["country"]
        logger.info(f"Fetching feed: {feed_url}")

        parsed = _parse_feed_with_timeout(feed_url)
        if parsed is None:
            logger.warning(f"  Skipping feed (timeout/error): {feed_url}")
            continue

        if not parsed.entries:
            logger.warning(f"  No entries from: {feed_url}")
            continue

        for entry in parsed.entries:
            if not getattr(entry, "title", None) or not getattr(entry, "link", None):
                continue

            title        = entry.title.strip()
            url          = entry.link.strip()
            published_at = getattr(entry, "published", None)

            # Get RSS-level text first (no HTTP request needed)
            rss_summary = _get_rss_summary(entry)

            # Quick keyword pre-check on title + rss_summary
            # Skip full scrape if clearly not funding-related
            haystack = (title + " " + rss_summary[:200]).lower()
            likely_funding = any(kw in haystack for kw in FUNDING_KEYWORDS)

            if likely_funding and not _is_no_scrape(url):
                # Only fetch full text for likely-relevant articles
                text = get_article_text(url, rss_fallback=rss_summary)
            else:
                # Use RSS summary (saves time for non-funding or blocked sites)
                text = rss_summary

            # Always save to raw_articles — extractor does the real filtering
            inserted = save_raw_article(
                url          = url,
                title        = title,
                text         = text,
                country      = country,
                source       = feed_url,
                published_at = published_at,
            )

            if inserted:
                new_count += 1
                logger.debug(f"  [NEW] {title[:80]}")
            else:
                skipped_count += 1
                logger.debug(f"  [DUP] {title[:80]}")

    logger.info(f"RSS fetch done. New: {new_count}, Already-seen: {skipped_count}")
    return new_count, skipped_count