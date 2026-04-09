"""
migrate_db.py — Run once to upgrade existing startups.db to the new schema.

Safe to run multiple times (uses ADD COLUMN IF NOT EXISTS pattern).
"""
import sqlite3
from config import DB_PATH

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# ── Inspect current state ────────────────────────────────────
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in cursor.fetchall()]
print("Existing tables:", tables)

cursor.execute("PRAGMA table_info(startups)")
cols = [row[1] for row in cursor.fetchall()]
print("startups columns:", cols)

# ── Add missing columns to startups ─────────────────────────
if "date_found" not in cols:
    cursor.execute("ALTER TABLE startups ADD COLUMN date_found TEXT")
    print("Added: date_found")

if "verified" not in cols:
    cursor.execute("ALTER TABLE startups ADD COLUMN verified INTEGER DEFAULT 0")
    print("Added: verified")

# ── Create raw_articles if it doesn't exist ──────────────────
if "raw_articles" not in tables:
    cursor.execute('''
        CREATE TABLE raw_articles (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            url         TEXT    UNIQUE,
            title       TEXT,
            text        TEXT,
            country     TEXT,
            source      TEXT,
            published_at TEXT,
            fetched_at  TEXT DEFAULT (datetime('now')),
            processed   INTEGER DEFAULT 0,
            retry_count INTEGER DEFAULT 0,
            skip_reason TEXT
        )
    ''')
    print("Created: raw_articles")
else:
    print("raw_articles already exists — skipping")

conn.commit()
conn.close()
print("\nMigration complete.")
