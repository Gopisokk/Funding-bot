"""
extractor.py — Groq extraction layer

Flow:
  raw_articles (processed=0 or retry) 
    → keyword filter (title + first 200 chars)
    → Groq → JSON ARRAY (handles roundup articles with multiple startups)
    → validation gate per startup
    → hash dedup
    → save_startup()
    → mark raw_article processed=1 (or 2 on error)

Key design decisions:
  - Returns JSON ARRAY: one roundup article can yield 5-10 startups
  - SEC EDGAR articles: lightweight structured path (no Groq), direct save
  - skip_reason is logged for every rejection (full observability)
  - retry_count tracked; articles with errors retry up to MAX_RETRY_COUNT times
"""

import json
import time
import logging
from groq import Groq

from config import GROQ_API_KEY, CONFIDENCE_THRESHOLD, FUNDING_KEYWORDS
from database import (
    get_pending_articles, get_retry_articles,
    mark_processed, mark_error,
    save_startup, hash_exists,
)

logger = logging.getLogger(__name__)

client = Groq(api_key=GROQ_API_KEY)

# ─────────────────────────────────────────────
# KEYWORD FILTER
# ─────────────────────────────────────────────

def passes_keyword_filter(article: dict) -> bool:
    """
    Check title + first 200 chars of text for funding keywords.
    SEC EDGAR articles always pass (they are inherently funding documents).
    """
    if article.get("source") == "sec_edgar":
        return True   # EDGAR filings are always relevant

    haystack = (
        (article.get("title") or "") + " " +
        (article.get("text") or "")[:200]
    ).lower()

    return any(kw in haystack for kw in FUNDING_KEYWORDS)


# ─────────────────────────────────────────────
# GROQ EXTRACTION (RSS articles)
# ─────────────────────────────────────────────

ARRAY_PROMPT = """You are a startup funding data extraction engine. Extract ALL startup funding events mentioned in the article.

Return a JSON object with a single key "startups" containing an array.
Each item in the array must follow this exact schema:
{{
  "company_name":    "string or null",
  "funding_amount":  "string like '$5M' or '₹20 crore' or null",
  "funding_round":   "string like 'Series A' or 'Seed' or null",
  "founder_names":   ["list of strings"] or [],
  "country":         "India" or "US" or null,
  "sector":          "string or null",
  "website":         "url or null",
  "linkedin_links":  ["urls"] or [],
  "confidence":      0.0 to 1.0
}}

Rules:
- confidence = how clearly a real funding event is described (not speculation).
- country must be only "India" or "US" (use hints from the article).
- Return an empty array [] if no funding events are found.
- DO NOT add commentary. Only return the JSON object.

Article Country Tag: {country}
Title: {title}
Text:
{text}
"""

SEC_EDGAR_PROMPT = """You are processing a US SEC Form D regulatory filing.
This is a legal document confirming a private securities offering (VC/angel funding).

Return a JSON object with a single key "startups" containing an array with ONE item:
{{
  "company_name":    "string — the exact issuer/company name",
  "funding_amount":  null,
  "funding_round":   "Exempt Offering (Form D)",
  "founder_names":   [],
  "country":         "US",
  "sector":          null,
  "website":         null,
  "linkedin_links":  [],
  "confidence":      0.85
}}

Extract the company name from the filing text. Set confidence to 0.85.
DO NOT add commentary. Only return the JSON object.

Filing Text:
{text}
"""


def call_groq(article: dict) -> list[dict] | None:
    """
    Call Groq and return a list of startup dicts.
    Uses SEC-specific prompt for EDGAR articles (faster, cheaper, more accurate).
    Returns None on unrecoverable error.
    """
    is_edgar = article.get("source") == "sec_edgar"

    if is_edgar:
        prompt = SEC_EDGAR_PROMPT.format(text=article.get("text", ""))
    else:
        prompt = ARRAY_PROMPT.format(
            country = article.get("country", "Unknown"),
            title   = article.get("title", ""),
            text    = article.get("text", ""),
        )

    for attempt in range(3):
        try:
            resp = client.chat.completions.create(
                model           = "llama-3.3-70b-versatile",
                messages        = [{"role": "user", "content": prompt}],
                temperature     = 0.1,
                response_format = {"type": "json_object"},
            )
            raw = resp.choices[0].message.content
            parsed = json.loads(raw)

            # Support both {"startups": [...]} and bare list
            if isinstance(parsed, list):
                return parsed
            if isinstance(parsed, dict):
                # Could be {"startups": [...]} or a single startup object
                if "startups" in parsed:
                    val = parsed["startups"]
                    return val if isinstance(val, list) else [val]
                else:
                    # Single startup object returned directly
                    return [parsed]

        except json.JSONDecodeError as e:
            logger.warning(f"Groq JSON decode error (attempt {attempt+1}): {e}")
            time.sleep(5)
        except Exception as e:
            logger.error(f"Groq API error (attempt {attempt+1}): {e}")
            time.sleep(10)

    return None   # exhausted retries


