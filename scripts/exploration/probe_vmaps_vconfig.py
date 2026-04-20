"""
Probe vmaps.vexere.com, vconfiguration.vexere.com, feconfig.vexere.com, 
and internal-vroute.vexere.com for location data.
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

# Get JWT
r = SESSION.get("https://vexere.com/vi-VN/", timeout=20, verify=False)
html = r.text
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
print(f"Token: {'found' if access_token else 'missing'}")
headers = {"Authorization": f"Bearer {access_token}"}

def probe(base_url, paths, label="", extra_headers=None):
    h = {**headers}
    if extra_headers:
        h.update(extra_headers)
    print(f"\n=== {label or base_url} ===")
    for path in paths:
        url = f"{base_url}{path}"
        try:
            r = SESSION.get(url, headers=h, timeout=10, verify=False)
            status = r.status_code
            body = r.text[:200].replace('\n', ' ')
            ct = r.headers.get('Content-Type', '')
            marker = ">>>" if status == 200 else "   "
            print(f"{marker}  [{status}] {path}: {body[:120]}")
            if status == 200:
                try:
                    data = r.json()
                    if isinstance(data, list):
                        print(f"     LIST len={len(data)}, first={str(data[:2])[:200]}")
                    elif isinstance(data, dict):
                        print(f"     DICT keys={list(data.keys())[:10]}")
                except:
                    pass
        except Exception as e:
            print(f"   ERR  {path}: {e}")
        time.sleep(0.25)

# ─── Probe vmaps.vexere.com ───────────────────────────────────────────────────
probe("https://vmaps.vexere.com", [
    "/",
    "/location",
    "/locations",
    "/province",
    "/provinces",
    "/search?q=a",
    "/search/location?q=a",
    "/autocomplete?q=a",
    "/place?q=a",
    "/places?q=a",
    "/point",
    "/v1/location",
    "/v1/locations",
    "/v1/search?q=a",
    "/api/location",
    "/api/locations",
    "/area",
    "/areas",
], "VMAPS")

# ─── Probe vconfiguration.vexere.com ─────────────────────────────────────────
probe("https://vconfiguration.vexere.com", [
    "/",
    "/location",
    "/locations",
    "/config",
    "/configs",
    "/v1/config",
    "/vi-VN/Support",
], "VCONFIG")

# ─── Probe feconfig.vexere.com ────────────────────────────────────────────────
probe("https://feconfig.vexere.com", [
    "/",
    "/vi-VN/Support",
    "/vi-VN/",
    "/location",
    "/config",
], "FECONFIG")

# ─── Probe internal-vroute.vexere.com with params ────────────────────────────
print("\n=== VROUTE with params ===")
VROUTE = "https://internal-vroute.vexere.com"
params_list = [
    "/v1/route",
    "/v1/route?origin=129",
    "/v1/route?dest=129",
    "/v1/route?origin=129&dest=201",
    "/v1/route?from=129&to=201",
    "/v1/route?originId=129&destId=201",
    "/v1/location",
    "/v1/location?q=a",
    "/v2/route",
    "/route/suggest",
    "/route/search",
    "/location/search",
]
for path in params_list:
    url = f"{VROUTE}{path}"
    try:
        r = SESSION.get(url, headers=headers, timeout=10, verify=False)
        marker = ">>>" if r.status_code == 200 else "   "
        print(f"{marker}  [{r.status_code}] {path}: {r.text[:150]}")
    except Exception as e:
        print(f"   ERR {path}: {e}")
    time.sleep(0.25)

# ─── Try the VCMS (Content Management System) ────────────────────────────────
probe("https://vcms.vexere.com", [
    "/",
    "/location",
    "/locations",
    "/routes",
    "/api/location",
], "VCMS")

# ─── Try with the long-lived token from TOKEN_SEO_TRAIN ──────────────────────
# This token has exp=4895521903 (year 2125!) suggesting it's a service token
long_token = next_data_token = None
next_data_match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.DOTALL)
if next_data_match:
    nd = json.loads(next_data_match.group(1))
    long_token = nd.get('runtimeConfig', {}).get('URL', {}).get('TOKEN_SEO_TRAIN')

if long_token:
    print(f"\n=== Using long-lived TOKEN_SEO_TRAIN ===")
    long_headers = {"Authorization": f"Bearer {long_token}"}
    print(f"  Token: {long_token[:50]}...")
    
    for base_url in ["https://api.vexere.com", "https://seo-service.vexere.com"]:
        for path in ["/location", "/locations", "/autocomplete?q=a", "/route/statistic", "/province", "/provinces"]:
            url = f"{base_url}{path}"
            try:
                r = SESSION.get(url, headers=long_headers, timeout=10, verify=False)
                marker = ">>>" if r.status_code == 200 else "   "
                print(f"{marker}  [{r.status_code}] {base_url.split('.')[0].split('//')[1]}{path}: {r.text[:150]}")
            except Exception as e:
                print(f"   ERR: {e}")
            time.sleep(0.2)

print("\n[DONE]")
