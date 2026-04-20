"""
1. Try Vexere sitemap for all city URLs
2. Parse __NEXT_DATA__ props from homepage for pre-loaded locations
3. Check homelanguage.vi.js for embedded location data
"""
import sys, requests, urllib3, json, re, time, csv
from urllib.parse import quote
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "vi-VN,vi;q=0.9",
    "Referer": "https://vexere.com/vi-VN/",
})
SESSION.verify = False

# ─── Try sitemaps ─────────────────────────────────────────────────────────────
print("=== SITEMAPS ===")
sitemap_urls = [
    "https://vexere.com/sitemap.xml",
    "https://vexere.com/sitemap_index.xml",
    "https://vexere.com/sitemap-locations.xml",
    "https://vexere.com/sitemap-cities.xml",
    "https://vexere.com/vi-VN/sitemap.xml",
    "https://vexere.com/robots.txt",
]
for url in sitemap_urls:
    r = SESSION.get(url, timeout=15, verify=False)
    ct = r.headers.get('Content-Type', '')
    print(f"  [{r.status_code}] {url}: {ct}: {r.text[:200]}")
    time.sleep(0.3)

# ─── Get __NEXT_DATA__ from homepage ────────────────────────────────────────
print("\n=== __NEXT_DATA__ from homepage ===")
r = SESSION.get("https://vexere.com/vi-VN/", timeout=20, verify=False)
html = r.text

next_data_match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.DOTALL)
if next_data_match:
    nd = json.loads(next_data_match.group(1))
    print(f"  Top-level keys: {list(nd.keys())}")
    
    # Look for props
    props = nd.get('props', {})
    page_props = props.get('pageProps', {})
    print(f"  pageProps keys: {list(page_props.keys())}")
    
    # Look for location-related keys
    for key in page_props:
        val = page_props[key]
        if isinstance(val, list) and len(val) > 5:
            print(f"  pageProps.{key}: list of {len(val)} items")
            if val:
                print(f"    First item: {str(val[0])[:200]}")
        elif isinstance(val, dict) and len(str(val)) > 100:
            print(f"  pageProps.{key}: dict with keys {list(val.keys())[:5]}")
    
    # Save full nextdata for inspection
    with open("nextdata_homepage.json", "w", encoding="utf-8") as f:
        json.dump(nd, f, ensure_ascii=False, indent=2)
    print(f"\n  Saved full __NEXT_DATA__ to nextdata_homepage.json ({len(json.dumps(nd)):,} chars)")
    
    # Search for any 'location' related data
    nd_str = json.dumps(nd, ensure_ascii=False)
    location_keys = re.findall(r'"(?:location|province|district|city|destination)[^"]*":\s*(\[.{10,100}?\]|\{.{10,100}?\})', nd_str[:50000])
    print(f"\n  Location-related values: {len(location_keys)}")
    for lk in location_keys[:5]:
        print(f"    {lk[:200]}")
else:
    print("  No __NEXT_DATA__ found")

# ─── Check the booking search page ────────────────────────────────────────────
print("\n=== __NEXT_DATA__ from booking page ===")
booking_url = "https://vexere.com/vi-VN/xe-khach-tu-sai-gon-di-ha-noi.html"
r2 = SESSION.get(booking_url, timeout=20, verify=False)
nd2_match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.+?)</script>', r2.text, re.DOTALL)
if nd2_match:
    nd2 = json.loads(nd2_match.group(1))
    pp2 = nd2.get('props', {}).get('pageProps', {})
    print(f"  pageProps keys: {list(pp2.keys())}")
    
    # Search for location-related arrays
    for key in pp2:
        val = pp2[key]
        if isinstance(val, list) and len(val) > 3:
            print(f"  {key}: list of {len(val)}")
            if val and isinstance(val[0], dict):
                print(f"    First item keys: {list(val[0].keys())[:8]}")
                print(f"    First item: {str(val[0])[:200]}")
        elif isinstance(val, dict):
            for k2, v2 in val.items():
                if isinstance(v2, list) and len(v2) > 3:
                    print(f"  {key}.{k2}: list of {len(v2)}")
                    if v2:
                        print(f"    First: {str(v2[0])[:200]}")

# ─── Check the homelanguage.vi.js file ────────────────────────────────────────
print("\n=== homelanguage.vi.js ===")
r3 = SESSION.get("https://vexere.com/js/homelanguage.vi.js", timeout=20, verify=False)
print(f"  Status: {r3.status_code}, size: {len(r3.text):,}")
if r3.status_code == 200:
    js3 = r3.text
    # Look for location arrays
    locs = re.findall(r'(?:location|province|city|district)\s*[:=]\s*(\[.{50,500}?\])', js3[:100000], re.DOTALL)
    print(f"  Location arrays found: {len(locs)}")
    for l in locs[:3]:
        print(f"  {l[:300]}")

# ─── Check specific page for each first-letter to see if Vexere has location pages ─
print("\n=== Vexere location/area pages ===")
# Check if there's a dedicated area listing page
for url in [
    "https://vexere.com/vi-VN/xe-khach/ve-xe-khach.html",
    "https://vexere.com/vi-VN/ve-xe-khach.html",
    "https://vexere.com/vi-VN/dia-diem.html",
    "https://vexere.com/vi-VN/tuyen-xe.html",
    "https://vexere.com/vi-VN/locations",
    "https://vexere.com/vi-VN/all-routes.html",
]:
    r4 = SESSION.get(url, timeout=15, verify=False)
    print(f"  [{r4.status_code}] {url.split('/')[-1]}")
    if r4.status_code == 200:
        # Extract location links
        links = re.findall(r'href="[^"]*ve-xe-khach[^"]*"', r4.text)
        print(f"    Found {len(links)} bus route links")
        for lnk in links[:5]:
            print(f"    {lnk[:100]}")
    time.sleep(0.3)

print("\n[DONE]")
