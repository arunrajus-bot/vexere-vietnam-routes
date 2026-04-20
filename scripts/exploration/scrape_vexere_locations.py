"""
Vexere City & Area Scraper
Scrapes all cities (Tinh/Thanh pho) and areas (Quan/Huyen) from Vexere's inventory.
"""

import sys
import io
import requests
import urllib3
import json
import re
import time
import csv
from collections import defaultdict

# Fix stdout encoding for Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Suppress SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://vexere.com/",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)
SESSION.verify = False  # Disable SSL verification

# Known province/location IDs extracted from Vexere URLs
# Format: id -> (slug, name)
KNOWN_PROVINCE_IDS = {
    1: ("ha-noi", "Hà Nội"),
    121: ("ba-ria-vung-tau", "Bà Rịa-Vũng Tàu"),
    124: ("ha-noi", "Hà Nội (nội thành)"),
    129: ("sai-gon", "Sài Gòn / TP Hồ Chí Minh"),
    1221: ("ha-giang", "Hà Giang"),
    1271: ("hai-phong", "Hải Phòng"),
    1281: ("khanh-hoa", "Khánh Hòa"),
    131: ("binh-thuan", "Bình Thuận"),
    1361: ("lam-dong", "Lâm Đồng"),
    1411: ("nghe-an", "Nghệ An"),
}

# Known district/area IDs from Vexere URLs
KNOWN_DISTRICT_IDS = {
    2961: ("phan-thiet-binh-thuan", "Phan Thiết", "Bình Thuận"),
    21431: ("buon-ma-thuot-dak-lak", "Buôn Ma Thuột", "Đắk Lắk"),
    23591: ("nha-trang-khanh-hoa", "Nha Trang", "Khánh Hòa"),
    23991: ("da-lat-lam-dong", "Đà Lạt", "Lâm Đồng"),
    24241: ("sa-pa-lao-cai", "Sa Pa", "Lào Cai"),
    25851: ("moc-chau-son-la", "Mộc Châu", "Sơn La"),
}


def try_autocomplete_api(query=""):
    """Try various Vexere autocomplete/search API endpoints."""
    endpoints = [
        f"https://vexere.com/api/search?q={query}",
        f"https://vexere.com/api/locations?q={query}",
        f"https://vexere.com/api/v1/locations/search?keyword={query}",
        f"https://vexere.com/api/v2/locations?keyword={query}",
        f"https://vexere.com/vi-VN/api/search?q={query}",
        f"https://vexere.com/api/location/autocomplete?q={query}",
        f"https://vexere.com/api/places/autocomplete?input={query}",
    ]
    for url in endpoints:
        try:
            r = SESSION.get(url, timeout=10, verify=False)
            if r.status_code == 200:
                print(f"[HIT] {url}")
                return r.json()
            else:
                print(f"[{r.status_code}] {url}")
        except Exception as e:
            print(f"[ERR] {url}: {e}")
        time.sleep(0.3)
    return None


def fetch_page(url, timeout=20):
    """Fetch a Vexere page and return its text."""
    try:
        r = SESSION.get(url, timeout=timeout, verify=False)
        if r.status_code == 200:
            return r.text
        return None
    except Exception as e:
        print(f"[ERR] {url}: {e}")
        return None


def extract_location_links(html):
    """Extract location links from Vexere page HTML (ve-xe-khach-tu-X-di-Y-XtY.html)."""
    pattern = r'href="https://vexere\.com/vi-VN/ve-xe-khach-tu-([^"]+)-(\d+)t(\d+)\.html"'
    matches = re.findall(pattern, html)
    results = []
    for slug, origin_id, dest_id in matches:
        results.append({
            "slug": slug,
            "origin_id": int(origin_id),
            "dest_id": int(dest_id),
        })
    return results


def extract_breadcrumb_locations(html):
    """Extract province/area names from breadcrumb-style links."""
    # Match patterns like: xe đi [Province] từ [City]
    province_pattern = r'xe đi ([^<]+) từ [^<]+'
    matches = re.findall(province_pattern, html)
    return matches


def probe_province_page(province_id, province_name, origin_id=129, origin_name="sai-gon"):
    """Fetch a province-to-destination page and extract all child area links."""
    url = f"https://vexere.com/vi-VN/ve-xe-khach-tu-{origin_name}-di-{province_name}-{origin_id}t{province_id}.html"
    print(f"\n  Probing province page: {url}")
    html = fetch_page(url)
    if not html:
        return []
    links = extract_location_links(html)
    areas = []
    for link in links:
        if link["origin_id"] == origin_id:
            areas.append({
                "dest_id": link["dest_id"],
                "slug": link["slug"],
            })
    return areas


