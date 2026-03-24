import sqlite3
import json
import hashlib
from datetime import datetime
import os
from config import DB_PATH

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS startups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT,
            amount TEXT,
            round TEXT,
            founders TEXT,
            country TEXT,
            sector TEXT,
            website TEXT,
            linkedin TEXT,
            source_url TEXT,
            date_found TEXT DEFAULT (date('now')),
            hash TEXT UNIQUE
        )
    ''')
    conn.commit()
    conn.close()

def save_startup(data, source_url):
    company = data.get("company_name") or ""
    amount = data.get("funding_amount") or ""
    country = data.get("country") or ""
    
    hash_str = f"{company}_{amount}_{country}".lower()
    hash_md5 = hashlib.md5(hash_str.encode('utf-8')).hexdigest()
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    success = False
    try:
        founders_str = json.dumps(data.get("founder_names") or [])
        linkedin_str = json.dumps(data.get("linkedin_links") or [])
        
        cursor.execute('''
            INSERT INTO startups (company, amount, round, founders, country, sector, website, linkedin, source_url, hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            data.get("company_name"),
            data.get("funding_amount"),
            data.get("funding_round"),
            founders_str,
            data.get("country"),
            data.get("sector"),
            data.get("website"),
            linkedin_str,
            source_url,
            hash_md5
        ))
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        success = False
    finally:
        conn.close()
    
    return success

def get_todays_startups():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM startups 
        WHERE date_found = date('now')
        ORDER BY country, amount DESC
    ''')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_yesterdays_startups():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM startups 
        WHERE date_found = date('now', '-1 day')
        ORDER BY country, amount DESC
    ''')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def backup_to_json():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM startups')
    rows = cursor.fetchall()
    conn.close()
    
    data = [dict(row) for row in rows]
    with open('backup.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)