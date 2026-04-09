"""
sec_edgar.py — SEC EDGAR Form D fetcher

Flow:
  SEC EDGAR (efts.sec.gov) → raw_articles (source="sec_edgar") → startups table

Confirmed working API (discovered via diagnostics):
  https://efts.sec.gov/LATEST/search-index?q=%22%22&forms=D&dateRange=custom&startdt=DATE

Key findings from API exploration:
  - company name lives in `_source.display_names` (not entity_name)
  - display_names format: "COMPANY NAME  (CIK 0001234567)"
  - 836 Form D filings in last 3 days alone — real live data
  - empty q="" fetches ALL recent filings (no keyword needed)
  - User-Agent must follow SEC format: "Name/Version contact@email.com"
"""

import requests
import logging
import re
import time
from datetime import datetime, timedelta
import pytz

from config import SEC_EDGAR_CONFIG
from database import save_raw_article

logger = logging.getLogger(__name__)

# SEC requires a descriptive User-Agent with contact email
# See: https://www.sec.gov/os/accessing-edgar-data
HEADERS = {
    "User-Agent": "FundingBot/1.0 personal-research-bot radha@example.com",
    "Accept":     "application/json",
}


def _build_url(lookback_days: int, start: int = 0) -> str:
    """Build the EDGAR full-text search URL for recent Form D filings."""
    start_date = (datetime.now(pytz.utc) - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    end_date   = datetime.now(pytz.utc).strftime("%Y-%m-%d")
    return (
        f"https://efts.sec.gov/LATEST/search-index"
        f"?q=%22%22"              # empty query = all matching form type
        f"&forms=D"               # Form D only
        f"&dateRange=custom"
        f"&startdt={start_date}"
        f"&enddt={end_date}"
        f"&from={start}"
    )


def _clean_company_name(display_name: str) -> str:
    """
    display_names entries look like: "MAPLE PARK CAPITAL PARTNERS FUND I, LP  (CIK 0002052235)"
    Strip the CIK suffix.
    """
    return re.sub(r"\s+\(CIK \d+\)\s*$", "", display_name).strip()


def _parse_hit(hit: dict) -> dict | None:
    """Extract fields from a single EDGAR search hit."""
    src           = hit.get("_source", {})
    display_names = src.get("display_names", [])
    file_date     = src.get("file_date", "")
    file_nums     = src.get("file_num", [])
    ciks          = src.get("ciks", [])
    biz_states    = src.get("biz_states", [])
    accession_no  = hit.get("_id", "")

    if not display_names:
        return None

    # Use first entity as the issuer (may be the fund or the startup)
    raw_name    = display_names[0] if isinstance(display_names, list) else display_names
    entity_name = _clean_company_name(raw_name)

    if not entity_name:
        return None

    # Skip obvious investment fund/LP names — we want startups
    skip_patterns = [
        "FUND", " LP", " L.P.", "PARTNERS", "CAPITAL PARTNERS",
        "INVESTMENTS LLC", "HOLDINGS LLC", "VENTURES FUND",
    ]
    # Only skip if it ONLY contains fund-like names across all display_names
    all_names = [_clean_company_name(n) for n in (display_names if isinstance(display_names, list) else [display_names])]
    if all(any(pat in n.upper() for pat in skip_patterns) for n in all_names):
        return None  # Skip pure investment fund filings

    cik       = ciks[0] if ciks else ""
    file_num  = file_nums[0] if file_nums else ""
    state     = biz_states[0] if biz_states else ""

    # Build a direct link to the filing on EDGAR
    if cik:
        filing_url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=D&dateb=&owner=include&count=5"
    else:
        safe_name  = requests.utils.quote(entity_name)
        filing_url = f"https://www.sec.gov/cgi-bin/browse-edgar?company={safe_name}&CIK=&type=D&dateb=&owner=include&count=5&search_text=&action=getcompany"

    # Make URL unique by including accession number
    unique_url = f"{filing_url}&acc={accession_no}"

    # Rich text description for Groq to parse
    text = (
        f"SEC Form D Filing — Exempt Securities Offering. "
        f"Company: {entity_name}. "
        f"State of Business: {state or 'Unknown'}. "
        f"File Date: {file_date}. "
        f"CIK: {cik}. "
        f"File Number: {file_num}. "
        f"All registered issuers: {', '.join(all_names)}. "
        f"This is a US startup or company that has filed a Form D notice of exempt offering "
        f"of securities with the SEC, indicating a private capital raise (venture, seed, or angel round) "
        f"under Regulation D. Country: US."
    )

    return {
        "url":          unique_url,
        "title":        f"{entity_name} — SEC Form D ({file_date})",
        "text":         text,
        "country":      "US",
        "source":       "sec_edgar",
        "published_at": file_date,
    }


def fetch_sec_edgar() -> tuple[int, int]:
    """
    Fetch recent Form D filings from SEC EDGAR full-text search.
    Saves each as a raw_article with source='sec_edgar'.

    Returns (new_count, skipped_count).
    """
    lookback_days = SEC_EDGAR_CONFIG.get("lookback_days", 3)
    max_results   = SEC_EDGAR_CONFIG.get("max_results", 40)

    logger.info(f"SEC EDGAR: fetching Form D filings (last {lookback_days} days, max {max_results})...")

    new_count     = 0
    skipped_count = 0
    start         = 0
    total         = 0

    while total < max_results:
        url = _build_url(lookback_days, start)
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            logger.error(f"SEC EDGAR request failed (start={start}): {e}")
            break

        hits = data.get("hits", {}).get("hits", [])
        if not hits:
            logger.debug("No more hits from EDGAR.")
            break

        for hit in hits:
            if total >= max_results:
                break

            article = _parse_hit(hit)
            if not article:
                continue

            inserted = save_raw_article(
                url          = article["url"],
                title        = article["title"],
                text         = article["text"],
                country      = article["country"],
                source       = article["source"],
                published_at = article["published_at"],
            )

            if inserted:
                new_count += 1
                logger.debug(f"  [SEC NEW] {article['title'][:80]}")
            else:
                skipped_count += 1

            total += 1

        # Paginate
        start += len(hits)
        if len(hits) < 10:
            break
        time.sleep(0.3)   # be polite to SEC servers

    logger.info(f"SEC EDGAR done. New: {new_count}, Already-seen: {skipped_count}")
    return new_count, skipped_count