def get_js_bundle_locations():
    """Try to find location data from Vexere JS bundles."""
    # First get the homepage to find the JS bundle URLs
    html = fetch_page("https://vexere.com")
    if not html:
        return None
    
    # Find JS bundle URLs
    js_urls = re.findall(r'src="(/[^"]*\.js[^"]*)"', html)
    print(f"Found {len(js_urls)} JS files")
    
    for js_url in js_urls[:5]:  # Check first 5 JS files
        full_url = f"https://vexere.com{js_url}"
        print(f"  Checking JS: {full_url[:80]}...")
        js_content = fetch_page(full_url)
        if js_content:
            # Look for location data patterns
            if '"provinceId"' in js_content or '"locationId"' in js_content or 'Hà Nội' in js_content:
                print(f"    [FOUND location data in JS!]")
                return js_content
        time.sleep(0.2)
    return None


def scrape_province_subpages(province_id, province_slug, province_vn_name):
    """
    Given a province ID, probe routes FROM various origins TO this province
    to discover all district/area IDs within it.
    """
    areas_found = {}
    
    # Try different origin cities
    origins = [
        (129, "sai-gon"),
        (1, "ha-noi"),
        (1271, "hai-phong"),
    ]
    
    for origin_id, origin_slug in origins:
        url = f"https://vexere.com/vi-VN/ve-xe-khach-tu-{origin_slug}-di-{province_slug}-{origin_id}t{province_id}.html"
        print(f"  Fetching: {url}")
        html = fetch_page(url)
        if not html:
            time.sleep(1)
            continue
        
        # Find all area links within this province 
        # These will be links to specific districts within the province
        pattern = rf'href="https://vexere\.com/vi-VN/ve-xe-khach-tu-[^"]*-(\d+)t(\d+)\.html"[^>]*>([^<]*)</a>'
        matches = re.findall(pattern, html)
        
        # Also look for province-level area links
        area_pattern = r'/ve-xe-khach-tu-[^"]*-(\d+)t(\d+)\.html'
        area_matches = re.findall(area_pattern, html)
        
        for orig_id, dest_id in area_matches:
            orig_id = int(orig_id)
            dest_id = int(dest_id)
            # If destination ID is different from province ID, it's a sub-area
            if dest_id != province_id and orig_id == origin_id:
                areas_found[dest_id] = True
        
        # Look for district names in the page
        district_link_pattern = r'href="[^"]*-(\d+)t(\d+)\.html">([^<]+)</a>'
        for orig_id, dest_id, name in re.findall(district_link_pattern, html):
            if int(orig_id) == origin_id and int(dest_id) != province_id:
                areas_found[int(dest_id)] = name.strip()
        
        time.sleep(1)
    
    return areas_found


