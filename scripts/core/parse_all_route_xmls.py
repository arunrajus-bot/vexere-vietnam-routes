"""
Fetch all route-N.xml sub-sitemaps and extract ALL location IDs.
"""
import sys, requests, urllib3, json, re, time, csv
from collections import defaultdict
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/xml,*/*",
})
SESSION.verify = False

# ─── Fetch the 12 sub-sitemaps ────────────────────────────────────────────────
print("Fetching all route sub-sitemaps...")

all_urls = []
for i in range(1, 13):
    url = f"https://vexere.com/route/route-{i}.xml"
    try:
        r = SESSION.get(url, timeout=30, verify=False)
        if r.status_code == 200:
            urls = re.findall(r'<loc>([^<]+)</loc>', r.text)
            all_urls.extend(urls)
            print(f"  route-{i}.xml: {len(urls)} URLs (total so far: {len(all_urls)})")
        else:
            print(f"  route-{i}.xml: status {r.status_code}")
    except Exception as e:
        print(f"  route-{i}.xml: error {e}")
    time.sleep(0.3)

print(f"\nTotal URLs collected: {len(all_urls)}")

# ─── Filter for bus route URLs ────────────────────────────────────────────────
route_urls = [u for u in all_urls if 've-xe-khach' in u or 'bus-ticket' in u]
print(f"Bus route URLs: {len(route_urls)}")
print(f"\nSample URLs:")
for u in route_urls[:5]:
    print(f"  {u}")

# ─── Parse slugs and IDs from URLs ────────────────────────────────────────────
locations = {}  # id -> data

parse_errors = 0
for url in route_urls:
    # Pattern: tu-[origin-slug]-di-[dest-slug]-[originId]t[destId].html
    m = re.search(r'tu-(.+?)-di-(.+?)-(\d+)t(\d+)\.html', url)
    if m:
        origin_slug, dest_slug, origin_id, dest_id = m.groups()
        origin_id, dest_id = int(origin_id), int(dest_id)
        
        if origin_id not in locations:
            locations[origin_id] = {"id": origin_id, "slug": origin_slug, "as_origin": 0, "as_dest": 0, "dest_ids": set()}
        if dest_id not in locations:
            locations[dest_id] = {"id": dest_id, "slug": dest_slug, "as_origin": 0, "as_dest": 0, "dest_ids": set()}
        
        locations[origin_id]["as_origin"] += 1
        locations[origin_id]["dest_ids"].add(dest_id)
        locations[dest_id]["as_dest"] += 1
    else:
        parse_errors += 1

print(f"\nParsed {len(locations)} unique location IDs (parse errors: {parse_errors})")

# ─── Categorize IDs ───────────────────────────────────────────────────────────
sorted_locs = sorted(locations.values(), key=lambda x: x["id"])

# Remove set() for serialization
for loc in sorted_locs:
    loc["dest_count"] = len(loc.pop("dest_ids", set()))

province_range = [l for l in sorted_locs if 100 <= l["id"] <= 800]
district_2k = [l for l in sorted_locs if 2000 <= l["id"] < 20000]
district_20k = [l for l in sorted_locs if 20000 <= l["id"] < 30000]
other = [l for l in sorted_locs if l["id"] < 100 or l["id"] >= 30000]

print(f"\n====== LOCATION CATEGORY BREAKDOWN ======")
print(f"  Province-range (100-800):     {len(province_range):4d}")
print(f"  District-range (2000-20000):  {len(district_2k):4d}")
print(f"  District-range (20000-30000): {len(district_20k):4d}")
print(f"  Other IDs:                    {len(other):4d}")
print(f"  TOTAL:                        {len(sorted_locs):4d}")

print(f"\n====== PROVINCE-RANGE LOCATIONS ======")
for loc in province_range:
    active = "★" if loc["as_origin"] > 0 else " "
    print(f"  {active} ID={loc['id']:5d} slug={loc['slug'][:45]:45s} routes_from={loc['as_origin']:4d}")

print(f"\n====== DISTRICT-RANGE (2000-20000) LOCATIONS ======")
for loc in district_2k:
    active = "★" if loc["as_origin"] > 0 else " "
    print(f"  {active} ID={loc['id']:6d} slug={loc['slug'][:45]:45s} routes_from={loc['as_origin']:4d}")

print(f"\n====== DISTRICT-RANGE (20000-30000) LOCATIONS ======")
for loc in district_20k:
    active = "★" if loc["as_origin"] > 0 else " "
    print(f"  {active} ID={loc['id']:6d} slug={loc['slug'][:45]:45s} routes_from={loc['as_origin']:4d}")

if other:
    print(f"\n====== OTHER IDs ======")
    for loc in other:
        print(f"  ID={loc['id']:8d} slug={loc['slug'][:45]:45s}")

# ─── Save to CSV ─────────────────────────────────────────────────────────────
with open("vexere_complete_locations_sitemap.csv", "w", encoding="utf-8-sig", newline='') as f:
    writer = csv.DictWriter(f, fieldnames=["id", "slug", "as_origin", "as_dest", "dest_count", "category"])
    writer.writeheader()
    for loc in sorted_locs:
        loc["category"] = (
            "province" if 100 <= loc["id"] <= 800
            else "district_2k" if 2000 <= loc["id"] < 20000
            else "district_20k" if 20000 <= loc["id"] < 30000
            else "other"
        )
        writer.writerow({k: v for k, v in loc.items() if k != "dest_ids"})

print(f"\nSaved to vexere_complete_locations_sitemap.csv")
print("\n[DONE]")
