import requests

HEADERS = {
    "User-Agent": "FundingBot/1.0 personal-research radha@example.com",
    "Accept": "application/json",
}

# Test 1: EDGAR full-text search (correct URL)
url1 = "https://efts.sec.gov/LATEST/search-index?q=%22%22&forms=D&dateRange=custom&startdt=2026-04-06&enddt=2026-04-09&from=0"
print("Testing:", url1)
try:
    r = requests.get(url1, headers=HEADERS, timeout=15)
    print(f"Status: {r.status_code}")
    print(f"Content-Type: {r.headers.get('content-type')}")
    print(f"Body (first 500): {r.text[:500]}")
except Exception as e:
    print(f"Error: {e}")

print()

# Test 2: The EDGAR search UI endpoint (used by the website)
url2 = "https://efts.sec.gov/LATEST/search-index?q=%22%22&forms=D&dateRange=custom&startdt=2026-04-08&enddt=2026-04-09"
print("Testing:", url2)
try:
    r2 = requests.get(url2, headers=HEADERS, timeout=15)
    print(f"Status: {r2.status_code}")
    print(f"Body (first 500): {r2.text[:500]}")
except Exception as e:
    print(f"Error: {e}")

print()

# Test 3: The correct EDGAR full-text search API
url3 = "https://efts.sec.gov/LATEST/search-index?q=%22venture%22&forms=D&dateRange=custom&startdt=2026-04-07"
print("Testing:", url3)
try:
    r3 = requests.get(url3, headers={"User-Agent": "Mozilla/5.0 FundingBot radha@example.com", "Accept": "application/json"}, timeout=15)
    print(f"Status: {r3.status_code}")
    print(f"Body (first 800): {r3.text[:800]}")
except Exception as e:
    print(f"Error: {e}")
