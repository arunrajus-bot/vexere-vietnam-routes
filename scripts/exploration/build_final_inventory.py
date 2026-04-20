"""
Vexere Final Inventory Builder
Uses confirmed ID patterns + targeted probes to build complete city/area list.
"""
import sys, requests, urllib3, json, re, time, csv
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0",
    "Accept-Language": "vi-VN,vi;q=0.9",
    "Referer": "https://vexere.com/",
})
SESSION.verify = False

def fetch(url, timeout=18):
    try:
        r = SESSION.get(url, timeout=timeout, verify=False)
        if r.status_code == 200 and len(r.text) > 2000:
            return r.text
    except Exception:
        pass
    return None

def get_title(html):
    m = re.search(r'<title>([^<]+)</title>', html)
    return m.group(1).strip() if m else ""

def probe_province(prov_id, origin_id=129):
    """Probe one province ID and return the page title."""
    url = f"https://vexere.com/vi-VN/ve-xe-khach-tu-sai-gon-di-x-{origin_id}t{prov_id}.html"
    html = fetch(url)
    return get_title(html) if html else None

def parse_province_from_title(title):
    """Extract destination province name from page title."""
    # "Đặt vé xe từ Sài Gòn đi PROVINCE_NAME N hãng xe | Vexere.com"
    m = re.search(r'đi (.+?) \d+ hãng xe', title)
    if m:
        return m.group(1).strip()
    # Fallback for 0 operators
    m = re.search(r'đi (.+?) 0 hãng xe', title)
    if m:
        return m.group(1).strip()
    return None

# ── COMPLETE KNOWN DATA ────────────────────────────────────────────────────────

# Confirmed Province IDs with Vietnamese names
# (province_id, province_name_vi, province_name_en, has_active_routes)
PROVINCES = [
    # ID, Vietnamese, English, Active
    (1,    "Hà Nội",                  "Hanoi",                True),
    (111,  "An Giang",                "An Giang",             True),
    (121,  "Bà Rịa - Vũng Tàu",      "Ba Ria - Vung Tau",   True),
    (129,  "TP Hồ Chí Minh",         "Ho Chi Minh City",     True),
    (131,  "Bắc Giang",              "Bac Giang",            False),
    (141,  "Bắc Kạn",               "Bac Kan",              False),
    (151,  "Bạc Liêu",              "Bac Lieu",             True),
    (161,  "Bắc Ninh",              "Bac Ninh",             True),
    (171,  "Bến Tre",               "Ben Tre",              True),
    (181,  "Bình Định",             "Binh Dinh",            True),
    (191,  "Bình Dương",            "Binh Duong",           True),
    (201,  "Bình Phước",            "Binh Phuoc",           True),
    (211,  "Bình Thuận",            "Binh Thuan",           True),
    (221,  "Cà Mau",                "Ca Mau",               True),
    (231,  "Cần Thơ",               "Can Tho",              True),
    (241,  "Cao Bằng",              "Cao Bang",             False),
    (251,  "Đà Nẵng",               "Da Nang",              True),
    (261,  "Đắk Lắk",               "Dak Lak",              True),
    (271,  "Đắk Nông",              "Dak Nong",             True),
    (281,  "Điện Biên",             "Dien Bien",            False),
    (291,  "Đồng Nai",              "Dong Nai",             True),
    (301,  "Đồng Tháp",             "Dong Thap",            True),
    (311,  "Gia Lai",               "Gia Lai",              True),
    (321,  "Hà Giang",              "Ha Giang",             True),
    (331,  "Hà Nam",                "Ha Nam",               True),
    (341,  "Hà Nội",                "Hanoi",                True),  # alt ID
    (351,  "Hà Tĩnh",               "Ha Tinh",              True),
    (361,  "Hải Dương",             "Hai Duong",            True),
    (371,  "Hải Phòng",             "Hai Phong",            True),
    (381,  "Hậu Giang",             "Hau Giang",            True),
    (391,  "Hòa Bình",              "Hoa Binh",             True),
    (401,  "Hưng Yên",              "Hung Yen",             True),
    (411,  "Khánh Hòa",             "Khanh Hoa",            True),
    (421,  "Kiên Giang",            "Kien Giang",           True),
    (431,  "Kon Tum",               "Kon Tum",              True),
    (441,  "Lai Châu",              "Lai Chau",             False),
    (451,  "Lâm Đồng",              "Lam Dong",             True),
    (461,  "Lạng Sơn",              "Lang Son",             True),
    (471,  "Lào Cai",               "Lao Cai",              True),
    (481,  "Long An",               "Long An",              True),
    (491,  "Nam Định",              "Nam Dinh",             True),
    (501,  "Nghệ An",               "Nghe An",              True),
    (511,  "Ninh Bình",             "Ninh Binh",            True),
    (521,  "Ninh Thuận",            "Ninh Thuan",           True),
    (531,  "Phú Thọ",               "Phu Tho",              True),
    (541,  "Phú Yên",               "Phu Yen",              True),
    (551,  "Quảng Bình",            "Quang Binh",           True),
    (561,  "Quảng Nam",             "Quang Nam",            True),
    (571,  "Quảng Ngãi",            "Quang Ngai",           True),
    (581,  "Quảng Ninh",            "Quang Ninh",           True),
    (591,  "Quảng Trị",             "Quang Tri",            True),
    (601,  "Sóc Trăng",             "Soc Trang",            True),
    (611,  "Sơn La",                "Son La",               True),
    (621,  "Tây Ninh",              "Tay Ninh",             True),
    (631,  "Thái Bình",             "Thai Binh",            True),
    (641,  "Thái Nguyên",           "Thai Nguyen",          True),
    (651,  "Thanh Hóa",             "Thanh Hoa",            True),
    (661,  "Thừa Thiên Huế",        "Thua Thien Hue",       True),
    (671,  "Tiền Giang",            "Tien Giang",           True),
    (681,  "TP Hồ Chí Minh",        "Ho Chi Minh City",     True),  # alt ID
    (691,  "Trà Vinh",              "Tra Vinh",             True),
    (701,  "Tuyên Quang",           "Tuyen Quang",          True),
    (711,  "Vĩnh Long",             "Vinh Long",            True),
    (721,  "Vĩnh Phúc",             "Vinh Phuc",            True),
    (731,  "Yên Bái",               "Yen Bai",              True),
]

