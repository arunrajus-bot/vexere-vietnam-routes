"""
Use discovered service URLs from runtimeConfig to find location data.
Known services:
- MAIN: https://api.vexere.com
- ACCOUNT: https://account-service.vexere.com
- ROUTE: https://internal-vroute.vexere.com
- SEO: https://seo-service.vexere.com
- VGATE: https://vgate.vexere.com
"""
import sys, requests, urllib3, json, re, time, csv, base64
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

# ─── Get JWT from homepage ────────────────────────────────────────────────────
r = SESSION.get("https://vexere.com/vi-VN/", timeout=20, verify=False)
html = r.text

# Extract full runtimeConfig
next_data_match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.DOTALL)
if next_data_match:
    next_data = json.loads(next_data_match.group(1))
    rt = next_data.get('runtimeConfig', {})
    url_config = rt.get('URL', {})
    print("Full URL config:")
    for k, v in url_config.items():
        print(f"  {k}: {v}")
else:
    url_config = {
        "MAIN": "https://api.vexere.com",
        "SEO": "https://seo-service.vexere.com",
        "ROUTE": "https://internal-vroute.vexere.com",
    }
    print("Using hardcoded URL config")

# Get JWT
jwt_tokens = re.findall(r'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+', html)
access_token = ""
for tok in jwt_tokens:
    try:
        payload_b64 = tok.split('.')[1]
        payload_b64 += '=' * (4 - len(payload_b64) % 4)
        payload = json.loads(base64.b64decode(payload_b64).decode())
        if payload.get('typ') == 2 and not payload.get('rf'):
            access_token = tok
            break
    except:
        pass

print(f"\nJWT token: {'found' if access_token else 'missing'}")
headers = {"Authorization": f"Bearer {access_token}"}

def probe(base_url, paths, extra_headers=None):
    h = {**headers}
    if extra_headers:
        h.update(extra_headers)
    results = []
    for path in paths:
        url = f"{base_url}{path}"
        try:
            r = SESSION.get(url, headers=h, timeout=10, verify=False)
            status = r.status_code
            body_preview = r.text[:150].replace('\n', ' ')
            is_json = 'json' in r.headers.get('Content-Type', '')
            results.append((status, path, body_preview, is_json))
            marker = ">>>" if status == 200 else "   "
            print(f"{marker}  [{status}] {path}: {body_preview[:100]}")
        except Exception as e:
            print(f"   ERR  {path}: {e}")
        time.sleep(0.25)
    return results

# ─── Probe SEO service ────────────────────────────────────────────────────────
SEO_URL = url_config.get('SEO', 'https://seo-service.vexere.com')
print(f"\n=== SEO Service: {SEO_URL} ===")
probe(SEO_URL, [
    "/",
    "/location",
    "/locations",
    "/province",
    "/provinces",
    "/routes",
    "/seo/location",
    "/route/statistic",
    "/v1/location",
    "/v1/locations",
])

# ─── Probe Route service ──────────────────────────────────────────────────────
ROUTE_URL = url_config.get('ROUTE', 'https://internal-vroute.vexere.com')
print(f"\n=== Route Service: {ROUTE_URL} ===")
probe(ROUTE_URL, [
    "/",
    "/location",
    "/locations",
    "/routes",
    "/route",
    "/v1/location",
    "/v1/route",
    "/station",
    "/area",
])

# ─── Probe main API with more path variations ─────────────────────────────────
MAIN_URL = url_config.get('MAIN', 'https://api.vexere.com')
print(f"\n=== Main API (more paths): {MAIN_URL} ===")
probe(MAIN_URL, [
    "/bus-stop",
    "/bus-stops",
    "/stop",
    "/stops",
    "/hub",
    "/hubs",
    "/province",
    "/provinces",
    "/district",
    "/districts",
    "/ward",
    "/wards",
    "/destination",
    "/destinations",
    "/point",
    "/pickup-point",
    "/drop-point",
    "/goyolo/area",
    "/category",
    "/route/statistic",
    "/route/total",
    "/v2/route",
])

# ─── Check what routes the SEO service has ────────────────────────────────────
print(f"\n=== Vexere SEO service direct check ===")
r_seo = SESSION.get(SEO_URL, headers=headers, timeout=10, verify=False)
print(f"  Status: {r_seo.status_code}")
print(f"  Content-Type: {r_seo.headers.get('Content-Type', 'N/A')}")
print(f"  Body (500): {r_seo.text[:500]}")

# ─── Try vgate.vexere.com ─────────────────────────────────────────────────────
VGATE_URL = url_config.get('VGATE', 'https://vgate.vexere.com')
print(f"\n=== Vgate service: {VGATE_URL} ===")
probe(VGATE_URL, ["/", "/location", "/locations", "/route", "/routes", "/search"])

print("\n[DONE]")
