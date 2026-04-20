"""
Get fresh Bearer token from vexere.com/getToken and use it to call API.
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

# ─── Get fresh token from vexere.com/getToken ────────────────────────────────
print("Getting fresh Bearer token...")
r = SESSION.post("https://vexere.com/getToken", 
                 headers={"Content-Type": "application/json"},
                 json={}, timeout=10, verify=False)
print(f"  Status: {r.status_code}")
print(f"  Response: {r.text[:300]}")

token_data = r.json()
access_token = token_data.get('access_token')
print(f"\n  Token: {access_token[:60]}...")

# Decode token payload
payload_b64 = access_token.split('.')[1]
payload_b64 += '=' * (4 - len(payload_b64) % 4)
payload = json.loads(base64.b64decode(payload_b64).decode())
print(f"  Token payload: {payload}")

headers = {"Authorization": f"Bearer {access_token}"}

# ─── Now try all API paths ─────────────────────────────────────────────────────
API_BASES = [
    "https://api.vexere.com",
    "https://vexere.com",
]

print("\n=== Testing with fresh token ===")
test_paths = [
    "/autocomplete",
    "/autocomplete?q=a",
    "/autocomplete?keyword=a",
    "/location",
    "/location?q=a",
    "/location?keyword=a",
    "/search/location?q=a",
    "/search?q=a&type=location",
    "/suggest?q=a",
    "/route",
    "/route/statistic",
    "/v1/location?q=a",
    "/v2/location?q=a",
    "/getToken",
    "/bus-station",
    "/bus_station",
    "/point",
    "/pickup_point",
    "/drop_point",
    "/area",
    "/goyolo/area",
]

for base in API_BASES:
    print(f"\n--- {base} ---")
    for path in test_paths[:10]:  # first 10 paths
        url = f"{base}{path}"
        try:
            r = SESSION.get(url, headers=headers, timeout=8, verify=False)
            status = r.status_code
            body = r.text[:120].replace('\n', ' ')
            marker = ">>>" if status == 200 else "   "
            print(f"{marker}  [{status}] {path}: {body}")
        except Exception as e:
            print(f"   ERR {path}: {e}")
        time.sleep(0.2)

# ─── Try the vexere.com root API endpoints with fresh token ──────────────────
print("\n=== vexere.com search endpoints ===")
for path in [
    "/autocomplete?keyword=a",
    "/autocomplete?q=a",
    "/location?keyword=a",
    "/search?q=a",
    "/api/autocomplete?q=a",
    "/api/location?q=a",
]:
    url = f"https://vexere.com{path}"
    r = SESSION.get(url, headers=headers, timeout=10, verify=False)
    ct = r.headers.get('Content-Type', '')
    print(f"  [{r.status_code}] {path}: ({ct}) {r.text[:120]}")
    time.sleep(0.2)

# ─── Try with cookie-based auth (might use cookies instead of Bearer) ─────────
print("\n=== Cookie-based auth test ===")
# First get a session cookie by logging into the booking flow
BOOK_SESSION = requests.Session()
BOOK_SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0",
    "Accept": "application/json",
    "Accept-Language": "vi-VN,vi;q=0.9",
    "Referer": "https://vexere.com/vi-VN/",
})
BOOK_SESSION.verify = False

# Hit the main booking page first to get cookies
r2 = BOOK_SESSION.get("https://vexere.com/vi-VN/", timeout=20, verify=False)
print(f"  Homepage cookies: {dict(BOOK_SESSION.cookies)}")

# Store access token in cookie (as the browser would)
BOOK_SESSION.cookies.set('accessToken', access_token, domain='.vexere.com')

# Now try API calls with cookie
for path in ["/autocomplete?keyword=a", "/location?keyword=a"]:
    r3 = BOOK_SESSION.get(f"https://api.vexere.com{path}", timeout=10, verify=False)
    print(f"  [{r3.status_code}] {path}: {r3.text[:120]}")
    time.sleep(0.2)

print("\n[DONE]")
