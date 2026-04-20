"""
Build a comprehensive, clean inventory of ALL Vexere locations with active routes.
Includes slug-to-name conversion and province mapping.
"""
import csv, re
from collections import defaultdict

# ─── Load the sitemap data ────────────────────────────────────────────────────
rows = []
with open('vexere_complete_locations_sitemap.csv', encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        rows.append(r)

# ─── Slug to display name ─────────────────────────────────────────────────────
def slug_to_name(slug):
    """Convert URL slug to a display name."""
    # Remove province suffix (last part after last dash that is a province slug)
    parts = slug.replace('-', ' ').title()
    return parts

def extract_province_from_slug(slug):
    """Try to extract province name from district slug."""
    # Pattern: [district-name]-[province-slug]
    # e.g. vung-tau-ba-ria-vung-tau -> Vũng Tàu, Bà Rịa - Vũng Tàu
    # We'll just use the slug for now
    return slug

# Vietnamese province names mapping (slug -> Vietnamese name)
PROVINCE_NAMES = {
    "an-giang": "An Giang", "ba-ria-vung-tau": "Bà Rịa - Vũng Tàu",
    "bac-giang": "Bắc Giang", "bac-kan": "Bắc Kạn", "bac-lieu": "Bạc Liêu",
    "bac-ninh": "Bắc Ninh", "ben-tre": "Bến Tre", "binh-dinh": "Bình Định",
    "binh-duong": "Bình Dương", "binh-phuoc": "Bình Phước",
    "binh-thuan": "Bình Thuận", "ca-mau": "Cà Mau", "can-tho": "Cần Thơ",
    "cao-bang": "Cao Bằng", "da-nang": "Đà Nẵng", "dak-lak": "Đắk Lắk",
    "dak-nong": "Đắk Nông", "dien-bien": "Điện Biên", "dong-nai": "Đồng Nai",
    "dong-thap": "Đồng Tháp", "gia-lai": "Gia Lai", "ha-giang": "Hà Giang",
    "ha-nam": "Hà Nam", "ha-noi": "Hà Nội", "ha-tinh": "Hà Tĩnh",
    "hai-duong": "Hải Dương", "hai-phong": "Hải Phòng", "hau-giang": "Hậu Giang",
    "hoa-binh": "Hòa Bình", "hung-yen": "Hưng Yên", "khanh-hoa": "Khánh Hòa",
    "kien-giang": "Kiên Giang", "kon-tum": "Kon Tum", "lai-chau": "Lai Châu",
    "lam-dong": "Lâm Đồng", "lang-son": "Lạng Sơn", "lao-cai": "Lào Cai",
    "long-an": "Long An", "nam-dinh": "Nam Định", "nghe-an": "Nghệ An",
    "ninh-binh": "Ninh Bình", "ninh-thuan": "Ninh Thuận", "phu-tho": "Phú Thọ",
    "phu-yen": "Phú Yên", "quang-binh": "Quảng Bình", "quang-nam": "Quảng Nam",
    "quang-ngai": "Quảng Ngãi", "quang-ninh": "Quảng Ninh",
    "quang-tri": "Quảng Trị", "sai-gon": "TP Hồ Chí Minh", "son-la": "Sơn La",
    "tay-ninh": "Tây Ninh", "thai-binh": "Thái Bình", "thai-nguyen": "Thái Nguyên",
    "thanh-hoa": "Thanh Hóa", "thua-thien-hue": "Thừa Thiên Huế",
    "tien-giang": "Tiền Giang", "tra-vinh": "Trà Vinh", "tuyen-quang": "Tuyên Quang",
    "vinh-long": "Vĩnh Long", "vinh-phuc": "Vĩnh Phúc", "yen-bai": "Yên Bái",
}

# ─── Filter active locations ───────────────────────────────────────────────────
active = [r for r in rows if int(r['as_origin']) > 0]

print(f"Total locations with active routes: {len(active)}")

# Categorize by slug pattern
def infer_province(slug, loc_id):
    """Try to infer province from the slug."""
    # District slugs often end with '-[province-slug]'
    # e.g. vung-tau-ba-ria-vung-tau -> province = ba-ria-vung-tau
    for prov_slug, prov_name in PROVINCE_NAMES.items():
        if slug.endswith('-' + prov_slug):
            district_part = slug[:-len(prov_slug)-1]
            return prov_name, district_part
        if slug == prov_slug:
            return prov_name, None
    return None, None

# Build organized output
locations_out = []
for r in sorted(active, key=lambda x: int(x['id'])):
    loc_id = int(r['id'])
    slug = r['slug']
    cat = r['category']
    routes = int(r['as_origin'])
    
    prov_name, district_part = infer_province(slug, loc_id)
    
    # Determine type
    if slug.startswith('ben-xe-') or slug.startswith('ben-tau-'):
        loc_type = "Bus Terminal"
    elif slug.startswith('san-bay-'):
        loc_type = "Airport"
    elif slug in PROVINCE_NAMES:
        loc_type = "Province"
    elif prov_name and district_part:
        loc_type = "District/City"
    elif 'phnom-penh' in slug or 'prey-veng' in slug or 'svay-rieng' in slug:
        loc_type = "Cambodia"
    elif slug.startswith('chua-') or slug.startswith('nui-') or slug.startswith('ho-'):
        loc_type = "Tourist Attraction"
    else:
        loc_type = "Other"
    
    display_name = slug_to_name(slug)
    
    locations_out.append({
        "id": loc_id,
        "slug": slug,
        "display_name": display_name,
        "province": prov_name or "",
        "type": loc_type,
        "category": cat,
        "active_routes_from": routes,
        "active_routes_to": int(r['as_dest']),
        "vexere_url": f"https://vexere.com/vi-VN/xe-khach-tu-sai-gon-di-x-129t{loc_id}.html",
    })

# ─── Print summary ─────────────────────────────────────────────────────────────
type_counts = defaultdict(int)
for l in locations_out:
    type_counts[l['type']] += 1

print(f"\n====== VEXERE INVENTORY SUMMARY ======")
for t, c in sorted(type_counts.items(), key=lambda x: -x[1]):
    print(f"  {t:25s}: {c:4d}")
print(f"  {'TOTAL':25s}: {len(locations_out):4d}")

# Show provinces specifically
print(f"\n====== 63 PROVINCES ======")
provinces = [l for l in locations_out if l['type'] == 'Province']
for l in sorted(provinces, key=lambda x: x['display_name']):
    print(f"  ID={l['id']:5d} {l['display_name'][:40]:40s} {l['active_routes_from']:4d} routes")

print(f"\n====== TOP DISTRICT/CITY LOCATIONS BY ROUTES ======")
districts = [l for l in locations_out if l['type'] == 'District/City']
districts.sort(key=lambda x: -x['active_routes_from'])
for l in districts[:30]:
    print(f"  ID={l['id']:6d} {l['display_name'][:40]:40s} ({l['province']}) {l['active_routes_from']:4d} routes")
if len(districts) > 30:
    print(f"  ... and {len(districts)-30} more districts")

print(f"\n====== BUS TERMINALS ======")
terminals = [l for l in locations_out if l['type'] == 'Bus Terminal']
for l in sorted(terminals, key=lambda x: -x['active_routes_from']):
    print(f"  ID={l['id']:6d} {l['display_name'][:50]:50s} {l['active_routes_from']:4d} routes")

# Save to CSV
with open("vexere_full_inventory_active.csv", "w", encoding="utf-8-sig", newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(locations_out[0].keys()))
    writer.writeheader()
    writer.writerows(locations_out)
print(f"\nSaved {len(locations_out)} locations to vexere_full_inventory_active.csv")
print("\n[DONE]")
