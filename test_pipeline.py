"""
test_pipeline.py — Full pipeline test (no Telegram needed).
Runs: RSS fetch + SEC EDGAR + extractor, then prints results.
"""
import sys, io, logging
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

from database import init_db, get_stats, get_todays_startups, search_startups

print("=" * 55)
print("FUNDING BOT — FULL PIPELINE TEST")
print("=" * 55)

init_db()

# ── Step 1: RSS feeds ───────────────────────────────────────
print("\n[STEP 1] Fetching RSS feeds...")
from scraper import fetch_all_feeds
rss_new, rss_dup = fetch_all_feeds()
print(f"  RSS: {rss_new} new articles saved, {rss_dup} duplicates skipped")

# ── Step 2: SEC EDGAR ────────────────────────────────────────
print("\n[STEP 2] Fetching SEC EDGAR Form D filings...")
from sec_edgar import fetch_sec_edgar
sec_new, sec_dup = fetch_sec_edgar()
print(f"  SEC EDGAR: {sec_new} new filings saved, {sec_dup} duplicates skipped")

# ── Step 3: Extract ──────────────────────────────────────────
print("\n[STEP 3] Running extractor on all pending articles...")
from extractor import process_raw_articles
counters = process_raw_articles()
print(f"  Saved:            {counters['saved']} startups")
print(f"  Skip (keywords):  {counters['skipped_keywords']}")
print(f"  Skip (validation):{counters['validation_fails']}")
print(f"  Duplicates:       {counters['duplicates']}")
print(f"  Groq errors:      {counters['groq_errors']}")

# ── Results ───────────────────────────────────────────────────
print("\n[RESULTS]")
stats = get_stats()
print(f"  Total startups in DB: {stats['startups_total']}")
print(f"  Startups today:       {stats['startups_today']}")
print(f"  Pending articles:     {stats['pending']}")
print(f"  Retry queue:          {stats['retry_queue']}")
print(f"  Top skip reasons:     {stats['top_skip_reasons']}")

print("\n[TODAY'S STARTUPS]")
rows = get_todays_startups()
if not rows:
    print("  (none yet — try again after a few cycles or check skip reasons)")
else:
    for r in rows[:10]:
        print(f"  {r['company']} | {r['amount']} | {r['country']} | verified={r.get('verified',0)}")

print("\n[SEARCH TEST: 'AI']")
results = search_startups("AI")
print(f"  Search returned {len(results)} results")
for r in results[:5]:
    print(f"  -> {r['company']} | {r['sector']} | {r['country']}")

print("\n" + "=" * 55)
print("Pipeline test complete.")
print("=" * 55)
