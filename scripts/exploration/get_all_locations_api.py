"""
1. Fetch guest token from api.vexere.com/getToken
2. Use token to call /autocomplete for all Vietnamese prefixes
3. Collect all unique locations and save to CSV/JSON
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

# ─── Step 1: Get a token ───────────────────────────────────────────────────────
def get_token():
    print("Fetching guest token...")
    endpoints = [
        f"{API_BASE}/getToken",
        f"{API_BASE}/auth/token",
        f"{API_BASE}/token",
        f"{API_BASE}/auth/guest",
    ]
    for url in endpoints:
        try:
            r = SESSION.get(url, timeout=10, verify=False)
            print(f"  {url} → {r.status_code}: {r.text[:200]}")
            if r.status_code == 200:
                try:
                    data = r.json()
                    token = (data.get("token") or data.get("access_token") or 
                             data.get("data", {}).get("token") if isinstance(data, dict) else None)
                    if token:
                        print(f"  [GOT TOKEN] {token[:30]}...")
                        return token
                except:
                    pass
        except Exception as e:
            print(f"  {url} → Error: {e}")
        time.sleep(0.3)
    
    # Try POST
    for url in [f"{API_BASE}/getToken", f"{API_BASE}/auth/token"]:
        try:
            r = SESSION.post(url, json={}, timeout=10, verify=False)
            print(f"  POST {url} → {r.status_code}: {r.text[:200]}")
            if r.status_code == 200:
                try:
                    data = r.json()
                    token = (data.get("token") or data.get("access_token") or
                             data.get("data", {}).get("token") if isinstance(data, dict) else None)
                    if token:
                        return token
                except:
                    pass
        except Exception as e:
            print(f"  POST {url} → Error: {e}")
        time.sleep(0.3)
    return None

# ─── Step 2: Try the /location endpoint ───────────────────────────────────────
def try_location_endpoint(token=None):
    """Try /location endpoint with various params."""
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    # Different parameter variations
    test_urls = [
        f"{API_BASE}/location",
        f"{API_BASE}/location?q=a",
        f"{API_BASE}/location?keyword=a",
        f"{API_BASE}/location?lang=vi",
        f"{API_BASE}/location?all=1",
        f"{API_BASE}/location?limit=1000",
        f"{API_BASE}/location?type=province",
    ]
    for url in test_urls:
        try:
            r = SESSION.get(url, headers=headers, timeout=10, verify=False)
            print(f"  {url} → {r.status_code}: {r.text[:200]}")
        except Exception as e:
            print(f"  {url} → Error: {e}")
        time.sleep(0.2)

# ─── Step 3: Try /autocomplete with token ─────────────────────────────────────
def try_autocomplete(query, token=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    
    url = f"{API_BASE}/autocomplete?q={quote(query)}"
    try:
        r = SESSION.get(url, headers=headers, timeout=10, verify=False)
        if r.status_code == 200:
            try:
                return r.json()
            except:
                return r.text
        return f"Status {r.status_code}: {r.text[:100]}"
    except Exception as e:
        return f"Error: {e}"

# ─── Step 4: Try GraphQL ──────────────────────────────────────────────────────
def try_graphql(token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    
    queries_to_try = [
        '{"query": "{ locations { id name } }"}',
        '{"query": "{ provinces { id name } }"}',
        '{"query": "{ __schema { queryType { fields { name } } } }"}',  # introspection
        '{"query": "query { searchLocations(q: \\"a\\") { id name } }"}',
    ]
    print("\n  Trying GraphQL:")
    for gql_body in queries_to_try:
        try:
            r = SESSION.post(f"{API_BASE}/graphql", data=gql_body, 
                           headers=headers, timeout=10, verify=False)
            print(f"  → status={r.status_code}: {r.text[:300]}")
        except Exception as e:
            print(f"  → Error: {e}")
        time.sleep(0.3)

# ─── MAIN ─────────────────────────────────────────────────────────────────────
print("=" * 60)
print("VEXERE API AUTHENTICATION + LOCATION DISCOVERY")
print("=" * 60)

token = get_token()

print(f"\n{'Token found' if token else 'No token found'}")

print("\n--- Testing /location endpoint ---")
try_location_endpoint(token)

print("\n--- Testing /autocomplete ---")
for q in ["a", "hà nội", "sài gòn"]:
    result = try_autocomplete(q, token)
    print(f"  q={repr(q)}: {str(result)[:200]}")
    time.sleep(0.3)

try_graphql(token)

# ─── If token approach fails, try the Vexere web search API (different endpoint)
print("\n--- Trying Vexere web search (vexere.com) ---")
WEB_SESSION = requests.Session()
WEB_SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0",
    "Accept": "application/json",
    "Accept-Language": "vi-VN,vi;q=0.9",
    "Referer": "https://vexere.com/vi-VN/",
    "X-Requested-With": "XMLHttpRequest",
})
WEB_SESSION.verify = False

# First, get cookies by hitting the homepage
homepage = WEB_SESSION.get("https://vexere.com/vi-VN/", timeout=15, verify=False)
print(f"  Homepage: {homepage.status_code}, cookies: {dict(WEB_SESSION.cookies)}")

# Now try the search with cookies
for url_template in [
    "https://vexere.com/vi-VN/api/search/suggest?q={q}",
    "https://vexere.com/vi-VN/api/autocomplete?q={q}",
    "https://vexere.com/vi-VN/search?q={q}&format=json",
    "https://vexere.com/api/search?q={q}",
]:
    url = url_template.replace("{q}", quote("hà nội"))
    r = WEB_SESSION.get(url, timeout=10, verify=False)
    print(f"  {url[:70]} → {r.status_code}: {r.text[:150]}")
    time.sleep(0.3)

print("\n[DONE]")
