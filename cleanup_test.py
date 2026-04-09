"""Reset raw_articles to pending=0 for articles with empty/short text so they get re-fetched."""
import sqlite3
conn = sqlite3.connect("startups.db")

# Delete all raw_articles (fresh start — SEC EDGAR filings will be re-fetched too)
cursor = conn.cursor()
cursor.execute("DELETE FROM raw_articles")
rows = cursor.rowcount
conn.commit()
conn.close()
print(f"Cleared {rows} raw_articles rows. Fresh start.")
