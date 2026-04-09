"""
test_groq.py — Validate Groq key and test extraction on a real article.
"""
import sys
import io
import json
from groq import Groq
from dotenv import load_dotenv
import os

# Force UTF-8 output on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# ── Test 1: Groq connectivity ─────────────────────────────
print("Test 1: Groq API key check...")
try:
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": "Say OK"}],
        temperature=0.0,
        max_tokens=5,
    )
    print(f"  [PASS] Groq connected: {resp.choices[0].message.content.strip()}")
except Exception as e:
    print(f"  [FAIL] Groq failed: {e}")
    exit(1)

# ── Test 2: JSON array extraction (roundup article) ────────
print("\nTest 2: JSON array extraction (roundup article with 3 startups)...")

ARRAY_PROMPT = """You are a startup funding data extraction engine. Extract ALL startup funding events mentioned in the article.

Return a JSON object with a single key "startups" containing an array.
Each item in the array must follow this exact schema:
{
  "company_name":    "string or null",
  "funding_amount":  "string like '$5M' or null",
  "funding_round":   "string like 'Series A' or 'Seed' or null",
  "founder_names":   ["list of strings"] or [],
  "country":         "India" or "US" or null,
  "sector":          "string or null",
  "website":         "url or null",
  "linkedin_links":  ["urls"] or [],
  "confidence":      0.0 to 1.0
}
Rules: confidence = how clearly a real funding event is described.
Country must be only "India" or "US".
Return empty array [] if no funding events found.
DO NOT add commentary.

Article Country Tag: India
Title: Indian startups raise big in Q1 2026: Rapido raises $200M, Zepto secures $350M, Innovaccer gets $275M
Text: In a strong start to 2026, several Indian startups announced significant funding rounds.
Rapido, the bike taxi app founded by Aravind Sanka, raised $200 million in a Series E round led by WestBridge Capital.
Zepto, the 10-minute grocery startup co-founded by Aadit Palicha and Kaivalya Vohra, secured $350 million Series G at a $5 billion valuation.
Innovaccer, the healthcare data platform, announced a $275 million Series F round. The startup was founded by Abhinav Shashank."""

resp2 = client.chat.completions.create(
    model="llama-3.3-70b-versatile",
    messages=[{"role": "user", "content": ARRAY_PROMPT}],
    temperature=0.1,
    response_format={"type": "json_object"},
)
parsed = json.loads(resp2.choices[0].message.content)
startups = parsed.get("startups", [])
print(f"  Found {len(startups)} startups (expected 3):")
for s in startups:
    print(f"    -> {s.get('company_name')} | {s.get('funding_amount')} | {s.get('funding_round')} | confidence={s.get('confidence')}")

assert len(startups) == 3, f"Expected 3 startups, got {len(startups)}"
print("  [PASS] Roundup extraction OK")

# ── Test 3: SEC EDGAR extraction ────────────────────────────
print("\nTest 3: SEC EDGAR structured extraction...")

SEC_PROMPT = """You are processing a US SEC Form D regulatory filing.
Return a JSON object with a single key "startups" containing an array with ONE item:
{
  "company_name":    "string",
  "funding_amount":  null,
  "funding_round":   "Exempt Offering (Form D)",
  "founder_names":   [],
  "country":         "US",
  "sector":          null,
  "website":         null,
  "linkedin_links":  [],
  "confidence":      0.85
}
DO NOT add commentary. Only return the JSON object.

Filing Text:
SEC Form D Filing. Company: RoadRunner AI LLC. State of Business: CA. File Date: 2026-04-07. CIK: 0002156789. Country: US."""

resp3 = client.chat.completions.create(
    model="llama-3.3-70b-versatile",
    messages=[{"role": "user", "content": SEC_PROMPT}],
    temperature=0.1,
    response_format={"type": "json_object"},
)
parsed3 = json.loads(resp3.choices[0].message.content)
startups3 = parsed3.get("startups", [])
print(f"  EDGAR result: company={startups3[0].get('company_name') if startups3 else 'NONE'} | confidence={startups3[0].get('confidence') if startups3 else 'N/A'}")
assert startups3 and startups3[0].get("company_name"), "EDGAR extraction failed"
print("  [PASS] SEC EDGAR extraction OK")

# ── Test 4: Validation gate (low confidence rejection) ──────
print("\nTest 4: Validation gate — low confidence rejection...")
from extractor import validate_startup
bad_item = {"company_name": "FakeNews Corp", "funding_amount": None, "confidence": 0.3, "country": "US"}
is_valid, reason = validate_startup(bad_item, "US")
assert not is_valid, "Should have rejected low confidence"
print(f"  [PASS] Rejected correctly: skip_reason={reason}")

good_item = {"company_name": "Rapido", "funding_amount": "$200M", "confidence": 0.95, "country": "India"}
is_valid2, _ = validate_startup(good_item, "India")
assert is_valid2, "Should have passed"
print(f"  [PASS] Accepted correctly: {good_item['company_name']}")

print("\n========================================")
print("[ALL TESTS PASSED] Bot is ready to run.")
print("========================================")
print("\nNext step: fix TELEGRAM_TOKEN in .env then run: python bot.py")
