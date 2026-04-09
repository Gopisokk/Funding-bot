import sqlite3
conn = sqlite3.connect("startups.db")
cursor = conn.cursor()

cursor.execute("SELECT processed, retry_count, COUNT(*) as n FROM raw_articles GROUP BY processed, retry_count ORDER BY processed, retry_count")
rows = cursor.fetchall()
print("raw_articles breakdown:")
for r in rows:
    label = {0: "pending", 1: "done", 2: "error"}.get(r[0], "?")
    print(f"  processed={r[0]} ({label}), retry_count={r[1]}, count={r[2]}")

cursor.execute("SELECT COUNT(*) FROM startups")
print(f"\nStartups in DB: {cursor.fetchone()[0]}")

cursor.execute("SELECT skip_reason, COUNT(*) FROM raw_articles WHERE skip_reason IS NOT NULL GROUP BY skip_reason")
print("\nSkip reasons:")
for r in cursor.fetchall():
    print(f"  {r[0]}: {r[1]}")

conn.close()
