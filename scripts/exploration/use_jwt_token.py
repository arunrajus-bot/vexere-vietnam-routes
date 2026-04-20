"""
Extract JWT token from Vexere homepage and use it to query all locations.
"""
import sys, requests, urllib3, json, re, time, csv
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

API_BASE = "https://api.vexere.com"

# ─── Step 1: Get JWT from homepage ────────────────────────────────────────────
print("Fetching homepage to extract JWT token...")
r = SESSION.get("https://vexere.com/vi-VN/", timeout=20, verify=False)
html = r.text

# Extract JWT tokens (they start with eyJ)
jwt_tokens = re.findall(r'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+', html)
print(f"Found {len(jwt_tokens)} JWT tokens in page")
for i, tok in enumerate(jwt_tokens[:5]):
    print(f"  [{i}] {tok[:80]}...")

# Use the first accessToken (typically the longer one, not the refresh token)
access_token = None
refresh_token = None

# In the HTML, serverAuthorization contains both
# accessToken usually has typ=2, refreshToken has rf=1
for tok in jwt_tokens:
    try:
        import base64
        # Decode payload (second part of JWT)
        payload_b64 = tok.split('.')[1]
        # Add padding
        payload_b64 += '=' * (4 - len(payload_b64) % 4)
        payload = json.loads(base64.b64decode(payload_b64).decode('utf-8'))
        print(f"  JWT payload: {payload}")
        if payload.get('rf') == 1:
            refresh_token = tok
        elif payload.get('typ') == 2:
            access_token = tok
    except Exception as e:
        print(f"  Decode error: {e}")

print(f"\nAccess token: {'found' if access_token else 'not found'}")
print(f"Refresh token: {'found' if refresh_token else 'not found'}")

if not access_token and jwt_tokens:
    access_token = jwt_tokens[0]
    print(f"Using first JWT as access token")

# ─── Step 2: Try API with Bearer token ────────────────────────────────────────
def api_call(path, token, params=None):
    headers = {"Authorization": f"Bearer {token}"}
    url = f"{API_BASE}{path}"
    if params:
        url += "?" + "&".join(f"{k}={quote(str(v))}" for k, v in params.items())
    try:
        r = SESSION.get(url, headers=headers, timeout=15, verify=False)
        return r.status_code, r.text[:500] if len(r.text) > 500 else r.text
    except Exception as e:
        return 0, str(e)

print("\n=== TESTING API WITH JWT TOKEN ===")
test_paths = [
    "/autocomplete",
    "/location",
    "/location?all=1",
    "/location?type=all",
    "/location?lang=vi",
    "/location?limit=500",
    "/location/all",
    "/location/list",
    "/location/province",
    "/location/district",
    "/area",
    "/area?type=all",
    "/area?lang=vi",
]

for path in test_paths:
    status, body = api_call(path, access_token)
    marker = ">>>" if status == 200 else "   "
    print(f"{marker} [{status}] {path}: {body[:100]}")
    time.sleep(0.25)

# ─── Step 3: Comprehensive autocomplete scan ──────────────────────────────────
print("\n=== AUTOCOMPLETE SCAN ===")
status, body = api_call("/autocomplete", access_token, {"q": "a"})
print(f"  /autocomplete?q=a → {status}: {body[:300]}")

# Maybe autocomplete uses a different param name
for param in ["q", "keyword", "query", "text", "search", "name", "term"]:
    url = f"{API_BASE}/autocomplete"
    headers = {"Authorization": f"Bearer {access_token}"}
    full_url = f"{url}?{param}={quote('Hà Nội')}"
    r = SESSION.get(full_url, headers=headers, timeout=10, verify=False)
    print(f"  param={param}: {r.status_code}: {r.text[:150]}")
    time.sleep(0.2)

print("\n[DONE]")
