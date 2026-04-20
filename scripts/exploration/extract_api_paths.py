"""
Extract all API paths from Vexere's JS bundle and probe the autocomplete endpoint.
"""
import sys, requests, urllib3, json, re, time
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "vi-VN,vi;q=0.9",
    "Referer": "https://vexere.com/vi-VN/",
    "Origin": "https://vexere.com",
})
SESSION.verify = False

API_BASE = "https://api.vexere.com"

# Fetch the commons bundle
COMMONS_URL = "https://storage.googleapis.com/fe-production/_next/static/chunks/commons.dfc4bcd5f97fe9a9a823.js"

print("Fetching commons.js bundle...")
r = SESSION.get(COMMONS_URL, timeout=30, verify=False)
print(f"  Status: {r.status_code}, Size: {len(r.text):,} chars")

js = r.text

# Extract ALL string paths that look like API routes
all_paths = re.findall(r'["\'](/[a-zA-Z][a-zA-Z0-9/_\-{}$]+)["\']', js)
unique_paths = sorted(set(all_paths))
print(f"\n  Total unique paths found: {len(unique_paths)}")

# Filter for location/search/autocomplete related
location_paths = [p for p in unique_paths if any(kw in p.lower() for kw in [
    'location', 'autocomplete', 'search', 'suggest', 'province', 'district',
    'city', 'station', 'route', 'destination', 'origin', 'bus', 'area'
])]
print(f"\n  Location-related paths ({len(location_paths)}):")
for p in location_paths:
    print(f"    {p}")

print(f"\n  All paths (first 80):")
for p in unique_paths[:80]:
    print(f"    {p}")

# Now test the autocomplete endpoint specifically  
print("\n" + "=" * 60)
print("TESTING /autocomplete ENDPOINT")
print("=" * 60)

queries = ["a", "hà nội", "sài gòn", "đà lạt", ""]
for q in queries:
    url = f"{API_BASE}/autocomplete?q={requests.utils.quote(q)}"
    r = SESSION.get(url, timeout=10, verify=False)
    print(f"\n  q={repr(q)}: status={r.status_code}, size={len(r.text)}")
    if r.status_code == 200 or len(r.text) > 50:
        print(f"  Response: {r.text[:300]}")
    
    # Also try without encoding
    url2 = f"{API_BASE}/autocomplete?q={q}"
    r2 = SESSION.get(url2, timeout=10, verify=False)
    if r2.status_code != r.status_code:
        print(f"  [unencoded] status={r2.status_code}, size={len(r2.text)}")
        print(f"  Response: {r2.text[:300]}")
    time.sleep(0.3)

# Also check what the 400 error body is
print("\n--- 400 Error Body ---")
r = SESSION.get(f"{API_BASE}/locations?q=test", timeout=10, verify=False)
print(f"  Status: {r.status_code}")
print(f"  Body: {r.text}")
print(f"  Headers: {dict(r.headers)}")

print("\n[DONE]")
