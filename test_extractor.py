import logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

from database import init_db, get_stats
from extractor import process_raw_articles

init_db()

print("Running extractor on pending articles (includes SEC EDGAR filings)...")
counters = process_raw_articles()

print()
print("=== Extraction Results ===")
print(f"  Saved:            {counters['saved']}")
print(f"  Skipped keywords: {counters['skipped_keywords']}")
print(f"  Groq errors:      {counters['groq_errors']}")
print(f"  Validation fails: {counters['validation_fails']}")
print(f"  Duplicates:       {counters['duplicates']}")

stats = get_stats()
print()
print("=== DB Stats ===")
print(f"  Startups today: {stats['startups_today']}")
print(f"  Startups total: {stats['startups_total']}")
print(f"  Pending:        {stats['pending']}")
print(f"  Retry queue:    {stats['retry_queue']}")
print(f"  Top skip reasons: {stats['top_skip_reasons']}")
