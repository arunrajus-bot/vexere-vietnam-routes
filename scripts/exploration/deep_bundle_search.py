"""
Deep search of Vexere JS bundle to find the exact autocomplete API URL and parameters.
"""
import sys, requests, urllib3, json, re, time, base64
from urllib.parse import quote
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0",
    "Accept-Language": "vi-VN,vi;q=0.9",
})
SESSION.verify = False

# Get homepage
print("Fetching page...")
r = SESSION.get("https://vexere.com/vi-VN/", timeout=20, verify=False)
html = r.text

# Get JWT
jwt_tokens = re.findall(r'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+', html)
access_token = jwt_tokens[0] if jwt_tokens else ""

# Get all JS URLs
js_urls = re.findall(r'https://storage\.googleapis\.com/fe-production[^"\']+\.js', html)
js_urls = sorted(set(js_urls))
print(f"Found {len(js_urls)} JS bundle URLs")

# Download the LARGEST bundle (likely to have more features)
bundles = []
for url in js_urls:
    r2 = SESSION.get(url, timeout=30, verify=False)
    if r2.status_code == 200:
        bundles.append((len(r2.text), url, r2.text))
        print(f"  {len(r2.text):>10,}  {url[-60:]}")
    time.sleep(0.3)

bundles.sort(reverse=True)
print(f"\nSearching all bundles ({sum(len(b[2]) for b in bundles):,} total chars)...")

all_js = " ".join(b[2] for b in bundles)

# ─── Search 1: Find all https:// URLs in the JS ───────────────────────────────
print("\n=== All HTTPS URLs containing 'api' or 'vexere' ===")
all_https_urls = re.findall(r'https://[a-z0-9\-\.]+(?:api|vexere)[^"\'<>\s\\]{0,80}', all_js)
for url in sorted(set(all_https_urls))[:30]:
    print(f"  {url}")

# ─── Search 2: Look for the autocomplete search component URL ─────────────────
print("\n=== AutocompleteSearch component API calls ===")
# Find 200-char windows around each AutocompleteSearch reference
ac_search_pos = [m.start() for m in re.finditer('AutocompleteSearch', all_js)]
for pos in ac_search_pos[:3]:
    ctx = all_js[max(0, pos-500):pos+500]
    # Look for URL patterns in this context
    urls_in_ctx = re.findall(r'(?:url|URL|endpoint|path)["\']?\s*[:+]?\s*["\']([^"\']{5,80})["\']', ctx)
    if urls_in_ctx:
        print(f"\n  Context around pos {pos}:")
        for u in urls_in_ctx:
            print(f"    {u}")

# ─── Search 3: Look for 'location' close to 'url' ─────────────────────────────
print("\n=== 'location' near URL construction ===")
for bundle_size, bundle_url, js in bundles:
    locs = [m.start() for m in re.finditer(r'"location"', js, re.IGNORECASE)]
    for pos in locs[:5]:
        ctx = js[max(0, pos-200):pos+300]
        if 'url' in ctx.lower() or 'fetch' in ctx.lower() or 'axios' in ctx.lower():
            print(f"\n  Bundle: {bundle_url[-50:]}")
            print(f"  Context: {ctx}")
            break

# ─── Search 4: Look for vexere API base URL in __NEXT_DATA__ ──────────────────
print("\n=== NEXT_DATA config ===")
next_data = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.DOTALL)
if next_data:
    try:
        data = json.loads(next_data.group(1))
        # Look for API URLs in the next data
        data_str = json.dumps(data)
        api_urls_next = re.findall(r'https://[^"]{5,80}', data_str)
        for u in sorted(set(api_urls_next))[:20]:
            print(f"  {u}")
        # Also print runtime config
        rt = data.get('runtimeConfig', {})
        print(f"\n  runtimeConfig: {json.dumps(rt, indent=2)[:500]}")
        env = data.get('env', {})
        print(f"  env: {json.dumps(env, indent=2)[:500]}")
    except Exception as e:
        print(f"  Error: {e}")
else:
    print("  No __NEXT_DATA__ found")
    # Check for NEXT_DATA in different format
    next_props = re.findall(r'window\.__NEXT_DATA__\s*=\s*({.+?})\s*;', html, re.DOTALL)
    print(f"  window.__NEXT_DATA__ patterns: {len(next_props)}")
    if next_props:
        print(f"  Preview: {next_props[0][:500]}")

# ─── Search 5: Look for URL configuration in the bundle ───────────────────────
print("\n=== URL/Config objects with API URLs ===")
# Look for objects with URL keys
url_obj_pattern = re.findall(r'(?:BASE_URL|API_URL|SEARCH_URL|LOCATION_URL)\s*[:=]\s*["\']([^"\']+)["\']', all_js)
for u in set(url_obj_pattern):
    print(f"  CONFIG: {u}")

# Also look for process.env references
env_refs = re.findall(r'process\.env\.([A-Z_]+)', all_js)
for env in sorted(set(env_refs))[:20]:
    print(f"  process.env.{env}")

print("\n[DONE]")
