"""
Probe https://api.vexere.com for location data.
"""
import sys, requests, urllib3, json, re, time, csv
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
    "Referer": "https://vexere.com/vi-VN/",
    "Origin": "https://vexere.com",
})
SESSION.verify = False

API_BASE = "https://api.vexere.com"

VN_QUERIES = [
    "a", "ă", "â", "b", "c", "d", "đ", "e", "ê", "g", "h", "i",
    "k", "l", "m", "n", "o", "ô", "ơ", "p", "q", "r", "s", "t",
    "u", "ư", "v", "x", "y",
    "an", "ba", "bà", "bắc", "bến", "bình", "buôn", "cà",
    "cần", "cao", "cần thơ", "đà", "đắk", "điện", "đồng",
    "gia", "hà", "hải", "hậu", "hòa", "hồ chí minh", "hưng",
    "khánh", "kiên", "kon", "lạng", "lào", "lâm", "long",
    "nam", "nghệ", "ninh", "phú", "quảng", "sài gòn",
    "sóc", "sơn", "tây", "thái", "thanh", "thừa", "tiền",
    "trà", "tuyên", "vĩnh", "vũng", "yên",
]

ENDPOINT_TEMPLATES = [
    "/locations?q={q}",
    "/locations?keyword={q}",
    "/locations?search={q}",
    "/locations/search?q={q}",
    "/v1/locations?q={q}",
    "/v2/locations?q={q}",
    "/v1/locations/search?q={q}",
    "/location/suggest?q={q}",
    "/location/autocomplete?q={q}",
    "/search/location?q={q}",
    "/search/locations?q={q}",
    "/suggest?q={q}&type=location",
    "/autocomplete?q={q}",
    "/bus-stops?q={q}",
    "/stations?q={q}",
    "/provinces",
    "/provinces?lang=vi",
    "/districts",
    "/cities",
    "/all-locations",
]

print("=" * 60)
print(f"PROBING {API_BASE}")
print("=" * 60)

def test_endpoint(path, query="Hà Nội"):
    url = API_BASE + path.replace("{q}", requests.utils.quote(query))
    try:
        r = SESSION.get(url, timeout=10, verify=False)
        ct = r.headers.get("Content-Type", "")
        size = len(r.text)
        
        if r.status_code == 200:
            is_json = "json" in ct or (r.text.strip().startswith('[') or r.text.strip().startswith('{'))
            if is_json:
                try:
                    data = r.json()
                    if isinstance(data, list) and len(data) > 0:
                        return "LIST_HIT", r.status_code, len(data), str(data[:2])[:200]
                    elif isinstance(data, dict):
                        return "DICT_HIT", r.status_code, size, str(data)[:200]
                except:
                    pass
                return "JSON_EMPTY", r.status_code, size, r.text[:100]
            elif size > 100:
                return "HTML_OK", r.status_code, size, r.text[:80]
        return "MISS", r.status_code, size, ""
    except Exception as e:
        return "ERR", 0, 0, str(e)[:80]

# First try all endpoints with a test query
working = []
print("\n--- Testing endpoints ---")
for path in ENDPOINT_TEMPLATES:
    result, status, size, preview = test_endpoint(path)
    marker = ">>>" if result in ("LIST_HIT", "DICT_HIT") else "   "
    print(f"{marker} [{result:10s} {status}] {path[:50]:50s} size={size}")
    if result in ("LIST_HIT", "DICT_HIT"):
        print(f"    Preview: {preview}")
        working.append(path)
    time.sleep(0.25)

if not working:
    print("\n[INFO] No working endpoints found on api.vexere.com")
    
    # Check what the API base returns
    print("\n--- Checking API base ---")
    r = SESSION.get(API_BASE, timeout=10, verify=False)
    print(f"  Base URL status: {r.status_code}")
    print(f"  Content-Type: {r.headers.get('Content-Type', 'N/A')}")
    print(f"  Response (first 500 chars):\n{r.text[:500]}")
    
    # Try fetching the Vexere JS bundle to find the real API base
    print("\n--- Looking for API URLs in Vexere JS bundle ---")
    # Fetch one of the known JS chunk files from homepage
    homepage = SESSION.get("https://vexere.com/vi-VN/", timeout=15, verify=False)
    if homepage.status_code == 200:
        js_urls = re.findall(r'https://storage\.googleapis\.com/fe-production[^"\']+\.js', homepage.text)
        print(f"  Found {len(js_urls)} JS bundle URLs")
        for js_url in js_urls[:3]:
            print(f"  Fetching: {js_url[:100]}")
            try:
                jr = SESSION.get(js_url, timeout=20, verify=False)
                if jr.status_code == 200:
                    # Extract all api.vexere.com paths
                    api_paths = re.findall(r'["\'](/[a-z][a-z0-9/-]+(?:\?[^"\'<>]+)?)["\']', jr.text)
                    api_paths = [p for p in api_paths if len(p) > 3 and not p.startswith('/static')]
                    unique_paths = sorted(set(api_paths))[:50]
                    print(f"    Found {len(api_paths)} paths, {len(unique_paths)} unique")
                    for p in unique_paths[:20]:
                        print(f"    {p}")
                    
                    # Also look for fetch/axios calls
                    fetch_calls = re.findall(r'(?:fetch|axios\.get|axios\.post)\s*\(["\']([^"\']+)["\']', jr.text)
                    print(f"  fetch/axios calls: {fetch_calls[:10]}")
                    
                    api_calls = re.findall(r'api\.vexere\.com[^"\'<>]{0,80}', jr.text)
                    print(f"  api.vexere.com references: {api_calls[:10]}")
            except Exception as e:
                print(f"    Error: {e}")
            time.sleep(0.5)

print("\n[DONE]")
