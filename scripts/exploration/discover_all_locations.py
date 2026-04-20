"""
Vexere Location Discovery Script
Probes Vexere URLs to discover all valid province/city/district IDs
and build the complete province → areas mapping.
"""

import sys
import requests
import urllib3
import json
import re
import time
import csv
from collections import defaultdict

# Use UTF-8 for all output
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "vi-VN,vi;q=0.9",
    "Referer": "https://vexere.com/",
})
SESSION.verify = False

# ── Confirmed province-level IDs (from scraping) ─────────────────────────────
# Each entry: vexere_id → (slug, Vietnamese name, type)
CONFIRMED_PROVINCES = {
    1:    ("ha-noi", "Hà Nội", "municipality"),
    121:  ("ba-ria-vung-tau", "Bà Rịa - Vũng Tàu", "province"),
    124:  ("ha-noi", "Hà Nội (nội thành)", "district"),
    129:  ("sai-gon", "TP Hồ Chí Minh / Sài Gòn", "municipality"),
    1111: ("binh-thuan", "Bình Thuận", "province"),
    1161: ("dak-lak", "Đắk Lắk", "province"),
    1221: ("ha-giang", "Hà Giang", "province"),
    1271: ("hai-phong", "Hải Phòng", "municipality"),
    1321: ("khanh-hoa", "Khánh Hòa", "province"),
    1361: ("lam-dong", "Lâm Đồng", "province"),
    1381: ("lao-cai", "Lào Cai", "province"),
    1411: ("nghe-an", "Nghệ An", "province"),
    1521: ("son-la", "Sơn La", "province"),
}

# Confirmed parent-child relationships (from page link analysis):
# district_id → province_id
CONFIRMED_PARENT_MAP = {
    2131:  121,   # Vũng Tàu → Bà Rịa-Vũng Tàu
    2961:  1111,  # Phan Thiết → Bình Thuận
    21431: 1161,  # Buôn Ma Thuột → Đắk Lắk
    23591: 1321,  # Nha Trang → Khánh Hòa
    23991: 1361,  # Đà Lạt → Lâm Đồng
    24241: 1381,  # Sa Pa → Lào Cai
    24701: 1411,  # Vinh → Nghệ An
    25851: 1521,  # Mộc Châu → Sơn La
}

# Confirmed district names
CONFIRMED_DISTRICTS = {
    2131:  ("vung-tau-ba-ria-vung-tau", "Vũng Tàu"),
    2961:  ("phan-thiet-binh-thuan", "Phan Thiết"),
    21431: ("buon-ma-thuot-dak-lak", "Buôn Ma Thuột"),
    23591: ("nha-trang-khanh-hoa", "Nha Trang"),
    23991: ("da-lat-lam-dong", "Đà Lạt"),
    24241: ("sa-pa-lao-cai", "Sa Pa"),
    24701: ("vinh-nghe-an", "Vinh"),
    25851: ("moc-chau-son-la", "Mộc Châu"),
}


def fetch(url, timeout=20):
    try:
        r = SESSION.get(url, timeout=timeout, verify=False)
        if r.status_code == 200 and len(r.text) > 3000:
            return r.text
        return None
    except Exception:
        return None


def get_title_and_links(html, origin_id):
    """Extract page title and all destination links for a given origin."""
    title_m = re.search(r'<title>([^<]+)</title>', html)
    title = title_m.group(1).strip() if title_m else ""

    links = {}
    for slug, oid, did in re.findall(
        r'href="https://vexere\.com/vi-VN/ve-xe-khach-tu-([^"]+)-(\d+)t(\d+)\.html"',
        html
    ):
        if int(oid) == origin_id:
            did = int(did)
            if did != origin_id:
                links[did] = slug
    return title, links


def probe_id_range(origin_id, origin_slug, id_list, delay=1.0):
    """
    Probe each ID in id_list as a destination from origin_id.
    Returns dict of {dest_id: (title, related_links)}.
    """
    valid = {}
    total = len(id_list)

    for i, dest_id in enumerate(id_list):
        url = (
            f"https://vexere.com/vi-VN/ve-xe-khach-tu-{origin_slug}-di-"
            f"location-{origin_id}t{dest_id}.html"
        )
        html = fetch(url, timeout=15)
        if html:
            title, links = get_title_and_links(html, origin_id)
            if title and "vexere" in title.lower():
                valid[dest_id] = {
                    "title": title,
                    "origin_id": origin_id,
                    "related": links,
                }
                print(f"  [VALID] ID {dest_id}: {title[:70]}")

        time.sleep(delay)
        if (i + 1) % 20 == 0:
            print(f"  Progress: {i+1}/{total} ({len(valid)} found so far)")

    return valid


