"""Quick test: fetch from a few RSS sources and show results."""
from loguru import logger

from src.ingestion.sources import fetch_rss_feed
from src.ingestion.prefilter import prefilter

# Test 1: RBI Notifications
print("\n=== RBI Notifications ===")
rbi = fetch_rss_feed(
    "https://www.rbi.org.in/notifications_rss.xml",
    "RBI Notifications",
    "Regulatory Circular",
    max_items=5,
)
for a in rbi[:3]:
    print(f"  [{a.publication_date}] {a.title[:80]}")
    print(f"    URL: {a.source_url[:80]}")
    print()

# Test 2: Livemint Companies
print("\n=== Livemint Companies ===")
mint = fetch_rss_feed(
    "https://www.livemint.com/rss/companies",
    "Livemint - Companies",
    "News Report",
    max_items=5,
)
for a in mint[:3]:
    print(f"  [{a.publication_date}] {a.title[:80]}")
    print(f"    URL: {a.source_url[:80]}")
    print()

# Test 3: Pre-filter all fetched articles
all_articles = rbi + mint
print(f"\n=== Pre-filter ({len(all_articles)} articles) ===")
filtered = prefilter(all_articles)
print(f"  Passed: {len(filtered)}")
for a in filtered[:3]:
    print(f"  [Q:{a.has_quant} R:{a.has_regulatory}] {a.title[:70]}")
