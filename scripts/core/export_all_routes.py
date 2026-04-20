"""
Fetch all 12 route XML sub-sitemaps and export every route to CSV + JSON.
"""
import requests, urllib3, json, re, time, csv
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 Chrome/124.0.0.0"})
SESSION.verify = False

# ─── Fetch all 12 sub-sitemaps ────────────────────────────────────────────────
print("Fetching route sub-sitemaps...")
all_urls = []
for i in range(1, 13):
    url = f"https://vexere.com/route/route-{i}.xml"
    try:
        r = SESSION.get(url, timeout=30, verify=False)
        if r.status_code == 200:
            urls = re.findall(r'<loc>([^<]+)</loc>', r.text)
            all_urls.extend(urls)
            print(f"  route-{i}.xml: {len(urls):5,} URLs  (running total: {len(all_urls):6,})")
        else:
            print(f"  route-{i}.xml: HTTP {r.status_code}")
    except Exception as e:
        print(f"  route-{i}.xml: ERROR {e}")
    time.sleep(0.3)

print(f"\nTotal URLs: {len(all_urls):,}")

# ─── Parse each URL into structured fields ────────────────────────────────────
print("Parsing routes...")
routes = []
parse_errors = 0

for url in all_urls:
    # e.g. https://vexere.com/vi-VN/ve-xe-khach-tu-[origin-slug]-di-[dest-slug]-[originId]t[destId].html
    m = re.search(r'/ve-xe-khach-tu-(.+?)-di-(.+?)-(\d+)t(\d+)\.html', url)
    if m:
        origin_slug, dest_slug, origin_id, dest_id = m.groups()
        routes.append({
            "origin_id":    int(origin_id),
            "origin_slug":  origin_slug,
            "dest_id":      int(dest_id),
            "dest_slug":    dest_slug,
            "url":          url,
        })
    else:
        parse_errors += 1

print(f"Parsed: {len(routes):,} routes  (errors: {parse_errors})")

# ─── Sort by origin_id then dest_id ──────────────────────────────────────────
routes.sort(key=lambda r: (r["origin_id"], r["dest_id"]))

# ─── Save CSV ─────────────────────────────────────────────────────────────────
CSV_FILE = "vexere_all_55011_routes.csv"
print(f"\nSaving to {CSV_FILE}...")
with open(CSV_FILE, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["origin_id","origin_slug","dest_id","dest_slug","url"])
    writer.writeheader()
    writer.writerows(routes)
print(f"  Saved {len(routes):,} rows")

# ─── Save JSON ────────────────────────────────────────────────────────────────
JSON_FILE = "vexere_all_55011_routes.json"
print(f"Saving to {JSON_FILE}...")
with open(JSON_FILE, "w", encoding="utf-8") as f:
    json.dump(routes, f, ensure_ascii=False, separators=(',', ':'))
print(f"  Saved {len(routes):,} entries ({round(len(open(JSON_FILE).read())/1024/1024,1)} MB)")

# ─── Quick stats ──────────────────────────────────────────────────────────────
from collections import Counter
origin_counts = Counter(r["origin_id"] for r in routes)
dest_counts   = Counter(r["dest_id"]   for r in routes)

print(f"\n====== STATS ======")
print(f"  Total routes:          {len(routes):6,}")
print(f"  Unique origins:        {len(origin_counts):6,}")
print(f"  Unique destinations:   {len(dest_counts):6,}")

print(f"\n  Top 10 origins by route count:")
for loc_id, cnt in origin_counts.most_common(10):
    slug = next((r["origin_slug"] for r in routes if r["origin_id"] == loc_id), "?")
    print(f"    ID={loc_id:7d}  {slug[:45]:45s}  {cnt:4d} routes")

print(f"\n  Top 10 destinations by route count:")
for loc_id, cnt in dest_counts.most_common(10):
    slug = next((r["dest_slug"] for r in routes if r["dest_id"] == loc_id), "?")
    print(f"    ID={loc_id:7d}  {slug[:45]:45s}  {cnt:4d} routes")

print("\n[DONE]")