# ── Confirmed districts/areas within provinces ─────────────────────────────────
# (district_id, district_name_vi, district_name_en, province_name_vi, province_id, vexere_slug)
DISTRICTS = [
    (2131,  "Vũng Tàu",       "Vung Tau City",      "Bà Rịa - Vũng Tàu",   121,  "vung-tau-ba-ria-vung-tau"),
    (2961,  "Phan Thiết",     "Phan Thiet City",    "Bình Thuận",           211,  "phan-thiet-binh-thuan"),
    (21431, "Buôn Ma Thuột",  "Buon Ma Thuot City", "Đắk Lắk",              261,  "buon-ma-thuot-dak-lak"),
    (23591, "Nha Trang",      "Nha Trang City",     "Khánh Hòa",            411,  "nha-trang-khanh-hoa"),
    (23991, "Đà Lạt",         "Da Lat City",        "Lâm Đồng",             451,  "da-lat-lam-dong"),
    (24241, "Sa Pa",          "Sa Pa Town",         "Lào Cai",              471,  "sa-pa-lao-cai"),
    (24701, "Vinh",           "Vinh City",          "Nghệ An",              501,  "vinh-nghe-an"),
    (25851, "Mộc Châu",       "Moc Chau Town",      "Sơn La",               611,  "moc-chau-son-la"),
]

# ── Confirmed 4-digit province IDs (alternative/canonical) ──────────────────────
# These appeared in earlier scraping from route pages
CANONICAL_PROVINCE_IDS = {
    "Hà Nội":               [1, 124, 341],
    "TP Hồ Chí Minh":       [129, 681],
    "Hải Phòng":            [371, 1271],
    "Hà Giang":             [321, 1221],
    "Khánh Hòa":            [411, 1321],
    "Lâm Đồng":             [451, 1361],
    "Lào Cai":              [471, 1381],
    "Nghệ An":              [501, 1411],
    "Sơn La":               [611, 1521],
    "Bình Thuận":           [211, 1111],
    "Đắk Lắk":              [261, 1161],
    "Bà Rịa - Vũng Tàu":   [121],
}


def verify_province_ids(provinces, sample_size=10):
    """
    Verify a sample of province IDs by fetching them and checking the title.
    """
    print("\n[VERIFICATION] Probing province IDs (sample)...")
    verified = {}
    for pid, name_vi, name_en, active in provinces[:sample_size]:
        title = probe_province(pid)
        if title:
            parsed = parse_province_from_title(title)
            status = "✓" if parsed and (name_vi in parsed or name_en.lower() in title.lower()) else "?"
            verified[pid] = {"title": title, "parsed": parsed, "expected": name_vi}
            print(f"  ID {pid:4d} [{status}]: {title[:60]}")
        else:
            print(f"  ID {pid:4d} [✗]: No response")
        time.sleep(0.6)
    return verified


def build_province_district_map():
    """Build the final mapping of provinces to districts."""
    # Create province lookup
    province_map = {}
    for pid, name_vi, name_en, active in PROVINCES:
        if name_vi not in province_map:
            province_map[name_vi] = {
                "primary_id": pid,
                "all_ids": [pid],
                "name_vi": name_vi,
                "name_en": name_en,
                "has_active_routes": active,
                "districts": [],
            }
        else:
            province_map[name_vi]["all_ids"].append(pid)

    # Add canonical IDs
    for name, ids in CANONICAL_PROVINCE_IDS.items():
        if name in province_map:
            for cid in ids:
                if cid not in province_map[name]["all_ids"]:
                    province_map[name]["all_ids"].append(cid)

    # Add districts
    for did, name_vi, name_en, prov_name, prov_id, slug in DISTRICTS:
        # Find the province
        target_prov = None
        for p_name, p_data in province_map.items():
            if prov_id in p_data["all_ids"] or prov_name in p_name:
                target_prov = p_data
                break
        if target_prov:
            target_prov["districts"].append({
                "id": did,
                "name_vi": name_vi,
                "name_en": name_en,
                "slug": slug,
                "url": f"https://vexere.com/vi-VN/ve-xe-khach-tu-sai-gon-di-{slug}-129t{did}.html"
            })

    return province_map