# ─────────────────────────────────────────────
# VALIDATION GATE
# ─────────────────────────────────────────────

def validate_startup(item: dict, article_country: str) -> tuple[bool, str]:
    """
    Validate a single extracted startup dict.
    Returns (is_valid, skip_reason).
    """
    groq_country = item.get("country")

    # Trust Groq's country if it returned a valid value —
    # Groq reads the article body and correctly identifies India vs US
    # even when a US feed (Google News) picks up India articles.
    # Only fall back to feed tag if Groq didn't return a valid country.
    if groq_country in ["India", "US"]:
        item["country"] = groq_country       # keep Groq's read
    elif article_country in ["India", "US"]:
        item["country"] = article_country    # feed tag as fallback
    else:
        item["country"] = "US"               # safest default

    company = (item.get("company_name") or "").strip()

    if not company:
        return False, "no_company"

    confidence = item.get("confidence")
    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        return False, "invalid_confidence"

    if confidence < CONFIDENCE_THRESHOLD:
        return False, f"low_confidence_{confidence:.2f}"

    return True, ""


# ─────────────────────────────────────────────
# MAIN PROCESSOR
# ─────────────────────────────────────────────

def _process_batch(articles: list[dict]) -> dict:
    """Process a batch of raw_articles. Returns counters dict."""
    counters = {
        "skipped_keywords": 0,
        "groq_errors":      0,
        "validation_fails": 0,
        "duplicates":       0,
        "saved":            0,
    }

    for article in articles:
        article_id  = article["id"]
        source_url  = article["url"]
        country     = article.get("country", "US")

        # ── Step 1: Keyword filter ──────────────────────────
        if not passes_keyword_filter(article):
            mark_processed(article_id, skip_reason="no_keywords")
            counters["skipped_keywords"] += 1
            logger.debug(f"  [SKIP:keywords] {article.get('title','')[:60]}")
            continue

        # ── Step 2: Groq extraction ─────────────────────────
        startups_list = call_groq(article)

        if startups_list is None:
            mark_error(article_id)
            counters["groq_errors"] += 1
            logger.warning(f"  [ERROR:groq] {article.get('title','')[:60]}")
            continue

        if not startups_list:
            mark_processed(article_id, skip_reason="groq_empty_array")
            logger.debug(f"  [SKIP:groq_empty] {article.get('title','')[:60]}")
            continue

        # ── Step 3: Per-startup validation + dedup + save ───
        article_saved = 0
        last_skip     = None

        for item in startups_list:
            is_valid, skip_reason = validate_startup(item, country)
            if not is_valid:
                counters["validation_fails"] += 1
                last_skip = skip_reason
                logger.debug(f"    [SKIP:{skip_reason}] {item.get('company_name','?')}")
                continue

            company = (item.get("company_name") or "").strip()
            amount  = (item.get("funding_amount") or "").strip()
            c       = (item.get("country") or country).strip() or country

            # ── Step 4: Hash dedup ──────────────────────────
            if hash_exists(company, amount, c):
                counters["duplicates"] += 1
                last_skip = "duplicate_hash"
                logger.debug(f"    [DUP] {company}")
                continue

            # ── Step 5: Save ────────────────────────────────
            verified = 1 if article.get("source") == "sec_edgar" else 0
            saved = save_startup(item, source_url, verified=verified)
            if saved:
                article_saved += 1
                counters["saved"] += 1
                logger.info(f"    [SAVED] {company} | {amount} | {c}")

        # Mark article done
        if article_saved > 0:
            mark_processed(article_id)
        elif last_skip:
            mark_processed(article_id, skip_reason=last_skip)
        else:
            mark_processed(article_id, skip_reason="no_valid_startups")

        time.sleep(1.5)   # rate limit — Groq free tier: ~30 req/min

    return counters


def process_raw_articles() -> dict:
    """
    Entry point for the extraction pipeline.
    Processes both pending (processed=0) and retry (processed=2) articles.
    Returns combined counters dict.
    """
    pending = get_pending_articles()
    retries = get_retry_articles()
    total   = pending + retries

    logger.info(
        f"Extractor: {len(pending)} pending + {len(retries)} retries = {len(total)} articles to process"
    )

    if not total:
        return {"skipped_keywords": 0, "groq_errors": 0,
                "validation_fails": 0, "duplicates": 0, "saved": 0}

    return _process_batch(total)