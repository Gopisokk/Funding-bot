import sqlite3
import json
import hashlib
from datetime import datetime
import pytz
import os
from config import DB_PATH

IST = pytz.timezone("Asia/Kolkata")

def get_ist_date():
    """Return today's date string in IST (not UTC) to avoid midnight mismatch."""
    return datetime.now(IST).strftime("%Y-%m-%d")

# ─────────────────────────────────────────────
# INIT
# ─────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # ── raw_articles: every article (RSS + SEC EDGAR) lands here first ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS raw_articles (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            url         TEXT    UNIQUE,
            title       TEXT,
            text        TEXT,
            country     TEXT,
            source      TEXT,               -- feed URL or "sec_edgar"
            published_at TEXT,
            fetched_at  TEXT DEFAULT (datetime('now')),
            processed   INTEGER DEFAULT 0,  -- 0=pending, 1=done, 2=error
            retry_count INTEGER DEFAULT 0,
            skip_reason TEXT                -- why it was rejected (if any)
        )
    ''')

    # ── startups: final structured output ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS startups (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            company     TEXT,
            amount      TEXT,
            round       TEXT,
            founders    TEXT,              -- JSON array
            country     TEXT,
            sector      TEXT,
            website     TEXT,
            linkedin    TEXT,              -- JSON array
            source_url  TEXT,
            date_found  TEXT,
            hash        TEXT UNIQUE,
            verified    INTEGER DEFAULT 0  -- 0=media-extracted, 1=SEC-verified
        )
    ''')

    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
# RAW ARTICLES
# ─────────────────────────────────────────────

def save_raw_article(url, title, text, country, source, published_at=None):
    """
    INSERT OR IGNORE — dedup at URL level.
    Returns True if new article was inserted, False if already existed.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT OR IGNORE INTO raw_articles
                (url, title, text, country, source, published_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (url, title, text, country, source, published_at))
        inserted = cursor.rowcount == 1
        conn.commit()
        return inserted
    finally:
        conn.close()


def get_pending_articles():
    """Articles not yet processed (processed=0)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM raw_articles
        WHERE processed = 0
        ORDER BY id ASC
    ''')
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_retry_articles():
    """Articles that errored but haven't hit max retries."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM raw_articles
        WHERE processed = 2 AND retry_count < 3
        ORDER BY retry_count ASC, id ASC
    ''')
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_processed(article_id, skip_reason=None):
    """Mark article done (processed=1). Optionally log why it was skipped."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE raw_articles
        SET processed = 1, skip_reason = ?
        WHERE id = ?
    ''', (skip_reason, article_id))
    conn.commit()
    conn.close()


def mark_error(article_id):
    """Mark article as errored (processed=2) and increment retry_count."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE raw_articles
        SET processed = 2, retry_count = retry_count + 1
        WHERE id = ?
    ''', (article_id,))
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
# STARTUPS
# ─────────────────────────────────────────────

def _normalise_amount(amount: str) -> str:
    """
    Normalise funding amount string for dedup hashing.
    '$280M', '$280 million', '$280 Mn', '280000000' all → '280m'
    Removes currency symbols, collapses synonyms, lowercases.
    """
    import re
    a = (amount or "").lower().strip()
    a = re.sub(r"[^0-9a-z.]", "", a)          # strip $, £, ₹, spaces, commas
    a = re.sub(r"(million|mn)", "m", a)        # million / mn → m
    a = re.sub(r"billion", "b", a)             # billion → b
    a = re.sub(r"crore|cr", "cr", a)           # crore / cr normalised
    return a


def startup_hash(company: str, amount: str, country: str) -> str:
    """
    Dedup key = company (normalised) + amount (normalised) + country.
    If amount is empty, hash only on company+country so SEC EDGAR
    filings don't create duplicate empty-amount rows.
    """
    c = (company or "").lower().strip()
    a = _normalise_amount(amount)
    k = (country or "").lower().strip()
    raw = f"{c}_{a}_{k}" if a else f"{c}_{k}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def save_startup(data, source_url, verified=0):
    """
    Save a structured startup record.
    Returns True if new insert, False if duplicate hash.
    """
    company = (data.get("company_name") or "").strip()
    amount  = (data.get("funding_amount") or "").strip()
    country = (data.get("country") or "").strip()

    if not company:
        return False

    h = startup_hash(company, amount, country)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        founders_json = json.dumps(data.get("founder_names") or [])
        linkedin_json = json.dumps(data.get("linkedin_links") or [])

        cursor.execute('''
            INSERT INTO startups
                (company, amount, round, founders, country, sector,
                 website, linkedin, source_url, date_found, hash, verified)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            company,
            amount,
            data.get("funding_round"),
            founders_json,
            country,
            data.get("sector"),
            data.get("website"),
            linkedin_json,
            source_url,
            get_ist_date(),
            h,
            verified,
        ))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False   # duplicate hash
    finally:
        conn.close()


def hash_exists(company, amount, country):
    """Check if a startup already exists in DB (before attempting insert)."""
    h = startup_hash(company, amount, country)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM startups WHERE hash = ?", (h,))
    exists = cursor.fetchone() is not None
    conn.close()
    return exists


# ─────────────────────────────────────────────
# QUERIES
# ─────────────────────────────────────────────

def get_todays_startups():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM startups
        WHERE date_found = ?
        ORDER BY country, amount DESC
    ''', (get_ist_date(),))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_yesterdays_startups():
    from datetime import timedelta
    yesterday = (datetime.now(IST) - timedelta(days=1)).strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM startups
        WHERE date_found = ?
        ORDER BY country, amount DESC
    ''', (yesterday,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def search_startups(query):
    """Full-text search across company name, sector, founders."""
    q = f"%{query.lower()}%"
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM startups
        WHERE lower(company) LIKE ?
           OR lower(sector)  LIKE ?
           OR lower(founders) LIKE ?
        ORDER BY date_found DESC
        LIMIT 20
    ''', (q, q, q))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stats():
    """Return a stats dict for the /status command."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    stats = {}

    cursor.execute("SELECT COUNT(*) FROM raw_articles WHERE processed = 0")
    stats["pending"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM raw_articles WHERE processed = 2 AND retry_count < 3")
    stats["retry_queue"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM raw_articles WHERE processed = 1")
    stats["processed_total"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM startups")
    stats["startups_total"] = cursor.fetchone()[0]

    today = get_ist_date()
    cursor.execute("SELECT COUNT(*) FROM startups WHERE date_found = ?", (today,))
    stats["startups_today"] = cursor.fetchone()[0]

    cursor.execute('''
        SELECT skip_reason, COUNT(*) as cnt
        FROM raw_articles
        WHERE skip_reason IS NOT NULL
        GROUP BY skip_reason
        ORDER BY cnt DESC
        LIMIT 5
    ''')
    stats["top_skip_reasons"] = cursor.fetchall()

    conn.close()
    return stats


# ─────────────────────────────────────────────
# BACKUP
# ─────────────────────────────────────────────

def backup_to_json():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM startups")
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    with open("backup.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)