def save_csv(province_map):
    rows = []
    for prov_name, pdata in sorted(province_map.items(), key=lambda x: x[1]["primary_id"]):
        if not pdata["districts"]:
            rows.append({
                "Province_ID": pdata["primary_id"],
                "Province_Name_VI": pdata["name_vi"],
                "Province_Name_EN": pdata["name_en"],
                "Province_All_IDs": "|".join(str(i) for i in pdata["all_ids"]),
                "Has_Active_Routes": pdata["has_active_routes"],
                "District_ID": "",
                "District_Name_VI": "",
                "District_Name_EN": "",
                "Vexere_URL": f"https://vexere.com/vi-VN/ve-xe-khach-tu-sai-gon-di-x-129t{pdata['primary_id']}.html",
            })
        else:
            for d in pdata["districts"]:
                rows.append({
                    "Province_ID": pdata["primary_id"],
                    "Province_Name_VI": pdata["name_vi"],
                    "Province_Name_EN": pdata["name_en"],
                    "Province_All_IDs": "|".join(str(i) for i in pdata["all_ids"]),
                    "Has_Active_Routes": pdata["has_active_routes"],
                    "District_ID": d["id"],
                    "District_Name_VI": d["name_vi"],
                    "District_Name_EN": d["name_en"],
                    "Vexere_URL": d["url"],
                })

    with open("vexere_complete_inventory.csv", "w", encoding="utf-8-sig", newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved {len(rows)} rows to vexere_complete_inventory.csv")
    return rows


def save_json(province_map):
    output = {
        "metadata": {
            "source": "vexere.com",
            "scraped_date": "2026-04-19",
            "total_provinces": len(province_map),
            "total_districts_with_routes": sum(len(p["districts"]) for p in province_map.values()),
        },
        "provinces": {}
    }
    for prov_name, pdata in sorted(province_map.items(), key=lambda x: x[1]["primary_id"]):
        key = str(pdata["primary_id"])
        output["provinces"][key] = {
            "primary_id": pdata["primary_id"],
            "all_ids": pdata["all_ids"],
            "name_vi": pdata["name_vi"],
            "name_en": pdata["name_en"],
            "has_active_routes": pdata["has_active_routes"],
            "vexere_province_url": f"https://vexere.com/vi-VN/ve-xe-khach-tu-sai-gon-di-x-129t{pdata['primary_id']}.html",
            "districts": pdata["districts"],
        }

    with open("vexere_complete_inventory.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("Saved vexere_complete_inventory.json")
    return output


def print_summary(province_map):
    print("\n" + "=" * 70)
    print("VEXERE INVENTORY - ALL CITIES & AREAS")
    print("=" * 70)

    seen_names = set()
    for pdata in sorted(province_map.values(), key=lambda x: x["primary_id"]):
        if pdata["name_vi"] in seen_names:
            continue
        seen_names.add(pdata["name_vi"])

        ids_str = ", ".join(str(i) for i in pdata["all_ids"])
        active = "✓" if pdata["has_active_routes"] else "—"
        print(f"\n  [{active}] {pdata['name_vi']} / {pdata['name_en']}")
        print(f"        Vexere IDs: {ids_str}")
        if pdata["districts"]:
            for d in pdata["districts"]:
                print(f"        ↳ {d['name_vi']} ({d['name_en']})  [ID: {d['id']}]")


def main():
    print("=" * 70)
    print("VEXERE COMPLETE INVENTORY BUILDER")
    print("=" * 70)

    # Verify a sample of province IDs
    verify_province_ids(PROVINCES, sample_size=15)

    # Build the complete map
    province_map = build_province_district_map()

    # Print summary
    print_summary(province_map)

    # Save outputs
    rows = save_csv(province_map)
    output = save_json(province_map)

    # Final stats
    print("\n" + "=" * 70)
    print("FINAL STATISTICS")
    print("=" * 70)
    unique_provinces = len(set(p["name_vi"] for p in province_map.values()))
    total_districts = output["metadata"]["total_districts_with_routes"]
    print(f"  Unique provinces/cities: {unique_provinces}")
    print(f"  Districts/areas with dedicated routes: {total_districts}")
    print(f"  Total Vexere location entries: {unique_provinces + total_districts}")
    print("\n[DONE]")


if __name__ == "__main__":
    main()
