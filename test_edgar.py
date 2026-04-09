import logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
from database import init_db, get_pending_articles
init_db()
from sec_edgar import fetch_sec_edgar

new, dup = fetch_sec_edgar()
print(f"Result: new={new}, dup={dup}")

pending = get_pending_articles()
edgar_articles = [a for a in pending if a["source"] == "sec_edgar"]
print(f"SEC EDGAR articles in raw_articles: {len(edgar_articles)}")
for a in edgar_articles[:5]:
    print(f"  title={a['title'][:70]}")
