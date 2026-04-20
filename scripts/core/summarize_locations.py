"""Summarize the locations from sitemap CSV."""
import csv
from collections import defaultdict

rows = []
with open('vexere_complete_locations_sitemap.csv', encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        rows.append(r)

cats = defaultdict(list)
for r in rows:
    cats[r['category']].append(r)

print(f'Total unique locations: {len(rows)}')
print()

for cat, locs in sorted(cats.items()):
    active = [l for l in locs if int(l['as_origin']) > 0]
    print(f'{cat}: {len(locs)} total, {len(active)} with active routes')

print()
print('Province-range (100-800) with active routes:')
province_active = [l for l in cats['province'] if int(l['as_origin']) > 0]
province_active.sort(key=lambda x: int(x['id']))
for l in province_active:
    print(f"  ID={l['id']:5s} {l['slug'][:50]:50s} routes={l['as_origin']}")
print(f'Total province-range with active routes: {len(province_active)}')

print()
total_active = [l for l in rows if int(l['as_origin']) > 0]
print(f'Grand total locations with active routes (as origin): {len(total_active)}')

# Show district_2k active
d2k_active = [l for l in cats['district_2k'] if int(l['as_origin']) > 0]
print(f'\nDistrict_2k active locations ({len(d2k_active)} total):')
for l in sorted(d2k_active, key=lambda x: int(x['id']))[:30]:
    print(f"  ID={l['id']:7s} {l['slug'][:50]:50s} routes={l['as_origin']}")
if len(d2k_active) > 30:
    print(f"  ... and {len(d2k_active)-30} more")

d20k_active = [l for l in cats['district_20k'] if int(l['as_origin']) > 0]
print(f'\nDistrict_20k active locations ({len(d20k_active)} total):')
for l in sorted(d20k_active, key=lambda x: int(x['id']))[:30]:
    print(f"  ID={l['id']:7s} {l['slug'][:50]:50s} routes={l['as_origin']}")
if len(d20k_active) > 30:
    print(f"  ... and {len(d20k_active)-30} more")

other_active = [l for l in cats['other'] if int(l['as_origin']) > 0]
print(f'\nOther active locations ({len(other_active)} total):')
for l in sorted(other_active, key=lambda x: int(x['id']))[:20]:
    print(f"  ID={l['id']:10s} {l['slug'][:50]:50s} routes={l['as_origin']}")

print()
print('=== FINAL ANSWER ===')
print(f'Vexere total unique city/district/location entries in sitemap: {len(rows)}')
print(f'  - Province-level (63 provinces + sub-regions): {len(cats["province"])}')
print(f'  - District/city-level (2000-20000 range): {len(cats["district_2k"])}')
print(f'  - District/city-level (20000-30000 range): {len(cats["district_20k"])}')
print(f'  - Other (old IDs, airports, bus stations, cross-border, tourist spots): {len(cats["other"])}')
print(f'  - Locations with active routes: {len(total_active)}')
