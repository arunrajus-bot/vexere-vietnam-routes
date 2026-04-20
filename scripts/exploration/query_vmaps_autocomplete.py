"""
Use vmaps.vexere.com/autocomplete?address=... to get all locations.
Query all Vietnamese letter prefixes to collect a comprehensive location list.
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

VMAPS = "https://vmaps.vexere.com"

# ─── Step 1: Understand the autocomplete schema ───────────────────────────────
print("\n=== Testing vmaps autocomplete ===")

# Try various param names
for endpoint in ["/autocomplete", "/location"]:
    for param in ["address", "q", "keyword", "name", "query", "text"]:
        url = f"{VMAPS}{endpoint}?{param}={quote('Hà Nội')}"
        r = SESSION.get(url, headers=headers, timeout=10, verify=False)
        print(f"  [{r.status_code}] {endpoint}?{param}=... : {r.text[:200]}")
        time.sleep(0.2)

# ─── Step 2: Test with valid address param ────────────────────────────────────
print("\n=== Calling vmaps/autocomplete with address param ===")
test_queries = ["a", "hà nội", "sài gòn", "đà lạt", "hải phòng", ""]
for q in test_queries:
    url = f"{VMAPS}/autocomplete?address={quote(q)}"
    r = SESSION.get(url, headers=headers, timeout=10, verify=False)
    print(f"\n  q={repr(q)}: status={r.status_code}")
    if r.status_code == 200:
        try:
            data = r.json()
            print(f"  Response type: {type(data).__name__}")
            if isinstance(data, list):
                print(f"  Count: {len(data)}")
                print(f"  First 3: {data[:3]}")
            elif isinstance(data, dict):
                print(f"  Keys: {list(data.keys())}")
                print(f"  Preview: {str(data)[:300]}")
        except:
            print(f"  Raw: {r.text[:200]}")
    else:
        print(f"  Error: {r.text[:200]}")
    time.sleep(0.3)

print("\n[DONE CHECK 1]")

# ─── Step 3: If autocomplete works, scrape ALL locations ─────────────────────
# Vietnamese first letters covering all cities
VN_LETTERS = [
    "a", "ă", "â", "b", "c", "d", "đ", "e", "ê", "g", "h", "i",
    "k", "l", "m", "n", "o", "ô", "ơ", "p", "q", "r", "s", "t",
    "u", "ư", "v", "x", "y",
    # Common city prefixes
    "an", "bà", "bắc", "bến", "bình", "buôn", "cà", "cần", "cao",
    "châu", "đà", "đắk", "điện", "đồng", "gia", "hà", "hải", "hậu",
    "hòa", "hồ", "hưng", "khánh", "kiên", "kon", "lạng", "lào",
    "lâm", "long", "nam", "nghệ", "ninh", "phú", "quảng", "sài",
    "sóc", "sơn", "tây", "thái", "thanh", "thừa", "tiền", "trà",
    "tuyên", "vĩnh", "vũng", "yên",
]

all_locations = {}
found_with_routes = {}

print("\n=== Querying all city prefixes via vmaps/autocomplete ===")

def parse_autocomplete_result(data):
    """Parse autocomplete response and extract location entries."""
    locs = []
    if isinstance(data, list):
        for item in data:
            locs.append(item)
    elif isinstance(data, dict):
        # Try common wrapper keys
        for key in ['data', 'results', 'locations', 'items', 'suggestions']:
            if key in data:
                inner = data[key]
                if isinstance(inner, list):
                    locs.extend(inner)
                    break
    return locs

# First test to see if it works
test_url = f"{VMAPS}/autocomplete?address={quote('a')}"
r_test = SESSION.get(test_url, headers=headers, timeout=10, verify=False)
if r_test.status_code != 200:
    print(f"WARNING: autocomplete returns {r_test.status_code}: {r_test.text[:200]}")
    print("Trying /location?address=... instead")
    AUTOCOMPLETE_ENDPOINT = "/location"
else:
    print(f"autocomplete works! Sample: {r_test.text[:200]}")
    AUTOCOMPLETE_ENDPOINT = "/autocomplete"

for query in VN_LETTERS:
    url = f"{VMAPS}{AUTOCOMPLETE_ENDPOINT}?address={quote(query)}"
    try:
        r = SESSION.get(url, headers=headers, timeout=10, verify=False)
        if r.status_code == 200:
            try:
                data = r.json()
                locs = parse_autocomplete_result(data)
                for loc in locs:
                    loc_id = loc.get('id') or loc.get('_id') or loc.get('location_id')
                    loc_name = loc.get('name') or loc.get('title') or loc.get('display_name') or str(loc)
                    if loc_id:
                        all_locations[str(loc_id)] = loc
                print(f"  q={repr(query):15s}: {len(locs):3d} results → total unique: {len(all_locations)}")
            except:
                print(f"  q={repr(query):15s}: parse error: {r.text[:100]}")
        else:
            print(f"  q={repr(query):15s}: status {r.status_code}")
    except Exception as e:
        print(f"  q={repr(query):15s}: error {e}")
    time.sleep(0.4)

print(f"\nTotal unique locations found: {len(all_locations)}")
if all_locations:
    print("\nSample (first 10):")
    for i, (lid, loc) in enumerate(list(all_locations.items())[:10]):
        print(f"  {lid}: {loc}")

    # Save results
    with open("vmaps_locations.json", "w", encoding="utf-8") as f:
        json.dump(list(all_locations.values()), f, ensure_ascii=False, indent=2)
    print(f"\nSaved to vmaps_locations.json")

print("\n[DONE]")
