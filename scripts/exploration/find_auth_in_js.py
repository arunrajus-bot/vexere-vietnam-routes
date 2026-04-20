"""
Search Vexere JS bundles for Basic Auth credentials or API tokens.
"""
import sys, requests, urllib3, json, re, base64, time
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0",
})
SESSION.verify = False

# ─── Fetch homepage to get current bundle URLs ────────────────────────────────
print("Fetching Vexere homepage to get bundle URLs...")
r = SESSION.get("https://vexere.com/vi-VN/", timeout=15, verify=False)
html = r.text

# Get all JS bundle URLs
js_urls = re.findall(r'https://storage\.googleapis\.com/fe-production[^"\']+\.js', html)
js_urls = list(set(js_urls))
print(f"Found {len(js_urls)} JS bundle URLs")

# Sort by name, put 'commons' first since it has the API client
js_urls.sort(key=lambda u: (0 if 'commons' in u else 1, u))

def search_bundle(js_url, search_terms, max_context=100):
    """Download a JS bundle and search it for credentials."""
    print(f"\nSearching: {js_url[-70:]}")
    try:
        r = SESSION.get(js_url, timeout=30, verify=False)
        if r.status_code != 200:
            print(f"  Status: {r.status_code}")
            return {}
        js = r.text
        print(f"  Size: {len(js):,} chars")
        
        findings = {}
        for term in search_terms:
            positions = [m.start() for m in re.finditer(re.escape(term), js, re.IGNORECASE)]
            if positions:
                print(f"  [{len(positions)} hits] '{term}':")
                for pos in positions[:3]:
                    ctx = js[max(0, pos-50):pos+max_context]
                    print(f"    ...{ctx}...")
                findings[term] = positions
        return findings
    except Exception as e:
        print(f"  Error: {e}")
        return {}

AUTH_TERMS = [
    "Basic ",
    "Authorization",
    "basicAuth",
    "basic_auth",
    "username",
    "password",
    "btoa(",
    "atob(",
    "getToken",
    "Bearer ",
    "api_key",
    "apiKey",
    "x-api-key",
    "secret",
    "credential",
]

# Search commons bundle first (largest, most relevant)
commons_urls = [u for u in js_urls if 'commons' in u]
if commons_urls:
    findings = search_bundle(commons_urls[0], AUTH_TERMS, max_context=150)

# Also search other bundles
for url in js_urls[:5]:
    if 'commons' not in url:
        search_bundle(url, ["Basic ", "Authorization", "getToken", "btoa("], max_context=150)

# ─── Also look at the Vexere homepage HTML for embedded tokens ────────────────
print("\n=== CHECKING HTML FOR EMBEDDED AUTH ===")
auth_in_html = re.findall(r'(?:token|auth|api[_-]?key)["\s:=]+["\']([A-Za-z0-9_\-\.]{20,})["\']', html, re.IGNORECASE)
print(f"Found {len(auth_in_html)} potential tokens in HTML:")
for t in auth_in_html[:10]:
    print(f"  {t[:60]}")

# ─── Try base64 decoding any long base64 strings found in JS ─────────────────
if commons_urls:
    r2 = SESSION.get(commons_urls[0], timeout=30, verify=False)
    if r2.status_code == 200:
        js = r2.text
        # Find base64 strings that look like they could be credentials
        b64_strings = re.findall(r'["\']([A-Za-z0-9+/]{20,}={0,2})["\']', js)
        print(f"\nFound {len(b64_strings)} potential base64 strings")
        for b64 in b64_strings[:30]:
            try:
                decoded = base64.b64decode(b64).decode('utf-8', errors='ignore')
                if ':' in decoded and len(decoded) < 100:  # looks like user:pass
                    print(f"  CRED? {b64[:40]} → {decoded}")
            except:
                pass

print("\n[DONE]")
