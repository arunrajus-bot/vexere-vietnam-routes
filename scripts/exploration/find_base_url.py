"""
Find BASE_URL and exact API paths from Vexere's JS bundle.
Then use the JWT token to call the location endpoint.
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

# ─── Get JWT token ────────────────────────────────────────────────────────────
print("Fetching JWT token from homepage...")
r = SESSION.get("https://vexere.com/vi-VN/", timeout=20, verify=False)
html = r.text

jwt_tokens = re.findall(r'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+', html)
access_token = None
for tok in jwt_tokens:
    try:
        payload_b64 = tok.split('.')[1]
        payload_b64 += '=' * (4 - len(payload_b64) % 4)
        payload = json.loads(base64.b64decode(payload_b64).decode('utf-8'))
        if payload.get('typ') == 2 and not payload.get('rf'):
            access_token = tok
            print(f"  Token exp: {payload.get('exp')}, user: {payload.get('usr')}")
            break
    except:
        pass

if not access_token:
    access_token = jwt_tokens[0] if jwt_tokens else ""
print(f"  Token: {access_token[:50]}...")

# ─── Fetch and analyze the commons bundle ─────────────────────────────────────
print("\nFetching commons.js bundle...")
r2 = SESSION.get("https://vexere.com/vi-VN/", timeout=20, verify=False)
homepage = r2.text

js_urls = re.findall(r'https://storage\.googleapis\.com/fe-production[^"\']+\.js', homepage)
commons_url = next((u for u in js_urls if 'commons' in u), None)

r3 = SESSION.get(commons_url, timeout=30, verify=False)
js = r3.text
print(f"  Bundle size: {len(js):,} chars")

# Find BASE_URL pattern
print("\n=== BASE_URL patterns ===")
base_url_patterns = re.findall(r'BASE_URL[^,;}]{0,100}', js)
for p in base_url_patterns[:10]:
    print(f"  {p}")

# Find URL config objects
url_configs = re.findall(r'URL\s*[:=]\s*\{[^}]{0,500}\}', js)
for cfg in url_configs[:3]:
    print(f"\nURL config:\n  {cfg[:400]}")

# Find autocomplete URL construction
print("\n=== Autocomplete URL patterns ===")
autocomplete_patterns = re.findall(r'["\']autocomplete["\'][^,;]{0,200}', js)
for p in autocomplete_patterns[:5]:
    print(f"  {p}")

# Full context around 'autocomplete'
positions = [m.start() for m in re.finditer('autocomplete', js, re.IGNORECASE)]
print(f"\n  Total 'autocomplete' mentions: {len(positions)}")
for pos in positions[:5]:
    ctx = js[max(0, pos-100):pos+200]
    print(f"\n  Context: ...{ctx}...")

# Find search/location API calls
print("\n=== Search/Location API call patterns ===")
search_patterns = re.findall(r'(?:url|URL|endpoint).*?(?:location|search|autocomplete|suggest)[^,;]{0,200}', js, re.IGNORECASE)
for p in search_patterns[:10]:
    print(f"  {p[:200]}")

# Find the actual BASE_URL value
print("\n=== Looking for API base URL value ===")
base_urls = re.findall(r'(?:BASE_URL|baseURL|apiUrl|API_URL)\s*[:=]\s*["\']([^"\']+)["\']', js)
for u in set(base_urls):
    print(f"  {u}")

# Also search for vexere.com in API call patterns
api_refs = re.findall(r'(?:api\.|vexere\.com)[^"\'<>\s]{5,60}', js)
for ref in sorted(set(api_refs))[:30]:
    print(f"  API ref: {ref}")

# ─── Try the /getToken POST with the guest credentials ────────────────────────
print("\n=== Trying POST /getToken with discovered token ===")
API_BASE = "https://api.vexere.com"
headers = {"Authorization": f"Bearer {access_token}"}

# Try calling getToken to get a fresh session token
r4 = SESSION.post(f"{API_BASE}/getToken", headers=headers, json={}, timeout=10, verify=False)
print(f"  POST /getToken with Bearer: {r4.status_code}: {r4.text[:200]}")

# The frontend token (usr=fe) is the "frontend guest" token
# Try a versioned API path
for version_prefix in ["", "/v1", "/v2", "/api", "/api/v1"]:
    path = f"{version_prefix}/autocomplete"
    url = f"{API_BASE}{path}?q={quote('a')}"
    r5 = SESSION.get(url, headers=headers, timeout=10, verify=False)
    print(f"  GET {path} → {r5.status_code}: {r5.text[:100]}")
    time.sleep(0.2)

# Try location endpoints with version prefix
for path in ["/v1/location", "/v2/location", "/location/search", "/search/location", "/location/suggest"]:
    url = f"{API_BASE}{path}?q={quote('a')}"
    r6 = SESSION.get(url, headers=headers, timeout=10, verify=False)
    print(f"  GET {path} → {r6.status_code}: {r6.text[:100]}")
    time.sleep(0.2)

print("\n[DONE]")
