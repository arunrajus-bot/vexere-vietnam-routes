"""
Comprehensive Vexere Location Scraper
Systematically finds all provinces/cities and their areas (districts) in Vexere's inventory.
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

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
    "Referer": "https://vexere.com/",
})
SESSION.verify = False

# ── Discovered IDs from initial scraping ──────────────────────────────────────
# Province-level IDs (used as parent city in Vexere search)
PROVINCE_IDS = {
    1: "Hà Nội",
    121: "Bà Rịa-Vũng Tàu",
    124: "Hà Nội (nội thành)",
    129: "TP Hồ Chí Minh / Sài Gòn",
    1111: "Bình Thuận",
    1161: "Đắk Lắk",
    1221: "Hà Giang",
    1271: "Hải Phòng",
    1281: "Khánh Hòa",
    1361: "Lâm Đồng",
    1381: "Lào Cai",
    1411: "Nghệ An",
    1521: "Sơn La",
}

# Slug map for known provinces (for building probe URLs)
PROVINCE_SLUGS = {
    1: "ha-noi",
    121: "ba-ria-vung-tau",
    124: "ha-noi",
    129: "sai-gon",
    1111: "binh-thuan",
    1161: "dak-lak",
    1221: "ha-giang",
    1271: "hai-phong",
    1281: "khanh-hoa",
    1361: "lam-dong",
    1381: "lao-cai",
    1411: "nghe-an",
    1521: "son-la",
}

# Origin cities to try when probing a province page
ORIGIN_PROBES = [
    (129, "sai-gon"),
    (124, "ha-noi"),
]


def fetch(url, timeout=25):
    try:
        r = SESSION.get(url, timeout=timeout, verify=False)
        if r.status_code == 200:
            return r.text
        return None
    except Exception:
        return None


def extract_route_ids(html, expected_origin_id):
    """Extract all (origin_id, dest_id, slug) pairs from a page."""
    pattern = r'href="https://vexere\.com/vi-VN/ve-xe-khach-tu-([^"]+)-(\d+)t(\d+)\.html"'
    results = set()
    for slug, oid, did in re.findall(pattern, html):
        if int(oid) == expected_origin_id:
            results.add((int(did), slug))
    return results


def probe_province(province_id, province_name, province_slug):
    """
    Fetch the province-level route page from multiple origins and extract
    all linked destination IDs (sub-areas / districts within this province).
    """
    all_dests = {}

    for origin_id, origin_slug in ORIGIN_PROBES:
        if origin_id == province_id:
            continue

        url = (
            f"https://vexere.com/vi-VN/ve-xe-khach-tu-{origin_slug}-di-"
            f"{province_slug}-{origin_id}t{province_id}.html"
        )
        html = fetch(url)
        if not html:
            time.sleep(1)
            continue

        pairs = extract_route_ids(html, origin_id)
        for dest_id, slug in pairs:
            if dest_id != province_id:
                all_dests[dest_id] = slug

        time.sleep(1.2)

    return all_dests


def probe_province_index(origin_id, origin_slug, dest_id, dest_slug, dest_name):
    """
    Fetch a specific destination page and return all related dest links
    (useful for finding sibling areas within the same province).
    """
    url = (
        f"https://vexere.com/vi-VN/ve-xe-khach-tu-{origin_slug}-di-"
        f"{dest_slug}-{origin_id}t{dest_id}.html"
    )
    html = fetch(url)
    if not html:
        return {}

    # Extract the province-level link to find the parent province ID
    # e.g., "sai-gon-di-lam-dong: 129 -> 1361"
    parent_province_pattern = (
        r'href="https://vexere\.com/vi-VN/ve-xe-khach-tu-'
        + re.escape(origin_slug)
        + r'-di-([^"]+)-'
        + str(origin_id)
        + r't(\d+)\.html"'
    )
    # Find the province page link within this area page
    all_links = {}
    for slug, did in re.findall(
        r'href="https://vexere\.com/vi-VN/ve-xe-khach-tu-[^"]*-(\d+)t(\d+)\.html"',
        html,
    ):
        all_links[int(did)] = slug

    return all_links


def discover_all_province_ids():
    """
    Probe a range of IDs from Sài Gòn to discover which ones are valid province IDs.
    This probes IDs in likely ranges based on patterns already observed.
    """
    print("\n[DISCOVERY] Probing province IDs ...")
    valid_provinces = dict(PROVINCE_IDS)  # start with what we know

    # Observed patterns:
    # - Province IDs like 1xx1 (e.g., 1111, 1161, 1221, ..., 1521)
    # - The "middle digits" range from 11 to 96 roughly
    # Generate candidate 4-digit IDs of the form 1XY1
    candidates = []
    for xy in range(0, 1000):
        cid = 1000 + xy * 10 + 1
        if 1000 < cid < 2000:
            candidates.append(cid)

    # Also probe 3-digit IDs in range 100-200
    for c in range(100, 200):
        candidates.append(c)

    # Add all 1-digit to 2-digit candidates
    for c in range(1, 100):
        candidates.append(c)

    # Remove already known
    candidates = [c for c in candidates if c not in valid_provinces]
    candidates.sort()

    print(f"  Will probe {len(candidates)} candidate IDs")

    confirmed = {}
    batch_size = 20
    for i, cid in enumerate(candidates[:300]):  # limit to 300 probes
        url = (
            f"https://vexere.com/vi-VN/ve-xe-khach-tu-sai-gon-di-"
            f"location-129t{cid}.html"
        )
        html = fetch(url, timeout=15)
        if html and len(html) > 5000:
            # Extract province name from breadcrumb or title
            title_match = re.search(r'<title>([^<]+)</title>', html)
            if title_match:
                title = title_match.group(1)
                if "vexere" in title.lower() or "xe" in title.lower():
                    confirmed[cid] = title.strip()
                    print(f"  FOUND ID {cid}: {title.strip()[:80]}")
        time.sleep(0.8)

        if i % 50 == 0:
            print(f"  Progress: {i}/{min(len(candidates), 300)}")

    return confirmed


def extract_name_from_slug(slug):
    """Convert a Vexere URL slug to a readable name."""
    # Remove origin prefix (e.g., "sai-gon-di-" or "ha-noi-di-")
    slug = re.sub(r'^[^-]+-[^-]+-[^-]+-di-', '', slug)
    slug = re.sub(r'^[^-]+-[^-]+-di-', '', slug)
    # Remove province suffix (last word if it's a province name)
    parts = slug.split('-')
    # Capitalize each part
    return ' '.join(p.capitalize() for p in parts)


def scrape_all_provinces():
    """
    Main scraping function: for each known province, discover all district/area pages.
    """
    print("\n[SCRAPING] Province sub-area discovery...")
    results = {}

    for prov_id, prov_name in PROVINCE_IDS.items():
        prov_slug = PROVINCE_SLUGS.get(prov_id, prov_name.lower().replace(' ', '-'))
        print(f"\n  Province: {prov_name} (ID: {prov_id})")

        areas = probe_province(prov_id, prov_name, prov_slug)
        results[prov_id] = {
            "id": prov_id,
            "name": prov_name,
            "slug": prov_slug,
            "areas": areas,
        }

        if areas:
            print(f"    Found {len(areas)} linked area IDs: {list(areas.keys())[:10]}")
        else:
            print(f"    No sub-areas found")

    return results


def fetch_detailed_routes():
    """
    Fetch specific known routes and extract linked sibling areas for each province.
    This uses the "related routes" sidebar on each page.
    """
    print("\n[DETAIL] Fetching detailed route pages...")

    # These are the key routes that show many related areas
    key_routes = [
        # (origin_id, origin_slug, dest_id, dest_slug, dest_name, parent_province)
        (129, "sai-gon", 23991, "da-lat-lam-dong", "Đà Lạt", "Lâm Đồng"),
        (129, "sai-gon", 23591, "nha-trang-khanh-hoa", "Nha Trang", "Khánh Hòa"),
        (129, "sai-gon", 2961, "phan-thiet-binh-thuan", "Phan Thiết", "Bình Thuận"),
        (129, "sai-gon", 21431, "buon-ma-thuot-dak-lak", "Buôn Ma Thuột", "Đắk Lắk"),
        (129, "sai-gon", 2131, "vung-tau-ba-ria-vung-tau", "Vũng Tàu", "Bà Rịa-Vũng Tàu"),
        (124, "ha-noi", 24241, "sa-pa-lao-cai", "Sa Pa", "Lào Cai"),
        (124, "ha-noi", 1221, "ha-giang", "Hà Giang", "Hà Giang"),
        (124, "ha-noi", 25851, "moc-chau-son-la", "Mộc Châu", "Sơn La"),
        (124, "ha-noi", 1271, "hai-phong", "Hải Phòng", "Hải Phòng"),
        (124, "ha-noi", 24701, "vinh-nghe-an", "Vinh", "Nghệ An"),
        (124, "ha-noi", 1411, "nghe-an", "Nghệ An (tỉnh)", "Nghệ An"),
        (124, "ha-noi", 1381, "lao-cai", "Lào Cai (tỉnh)", "Lào Cai"),
        (124, "ha-noi", 1521, "son-la", "Sơn La (tỉnh)", "Sơn La"),
    ]

    location_map = {}

    for origin_id, origin_slug, dest_id, dest_slug, dest_name, province in key_routes:
        url = (
            f"https://vexere.com/vi-VN/ve-xe-khach-tu-{origin_slug}-di-"
            f"{dest_slug}-{origin_id}t{dest_id}.html"
        )
        print(f"\n  Fetching: {dest_name} ({dest_id}) in {province}")
        html = fetch(url)
        if not html:
            print("    [FAIL]")
            time.sleep(2)
            continue

        # Extract title for name confirmation
        title_match = re.search(r'<title>([^<]+)</title>', html)
        title = title_match.group(1).strip() if title_match else dest_name

        # Extract all route links on this page
        route_links = re.findall(
            r'href="https://vexere\.com/vi-VN/ve-xe-khach-tu-([^"]+)-(\d+)t(\d+)\.html"',
            html
        )

        related_from_same_origin = {}
        parent_province_id = None
        for slug, oid, did in route_links:
            oid, did = int(oid), int(did)
            if oid == origin_id:
                related_from_same_origin[did] = slug
                # Check if this links back to a province-level page
                if did < 10000 and did != dest_id:
                    parent_province_id = did

        location_map[dest_id] = {
            "name": dest_name,
            "province": province,
            "parent_province_id": parent_province_id,
            "related_destinations": related_from_same_origin,
        }

        print(f"    Title: {title[:60]}")
        print(f"    Parent province ID: {parent_province_id}")
        print(f"    Related destinations: {list(related_from_same_origin.keys())[:15]}")

        time.sleep(1.5)

    return location_map


def build_province_area_map(province_results, detailed_routes):
    """
    Build a clean map of provinces -> areas using all discovered data.
    """
    # Province-level map
    provinces = {}

    # Add known provinces
    for prov_id, prov_data in province_results.items():
        provinces[prov_id] = {
            "id": prov_id,
            "name": prov_data["name"],
            "areas": {},
        }

    # Enrich with areas discovered from detailed route pages
    for dest_id, dest_data in detailed_routes.items():
        parent_id = dest_data.get("parent_province_id")
        if parent_id and parent_id in provinces:
            provinces[parent_id]["areas"][dest_id] = dest_data["name"]
        elif parent_id:
            # New province discovered
            if parent_id not in provinces:
                provinces[parent_id] = {
                    "id": parent_id,
                    "name": f"Province ID {parent_id}",
                    "areas": {},
                }
            provinces[parent_id]["areas"][dest_id] = dest_data["name"]

    # Also add areas from province probe results
    for prov_id, prov_data in province_results.items():
        for area_id, area_slug in prov_data.get("areas", {}).items():
            area_name = extract_name_from_slug(area_slug)
            if area_id not in provinces[prov_id]["areas"]:
                provinces[prov_id]["areas"][area_id] = area_name

    return provinces


def resolve_area_names(provinces, detailed_routes):
    """
    Try to resolve area names from their slugs or from the detailed routes data.
    """
    # Build a slug -> name map from detailed routes
    slug_name_map = {}
    for dest_id, dest_data in detailed_routes.items():
        slug_name_map[dest_id] = dest_data["name"]

    for prov_id, prov_data in provinces.items():
        for area_id in list(prov_data["areas"].keys()):
            if area_id in slug_name_map:
                prov_data["areas"][area_id] = slug_name_map[area_id]

    return provinces


def save_to_csv(provinces):
    """Save the province -> area map to CSV."""
    with open("vexere_cities_areas.csv", "w", encoding="utf-8-sig", newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Province_ID", "Province_Name", "Area_ID", "Area_Name", "Area_Slug"])

        for prov_id, prov_data in sorted(provinces.items()):
            if not prov_data["areas"]:
                # Province with no areas - write province row only
                writer.writerow([prov_id, prov_data["name"], "", "", ""])
            else:
                for area_id, area_name in sorted(prov_data["areas"].items()):
                    if isinstance(area_name, dict):
                        area_slug = area_name.get("slug", "")
                        area_name = area_name.get("name", f"Area {area_id}")
                    else:
                        area_slug = ""
                    writer.writerow([prov_id, prov_data["name"], area_id, area_name, area_slug])

    print(f"\nSaved to vexere_cities_areas.csv")


def save_to_json(provinces, detailed_routes):
    """Save complete data to JSON."""
    output = {
        "provinces": {
            str(pid): {
                "id": pid,
                "name": pdata["name"],
                "areas": {
                    str(aid): aname
                    for aid, aname in pdata["areas"].items()
                }
            }
            for pid, pdata in sorted(provinces.items())
        },
        "detailed_routes": {
            str(did): {
                "name": ddata["name"],
                "province": ddata["province"],
                "parent_province_id": ddata.get("parent_province_id"),
            }
            for did, ddata in detailed_routes.items()
        }
    }

    with open("vexere_locations_complete.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("Saved to vexere_locations_complete.json")


def print_summary(provinces, detailed_routes):
    """Print a human-readable summary."""
    print("\n" + "=" * 70)
    print("VEXERE INVENTORY - CITIES & AREAS")
    print("=" * 70)

    # Known areas from detailed routes
    known_areas = {did: d["name"] for did, d in detailed_routes.items()}

    for prov_id, prov_data in sorted(provinces.items()):
        print(f"\n{'─' * 50}")
        print(f"  {prov_data['name']} (Vexere ID: {prov_id})")
        if prov_data["areas"]:
            print(f"  Sub-areas ({len(prov_data['areas'])}):")
            for area_id, area_name in sorted(prov_data["areas"].items()):
                display_name = known_areas.get(area_id, area_name)
                print(f"    • ID {area_id}: {display_name}")
        else:
            print(f"  (No sub-areas found - accessed as province-level)")

    # Also show detailed routes not yet mapped to a province
    unmapped = {did: d for did, d in detailed_routes.items()
                if not any(did in p["areas"] for p in provinces.values())}
    if unmapped:
        print(f"\n{'─' * 50}")
        print(f"  Unmapped Areas/Districts ({len(unmapped)}):")
        for did, ddata in sorted(unmapped.items()):
            print(f"    • ID {did}: {ddata['name']} ({ddata['province']})")


def main():
    print("=" * 70)
    print("COMPREHENSIVE VEXERE CITY & AREA SCRAPER")
    print("=" * 70)

    # Step 1: Probe each known province to find sub-areas
    province_results = scrape_all_provinces()

    # Step 2: Fetch detailed route pages for known key destinations
    detailed_routes = fetch_detailed_routes()

    # Step 3: Build unified province -> area map
    provinces = build_province_area_map(province_results, detailed_routes)
    provinces = resolve_area_names(provinces, detailed_routes)

    # Step 4: Print summary
    print_summary(provinces, detailed_routes)

    # Step 5: Save outputs
    save_to_csv(provinces)
    save_to_json(provinces, detailed_routes)

    print("\n[DONE] Scraping complete!")


if __name__ == "__main__":
    main()
