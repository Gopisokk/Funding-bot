"""
dedupe_existing.py — Remove duplicate startups from existing DB.

Keeps the most complete record (has amount, has founders, most recent).
Rebuilds hash column with new normalised hashing function.
"""
import sqlite3
import json
from database import DB_PATH, _normalise_amount, startup_hash

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

cursor.execute("SELECT * FROM startups ORDER BY id ASC")
all_rows = [dict(r) for r in cursor.fetchall()]
print(f"Total rows before dedup: {len(all_rows)}")

seen   = {}   # new_hash -> row_id to keep
to_del = []

for row in all_rows:
    company = (row.get("company") or "").strip()
    amount  = (row.get("amount") or "").strip()
    country = (row.get("country") or "").strip()

    new_hash = startup_hash(company, amount, country)

    if new_hash in seen:
        # Keep the one with more data (founders, amount, sector)
        kept_id = seen[new_hash]
        kept    = next(r for r in all_rows if r["id"] == kept_id)

        # Score: count non-empty fields
        def score(r):
            return sum([
                bool(r.get("amount")),
                bool(r.get("round")),
                bool(r.get("founders") and r["founders"] != "[]"),
                bool(r.get("sector")),
                bool(r.get("website")),
            ])

        if score(row) > score(kept):
            to_del.append(kept_id)
            seen[new_hash] = row["id"]
        else:
            to_del.append(row["id"])
    else:
        seen[new_hash] = row["id"]
        # Update hash in DB with new normalised value
        cursor.execute("UPDATE startups SET hash = ? WHERE id = ?", (new_hash, row["id"]))

# Delete duplicates
if to_del:
    placeholders = ",".join("?" * len(to_del))
    cursor.execute(f"DELETE FROM startups WHERE id IN ({placeholders})", to_del)
    print(f"Removed {len(to_del)} duplicates.")

conn.commit()
conn.close()

# Verify
conn2 = sqlite3.connect(DB_PATH)
c2 = conn2.cursor()
c2.execute("SELECT COUNT(*) FROM startups")
print(f"Total rows after dedup:  {c2.fetchone()[0]}")
conn2.close()
