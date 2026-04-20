"""
Find the exact autocomplete search URL used by Vexere's search box.
Also try POST methods and the getToken on vexere.com.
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

# Get JWT from homepage
r = SESSION.get("https://vexere.com/vi-VN/", timeout=20, verify=False)
html = r.text
jwt_tokens = re.findall(r'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+', html)
access_token = ""
for tok in jwt_tokens:
    try:
        pb = tok.split('.')[1] + "=="
        pl = json.loads(base64.b64decode(pb).decode())
        if pl.get('typ') == 2 and not pl.get('rf'):
            access_token = tok
            break
    except:
        pass

headers = {"Authorization": f"Bearer {access_token}"}
print(f"Token: {'OK' if access_token else 'MISSING'}")

# ─── Search the commons.js bundle for the search URL ─────────────────────────
print("\nFetching commons bundle...")
js_urls = re.findall(r'https://storage\.googleapis\.com/fe-production[^"\']+\.js', html)
commons_url = next((u for u in js_urls if 'commons' in u), None)
r2 = SESSION.get(commons_url, timeout=30, verify=False)
js = r2.text
print(f"Bundle size: {len(js):,} chars")

# Find URL construction patterns: "concat" near known paths
print("\n=== URL concat patterns ===")
concat_patterns = re.findall(r'concat\(["\'][^"\']*(?:location|autocomplete|search|suggest|station)[^"\']*["\'][^)]{0,100}\)', js, re.IGNORECASE)
for p in concat_patterns[:10]:
    print(f"  {p}")

# Find where "location" or "search" appears right after "concat("
url_builds = re.findall(r'concat\(["\'](/[a-z][a-z0-9/_\-]*)["\']', js)
relevant = [u for u in url_builds if any(kw in u for kw in ['location', 'search', 'autocomplete', 'suggest', 'route', 'area'])]
print(f"\n=== URL path concat patterns ===")
for u in sorted(set(relevant)):
    print(f"  {u}")

# Look for the getToken URL - what BASE_URL does it use?
print("\n=== getToken URL patterns ===")
gettoken_patterns = re.findall(r'.{0,80}getToken.{0,80}', js)
for p in gettoken_patterns[:5]:
    print(f"  {p}")

# Look for "MAIN" URL reference patterns
print("\n=== MAIN URL patterns ===")
main_patterns = re.findall(r'(?:MAIN|main_url|mainUrl)[^,;]{0,100}', js)
for p in main_patterns[:5]:
    print(f"  {p}")

# Look at how "Authorization" is built and what URL it's sent to
print("\n=== Authorization + URL patterns ===")
auth_url_patterns = re.findall(r'Authorization[^}]{0,300}url[^}]{0,100}', js, re.DOTALL)
for p in auth_url_patterns[:3]:
    # Clean up newlines
    p_clean = p.replace('\n', ' ')[:300]
    print(f"  {p_clean}")

# ─── Try POST requests on api.vexere.com ─────────────────────────────────────
print("\n=== POST requests on api.vexere.com ===")
API = "https://api.vexere.com"
for path in ["/autocomplete", "/location", "/search", "/search/location", "/getToken"]:
    try:
        r = SESSION.post(f"{API}{path}", 
                        headers={**headers, "Content-Type": "application/json"},
                        json={"q": "hà nội"}, timeout=10, verify=False)
        print(f"  POST [{r.status_code}] {path}: {r.text[:150]}")
    except Exception as e:
        print(f"  POST ERR {path}: {e}")
    time.sleep(0.2)

# ─── Try getToken on vexere.com directly ─────────────────────────────────────
print("\n=== getToken on vexere.com ===")
for url in ["https://vexere.com/getToken", "https://vexere.com/vi-VN/getToken"]:
    try:
        r = SESSION.post(url, headers={"Content-Type": "application/json"}, json={}, timeout=10, verify=False)
        print(f"  POST [{r.status_code}] {url}: {r.text[:200]}")
    except Exception as e:
        print(f"  ERR: {e}")

# ─── Check feconfig.vexere.com endpoints ─────────────────────────────────────
print("\n=== feconfig.vexere.com details ===")
for path in ["/", "/config", "/location", "/vi-VN/", "/vi-VN/location", "/vi-VN/config"]:
    r = SESSION.get(f"https://feconfig.vexere.com{path}", headers=headers, timeout=10, verify=False)
    ct = r.headers.get("Content-Type", "")
    print(f"  [{r.status_code}] {path}: {ct}: {r.text[:100]}")
    time.sleep(0.2)

# ─── Look at vconfiguration more carefully ───────────────────────────────────
print("\n=== vconfiguration.vexere.com /config full response ===")
r = SESSION.get("https://vconfiguration.vexere.com/config", headers=headers, timeout=10, verify=False)
if r.status_code == 200:
    try:
        data = r.json()
        print(f"  Keys: {list(data.keys())}")
        config_data = data.get('data', {})
        print(f"  Config keys: {list(config_data.keys())}")
        for k, v in config_data.items():
            print(f"    {k}: {str(v)[:100]}")
    except:
        print(f"  Raw: {r.text[:500]}")

print("\n[DONE]")
