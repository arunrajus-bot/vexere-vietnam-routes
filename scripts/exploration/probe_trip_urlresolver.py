"""
Probe trip-service, url-resolver-service, and try GraphQL on api.vexere.com.
Also try Next.js API routes on vexere.com with fresh token.
"""
import sys, requests, urllib3, json, re, time, base64
from urllib.parse import quote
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

# Get fresh token
r = SESSION.post("https://vexere.com/getToken", json={}, timeout=10, verify=False)
token_data = r.json()
access_token = token_data.get('access_token')
print(f"Fresh token: OK")
headers = {"Authorization": f"Bearer {access_token}"}

def probe(base, paths, label, h=None, delay=0.25):
    headers_to_use = h or {"Authorization": f"Bearer {access_token}"}
    print(f"\n=== {label} ===")
    for path in paths:
        url = f"{base}{path}"
        try:
            r2 = SESSION.get(url, headers=headers_to_use, timeout=10, verify=False)
            ct = r2.headers.get('Content-Type', '')
            body = r2.text[:150].replace('\n', ' ')
            is_json = 'json' in ct or (r2.text.strip().startswith('{') or r2.text.strip().startswith('['))
            marker = ">>>" if r2.status_code == 200 and is_json else "   "
            print(f"{marker}  [{r2.status_code}] {path}: {body[:100]}")
            if r2.status_code == 200 and is_json:
                try:
                    data = r2.json()
                    if isinstance(data, list):
                        print(f"     LIST len={len(data)}")
                    elif isinstance(data, dict):
                        print(f"     DICT keys={list(data.keys())[:8]}")
                except:
                    pass
        except Exception as e:
            print(f"   ERR {path}: {str(e)[:60]}")
        time.sleep(delay)

# ─── Trip service ────────────────────────────────────────────────────────────
probe("https://trip-service.vexere.com", [
    "/",
    "/location",
    "/locations",
    "/station",
    "/stations",
    "/pickup-point",
    "/bus-stop",
    "/area",
    "/route",
    "/routes",
    "/v1/location",
    "/v1/station",
    "/v1/route",
    "/v1/area",
    "/search?q=a",
    "/search/location?q=a",
    "/location?q=a",
    "/location?keyword=a",
], "TRIP-SERVICE")

# ─── URL Resolver service ─────────────────────────────────────────────────────
probe("https://url-resolver-service.vexere.com", [
    "/",
    "/resolve",
    "/resolve?url=/vi-VN/ve-xe-khach-tu-sai-gon-di-da-lat.html",
    "/location",
    "/locations",
    "/route",
], "URL-RESOLVER")

# ─── Try GraphQL on main API ───────────────────────────────────────────────────
print("\n=== GraphQL on api.vexere.com ===")
gql_headers = {**headers, "Content-Type": "application/json"}

introspection = '{"query":"{ __schema { queryType { name fields { name } } } }"}'
try:
    r3 = SESSION.post("https://api.vexere.com/graphql", 
                      data=introspection, headers=gql_headers, timeout=10, verify=False)
    print(f"  Introspection: [{r3.status_code}]: {r3.text[:500]}")
except Exception as e:
    print(f"  Introspection error: {e}")

# ─── Try Vexere Next.js API routes ────────────────────────────────────────────
# Next.js apps have API routes at /api/* (not /vi-VN/api/*)
probe("https://vexere.com", [
    "/api/locations",
    "/api/location",
    "/api/search-location",
    "/api/autocomplete",
    "/api/province",
    "/api/district",
    "/api/bus-stop",
    "/api/station",
], "VEXERE.COM Next.js API routes", h={
    **headers,
    "Accept": "application/json",
    "X-Requested-With": "XMLHttpRequest",
})

# ─── Check the old vexere.com (before Next.js migration) ─────────────────────
probe("https://vexere.com", [
    "/ajax/search?q=a",
    "/ajax/locations?q=a",
    "/ajax/autocomplete?q=a",
    "/xhr/location?q=a",
    "/xhr/autocomplete?q=a",
    "/json/locations?q=a",
    "/json/province",
], "OLD VEXERE.COM AJAX")

# ─── Try DSVN (k.vnticketonline.vn) ─────────────────────────────────────────
probe("https://k.vnticketonline.vn/api", [
    "/",
    "/location",
    "/locations",
    "/province",
    "/station",
], "DSVN SERVICE")

print("\n[DONE]")