def fetch_province_page_for_districts(province_id, province_slug, origin_id, origin_slug):
    """
    Fetch the province-level page and extract district/city links within it.
    The key: on a province page, there should be links to specific cities within
    that province using a slug that includes the province name.
    """
    url = (
        f"https://vexere.com/vi-VN/ve-xe-khach-tu-{origin_slug}-di-"
        f"{province_slug}-{origin_id}t{province_id}.html"
    )
    html = fetch(url)
    if not html:
        return {}

    title, all_links = get_title_and_links(html, origin_id)

    # Filter: look for links where the SLUG contains the province slug
    # e.g., for Lâm Đồng (lam-dong), we want links like "da-lat-lam-dong" (Đà Lạt)
    province_related = {}
    for dest_id, slug in all_links.items():
        if province_slug in slug or dest_id == province_id:
            province_related[dest_id] = slug

    # Also look for the "xe đi [City] - [Province] từ [Origin]" breadcrumb pattern
    # These are specific route subpages within this province
    city_links = re.findall(
        r'href="[^"]*-(\d+)t(\d+)\.html"[^>]*>\s*(?:xe đi\s+)?([^<]{3,50}?)(?:\s*[-–]\s*' 
        + re.escape(province_slug.replace('-', ' ').title()) + r')?\s*<',
        html
    )

    return province_related


def discover_province_ids_from_known_districts():
    """
    Use the confirmed parent map to probe for additional provinces.
    Each district page contains a link to its parent province (e.g., "sai-gon-di-lam-dong").
    We use these parent IDs to find any provinces we might have missed.
    """
    print("\n[PHASE 1] Extracting province-district relationships from known pages...")

    province_district_map = defaultdict(dict)

    # Add confirmed relationships
    for dist_id, prov_id in CONFIRMED_PARENT_MAP.items():
        dist_slug, dist_name = CONFIRMED_DISTRICTS[dist_id]
        _, prov_name, _ = CONFIRMED_PROVINCES[prov_id]
        province_district_map[prov_id][dist_id] = dist_name
        print(f"  {prov_name} ({prov_id}) → {dist_name} ({dist_id})")

    return province_district_map


def probe_additional_provinces():
    """
    Try to discover additional province IDs by probing from Sài Gòn.
    Based on the pattern: 4-digit IDs ending in 1 (e.g., 1011, 1021, ...)
    """
    print("\n[PHASE 2] Probing for additional province IDs...")

    # Generate province ID candidates based on observed pattern
    # Known: 1111(Bình Thuận), 1161(Đắk Lắk), 1221(Hà Giang), 1271(Hải Phòng),
    #        1321(Khánh Hòa), 1361(Lâm Đồng), 1381(Lào Cai), 1411(Nghệ An), 1521(Sơn La)
    # The "middle" values: 11,16,22,27,32,36,38,41,52
    # Gap analysis suggests more at: 12,13,14,15,17,18,19,20,21,23-26,28-31,33-35,37,39,40,42-51,53-96

    # Also 3-digit province IDs: 121 (Ba Ria-VT), 129 (TPHCM)
    # Possible others: 122-128, 130-200?

    # Let me probe systematically
    all_candidates = []

    # 3-digit candidates (provinces/municipalities)
    for n in range(100, 200):
        if n not in CONFIRMED_PROVINCES:
            all_candidates.append(n)

    # 4-digit candidates ending in 1 (in range 1011-1991)
    for mid in range(10, 200):
        cid = 1000 + mid * 10 + 1
        if cid not in CONFIRMED_PROVINCES:
            all_candidates.append(cid)

    # Single-digit candidates
    for n in range(2, 100):
        if n not in CONFIRMED_PROVINCES:
            all_candidates.append(n)

    print(f"  Probing {len(all_candidates)} candidate IDs from Sài Gòn...")

    new_provinces = {}
    for cid in all_candidates[:200]:  # Limit to 200 additional probes
        url = (
            f"https://vexere.com/vi-VN/ve-xe-khach-tu-sai-gon-di-"
            f"unknown-129t{cid}.html"
        )
        html = fetch(url, timeout=12)
        if html and len(html) > 8000:
            title_m = re.search(r'<title>([^<]+)</title>', html)
            if title_m:
                title = title_m.group(1).strip()
                # Valid Vexere route pages have "hãng xe" or "Vexere" in title
                if any(kw in title for kw in ["hãng xe", "Vexere", "vé xe"]):
                    new_provinces[cid] = title
                    print(f"  [FOUND] ID {cid}: {title[:70]}")
        time.sleep(0.8)

    return new_provinces


