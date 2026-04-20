"""
Try to find Vexere's internal location API endpoints.
Queries the autocomplete for every letter of the Vietnamese alphabet
to extract all city names, IDs, and slugs.
"""
import sys, requests, urllib3, json, re, time
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
    "Referer": "https://vexere.com/vi-VN/",
    "Origin": "https://vexere.com",
    "x-requested-with": "XMLHttpRequest",
})
SESSION.verify = False

BASE = "https://vexere.com"
CANDIDATES = [
    "/api/locations?q={q}",
    "/api/v1/locations?q={q}",
    "/api/v2/locations?q={q}",
    "/api/v1/search/locations?q={q}",
    "/api/v2/search/locations?q={q}",
    "/api/locations/search?q={q}",
    "/api/search?q={q}&type=location",
    "/api/v1/autocomplete?q={q}",
    "/api/v2/autocomplete?q={q}",
    "/vi-VN/api/locations?q={q}",
    "/api/location/suggest?q={q}",
    "/api/suggest?q={q}",
    "/booking/api/locations?q={q}",
    "/api/station?q={q}",
    "/api/stations?q={q}",
    "/api/v1/station/search?q={q}",
    "/api/locations/autocomplete?q={q}",
    "/api/search/suggest?q={q}&type=location",
    "/api/location?keyword={q}",
    "/ve-xe-khach/api/locations?q={q}",
]

print("=" * 60)
print("PROBING POTENTIAL API ENDPOINTS")
print("=" * 60)

working_endpoints = []
for path in CANDIDATES:
    url = BASE + path.replace("{q}", "Hà Nội")
    try:
        r = SESSION.get(url, timeout=10, verify=False)
        status = r.status_code
        ct = r.headers.get("Content-Type", "")
        preview = r.text[:200].replace('\n', ' ')
        if status == 200 and ("json" in ct or preview.strip().startswith('[')):
            print(f"  [HIT  {status}] {path}")
            print(f"         Content-Type: {ct}")
            print(f"         Preview: {preview}")
            working_endpoints.append(path)
        else:
            print(f"  [MISS {status}] {path}")
    except Exception as e:
        print(f"  [ERR      ] {path} — {e}")
    time.sleep(0.3)

print("\n" + "=" * 60)
print(f"WORKING ENDPOINTS: {len(working_endpoints)}")
for ep in working_endpoints:
    print(f"  {ep}")

if not working_endpoints:
    print("\n[INFO] No direct JSON API found. Trying XHR approach via homepage...")
    # Check if main page contains embedded location data
    r = SESSION.get("https://vexere.com/vi-VN/", timeout=15, verify=False)
    if r.status_code == 200:
        # Look for JSON blobs embedded in the page
        blobs = re.findall(r'(?:provinces|locations|cities|destinations)\s*[=:]\s*(\[.{20,}?\])', r.text, re.DOTALL)
        print(f"  Found {len(blobs)} potential JSON blobs in homepage")
        for i, blob in enumerate(blobs[:3]):
            print(f"  Blob {i}: {blob[:300]}")
        
        # Look for any API base URL pattern
        apis = re.findall(r'https?://[^"\s]*api[^"\s]{5,50}', r.text)
        print(f"\n  API URLs found in homepage: {len(apis)}")
        for a in sorted(set(apis))[:30]:
            print(f"  {a}")

print("\n[DONE]")
