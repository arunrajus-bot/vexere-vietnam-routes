# Vexere — Vietnam City & Route Inventory

Scraped inventory of all cities, districts, and bus routes listed on [vexere.com](https://vexere.com).

---

## Quick Facts (last updated: April 2026)

| Metric | Value |
|---|---|
| Total routes in sitemap | **55,011** |
| Unique locations (all) | **1,326** |
| Active locations (with routes) | **686** |
| — Provinces | 63 |
| — Districts / Cities | 566 |
| — Bus Terminals | 16 |
| — Airports | 14 |
| — Cross-border (Cambodia) | 7 |
| — Tourist Attractions | 4 |

---

## Folder Structure

```
Vexere/
├── scripts/
│   ├── core/               ← Run these for a fresh update
│   │   ├── export_all_routes.py
│   │   ├── parse_all_route_xmls.py
│   │   ├── build_comprehensive_inventory.py
│   │   └── summarize_locations.py
│   └── exploration/        ← Research scripts (API discovery, one-off probes)
│
├── data/
│   ├── current/            ← Latest outputs (replace on each update)
│   │   ├── vexere_all_55011_routes.csv          (55,011 rows)
│   │   ├── vexere_all_55011_routes.json         (10.4 MB)
│   │   ├── vexere_full_inventory_active.csv     (686 active locations)
│   │   └── vexere_complete_locations_sitemap.csv (1,326 all locations)
│   └── archive/            ← Earlier outputs (province-only era)
│
├── raw/                    ← Fetched source files (XML, JSON snapshots)
│   ├── route_sitemap.xml
│   └── nextdata_homepage.json
│
└── README.md               ← This file
```

---

## How to Run an Update

Run the four core scripts in order from the **`scripts/core/`** directory.  
All outputs land in the working directory — move them to `data/current/` afterward.

```powershell
cd "C:\Users\arunraju.s\Desktop\AI_Cursor\Geographies\Vietnam\Vexere\scripts\core"

# Step 1 — Fetch all routes from Vexere's sitemap (takes ~15 seconds)
python export_all_routes.py
# Outputs: vexere_all_55011_routes.csv, vexere_all_55011_routes.json

# Step 2 — Parse the sitemap XMLs into a locations table
python parse_all_route_xmls.py
# Outputs: vexere_complete_locations_sitemap.csv

# Step 3 — Build the clean active-locations inventory
python build_comprehensive_inventory.py
# Outputs: vexere_full_inventory_active.csv

# Step 4 — Print a summary of counts and top routes
python summarize_locations.py
```

Move the new files into `data/current/` (archive the previous ones to `data/archive/`).

---

## Output File Reference

### `vexere_all_55011_routes.csv`
Every bookable route on Vexere, one row per route.

| Column | Description |
|---|---|
| `origin_id` | Vexere numeric ID of the departure location |
| `origin_slug` | URL slug (e.g. `sai-gon`, `bien-hoa-dong-nai`) |
| `dest_id` | Vexere numeric ID of the destination |
| `dest_slug` | Destination URL slug |
| `url` | Full Vexere booking page URL |

### `vexere_full_inventory_active.csv`
All 686 locations that have at least one active route.

| Column | Description |
|---|---|
| `id` | Vexere numeric location ID |
| `slug` | URL slug |
| `display_name` | Human-readable name (title-cased from slug) |
| `province` | Vietnamese province name (where known) |
| `type` | `Province`, `District/City`, `Bus Terminal`, `Airport`, `Cambodia`, `Tourist Attraction`, `Other` |
| `category` | ID range bucket: `province` (100–800), `district_2k` (2k–20k), `district_20k` (20k–30k), `other` |
| `active_routes_from` | Number of routes departing from this location |
| `active_routes_to` | Number of routes arriving at this location |
| `vexere_url` | Example route URL (Sài Gòn → this location) |

### `vexere_complete_locations_sitemap.csv`
All 1,326 location IDs seen anywhere in the sitemap (including inactive ones).

---

## How Vexere's Location ID System Works

| ID Range | Type |
|---|---|
| 11–28 | Legacy province/district IDs (old system) |
| 100–800 | Current province-level IDs (110=Bình Phước … 163=Yên Bái) |
| 2000–20000 | District and city-level IDs |
| 20000–30000 | Secondary district IDs / bus terminal IDs |
| 149xxx | Cambodia province IDs |
| 2xxxxxx+ | Newer special-purpose IDs (airports, tourist spots, newer districts) |

Route URLs follow the pattern:
```
https://vexere.com/vi-VN/ve-xe-khach-tu-[origin-slug]-di-[dest-slug]-[originId]t[destId].html
```

---

## Data Source

Vexere publishes a public SEO sitemap at:
- `https://vexere.com/sitemap.xml` → `https://vexere.com/route.xml` → `route-1.xml` … `route-12.xml`

Each sub-sitemap contains up to 5,000 route URLs. No authentication is required to read the sitemap.

---

## Notes for Future Updates

- **Frequency:** Vexere's sitemap `lastmod` dates suggest it updates quarterly. Running the pipeline monthly is sufficient.
- **New locations:** Any ID not in the current `vexere_complete_locations_sitemap.csv` is a new addition.
- **Discontinued routes:** IDs that drop from `active_routes_from > 0` to `0` between runs have been discontinued.
- **API access:** Vexere's internal REST API (`api.vexere.com`) requires HTTP Basic Auth and a Bearer JWT token fetched from `https://vexere.com/getToken`. See `scripts/exploration/` for research on this. The sitemap approach is simpler and doesn't require authentication.
