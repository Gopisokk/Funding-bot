import sys, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from database import get_todays_startups, search_startups, get_stats

print("=" * 60)
print("LIVE DB SNAPSHOT")
print("=" * 60)

stats = get_stats()
print(f"\nPipeline Stats:")
print(f"  Startups today:   {stats['startups_today']}")
print(f"  Startups total:   {stats['startups_total']}")
print(f"  Pending articles: {stats['pending']}")
print(f"  Retry queue:      {stats['retry_queue']}")

print("\nTop Skip Reasons:")
for reason, cnt in (stats['top_skip_reasons'] or []):
    print(f"  {reason:30s} {cnt}")

rows = get_todays_startups()
india = [r for r in rows if r.get('country') == 'India']
us    = [r for r in rows if r.get('country') == 'US']

print(f"\n{'='*60}")
print(f"INDIA ({len(india)} deals today)")
print(f"{'='*60}")
for r in india:
    founders = ", ".join(json.loads(r.get('founders','[]') or '[]'))
    print(f"  {r['company']:30s} | {(r['amount'] or 'N/A'):15s} | {r.get('round','') or ''}")
    if founders:
        print(f"    Founders: {founders}")
    if r.get('sector'):
        print(f"    Sector:   {r['sector']}")

print(f"\n{'='*60}")
print(f"US ({len(us)} deals today)")
print(f"{'='*60}")
for r in us[:20]:  # cap at 20
    founders = ", ".join(json.loads(r.get('founders','[]') or '[]'))
    print(f"  {r['company']:30s} | {(r['amount'] or 'N/A'):15s} | {r.get('round','') or ''}")
    if founders:
        print(f"    Founders: {founders}")
    if r.get('sector'):
        print(f"    Sector:   {r['sector']}")

print(f"\n{'='*60}")
print("SEARCH TEST: 'AI'")
print(f"{'='*60}")
ai_results = search_startups("AI")
for r in ai_results[:8]:
    print(f"  {r['company']:30s} | {r['country']:6s} | {r['sector'] or ''}")