def probe_district_ids_for_province(province_id, province_slug, province_name):
    """
    Probe a range of district IDs to find cities within a given province.
    Districts often have 4-5 digit IDs starting with the province's position number.
    """
    print(f"\n  Probing districts for {province_name} (ID: {province_id})")

    # Based on observed pattern: district IDs seem to be in 4-5 digit ranges
    # Vũng Tàu=2131, Phan Thiết=2961, BMT=21431, Nha Trang=23591
    # Đà Lạt=23991, Sa Pa=24241, Vinh=24701, Mộc Châu=25851
    # These are all in the 2000-30000 range

    found_districts = {}

    # Fetch the province page and look for sub-area links
    for origin_id, origin_slug in [(129, "sai-gon"), (124, "ha-noi")]:
        if origin_id == province_id:
            continue
        url = (
            f"https://vexere.com/vi-VN/ve-xe-khach-tu-{origin_slug}-di-"
            f"{province_slug}-{origin_id}t{province_id}.html"
        )
        html = fetch(url)
        if not html:
            continue

        _, links = get_title_and_links(html, origin_id)

        # Look for links where the slug ends with or contains the province slug
        for dest_id, slug in links.items():
            if dest_id in CONFIRMED_PROVINCES:
                continue  # Skip province-level links (not districts)
            if province_slug.split('-')[0] in slug or province_name.split(' ')[0].lower() in slug:
                found_districts[dest_id] = slug
                print(f"    Candidate district: ID {dest_id} ({slug})")

        time.sleep(1)

    return found_districts


def build_complete_inventory():
    """Build the complete Vexere inventory: provinces and their districts."""

    # Phase 1: Start with confirmed data
    province_district_map = discover_province_ids_from_known_districts()

    # Phase 2: Try to find more provinces
    new_found = probe_additional_provinces()

    # Phase 3: For each province, look for districts
    all_provinces = dict(CONFIRMED_PROVINCES)

    # Process confirmed provinces for districts
    print("\n[PHASE 3] Finding districts for each province...")

    for prov_id, (prov_slug, prov_name, _) in sorted(all_provinces.items()):
        if prov_id in [1, 124, 129]:
            # Major municipalities - they ARE the top-level cities
            continue

        districts = probe_district_ids_for_province(prov_id, prov_slug, prov_name)
        if districts:
            for did, slug in districts.items():
                if did not in province_district_map[prov_id]:
                    province_district_map[prov_id][did] = f"Area {did}"

    return province_district_map, all_provinces, new_found


def generate_final_report(province_district_map, all_provinces):
    """Generate a clean, comprehensive report of Vexere's city inventory."""

    print("\n" + "=" * 70)
    print("VEXERE INVENTORY - ALL CITIES & SUB-AREAS")
    print("=" * 70)

    # Sort provinces: municipalities first, then alphabetically
    municipality_ids = {1, 129, 1271}  # Hà Nội, TPHCM, Hải Phòng

    rows = []

    for prov_id, (prov_slug, prov_name, prov_type) in sorted(all_provinces.items()):
        districts = province_district_map.get(prov_id, {})

        # Also add confirmed districts
        for dist_id, parent_id in CONFIRMED_PARENT_MAP.items():
            if parent_id == prov_id and dist_id not in districts:
                dist_slug, dist_name = CONFIRMED_DISTRICTS[dist_id]
                districts[dist_id] = dist_name

        print(f"\n{'─' * 60}")
        print(f"  {prov_name} (ID: {prov_id}, Type: {prov_type})")
        print(f"  Vexere URL slug: {prov_slug}")

        if districts:
            print(f"  Sub-areas/Districts ({len(districts)}):")
            for dist_id, dist_name in sorted(districts.items()):
                dist_info = CONFIRMED_DISTRICTS.get(dist_id, (None, dist_name))
                final_name = dist_info[1] if isinstance(dist_info, tuple) else dist_name
                dist_slug = dist_info[0] if isinstance(dist_info, tuple) else ""
                print(f"    • {final_name} (ID: {dist_id})")
                rows.append([prov_id, prov_name, prov_type, dist_id, final_name, dist_slug])
        else:
            print(f"  (Accessed directly as province/city level - no sub-districts found)")
            rows.append([prov_id, prov_name, prov_type, "", "", ""])

    return rows


