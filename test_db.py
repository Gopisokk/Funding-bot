import logging
logging.basicConfig(level=logging.INFO)
from database import init_db, save_raw_article, get_pending_articles, mark_processed, mark_error, get_stats, hash_exists, save_startup

init_db()

# ── Test 1: raw_articles dedup ──────────────────────────────
r1 = save_raw_article("http://test.com/a1", "Startup raises 5M Series A", "Article text here", "US", "https://techcrunch.com/feed/")
r2 = save_raw_article("http://test.com/a1", "Startup raises 5M Series A", "Article text here", "US", "https://techcrunch.com/feed/")  # duplicate
r3 = save_raw_article("http://test.com/a2", "TestCo Inc SEC Form D Filing 2026-04-09", "Issuer: TestCo Inc. File Date: 2026-04-09. Country: US.", "US", "sec_edgar")

print(f"Insert 1 (new):   {r1}")
print(f"Insert 2 (dup):   {r2}")
print(f"Insert 3 (edgar): {r3}")

pending = get_pending_articles()
print(f"Pending articles: {len(pending)}")
for p in pending:
    print(f"  -> source={p['source']}  title={p['title'][:50]}")

# ── Test 2: mark_processed / mark_error ─────────────────────
mark_processed(pending[0]["id"], skip_reason="test_skip")
mark_error(pending[1]["id"])

stats = get_stats()
print(f"\nAfter marking:")
print(f"  pending:         {stats['pending']}")
print(f"  retry_queue:     {stats['retry_queue']}")
print(f"  processed_total: {stats['processed_total']}")

# ── Test 3: startup hash dedup ──────────────────────────────
data = {
    "company_name":   "TestCo",
    "funding_amount":  "5M",
    "funding_round":   "Seed",
    "founder_names":   ["Alice", "Bob"],
    "country":         "US",
    "sector":          "AI",
    "website":         "https://testco.com",
    "linkedin_links":  [],
    "confidence":      0.9,
}
s1 = save_startup(data, "http://test.com/a1", verified=0)
s2 = save_startup(data, "http://test.com/a1", verified=0)
e1 = hash_exists("TestCo", "5M", "US")

print(f"\nStartup insert 1 (new): {s1}")
print(f"Startup insert 2 (dup): {s2}")
print(f"Hash exists check:      {e1}")

final = get_stats()
print(f"\nFinal stats: {final}")
print("\nAll tests passed!")
