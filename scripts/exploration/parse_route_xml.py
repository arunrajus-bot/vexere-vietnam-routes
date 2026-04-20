"""
Fetch and parse Vexere's route.xml sitemap to extract all cities and routes.
"""
import sys, requests, urllib3, json, re, time, csv
from collections import defaultdict
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/xml,text/xml,*/*",
    "Accept-Language": "vi-VN,vi;q=0.9",
})
SESSION.verify = False

print("Fetching route.xml sitemap...")
r = SESSION.get("https://vexere.com/route.xml", timeout=60, verify=False)
print(f"  Status: {r.status_code}")
print(f"  Content-Type: {r.headers.get('Content-Type', 'N/A')}")
print(f"  Content size: {len(r.text):,} chars")
print(f"  First 500 chars:\n{r.text[:500]}")
print(f"\n  Last 200 chars:\n{r.text[-200:]}")

if r.status_code != 200:
    print(f"\nFailed to fetch route.xml. Trying alternative...")
    # Check if robots.txt shows more disallowed paths that might lead to good data
    r2 = SESSION.get("https://vexere.com/robots.txt", timeout=10, verify=False)
    print(f"\nrobots.txt full content:\n{r2.text}")
    sys.exit(0)

xml = r.text

# ─── Parse the XML for route URLs ────────────────────────────────────────────
# The URL pattern: https://vexere.com/vi-VN/ve-xe-khach-tu-[origin]-di-[dest]-[originId]t[destId].html
urls = re.findall(r'<loc>([^<]+ve-xe-khach[^<]+)</loc>', xml)
print(f"\n  Total route URLs found: {len(urls)}")
print(f"\n  Sample URLs:")
for u in urls[:5]:
    print(f"    {u}")

# ─── Parse slugs and IDs ──────────────────────────────────────────────────────
print("\n  Parsing IDs from URLs...")

locations = {}  # id -> {id, slug, type, appearances}

for url in urls:
    # Pattern: tu-[origin-slug]-di-[dest-slug]-[originId]t[destId].html
    m = re.search(r'tu-(.+)-di-(.+)-(\d+)t(\d+)\.html', url)
    if m:
        origin_slug, dest_slug, origin_id, dest_id = m.groups()
        origin_id, dest_id = int(origin_id), int(dest_id)
        
        # Clean up slugs (remove trailing hyphens that might be part of the dest slug)
        # The dest slug ends just before -[destId].html
        
        if origin_id not in locations:
            locations[origin_id] = {"id": origin_id, "slug": origin_slug, "as_origin": 0, "as_dest": 0}
        if dest_id not in locations:
            locations[dest_id] = {"id": dest_id, "slug": dest_slug, "as_origin": 0, "as_dest": 0}
        
        locations[origin_id]["as_origin"] += 1
        locations[dest_id]["as_dest"] += 1

print(f"  Unique location IDs found: {len(locations)}")

# Sort by ID
sorted_locs = sorted(locations.values(), key=lambda x: x["id"])

# ─── Categorize IDs ───────────────────────────────────────────────────────────
province_range = [(l) for l in sorted_locs if 100 <= l["id"] <= 800]
district_range_2k = [(l) for l in sorted_locs if 2000 <= l["id"] < 20000]
district_range_20k = [(l) for l in sorted_locs if 20000 <= l["id"] < 30000]
other = [(l) for l in sorted_locs if l["id"] < 100 or l["id"] >= 30000]

print(f"\n  ID Range Analysis:")
print(f"    Province-range (100-800): {len(province_range)} locations")
print(f"    District-range (2000-20000): {len(district_range_2k)} locations")
print(f"    District-range (20000-30000): {len(district_range_20k)} locations")
print(f"    Other: {len(other)} locations")

# Show all province-range locations
print(f"\n  Province-range locations (100-800):")
for loc in province_range:
    print(f"    ID={loc['id']:5d} slug={loc['slug'][:50]} (orig:{loc['as_origin']}, dest:{loc['as_dest']})")

print(f"\n  District-range locations (2000-20000):")
for loc in district_range_2k:
    print(f"    ID={loc['id']:6d} slug={loc['slug'][:50]} (orig:{loc['as_origin']}, dest:{loc['as_dest']})")

print(f"\n  District-range locations (20000-30000):")
for loc in district_range_20k:
    print(f"    ID={loc['id']:6d} slug={loc['slug'][:50]} (orig:{loc['as_origin']}, dest:{loc['as_dest']})")

if other:
    print(f"\n  Other IDs:")
    for loc in other:
        print(f"    ID={loc['id']:6d} slug={loc['slug'][:50]}")

# ─── Save to CSV ─────────────────────────────────────────────────────────────
print(f"\n  Saving {len(sorted_locs)} locations to CSV...")
with open("vexere_all_locations_from_sitemap.csv", "w", encoding="utf-8-sig", newline='') as f:
    writer = csv.DictWriter(f, fieldnames=["id", "slug", "as_origin", "as_dest", "id_range"])
    writer.writeheader()
    for loc in sorted_locs:
        loc["id_range"] = (
            "province" if 100 <= loc["id"] <= 800
            else "district_2k" if 2000 <= loc["id"] < 20000
            else "district_20k" if 20000 <= loc["id"] < 30000
            else "other"
        )
        writer.writerow(loc)

print(f"  Saved to vexere_all_locations_from_sitemap.csv")

# Save XML too
with open("route_sitemap.xml", "w", encoding="utf-8") as f:
    f.write(xml)
print(f"  Saved route.xml ({len(xml):,} chars)")

print(f"\n====== FINAL SUMMARY ======")
print(f"  Total unique locations in Vexere's route sitemap: {len(sorted_locs)}")
print(f"  Province-level: {len(province_range)}")
print(f"  District-level (2000-20000 range): {len(district_range_2k)}")
print(f"  District-level (20000-30000 range): {len(district_range_20k)}")
print(f"  Total routes: {len(urls)}")

print("\n[DONE]")