def main():
    print("=" * 60)
    print("VEXERE LOCATION SCRAPER")
    print("=" * 60)
    
    # Step 1: Try autocomplete API
    print("\n[1] Testing Vexere autocomplete APIs...")
    api_data = try_autocomplete_api("ha")
    if api_data:
        print(f"API data found: {json.dumps(api_data, ensure_ascii=False)[:500]}")
    
    # Step 2: Try to get JS bundle with location data
    print("\n[2] Looking for location data in JS bundles...")
    js_data = get_js_bundle_locations()
    
    # Step 3: Fetch the main Vexere homepage and extract all location links
    print("\n[3] Fetching Vexere homepage for location links...")
    homepage_html = fetch_page("https://vexere.com")
    if homepage_html:
        links = extract_location_links(homepage_html)
        print(f"  Found {len(links)} location links on homepage")
        for link in links[:20]:
            print(f"    {link}")
    
    # Step 4: Probe province pages from Sài Gòn
    print("\n[4] Probing province-level destination pages from Sài Gòn...")
    
    # Vietnam's 63 traditional provinces - Vexere IDs to probe
    # Based on URL patterns we've discovered
    provinces_to_probe = [
        # ID, slug, Vietnamese name
        (1221, "ha-giang", "Hà Giang"),
        (1271, "hai-phong", "Hải Phòng"),
        (1281, "khanh-hoa", "Khánh Hòa"),
        (131, "binh-thuan", "Bình Thuận"),
        (1361, "lam-dong", "Lâm Đồng"),
        (1411, "nghe-an", "Nghệ An"),
        (121, "ba-ria-vung-tau", "Bà Rịa-Vũng Tàu"),
    ]
    
    all_locations = {}
    
    for prov_id, prov_slug, prov_name in provinces_to_probe:
        print(f"\n  Province: {prov_name} (ID: {prov_id})")
        areas = scrape_province_subpages(prov_id, prov_slug, prov_name)
        all_locations[prov_name] = {
            "province_id": prov_id,
            "province_slug": prov_slug,
            "areas": areas,
        }
        time.sleep(1)
    
    # Step 5: Also probe from known area IDs
    print("\n[5] Probing known area/district pages...")
    
    # Try fetching some district-to-district routes to find more areas
    known_routes = [
        # Route slug, origin_id, dest_id, expected dest name
        ("sai-gon-di-da-lat-lam-dong", 129, 23991, "Đà Lạt"),
        ("sai-gon-di-nha-trang-khanh-hoa", 129, 23591, "Nha Trang"),
        ("sai-gon-di-phan-thiet-binh-thuan", 129, 2961, "Phan Thiết"),
        ("sai-gon-di-buon-ma-thuot-dak-lak", 129, 21431, "Buôn Ma Thuột"),
        ("ha-noi-di-sa-pa-lao-cai", 124, 24241, "Sa Pa"),
        ("ha-noi-di-ha-giang", 124, 1221, "Hà Giang"),
        ("ha-noi-di-moc-chau-son-la", 124, 25851, "Mộc Châu"),
        ("ha-noi-di-hai-phong", 124, 1271, "Hải Phòng"),
        ("ha-noi-di-nghe-an", 124, 1411, "Nghệ An"),
    ]
    
    discovered_locations = defaultdict(list)
    
    for route_slug, origin_id, dest_id, dest_name in known_routes:
        url = f"https://vexere.com/vi-VN/ve-xe-khach-tu-{route_slug}-{origin_id}t{dest_id}.html"
        print(f"\n  Fetching route: {dest_name} ({dest_id})")
        print(f"  URL: {url}")
        html = fetch_page(url)
        if not html:
            print("  [TIMEOUT/FAIL]")
            time.sleep(2)
            continue
        
        # Look for related area links in the sidebar/footer
        # These often contain "xe đi [area] từ [city]" patterns
        area_links = re.findall(
            r'href="https://vexere\.com/vi-VN/ve-xe-khach-tu-([^"]+)-(\d+)t(\d+)\.html"',
            html
        )
        
        print(f"  Found {len(area_links)} route links")
        for slug, o_id, d_id in area_links[:10]:
            print(f"    {slug}: {o_id} -> {d_id}")
            discovered_locations[int(o_id)].append({
                "dest_id": int(d_id),
                "slug": slug,
            })
        
        time.sleep(1.5)
    
    # Step 6: Compile results
    print("\n" + "=" * 60)
    print("COMPILATION OF DISCOVERED LOCATIONS")
    print("=" * 60)
    
    print("\nKnown Provinces/Cities:")
    for pid, (slug, name) in KNOWN_PROVINCE_IDS.items():
        print(f"  ID {pid}: {name} ({slug})")
    
    print("\nKnown Districts/Areas:")
    for did, (slug, name, province) in KNOWN_DISTRICT_IDS.items():
        print(f"  ID {did}: {name}, {province} ({slug})")
    
    print("\nDiscovered from route pages:")
    for origin_id, dests in discovered_locations.items():
        origin_name = KNOWN_PROVINCE_IDS.get(origin_id, (str(origin_id), f"Unknown-{origin_id}"))[1]
        print(f"\n  FROM {origin_name} (ID: {origin_id}):")
        for d in dests:
            print(f"    -> ID {d['dest_id']}: {d['slug']}")
    
    # Save results
    save_results(all_locations, discovered_locations)


def save_results(all_locations, discovered_locations):
    """Save all discovered location data to files."""
    
    # Save raw data as JSON
    output = {
        "known_provinces": {str(k): {"slug": v[0], "name": v[1]} for k, v in KNOWN_PROVINCE_IDS.items()},
        "known_districts": {str(k): {"slug": v[0], "name": v[1], "province": v[2]} for k, v in KNOWN_DISTRICT_IDS.items()},
        "discovered_from_province_pages": {
            name: {
                "province_id": data["province_id"],
                "province_slug": data["province_slug"],
                "areas": {str(aid): aname for aid, aname in data["areas"].items()}
            }
            for name, data in all_locations.items()
        },
        "discovered_from_routes": {
            str(orig_id): [{"dest_id": d["dest_id"], "slug": d["slug"]} for d in dests]
            for orig_id, dests in discovered_locations.items()
        }
    }
    
    with open("vexere_locations_raw.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("\nSaved raw data to vexere_locations_raw.json")


if __name__ == "__main__":
    main()