def save_csv(rows):
    """Save the complete inventory to CSV."""
    with open("vexere_complete_inventory.csv", "w", encoding="utf-8-sig", newline='') as f:
        writer = csv.writer(f)
        writer.writerow([
            "Province_ID", "Province_Name", "Province_Type",
            "District_ID", "District_Name", "District_Slug"
        ])
        writer.writerows(rows)
    print(f"\nSaved to vexere_complete_inventory.csv ({len(rows)} rows)")


def save_json_report(province_district_map, all_provinces):
    """Save complete JSON report."""
    report = {
        "metadata": {
            "source": "vexere.com",
            "scraped_date": "2026-04-19",
            "description": "Vexere bus booking platform - all cities and areas inventory"
        },
        "provinces": {}
    }

    for prov_id, (prov_slug, prov_name, prov_type) in sorted(all_provinces.items()):
        districts = {}

        # Add confirmed districts
        for dist_id, parent_id in CONFIRMED_PARENT_MAP.items():
            if parent_id == prov_id:
                dist_slug, dist_name = CONFIRMED_DISTRICTS[dist_id]
                districts[str(dist_id)] = {
                    "id": dist_id,
                    "name": dist_name,
                    "slug": dist_slug,
                    "url": f"https://vexere.com/vi-VN/ve-xe-khach-tu-sai-gon-di-{dist_slug}-129t{dist_id}.html"
                }

        # Add discovered districts
        for dist_id, dist_name in province_district_map.get(prov_id, {}).items():
            if str(dist_id) not in districts:
                dist_slug = CONFIRMED_DISTRICTS.get(dist_id, (None, None))[0] or ""
                districts[str(dist_id)] = {
                    "id": dist_id,
                    "name": dist_name if isinstance(dist_name, str) else f"Area {dist_id}",
                    "slug": dist_slug,
                }

        report["provinces"][str(prov_id)] = {
            "id": prov_id,
            "name": prov_name,
            "type": prov_type,
            "slug": prov_slug,
            "vexere_url": f"https://vexere.com/vi-VN/ve-xe-khach-tu-sai-gon-di-{prov_slug}-129t{prov_id}.html",
            "districts": districts
        }

    with open("vexere_inventory_final.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("Saved to vexere_inventory_final.json")
    return report


def main():
    print("=" * 70)
    print("VEXERE COMPLETE LOCATION DISCOVERY")
    print("=" * 70)

    # Build the complete inventory
    province_district_map, all_provinces, new_found = build_complete_inventory()

    # Show any new provinces found
    if new_found:
        print(f"\n[NEW PROVINCES DISCOVERED]: {len(new_found)}")
        for pid, title in sorted(new_found.items()):
            print(f"  ID {pid}: {title[:60]}")

    # Generate final report
    rows = generate_final_report(province_district_map, all_provinces)

    # Save outputs
    save_csv(rows)
    report = save_json_report(province_district_map, all_provinces)

    # Print summary statistics
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    total_provinces = len(all_provinces)
    total_districts = sum(
        len(d.get("districts", {}))
        for d in report["provinces"].values()
    )
    print(f"  Total provinces/cities: {total_provinces}")
    print(f"  Total districts/areas: {total_districts}")
    print(f"  Approximate total locations: {total_provinces + total_districts}")
    print("\n[DONE]")


if __name__ == "__main__":
    main()
